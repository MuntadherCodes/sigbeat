# detector/ — SIG-φ implementation

Two Maven modules, Java 11+.

## sigphi-core (no dependencies)

`io.sigphi.core` implements `docs/ALGORITHM.md` exactly: `Signature` (28-byte wire format), `NormalAccrual`,
the four baselines (`Baselines.Timeout`, `PhiCassandra`, `PhiNormal`, `PhiOob`, `Iaso`), `SigPhi`
(per-resource accrual, staleness discount, contradiction rule, max/wsum/fisher fusion, attribution),
`Detectors` (keys, defaults, factory), `Events` (events.jsonl line builders) and `Replay` (offline replay
of a campaign directory, byte-comparable with `analysis/replay.py`).

```
./build.sh core                         # Maven if present, else plain javac; runs the self-test
java -jar sigphi-core/target/sigphi-core-1.0.0.jar selftest
java -jar sigphi-core/target/sigphi-core-1.0.0.jar replay --campaign ../analysis/tests/synthetic --out /tmp/r
java -jar sigphi-core/target/sigphi-core-1.0.0.jar decode <40-char signature>
```

Equivalence with the Python reference is enforced by `analysis/tests/test_replay_equivalence.py` (identical
transitions, levels within 1e-6 on the synthetic campaign). `SelfTest` asserts the same hand-computed values
as `analysis/tests/test_detectors.py`. Run both after any change to either implementation.

## sigphi-cassandra (Cassandra 4.1 integration)

A Java agent (`-javaagent:sigphi-cassandra-1.0.0-all.jar`, shaded with sigphi-core) that, once gossip is up:

* publishes the node's signature in gossip `ApplicationState.X1` every second (`SignatureCollector` reads
  `/proc/pressure/*`, `/proc/loadavg`, `/proc/stat`, `/proc/vmstat`, `/proc/diskstats`, `/proc/net/dev`,
  `/proc/net/snmp`);
* runs every detector in shadow mode against the identical heartbeat stream (`ShadowMonitor` polls the
  gossip endpoint table every 25 ms; an arrival is a new heartbeat version, timestamped with the endpoint
  state's own update time) and writes `trace.jsonl` / `events.jsonl`;
* scrapes peers' `/metrics` every 5 s for the phi-oob baseline (`OobScraper` → `oob.jsonl`) and sends
  1 Hz `ECHO_REQ` probes with a 100 ms deadline for the IASO-style baseline (`EchoProber` → `echo.jsonl`);
* records overhead every 10 s (`OverheadRecorder` → `overhead.jsonl`);
* serves `GET /metrics`, `/status`, `/control/signature/on|off`, `/health` on port 9114 (the contract
  used by `orchestration/run_campaign.py`).

`CassandraGossip` is the only class that imports Cassandra; the API surface it uses is listed in its Javadoc.
`SigPhiFailureDetector` is the drop-in `IFailureDetector` for the validation run (convict mode); it needs
the one-method `cassandra-4.1-pluggable-fd.patch` and `-Dcassandra.failuredetector.class=...`.

Build: `./build.sh cassandra` (needs Maven and access to Maven Central for `cassandra-all:4.1.9`). On a
machine without Central access, `./build.sh check-cassandra` compiles the module against `api-stubs/`, which
mirror the 4.1 signatures used — a syntax/type sanity check, not a replacement for the real build. The
module was exercised offline with a fake `GossipView` (3 peers, one degrading) and produced the expected
trace, events (attribution `cpu`), echo, overhead lines and HTTP responses; the first run on a real
cluster is the smoke test in `docs/RUNBOOK.md` and is the point at which the Cassandra API assumptions
(listed in `CassandraGossip`) get confirmed.

System properties are documented in `SigPhiAgent`. The Ansible role sets `sigphi.enabled`, `sigphi.node`,
`sigphi.out`, `sigphi.mode`, `sigphi.metrics.port`, `sigphi.listen_address`, `sigphi.datadir`,
`sigphi.nodemap` and the `-javaagent` flag.

### Things to confirm on the first cluster start

1. `tail -f /opt/cassandra/logs/system.log | grep sigphi` shows `[sigphi] started on n01 ... iface=ens10 datadev=dm-0`.
   If `iface=null` set `-Dsigphi.iface`; if `datadev=null` set `-Dsigphi.datadev` to the name in `/proc/diskstats`
   (for the dm-delay device it is `dm-N`).
2. `curl n01:9114/metrics` shows non-null values for all nine fields (net_drop may legitimately be 0.0).
3. `nodetool gossipinfo | grep X1` on any node shows 40-character values that change every second.
4. `head -3 /var/log/sigphi/trace.jsonl` shows one line per peer per second with `sig` populated and
   `t` increasing; `/var/log/sigphi/events.jsonl` shows 1 Hz samples for six detectors per peer.
5. Replay the first minutes of the trace (`java -jar sigphi-core.jar replay --campaign <collected dir>`) and
   compare with the online events (`analysis/metrics.py` agreement check, target ≥ 99 % of samples).
