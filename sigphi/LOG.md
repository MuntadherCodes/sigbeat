# SIG-φ three-part implementation: log

What was done under `sigphi/`, in order, with versions, commands and results, including what failed. Times are
UTC. The specification is `SPEC.md`; the confirmatory test's own log stays `killtest/results/confirm/LOG.md`.

---

## 2026-10-30 — Step 0 (preparation) and the design specification

**Mandate.** Decided by Fahad on 30 October: SIG-φ becomes three standalone parts (core library in Java 11 without
a Cassandra dependency; a node agent in its own process derived from `killtest/node/kt_collector.py`; a Cassandra
4.1 adapter with shadow and convict modes). Implement the current design (proposal of 30 September §3 and §5,
`killtest/AMENDMENT_A10.md`, `killtest/ktlib`), not the September window design of `docs/ALGORITHM.md` §4. New
code goes under `sigphi/`. This step: preparation and the spec only; no detector code, no cloud, nothing pushed.

### 0a. JDK 11 and Maven installed in the `sigphi-kt` container

Container: Ubuntu 24.04.5 LTS (WSL 2 host, kernel 6.6.87.2), user `kt` with passwordless sudo. Before: no `java`,
`javac` or `mvn` on the path. Commands (`DEBIAN_FRONTEND=noninteractive`):

```
sudo apt-get update -qq                                                    # 20:56:48, rc 0
sudo apt-get install -y -qq --no-install-recommends openjdk-11-jdk-headless maven   # 20:58:45 → 21:07:10, rc 0
```

Installed (42 packages, `dpkg` "Setting up" order): liblcms2-2 2.14-2ubuntu0.1, libslf4j-java 1.7.32-1,
libplexus-utils2-java 3.4.2-1, libplexus-classworlds-java 2.7.0-1, libjsr305-java 0.1~+svn49-11, java-common
0.75+exp1, libaopalliance-java 20070526-7, libcommons-cli-java 1.6.0-1, libplexus-component-annotations-java 2.1.1-1,
libgeronimo-annotation-1.3-spec-java 1.3-1, libgeronimo-interceptor-3.0-spec-java 1.0.1-4fakesync, libnspr4
2:4.35-1.1build1, libjansi-java 2.4.1-2, libapache-pom-java 29-2, libatinject-jsr330-api-java 1.0+ds1-5,
libplexus-interpolation-java 1.26-1, libpcsclite1 2.0.3-1build1, libjpeg-turbo8 2.1.5-2ubuntu2,
libwagon-http-shaded-java 3.5.3-1, ca-certificates-java 20240118, libcdi-api-java 1.2-3, libjpeg8 8c-2ubuntu11,
libwagon-provider-api-java 3.5.3-1, libmaven-parent-java 35-1, libcommons-parent-java 56-1, libsisu-inject-java
0.3.4-2, libnss3 2:3.98-1ubuntu0.3, libplexus-cipher-java 2.0-1, libsisu-plexus-java 0.3.4-3, libcommons-lang3-java
3.14.0-1, libplexus-sec-dispatcher-java 2.0-3, libwagon-file-java 3.5.3-1, libcommons-io-java 2.11.0-2,
**openjdk-11-jre-headless 11.0.32.1+1-1ubuntu1~24.04**, libmaven-resolver-java 1.6.3-1, libmaven-shared-utils-java
3.3.4-1, libguava-java 32.0.1-1, liberror-prone-java 2.18.0-1, libguice-java 4.2.3-2, libmaven3-core-java 3.8.7-2,
**maven 3.8.7-2**, **openjdk-11-jdk-headless 11.0.32.1+1-1ubuntu1~24.04**. Not installed: default-jre-headless,
openjdk-21 (the `--no-install-recommends` flag kept Maven on JDK 11).

Versions: `java -version` → OpenJDK 11.0.32.1 (2026-08-18, build 11.0.32.1+1-post-1ubuntu1-24.04-Ubuntu);
`javac 11.0.32.1`; `mvn -v` → Apache Maven 3.8.7, Maven home /usr/share/maven, Java 11.0.32.1 at
/usr/lib/jvm/java-11-openjdk-amd64; `update-alternatives --display java` → java-11 is the only and current link.

Maven Central access: `HEAD https://repo.maven.apache.org/maven2/org/apache/cassandra/cassandra-all/maven-metadata.xml`
→ HTTP 200 in 0.6 s; the `sigphi-core` build resolved its plugins and JUnit 5.10.2 from Central (`~/.m2` created
by that build). `cassandra-all-4.1.9-sources.jar` (5,224,957 bytes) downloaded for step 0d, SHA-1
`8455b9e4b1889fed8d5069daca87e65ef72f48f8` matching Central's `.sha1`.

Also, not a system change: `pypdf 6.21.4` installed with `pip --target` into this session's scratchpad folder only,
to extract the proposal PDF's text; `poppler-utils` was not installed.

### 0b. September Java tests and the ktlib suite

- `detector/sigphi-core`: `mvn -B -q package` (JDK 11, surefire 3.2.5, JUnit 5.10.2) — **CoreTest: 3 tests run,
  1 failure, 0 errors** (`replayProducesTransitionsAndSamples`, `CoreTest.java:53`); the two other tests
  (`handValuesAgreeWithPythonReference`, `jsonRoundTrip`) pass. The build therefore produced no jar in that run.
  Reproduced outside Maven: the first `sigphi` transition in the test's synthetic trace is a stale-component alarm
  (`"components": {"time": 0.179, "cpu": 0.0, …, "stale": 46.12}, "attribution": "unattributed"`) at the tick one
  second after an arrival — the September stale window learns `ln(1 + 200 ms)` at arrivals and is queried with
  1,160–1,200 ms at ticks, so it sits at the σ-floor and crosses the 50-cap; the detector then flaps S/T on every
  arrival/tick pair until the cpu jump at t = 45 s, which is attributed `cpu` correctly. Not fixed in `detector/`
  (SPEC §3.5 replaces φ_stale; SPEC §7.5 records this).
- `SelfTest` (`java -cp target/classes io.sigphi.core.Main selftest`): **69 checks, ALL OK**, on the freshly
  compiled classes and on the committed jar.
- `mvn -B -q package -DskipTests` → fresh `target/sigphi-core-1.0.0.jar` (54,596 bytes, 21:16); with it,
  `analysis/tests/test_replay_equivalence.py` (Java ↔ Python replay on the synthetic campaign): **2 passed** in
  26.8 s. (The 41-passed/2-skipped result of the analysis suite earlier that day had skipped these two for lack
  of Java.)
- The committed jar `detector/sigphi-core/target/sigphi-core-1.0.0.jar` (tracked in git, Sep 15 build) was
  overwritten by the Maven build and **restored with `git checkout`**; the build directories Maven created
  (`target/classes`, `test-classes`, `surefire-reports`, `maven-archiver`, `maven-status`) and the `__pycache__`
  folders the test runs created under `analysis/` were removed. A copy of the fresh jar is in the session's
  scratchpad only.
- `killtest/tests` (background job, `.venv/bin/python -m pytest tests -q`): **134 passed, 0 failed, 2 warnings,
  1,364.66 s (22 min 44 s)**; slowest: `test_day_roles.py::test_shifted_pipeline` 512.7 s,
  `test_pipeline.py::test_sealing_and_stages` 388.0 s, `test_a10_pipeline.py::test_detection_window_and_lines`
  (setup) 383.7 s. Warnings: two `divide by zero encountered in log` from pandas in
  `test_power_peer.py::test_power_reference_mode_on_the_archive`.

### 0c. Amendments A2 and A3 in the September detector

- In this repository "A2" and "A3" are kill-test amendments to the statistical checks (`PREREG.md` §11,
  `AMENDMENT_A10.md` §4): A2 = the bias-equivalent false-alarm ratio go line (`fa_check.ratio_go_mode`), A3 = the
  count cost measured against the budget and the LLR floor `count_llr_min_mu: 0.1`. `docs/PROTOCOL.md` §11
  contains only amendment A1 (15 September: `sigphi-rel`, `spike-single`).
- None of the detector features named — a pre-state learning gate, φ_stale evaluated at arrival, a two-phase tick,
  shadow windows, `tick()`, `t_rebase_s` — exists in `detector/sigphi-core` (Java), `analysis/detectors.py`
  (Python) or `docs/ALGORITHM.md`. What exists: post-state gating only (ALGORITHM.md §0 and §4 step 4,
  `SigPhi.onArrival`), a 1-s tick that re-evaluates (`Detector.evaluate`, `Replay.TICK_MS`), φ_stale learned at
  arrivals and evaluated at ticks (the flap of 0b), and no re-baselining of any kind. `grep` for `t_rebase`,
  `shadow window`, `two-phase`, `pre-state` finds nothing in the tree; `git log -S` over all history finds no
  commit that ever contained them.
- The 22 September package is **not on this machine**: no file in `/home/kt`, `/in`, `/out`, `/opt`, `/srv`,
  `/root` or `/tmp` is dated 18–30 September or contains those identifiers (apart from this session's own files);
  `/in/campaign/sigphi-experiment (1).zip` is dated 15 September (255 files; the baseline commit `e4d0012` of 2
  October was made from it), `/in/bundle/sigphi-killtest-v2.1.zip` is the 2 October kill-test package; the
  repository's history starts on 2 October. The only later document is the proposal PDF
  (`/in/bundle/SIG-phi_Proposal_2026-09-30.pdf`, copy of 30 September), whose §5.6 names trust-gated learning and
  the 600-s re-baselining; SPEC.md §1.5 and §4 specify these features from that text (open decision D12).

### 0d. Cassandra 4.1.9 sources (the version the clusters ran, `infra/ansible/group_vars/all.yml:19`)

- **Replacing the failure detector needs no patch.** `cassandra.yaml` has `failure_detector` (`Config.java:408`,
  default `"FailureDetector"`); `DatabaseDescriptor` builds `FailureDetector.instance` from it
  (`DatabaseDescriptor.java:1322`, `:1379–1384`, `:1655`; `FailureDetector.java:75`) with `FBUtilities.construct`
  (public no-arg constructor; a name without a dot is prefixed `org.apache.cassandra.gms.`). The September
  `cassandra-4.1-pluggable-fd.patch` re-implements this hook as a system property; it is unnecessary.
- **Contract:** `IFailureDetector` (`isAlive`, `interpret`, `report`, `remove`, `forceConviction`, listener
  registration); `report()` on every applied newer heartbeat version/generation (`Gossiper.java:1365, 1377, 1632`),
  `interpret()` once per endpoint per 1-s gossip round (`:1103`); conviction → `Gossiper.convict` → `markDead`
  (`:586–612`); a convicted node that keeps heartbeating is marked alive again on its next applied state (`:1620`,
  `markAlive` → `ECHO_REQ` → `realMarkAlive`, `:1385–1420`), so only a stopped node stays convicted — the reason
  only Φ_stop may convict. Stock φ: window 1,000, `INITIAL_VALUE` 2,000 ms, `MAX_INTERVAL` = `INITIAL_VALUE`,
  `φ = Δt / mean / ln 10`, threshold `phi_convict_threshold` 8, local-pause guard 5 s. MBean
  `org.apache.cassandra.net:type=FailureDetector` registered by the stock constructor; `PendingHintsTable` tests
  `instanceof FailureDetectorMBean`.
- **Shadow observation without replacing the detector:** `Gossiper.register(IEndpointStateChangeSubscriber)`
  (`:464`) gives `onChange(ep, X1, value)` for every applied `X1` (`applyNewStates`, `:1682/1699`); heartbeat
  arrival instants are visible only by polling `EndpointState.getUpdateTimestamp()` (September `ShadowMonitor`).
- **Gossip can carry the signature:** `ApplicationState.X1 … X10` are reserved and unused in 4.1.9 (no reference
  outside the enum); `addLocalApplicationState(X1, VersionedValue.unsafeMakeVersionedValue(value, version))`
  (`:2118`); the value is a `String` written with `writeUTF` (≤ 65,535 bytes, `VersionedValue.java:332`) plus a
  4-byte version; no other gossip size cap applies to a 36-character value.
- Details, line references and the resulting adapter design: SPEC.md §6.

### Step 1. `sigphi/SPEC.md`

Written: nine sections (parts and interfaces; ktlib field definitions; the 26-byte wire format byte by byte;
learning with the frozen model, trust gate, bounded drift, 600-s re-baselining and hysteresis; verdicts and A10
attribution with the Φ_stop-only eviction rule; Cassandra integration and the five baselines; tests including the
equivalence test on the confirmatory archive; fourteen open decisions with recommendations; the reuse map and
layout). Sources and their precedence are stated at its top. Committed together with this log entry and a
pointer line in `killtest/results/confirm/LOG.md`; a git bundle was made with `killtest/tools/backup.sh` right after
the commit (the bundle's path is in the day's report).
