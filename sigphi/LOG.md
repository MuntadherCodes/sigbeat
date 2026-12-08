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

## 2026-10-30 — SPEC.md revision 2 after the author's review, and the codec measurement

**Review points incorporated** (the author's list of 30 October; approved from the step-0 report: the install
record here, and documenting rather than fixing the September JUnit failure, which is S-A2a's case): the 22
September detector amendments are named S-A2/S-A3 and quoted in SPEC §4.2 with their translation to the curve
design; φ_stale evaluated at arrival and held (§3.4); two-phase tick (§1.5); trust gate, shadow baseline and
re-baselining with the per-bin median rule (§4.4–4.6); exact replay from a trace of every core input and the
live-equals-replay test (§1.1, §7.6); the codec acceptance check per field (§3.5, §7.2); the hook bound to
`127.0.0.1` with absent-never-zero (§1.2); `req` as kt_collector counted it; φ_stale calibrated on each campaign's
training days; D8 restated as primary (frozen) and secondary (replay with learning + S-A3) analyses.

**Codec measurement** (ktlib at `51da14c`, frozen model of `aa4e585`, dedicated arm, days 7–10; scripts appended
below, run from the session's scratchpad in about 40 s each):

- The exact-path replay with ktlib's own functions (`PartSet`, `residuals(point, winsorise=False)`,
  `unit_series`, `cusum_path`, `excursions`) reproduces `work/stages/verdict.json`'s `fa.per_unit_test` sums for
  every node field — frozen alarms / k = 2 / k = 3: F2 87/303/167, F3 70/102/85, F7 95/575/262, F4 30/333/166,
  F5 133/228/186, F10 0/0/0, F11 518/1717/1190. The equivalence harness of SPEC §7.2 is this method.
- Layout A = the revision-1 26-byte layout (14 × 12-bit hybrid, 50-ms `dt`): 3,090 of 362,856 intervals (days
  4–10) change load bin; largest |Δφ| F2 1.227, F3 0.457, F7 2.072, F4 0.067, F5 0.936, F11 0.314; alarms
  differing F2 4/87, F3 28/70, F7 21/95, F4 1/30, F5 18/133, F11 4/518.
- Layout B (12-bit values, exact `req` and `dt`): no bin moves, but F3 18, F7 14, F5 20, F11 4 alarms still differ.
  Layout C (16-bit `req`, 12-bit others): as B. Layout D (all 16-bit, 50-ms `dt`): 13 bin moves; F3 2, F7 1 alarms
  differ; F2's k = 2 count 303 → 302. Layout F (all 16-bit, 10-ms `dt`): 12 bin moves, same alarm picture.
- **Layout E = L34 (all 16-bit hybrid, exact 1-ms `dt`)**: 0 bin moves; largest |Δφ| F2 0.000, F3 0.004, F7 0.034,
  F4 0.000, F5 0.019, F10 0.000, **F11 0.011**; alarms identical for F2, F4, F5, F10, **F11**; F3 2 and F7 1
  differing alarms, all three at intervals where the exact path's φ is within 0.1 of `k`; k = 2 counts identical
  everywhere, k = 3 identical except F7 262 → 263.
- The archive's `dt`: 10.000 s, SD 2.9 ms, 0.1 %–99.9 % within 9.998–10.002 s, min 8.766, max 11.234.
- Conclusion written into SPEC §3: the 26-byte layout cannot carry ktlib's fourteen quantities without changing the
  deployed alarms; L34 (34 bytes, 48 base64 characters, 16-bit u16h codes exact below 32,768) is recommended (D3);
  the author owns the change to the proposal's stated bound. Day 11 (attribution) and the link fields were not run;
  SPEC §7.2 covers them.

**Files:** `sigphi/SPEC.md` (revision 2), this log. Committed as one commit; the spec copied to
`/out/sigphi-SPEC-<commit>.md` and a git bundle made with `killtest/tools/backup.sh` (paths in the day's report).

### Appendix: the codec measurement scripts (as run; paths are this machine's)

`codec_effect2.py`:

```python
"""Codec effect on the frozen CUSUMs (confirmatory archive, dedicated arm, days 7-10): four layouts, plus the check
that the exact path reproduces the verdict stage's own excursion counts."""
import sys, json, math, copy
import numpy as np, pandas as pd
sys.path.insert(0, '/home/kt/sigphi-experiment/killtest')
from ktlib import config as KC
from ktlib.analysis import checks as C, cusum as K, fields as FD
from ktlib.analysis.curves import Curve
from ktlib.analysis.ingest import assign_bins
WORK = '/home/kt/sigphi-experiment/killtest/results/confirm/work'
cfg = KC.load('/home/kt/sigphi-experiment/killtest/config/confirm.yaml')
model = json.load(open(WORK + '/frozen/model.json'))
verdict = json.load(open(WORK + '/stages/verdict.json'))
TRAIN, TEST = [4, 5, 6], [7, 8, 9, 10]
LN10 = math.log(10.0)

def hybrid(v, exact_below, codes_per_octave, max_code):
    v = np.asarray(v, float); out = np.full(v.shape, np.nan)
    ok = np.isfinite(v) & (v >= 0)
    small = ok & (v < exact_below); out[small] = np.round(v[small])
    big = ok & (v >= exact_below)
    lo = math.log2(exact_below)
    code = np.minimum(max_code, exact_below + np.round(codes_per_octave * (np.log2(v[big]) - lo)))
    out[big] = 2.0 ** (lo + (code - exact_below) / codes_per_octave)
    return out
def u12h(v): return hybrid(v, 1024, 96, 4094)
def u16h(v): return hybrid(v, 32768, 1200, 65534)
def ident(v): return np.asarray(v, float)

def quantise(df, x100, Q, Qreq, dt_step_ms):
    q = df.copy(); z = np.zeros(len(q))
    cpu = Q(q['d_proc_ut'] + q['d_proc_st']); q['d_proc_ut'], q['d_proc_st'] = cpu, z
    q['d_thr_all_wait'] = Q(np.round(q['d_thr_all_wait'] / 1000.0)) * 1000.0
    steal = Q(q['d_cpu_steal']); busy = Q(q['d_cpu_user'] + q['d_cpu_nice'] + q['d_cpu_sys'] + q['d_cpu_steal'])
    q['d_cpu_steal'], q['d_cpu_user'], q['d_cpu_nice'], q['d_cpu_sys'] = steal, busy - steal, z, z
    mf = Q(q['d_vm_pgmajfault'] + q['d_vm_pswpin']); q['d_vm_pgmajfault'], q['d_vm_pswpin'] = mf, z
    ios = Q(q['d_dm_reads'] + q['d_dm_writes']); ms = Q(q['d_dm_rms'] + q['d_dm_wms']); sect = Q(q['d_dm_rsect'] + q['d_dm_wsect'])
    q['d_dm_reads'], q['d_dm_writes'], q['d_dm_rms'], q['d_dm_wms'], q['d_dm_rsect'], q['d_dm_wsect'] = ios, z, ms, z, sect, z
    tx = Q(q['d_net_tx_pkts']); rx = Q(q['d_net_rx_pkts'])
    ed = Q(q['d_net_rx_errs'] + q['d_net_tx_errs'] + q['d_net_rx_drop'] + q['d_net_tx_drop'])
    q['d_net_tx_pkts'], q['d_net_rx_pkts'], q['d_net_rx_errs'], q['d_net_tx_errs'], q['d_net_rx_drop'], q['d_net_tx_drop'] = tx, rx, ed, z, z, z
    q['d_tcp_retrans'] = Q(q['d_tcp_retrans']); q['d_tcp_outsegs'] = Q(q['d_tcp_outsegs'])
    req = Qreq(q['req']); q['req'] = req
    if dt_step_ms:
        code = np.clip(np.round((q['dt'] * 1000.0 - 10000.0) / dt_step_ms) + 128, 0, 254)
        q['dt'] = (10000.0 + (code - 128) * dt_step_ms) / 1000.0
    q['x_req'] = req / q['dt']; q['x_net'] = tx / q['dt']
    return assign_bins(q, x100, cfg['analysis']['load_bins_pct'])

ad = C.ArmData(WORK, cfg, 'dedicated', days=sorted(set(TRAIN) | set(TEST)))
FIELDS = [('F2', 'peer'), ('F3', 'peer'), ('F7', 'peer'), ('F4', 'primary'), ('F5', 'primary'), ('F10', 'primary'), ('F11', 'primary')]

def run(ad_, fid, vname):
    v = next(x for x in FD.registry()[fid] if x.name == vname); part = v.parts[0]
    pm = model['arms']['dedicated'][fid]['parts'][part.name]
    F = C.part_frame(ad_, v, part)
    ps = C.PartSet(F, v.kind, cfg, TRAIN, TEST, peer=v.peer, scope=v.scope, floor_rate=pm['floor_rate'])
    for u in ps.units: ps.point[u] = Curve.from_dict(pm['units'][u]['curve'])
    E = ps.residuals(ps.point, winsorise=False); out = {}
    for u in ps.units:
        m = K.model_from_dict(pm['units'][u]['model']); ell = C.unit_series(ps, E, u, None, m)
        phi = K.cusum_path(ell) / LN10; k = m.h / LN10; g = ps.units[u].g
        out[u] = dict(g=g, e=E[u], phi=phi, k=k, alarms=set(g[K.excursions(phi, k)].tolist()),
                      k2=len(K.excursions(phi, 2.0)), k3=len(K.excursions(phi, 3.0)))
    return out

exact = {f: run(ad, *f) for f in FIELDS}
print('== exact path vs verdict.json (frozen alarms / k2 / k3 summed over units, test days)')
for (fid, vn), a in exact.items():
    pu = verdict['arms']['dedicated']['fields'][fid]['parts'][fid]['fa']['per_unit_test']
    vj = (sum(x['frozen_alarms'] or 0 for x in pu.values()), sum(x['k2'] for x in pu.values()), sum(x['k3'] for x in pu.values()))
    mine = (sum(len(a[u]['alarms']) for u in a), sum(a[u]['k2'] for u in a), sum(a[u]['k3'] for u in a))
    print(f"  {fid}: mine={mine} verdict={vj} {'OK' if mine == vj else 'DIFFERENT'}")

LAYOUTS = {'A: 14x12-bit, dt 50ms (SPEC v1)': (u12h, u12h, 50), 'B: 12-bit values, req+dt exact': (u12h, ident, 0),
           'C: req 16-bit, others 12-bit, dt 50ms': (u12h, u16h, 50), 'D: all 16-bit, dt 50ms': (u16h, u16h, 50)}
for name, (Q, Qreq, dts) in LAYOUTS.items():
    adq = copy.copy(ad); adq.iv = {n: quantise(df, model['meta']['x100'][n], Q, Qreq, dts) for n, df in ad.iv.items()}; adq.lk = ad.lk
    flips = sum(int((adq.iv[n]['bin'] != ad.iv[n]['bin']).sum()) for n in ad.iv)
    print(f"\n== layout {name}: bin flips {flips} of {sum(len(ad.iv[n]) for n in ad.iv)} intervals (days 4-10)")
    rows = []
    for f in FIELDS:
        a, b = exact[f], run(adq, *f); fid = f[0]
        maxde = maxdphi = relmu = 0.0; mism = 0; diff = shifted = 0; nal = 0; k2a = k2b = k3a = k3b = 0
        for u in a:
            A, B = a[u], b[u]; fa, fb = np.isfinite(A['e']), np.isfinite(B['e']); both = fa & fb; mism += int((fa != fb).sum())
            if fid in ('F4', 'F5', 'F10', 'F11'):
                if both.any(): relmu = max(relmu, float(np.nanmax(np.abs(B['e'][both] / A['e'][both] - 1.0))))
            elif both.any(): maxde = max(maxde, float(np.nanmax(np.abs(B['e'][both] - A['e'][both]))))
            maxdphi = max(maxdphi, float(np.nanmax(np.abs(B['phi'] - A['phi']))))
            sd = A['alarms'] ^ B['alarms']; diff += len(sd); nal += len(A['alarms'])
            shifted += sum(1 for x in sd if (x + 1 in sd or x - 1 in sd))
            k2a += A['k2']; k2b += B['k2']; k3a += A['k3']; k3b += B['k3']
        rows.append(dict(field=fid, max_abs_de=round(maxde, 4), max_rel_dmu0=round(relmu, 4), evid_mismatch=mism,
                         max_abs_dphi=round(maxdphi, 3), alarms=nal, alarms_differing=diff, of_which_shifted_1=shifted,
                         k2=f"{k2a}/{k2b}", k3=f"{k3a}/{k3b}"))
    print(pd.DataFrame(rows).to_string(index=False))
```

`codec_effect3.py` (reuses the definitions above):

```python
import sys, json, math, copy
import numpy as np, pandas as pd
exec(open('codec_effect2.py').read().split("exact = {f: run(ad, *f) for f in FIELDS}")[0])   # reuse definitions and data loading
exact = {f: run(ad, *f) for f in FIELDS}
print('== dt distribution over days 4-10 (seconds):')
alldt = pd.concat([ad.iv[n]['dt'] for n in ad.iv])
print(alldt.describe(percentiles=[0.001, 0.01, 0.5, 0.99, 0.999]).to_string())
print('share of |dt-10| > 0.05 s:', float((np.abs(alldt - 10.0) > 0.05).mean()), ' > 0.5 s:', float((np.abs(alldt - 10.0) > 0.5).mean()))
LAYOUTS = {'E: all 16-bit hybrid, dt exact (ms)': (u16h, u16h, 0), 'F: all 16-bit hybrid, dt 10ms steps': (u16h, u16h, 10)}
for name, (Q, Qreq, dts) in LAYOUTS.items():
    adq = copy.copy(ad); adq.iv = {n: quantise(df, model['meta']['x100'][n], Q, Qreq, dts) for n, df in ad.iv.items()}; adq.lk = ad.lk
    flips = sum(int((adq.iv[n]['bin'] != ad.iv[n]['bin']).sum()) for n in ad.iv)
    print(f"\n== layout {name}: bin flips {flips} of {sum(len(ad.iv[n]) for n in ad.iv)} intervals (days 4-10)")
    rows = []
    for f in FIELDS:
        a, b = exact[f], run(adq, *f); fid = f[0]
        maxde = maxdphi = relmu = 0.0; mism = 0; diff = shifted = 0; nal = 0; k2a = k2b = k3a = k3b = 0; graze = 0
        for u in a:
            A, B = a[u], b[u]; fa, fb = np.isfinite(A['e']), np.isfinite(B['e']); both = fa & fb; mism += int((fa != fb).sum())
            if fid in ('F4', 'F5', 'F10', 'F11'):
                if both.any(): relmu = max(relmu, float(np.nanmax(np.abs(B['e'][both] / A['e'][both] - 1.0))))
            elif both.any(): maxde = max(maxde, float(np.nanmax(np.abs(B['e'][both] - A['e'][both]))))
            maxdphi = max(maxdphi, float(np.nanmax(np.abs(B['phi'] - A['phi']))))
            sd = A['alarms'] ^ B['alarms']; diff += len(sd); nal += len(A['alarms'])
            shifted += sum(1 for x in sd if (x + 1 in sd or x - 1 in sd))
            gi = {int(np.flatnonzero(A['g'] == x)[0]) for x in sd}
            graze += sum(1 for i in gi if abs(A['phi'][i] - A['k']) < 0.1)
            k2a += A['k2']; k2b += B['k2']; k3a += A['k3']; k3b += B['k3']
        rows.append(dict(field=fid, max_abs_de=round(maxde, 4), max_rel_dmu0=round(relmu, 4), evid_mismatch=mism,
                         max_abs_dphi=round(maxdphi, 3), alarms=nal, alarms_differing=diff, shifted_1=shifted, grazing_k=graze,
                         k2=f"{k2a}/{k2b}", k3=f"{k3a}/{k3b}"))
    print(pd.DataFrame(rows).to_string(index=False))
```

## 2026-10-30, 22:06 UTC (the author's 31 October) — decisions recorded in SPEC.md (revision 3)

Decisions from Fahad (31 October), recorded without code: **D3** the 34-byte format (16-bit fields, 1 ms `dt`,
gossip key `X1`, version nibble 2, base64 padded to 48 characters) is the only format implemented and deployed; the
26-byte layout stays in SPEC §3.3 as the measured and rejected alternative with the replay table as the reason;
every statement of the size updated. **D8** as recommended: campaign nodes and the convict-mode validation run live
with the frozen model; primary analysis frozen; secondary analysis a replay with online learning and S-A3 on.
**D15** Φ_stop keeps Cassandra's `MAX_INTERVAL` rule unchanged with no extra gate (stock φ-accrual, identical QoS by
construction); S-A2b applies only to the windows SIG-φ learns itself (φ_stale). **Provenance** of the codec
measurement added to SPEC §3.5: the frozen model file `killtest/results/confirm/work/frozen/model.json` has SHA-256
`3235309dd47752b291ff6f2cd298d3c68efc5ba0d9d68b33fcebfa09c56e30f9` (= `work/frozen/model.sha256`, = the blob
committed at `ed2f42f`, = the file at the repository head); `kt freeze` ran with the working tree at `aa4e585`
(23 Oct 16:38 UTC commit; the model's `meta.git` and the report header name it), and the registered freeze is
`ed2f42f` (23 Oct 17:19 UTC), its direct successor, which committed the model, `DAY7.md`, `freeze-inputs.sha256`
and `work/config.json`. Checked with `sha256sum`, `git show ed2f42f:…/model.json | sha256sum`, `git merge-base
--is-ancestor` and `git rev-list --count aa4e585..ed2f42f` (= 1). One commit; spec copied to `/out/sigphi-SPEC-<commit>.md`;
bundle with `tools/backup.sh` (paths in the day's report).

## 2026-10-31 — SPEC.md revision 4 (the author's review of revision 3), then step 2 begins

Approved as recommended: D1 (a), D5 = 1 (with the expected-node rule), D6 (a), D9 φ_proc reported only, D12 (a)
(with adopt-only-suspected), D14 deferred to the campaign protocol (`clk_tck` defaults to 100 until then), D16 30
and 6; the rest of the spec approved as written. Eight fixes applied (SPEC "Changes", revision 4): expected-node
peer evaluation with `peers_used` logged; hook deadline `hook.deadline_ms` = 3,000 with lateness logged and
`hook_late`/`hook_absent` counted and served, live-`T_D` note (§5.6), lateness measured under `cpu.max` in §7.4;
re-baselining adopts only fields in state S and skips count bins with Σn = 0 (S-A3d translation choice); LINK and
LINKR shadows per link; D7 → `kt-calibrate` after the burn-in (9,145 → 4,572.30, deviation `dbf6f47`); `stale.k`
calibrated to a false-alarm budget per pair and `stale.in_phi_slow` off by default, φ_stale and φ_proc always
computed, logged and served; wrapper bounded queue and exception counting with tests; trace rotation and gzip, agent
HTTP bound to the internode address, §1.6 "Beyond Cassandra". One commit. Step 2 (the core library up to the
equivalence test) follows in its own commits, logged below as each part's tests pass.

## 2026-10-30/31 — Step 2: the core library up to the equivalence test (SPEC revision 4)

Built in this order, each part committed when its unit tests passed (JUnit 5.10.2 under JDK 11.0.32.1, Maven
3.8.7; `cd sigphi/core && mvn -q test`): codec (L34, u16h; 7 tests, `1e1f088`); table, configuration and the ktlib
field definitions F2–F11, D7, LINK, LINKR against `fields.py` fixtures on the archive (3 tests, 1e-12; `32d9914`);
the frozen model — Curve with numpy.interp semantics, ContModel, CountModel, ModelFile — against `curves.py` on the
frozen model's units (3 tests; `caa1ad6`); the deployed CUSUM against `cusum.py` on day-7 residuals (3 tests;
`8d8c977`); the peer registry against `PartSet.peer_transform` (2 tests; `df8628f`); the raw-record interval builder
(reader, flatten, records_to_intervals, derive_basic, steps, bins, link rows and link frame), the agent-side
quantities with the through-codec reconstruction, and `replay-raw` (5 tests on hand-made records; `ef25c34`); a
compact reader after the first archive run exceeded 10 GB of heap (boundary records flattened on the fly;
`731852f`); the equivalence test scripts (`08af966`). **23 unit tests, all passing.** Fixtures:
`sigphi/tests/make_fixtures.py` → `sigphi/core/src/test/resources/fixtures/` (1.8 MB, written by ktlib).

**The equivalence test (SPEC 7.2), run 30 October 22:57–23:13 UTC** on the confirmatory archive: `replay-raw` over
the six nodes' 1,722 raw files (6.17 million lines, 617,249 boundary records) in 432 s with six threads; the ktlib
reference (`sigphi/tests/ktlib_reference.py`, judge_field's path) in 367 s. Model `work/frozen/model.json`
(SHA-256 3235309d…e30f9), configuration `work/config.json`, days 7–10, fault day 11 from `faults/faults.jsonl`.

- **Interval builder** (`compare_intervals.py`, days 7–11): for every node the Java table equals ktlib's
  `work/intervals/<node>.csv.gz` on the same 39,802 rows — every delta the fields read (process, thread wait, CPU,
  vmstat, dm and loop0 diskstats, net/dev, snmp, Jolokia counts), dt, ok, req, x_req, x_net, load bins, day, seq,
  level, step start, the flags (hot, hot_any, transient, excluded, in_repair, usable, fa_set, idle) and the seg/mix
  strings; the link rows (199,010 per monitor) equal `work/links/<node>.csv.gz` in rtt_ms, d_retrans and d_segs with
  the same row set. "ALL COLUMNS EQUAL".
- **Exact path** (`compare_equivalence.py`): all ten fields pass — residuals and expected counts equal to ≤ 7e-11
  absolute (F5's expected counts of ~8,600; the others ≤ 5e-14), increments to ≤ 2.3e-13, φ to ≤ 1.8e-13; alarm
  sets at the frozen thresholds identical (F2 87, F3 70, F4 30, F5 133, F7 95, D7 104, F10 0, F11 518, LINKR 579,
  LINK 887 alarms over the six nodes or thirty links); k = 2 and k = 3 excursion counts identical. Fault day 11:
  all 396 td_unit records (22 episodes × 18 judged units) identical in td_s, alarm_at_onset, alarm_in_fault and
  max_excess_phi; all 22 attribution rows identical in components, detected, named and correct. "ALL PASS".
- **Through the codec (L34)**, against the acceptance table of SPEC 3.5:

  | Field | largest \|Δφ\| (line) | alarms exact/codec | differing (grazing) | k = 2 | k = 3 | verdict |
  | --- | --- | --- | --- | --- | --- | --- |
  | F2-rel | 0.00049 (0.1) | 87/87 | 0 | 303/303 | 167/167 | pass |
  | F3-rel | 0.0036 (0.1) | 70/70 | 2 (2) | 102/102 | 85/85 | pass |
  | F4 | 4e-8 (0.1) | 30/30 | 0 | 333/333 | 166/166 | pass |
  | F5 | 0.019 (0.1) | 133/133 | 0 | 228/228 | 186/186 | pass |
  | F7-rel | 0.034 (0.5) | 95/96 | 1 (1) | 575/575 | 262/263 | pass |
  | D7-rel | not carried by the signature | 104/0 | — | — | — | n/a |
  | F10 | 0 (0.1) | 0/0 | 0 | 0/0 | 0/0 | pass |
  | **F11** | **0.011 (0.05)** | **518/518** | **0** | 1717/1717 | 1190/1190 | **pass** |
  | LINKR | 0.0080 (0.05) | 579/579 | 0 | 2944/2944 | 1614/1614 | pass |
  | LINK (report-only) | 0.030 (0.05) | 887/887 | 2 (2) | 2423/2425 | 1549/1550 | **miss: k = 2 count +2, line ±1** |

  The grazing alarms: F3 d03's crossing sits at exact φ 4.7417 against k 4.742 (0.0003 below), so the codec path
  crosses 22 intervals earlier and the later crossing does not re-arm; F7 d05's extra alarm is a crossing 0.0003
  below k; LINK d04>d02's crossing at exact φ 3.6472 against k 3.644 moves two intervals later. LINK's k = 2 and k
  = 3 count differences are crossings at exact φ 2.0000, 1.9999, 2.0006, 3.0000, 2.9999, 3.0019 and 3.006 —
  grazing the level by ≤ 0.006 — but the k = 2 count moves by two against a line of one. LINK is report-only
  (A10 Clarification 4) and outside Φ_slow; the line is not changed here (a decision for the author, §8). Fault
  day: all 374 td_unit records of the carried fields identical (D7's 22 skipped as not carried); all 22
  attribution rows identical in detected, named and correct; the disk component differs from the reference only
  where the reference's came from D7 (three episodes), and equals the F7-only reference within tolerance.
- Nothing in ktlib, the model or the archive was changed. The one Java-side fix during the run was memory
  (the compact reader), not arithmetic. The comparison script's grazing rule was refined after the first codec
  comparison (a crossing that moved by a few intervals is grazing when the exact φ passes within 0.1 of k or k − 1
  within three intervals), and D7 is treated as not carried through the codec; both are properties of the test's
  implementation, not of the acceptance lines.

Outputs (git-ignored): `sigphi/tests/out/{exact,codec,reference}/` with per-unit CSVs and `summary.json`; the logs
beside them. Not done at this checkpoint, as instructed: the live schedule, φ_stale, learning, shadow and
re-baselining; the agent and the adapter.

## 2026-10-31 — Step-2 checkpoint accepted; two records before step 3

(a) **LINK's miss stays on record.** Through the L34 codec, LINK (report-only, outside Φ_slow) misses the k = 2
excursion-count line of SPEC §3.5 by one: 2,423 exact → 2,425 codec, where the line allows ±1. The two extra
excursions sit at exact φ 2.0000 and 2.0006 (grazing the level). The line is kept as written; the miss is recorded
here and in SPEC "Changes".

(b) **The comparison's grazing rule was refined after the first codec run**, and the change must stay visible.
Rule as first written: a differing alarm is grazing when the exact path's φ is within 0.1 of k at the same
interval. Refined rule (`compare_equivalence.py`, commit `6f232c7`): within 0.1 of k or of k − 1 at any interval
within three of the differing alarm, so a crossing that moved by a few intervals counts as grazing; and D7 is
treated as not carried through the codec instead of failing. Verdicts under both rules, codec path, days 7–10:

| Field | differing alarms (grazing: first rule / refined) | first rule | refined rule |
| --- | --- | --- | --- |
| F2-rel | 0 | pass | pass |
| F3-rel | 2 (2 / 2) | pass | pass |
| F4 | 0 | pass | pass |
| F5 | 0 | pass | pass |
| F7-rel | 1 (1 / 1) | pass | pass |
| D7-rel | not carried by the signature | FAIL (absent) | not carried (n/a) |
| F10 | 0 | pass | pass |
| **F11** | **0 — unaffected either way** | pass | pass |
| **LINKR** | **0 — unaffected either way** | pass | pass |
| LINK (report-only) | 2 (1 / 2); k = 2 count +2 | FAIL (alarm line and k = 2 line) | FAIL (k = 2 line only) |

The refinement changed no field's verdict except LINK's reason for failing; the fault-day T_D and attribution
comparisons are unaffected (D7's 22 T_D records are skipped as not carried; the attribution's disk component is
compared with the reference's F7-only component).

## 2026-10-31 — Step 3: the core library finished (SPEC revision 4; `sigphi/core` only, no agent or adapter)

Built in this order, each part committed when its unit tests passed (JUnit 5.10.2 under JDK 11.0.32.1, Maven 3.8.7;
`cd sigphi/core && mvn -q test`). Before the build, SPEC §1.5, §3.4, §4, §5 and §7.1 were re-read against the code
written before the context break; four rules had been lost and were put back: the peer-free fields (F4, F5, F10, F11,
LINK, LINKR) are evaluated as soon as the target's stamp is present rather than with the peer-relative fields; a stamp
older than the target's newest by more than `peer_wait_intervals + 1` is dropped as late; the shadow holds the
*deployed* (peer-relative) residuals, not the node's own; `peers_used` is on the `sample` line as well as the interval
record. One arithmetic error was found in the same pass: the learning step had subtracted the offset twice (the
residual against curve + offset already is `e − o_b`).

1. **Φ_stop** (`ebde216`): `StopWindow` is Cassandra 4.1.9's `ArrivalWindow` over `ArrayBackedBoundedStats` line for
   line (seed `INITIAL_VALUE` on the first arrival, intervals above `MAX_INTERVAL` not learned, ring of 1,000);
   `StopDetector` is `report()`/`interpret()` with `PHI_FACTOR = 1/ln 10`, the strict inequality against the threshold
   and the local-pause guard (an interpret more than `max_local_pause` after the previous one is skipped and holds
   verdicts for that long); `StopVerdict`; `SlowVerdict` as a distinct type with no member a convict path could
   consume; `ConvictPath.consider(StopVerdict)` with no overload. **How Φ_stop was tested:** `cassandra-all:4.1.9`
   is a test-scope dependency; `ArrivalWindowCrossCheckTest` lives in package `org.apache.cassandra.gms` (the class
   is package-private), calls `DatabaseDescriptor.clientInitialization()` with MBean registration disabled, and
   drives Cassandra's own `ArrivalWindow` and the core's `StopWindow` on identical nanosecond instants — 300 trials
   of 1–40 arrivals, rings of 7 and 1,000, one gap in ten above `MAX_INTERVAL` — asserting `mean()` and `phi()`
   bit-identical after every arrival (more than 5,000 comparisons, asserted); the default `phi_convict_threshold` (8) is read from
   `DatabaseDescriptor`. `FailureDetector.interpret()` itself reads the process clock and keeps `lastInterpret` and
   `lastPause` as instance state, so it cannot be driven on chosen instants in a test; the threshold rule and the
   pause guard are therefore tested against the copied formula (`StopDetectorTest`: the September hand values, the
   scaling, φ exactly at the threshold not suspected, the skip and the 5-s hold, the convict path's type rule by
   reflection, a pause-guard verdict never convicting). 5 tests.
2. **The five September baselines** (`39aa4dd`): `Detector`, `Baselines`, `NormalAccrual`, `Numerics` copied from
   `detector/sigphi-core` unchanged; `BaselinesTest` asserts the September `SelfTest`'s hand values. 3 tests.
3. **φ_stale's window** (`3d7f040`): `StaleWindow` — S-A2a/S-A2b as §3.4 (arrival-time age of the newest held
   signature at each heartbeat arrival, `y = ln(1 + age_ms)`, September `NormalAccrual` conventions, held between
   arrivals, learned only when T before and after, hysteresis). 2 tests. **Finding, for the author (no rule changed):**
   see below.
4. **Attribution rule** (`c584360`): `Attribution.name` (candidates = Φ_slow-set fields below threshold at onset;
   component = largest excess since onset; named at the margin, else `unattributed`) and the offline scoring rule.
   2 tests (margin met, tie, exactly the margin, alarm-at-onset exclusion, single/no component, memory and contention
   scoring).
5. **The live core** (`94f13f5`): `Core` with the schedule of §1.5, Φ_slow/verdicts/transitions, φ_proc, learning,
   shadows, re-baselining; `CoreConfig`, `FieldState`, `Records`, `VerdictSink`; `Quantities.rowFromSignature`.
   12 tests (schedule 2, φ_proc 1, Φ_slow and attribution 4, learning and re-baselining 5). Implementation choices
   to confirm, all visible in the code and recorded here:
   - *Two-stage evaluation.* At a tick, every evaluable interval (all expected nodes in, or the deadline) is
     evaluated completely from one registry snapshot; for an interval still waiting for its peers, the peer-free
     node fields and (once the monitor's own link observation is in) the link fields are stepped at once and a
     **partial** `SlowVerdict` is emitted (`partial: true` on the `slow` line; Φ_slow's state and transition follow
     it, so F11's live detection time does not wait for late peers); the complete verdict follows when the interval
     becomes evaluable. When every stamp arrives together — the archive replay — the stages coincide and there is
     one verdict per interval. The learning phase runs once, after the complete evaluation.
   - *Late and duplicate stamps.* A stamp of an interval the target was already evaluated for, or older than the
     target's newest by more than `peer_wait_intervals + 1`, is dropped and counted (`dropped_late`); a repeated
     stamp is a duplicate (`duplicates`). A stamp arriving after its interval was evaluated for the other nodes but
     before the target passed it is evaluated alone (peer-free fields with evidence, peer-relative fields without
     peers, `peers_used` 0). An expected node already past `g` is not waited for.
   - *The learning gate* (§4.4) is the node's Φ_slow T, Φ_stop T and φ_stale T after the evaluation ("every field of
     the node, φ_stale included" is read as including φ_stale's state even while it is outside Φ_slow).
   - *Count fields learn* the smoothed log ratio `ln((n + 1) / (μ0 + 1))` toward their log-rate offset (§4.4 says
     "the same way" without naming the count residual; `ln(n / μ0)` is undefined at n = 0).
   - *Re-evaluation after adoption* (§4.6): the stored predecessor is dropped and the newest interval is recomputed
     against the new offsets — a continuous residual shifts by `−shift` and becomes the next innovation's
     predecessor (its own innovation has no consistent predecessor, so `G` stays 0, `φ_after` = 0); a count field's
     expected count becomes `μ0·e^shift` and its increment is applied, floored at 0.
   - *A re-baselining record is written at every execution* of the three conditions, including one in which no field
     qualifies for adoption (the fields whose shadows were cleared are listed); `rebaselines` counts executions,
     `adopted_fields` the adopted fields.
   - *Alarm-at-onset* is implemented (a field S before the evaluation that opened the suspicion is not a candidate)
     but is vacuous online: Φ_slow is the OR of the set's states, so no set field can be S before an onset. It
     matters offline (ktlib's fault onsets), where the verdict's components let `kt attribution` recompute it.
   - `peers_expected` is 0 for the first interval a monitor ever sees (nobody is expected yet), then the heard set.
6. **Writers, trace, events, state file, replayers** (`1f2ae4a`): `JsonlWriter` (hourly `.jsonl.gz.part` rotation,
   Python `json.dumps` separators), `Trace.Recorder`/`Trace.replay` (every input in consumption order; `hb` lines
   carry generation and version, `sig` lines the decoded fields and the reconstructed boundary), `EventsSink`,
   `StateFile`, `replay-trace`, and `replay-raw --core` (the archive's FA intervals streamed through one live core
   per monitor: stamps 1.5 s after the boundary, links 0.1 s later, a tick every second). 4 tests (live events equal
   replayed events line for line; the same trace replayed under the other setting; rotation; a state file saved
   after ten intervals and restored continues with identical events; L34 signatures through the Recorder equal rows).

**Unit tests: 51** (23 from step 2 unchanged + 28: Φ_stop 5, baselines 3, φ_stale 2, attribution 2, core 12,
writers/replay 4), all passing (`mvn test`, about 3 s).

**Finding on φ_stale (S-A2a/S-A2b as specified in §3.4), for the author's decision — no rule changed.** With
`y = ln(1 + age_ms)` and the pre-and-post gate, the window keeps learning while the state is T, and a stopped
collector's age grows by one second per heartbeat, which in `ln` is a slow drift that the window follows. Simulated
with the test's healthy sawtooth (ages 1.5–10.5 s, window 200, σ floor 0.1, n_min 20; `StaleWindowTest` pins the
numbers):

| transform | scenario | k = 3 | k = 5 | k = 8 |
| --- | --- | --- | --- | --- |
| `ln(1 + age_ms)` (§3.4) | collector stopped | peak φ 2.08 at +22 s, never S | never S | never S |
| `ln(1 + age_ms)` (§3.4) | next signatures 60 s late | S at +11 s (peak 4.56) | never S (peak 4.18) | never S |
| age in seconds (alternative, not implemented) | collector stopped | S at +4 s | S at +12 s | peak 5.25, never S |
| age in seconds (alternative, not implemented) | next signatures 60 s late | S at +4 s | S at +11 s | S at +11 s |

So under §3.4 as written, φ_stale catches a collector that is suddenly late by about a minute (at a calibrated k ≤ 4)
but not one that has stopped — its φ peaks near 2 and decays as the window learns the growing ages. The sentence "a
collector that has stopped shows as arrival-time ages growing by one second per heartbeat … so φ_stale rises over the
following minutes at its own pace" describes the rise but not the decay. Options for the author: a linear age (the
table's second rows), or not learning an age above the window's current maximum, or accepting that φ_stale is a
late-report detector while a stopped collector is caught by the capacity fields going without evidence. The core
implements the spec as written; the transform is one line in `StaleWindow.onArrival`.

**Archive checks, 31 October 00:25–00:51 UTC** (`sigphi/tests/out/step3-archive-checks.log`; the jar built at 00:25
from the tree of commits `ebde216`…`1f2ae4a`; 6 threads, `-Xmx10g`; outputs git-ignored under `sigphi/tests/out/`):

1. **No regression** (frozen setting, the batch path of step 2, `replay-raw` on days 7–10 with fault day 11, exact and
   through the codec; 6 min 11 s and 6 min 5 s). `compare_equivalence.py` against the ktlib reference of the
   checkpoint: exact path **ALL PASS** with the checkpoint's numbers (alarms F2 87, F3 70, F4 30, F5 133, F7 95, D7
   104, F10 0, F11 518, LINKR 579, LINK 887; every k = 2 / k = 3 count equal; largest |Δφ| 1.8e-13); codec path: the
   checkpoint's table line for line, including LINK's recorded k = 2 miss (2,423 → 2,425) and nothing else. Byte
   comparison with the checkpoint's own outputs (`out/exact`, `out/codec`): all 108 per-unit files of each path
   identical in content, `summary.json` equal apart from the run time.
2. **The live core on the archive** (`replay-raw --core`, frozen setting, one core per monitor, 389 s):
   `compare_core_path.py` against the batch path on days 7–10 — 108 units, 3,561,624 rows, every bin, validity,
   residual, increment, path, φ, alarm and `peers_used` identical (largest difference 0), 2,503 alarms on both
   sides: the live schedule reproduces ktlib's arithmetic on real data. Counters, every monitor: `dropped_late` 0,
   `duplicates` 0, `deadline_evaluations` 0, `partial_evaluations` 0 — every gap in the archive's FA set is
   cluster-wide (the six nodes lack the same intervals), so the expected-node wait, the deadline and the early
   evaluation of peer-free fields were never exercised on the archive; they are covered by the unit tests only.
   Φ_slow transitions to S over days 7–11: 651–697 per monitor (the frozen detector's node-level alarms).
3. **Smoke run, deciding nothing** (`replay-raw --core --learn --rebase`, days 7–11, `t_rebase_s` 600, `n_min` 30,
   `n_bin` 6 at the spec defaults and, for this run only, `learn.tau_s` = 21,600 s and `learn.drift_rate` = 0.05 log
   units per hour — not proposals for the protocol; 433 s). It shows that the learning, shadow and re-baselining
   paths run on real data. Counts for monitor d01 by day (the other five monitors: re-baselinings 565–674 and adopted
   fields 861–1,054 over the five days, learning updates 1.67–1.75 million; the monitors differ only through their
   own link fields, since every monitor sees the same node rows):

   | day | re-baselining records | adopted fields | learning updates |
   | --- | --- | --- | --- |
   | 7 | 91 | 161 | 407,323 |
   | 8 | 98 | 148 | 382,714 |
   | 9 | 113 | 160 | 381,613 |
   | 10 | 115 | 168 | 375,867 |
   | 11 (fault day) | 148 | 224 | 198,302 |
   | total | 565 | 861 | 1,745,819 |

   Every execution adopted at least one field (no record with an empty adoption); the suspicion length at execution
   was 600 s (= `t_rebase_s`) in most records, at most 3,050 s. The per-unit CSVs, `summary.json` and the 3,731
   re-baselining records of the six monitors are kept under `out/core-smoke/` for the protocol's later analysis;
   nothing in them was used for a decision here.

**What did not match, and why.** (1) The φ_stale finding above: §3.4's own learning rule flattens a stopped
collector's signal (peak φ ≈ 2.1); implemented as written, recorded for the author. (2) The expected-node wait and the
deadline are not reachable on the confirmatory archive (cluster-wide FA gaps), so their only evidence is the unit
tests. (3) Test expectations corrected during the build, the code being right each time: the load bin of the test
world's healthy row is 5 (50 % of x100, nearest level on a log scale), Cassandra's pause guard needs a once-a-second
interpret cadence in any scenario that spans more than 5 s, and `peers_expected` is 0 for the first interval a monitor
sees. Nothing in ktlib, the frozen model or the archive was changed; `detector/` and `killtest/` are untouched.

## 2026-10-31 — F11's 518 frozen-threshold alarms against the 0.15× implied rate: plan (reported only, deciding nothing)

**Question (Fahad, 31 October).** The codec measurement and the verdict stage record 518 frozen-threshold alarms for
F11 over days 7–10 on six nodes (about 21 per node per day), while the registered false-alarm check gave F11 an
implied rate of 0.15× the per-signal budget (one ninth of a false alarm per monitor–target pair per week, about one
alarm per node in 60 weeks). Explain the gap with numbers. The registered verdict stands as computed; nothing in
ktlib, the frozen model or the archive changes. Plan written before the run, as the confirm rules ask.

**Inputs (read only).** `killtest/ktlib` at the repository head (unchanged since `51da14c` for the analysis
modules); `killtest/results/confirm/work/frozen/model.json` (SHA-256 `3235309d…e30f9`); `work/config.json` /
`config/confirm.yaml`; `work/intervals/d0*.csv.gz` and `work/links/d0*.csv.gz` (days 4–11); `runner/dedicated/steps.jsonl`;
`stalls/stalls-d4-8.json`, `stalls-d8.json`, `stalls-d9.json`, `stalls-d10.json` (the 42 windows of the 24 October
deviation) and `stalls/alarms-d7-10.json`; `work/stages/verdict.json`, `faults.json`, `attribution.json`;
`faults/faults.jsonl` (22 episodes, day 11).

**Method, per sub-question.**

- (a) *What the 518 are.* `cusum.excursions(phi, k)`: alarm **onsets** (φ ≥ k while armed; re-armed once φ < k − 1), the
  count `excursion_counts` writes as `frozen_alarms` and the verdict stage sums (`stages.py:756`). Exposure: the rows
  of the verdict's **false-alarm set** (`fa_set = ok ∧ ¬excluded`, `ingest.py:421`; days 7–10) with a finite increment
  (valid, load bin ≥ 0). Recompute per node and per day with ktlib's own functions (the method of the codec
  measurement, which reproduces `verdict.json`'s `per_unit_test`), and add what the count does not say: intervals in
  state S (onset to re-arm) and intervals with φ ≥ k.
- (b) *Empirical rate.* alarms / exposure × 60,480 intervals per week = alarms per CUSUM-week. F11 is one CUSUM per
  node, computed identically by every monitor from the same signature, so the per monitor–target pair rate equals the
  per-node rate. Budget: `target_fa_per_pair_week / n_cusums_per_pair` = 1/9 per pair-week per CUSUM (`target_arl`
  = 60,480 × 9 = 544,320 intervals, `config.py:358`). Factor = empirical / (1/9). The implied factor is
  `verdict.json` `fa.implied_factor`; the alarms it implies over the same exposure are factor × exposure / 544,320.
  The same for LINKR (579 alarms over 30 links).
- (c) *How the implied rate was computed.* Follow `stages.judge_field` → `checks.implied_factor`: for a count field
  it is `CountModel.rate(h, ratio) × target_arl`, the negative-binomial Markov chain's false-alarm rate at the
  frozen `h` under the fitted `mu0` per bin and `size`, with `ratio` = the count check's **upper bound of R**
  (`jc["hi"]`, 1.043 for F11), time-weighted over units; nothing observed on the test days enters it except R.
  Reproduce the 0.151 from the frozen models; compare with the model's own cross-check written at the freeze
  (`ref.predicted_excursions` against `ref.excursions` at k = 2, 3 on the reference day 6); measure on days 7–10 the
  dispersion of `n` given `μ0` per node against the frozen `size`, and the tail (share of intervals with n ≥ 3 μ0,
  the distribution of single-interval increments ℓ against h). State why the two numbers differ.
- (d) *When the alarms happen.* Join each onset with the interval table: step (`seq`, `seg`, `phase`, `level_pct`,
  `mix`, `bin`), flags (`in_repair`, `hot_any`, `transient`), compaction (`d_j_cp_completed`, `d_j_cp_bytes`,
  `j_tbl_pending_compactions`, `j_cp_pending` at the onset interval and within the excursion), stall windows (the
  deviation's rule: an interval overlapping a window), the hour of day; alarms per 1,000 exposure intervals by load
  level and by segment type; duration = intervals from onset until re-arm (φ < k − 1) and until φ < k, with the
  median, 90th percentile and maximum; `n`, `μ0` and ℓ at the onset.
- (e) *For information only.* The threshold that would have met the budget empirically on the training days 4–6:
  the procedure SPEC §3.4 prescribes for `stale.k`, applied to F11 — the smallest k in steps of 0.1 whose excursion
  count (hysteresis k − 1) summed over the six nodes on days 4–6 does not exceed floor(budget × exposure) — with
  budget × exposure = exposure₄₋₆ / 544,320 (< 1, so zero excursions), and beside it the k allowing one excursion
  and each node's largest φ on days 4–6. At that k: the alarms on days 7–10 per node, their share in stall windows;
  and for the 22 fault episodes F11's `td_s`, `alarm_at_onset`, `alarm_in_fault`, `max_excess_phi` recomputed exactly
  as `stages._fault_field` does (ktlib's functions on an in-memory copy of the model with `h = k·ln 10`), the
  episode's T_D (judged, any) and the resource named by `stage_attribution`'s rule with F11's component replaced,
  next to the frozen threshold's values from `faults.json` and `attribution.json`.

**Expectation, written before the run.** The implied factor is the fitted model's prediction and uses no observed
alarm; the freeze's own cross-check already shows the model under-predicting day-6 excursions (k = 2: about 9–10
predicted per node against 61–80 observed; k = 3: about 1 against 44–56), so the gap should be a misspecified count
model — retransmits arrive in bursts the negative binomial with the fitted `size` (13–19) does not describe — and not a
difference in what was counted. The alarms should cluster in stall windows (53 of 518 are known to) and at high load.

**Outputs.** `sigphi/tests/f11_fa_gap.py` (read-only use of ktlib, committed); `sigphi/tests/out/f11-fa-gap/`
(`report.md`, `alarms.csv`, `summary.json`; git-ignored like the other outputs); the numbers in the entry that
follows this plan. Nothing under `killtest/` is written.

## 2026-10-31 — F11's 518 alarms against the 0.15× implied rate: results (reported only, deciding nothing)

Run 31 October 01:2x UTC, `killtest/.venv/bin/python sigphi/tests/f11_fa_gap.py` (55 s; ktlib, the frozen model
`3235309d…` and the archive read only; outputs in `sigphi/tests/out/f11-fa-gap/{report.md,alarms.csv,summary.json}`,
git-ignored). Every recomputation below reproduces the registered files first: the 518 alarms and the per-node
exposures equal `verdict.json` `fa.per_unit_test`; the implied factor 0.1512 equals `fa.implied_factor`; F11's 22
`td_unit` records and all 22 attribution rows equal `faults.json` and `attribution.json`.

**(a) What the 518 are.** Alarm **onsets** — `cusum.excursions(phi, k)`: φ ≥ k while armed, re-armed once φ < k − 1 —
not intervals in alarm. Counted over the verdict's false-alarm set (`fa_set = ok ∧ ¬excluded`: the step transients and
the repair hour stay in it; idle, buffer and mix-change steps are out) on days 7–10, rows with a finite increment:
197,815 intervals over six nodes, the CUSUM running from G = 0 at the start of day 7. Per node (k = h/ln 10): d01 72
(6.10), d02 57 (6.16), d03 105 (6.14), d04 76 (6.13), d05 101 (6.11), d06 107 (6.09). Per day: 167, 166, 119, 66.
Rows in state S: 6,059 (3.06 % of the exposure); rows with φ ≥ k: 5,681 (2.87 %).

**(b) Empirical rate against the budget and the implied rate.** Budget per CUSUM = `target_fa_per_pair_week /
n_cusums_per_pair` = 1/9 per monitor–target pair per week (`target_arl` 544,320 intervals). F11 is one CUSUM per
node that every monitor computes from the same signature, so its per-pair rate is its per-node rate.

| field | alarms / exposure | per pair-week | × budget | implied factor | alarms the implied rate predicts over the exposure | empirical / implied | k = 2 ratio (ub, line) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 518 / 197,815 | 158.4 | **1,425** | 0.151 | 0.055 | 9,400 | 1.034 (1.111, 3.188) |
| LINKR | 579 / 989,029 (30 links) | 35.4 | **319** | 0.141 | 0.256 | 2,270 | 1.340 (1.424, 2.751) |

**(c) How the implied rate was computed, and why it differs.** `judge_field` (`stages.py:757`) calls
`implied_factor(…, h_factor 1.0, count_ratio = jc["hi"])`; for a count field (`checks.py:752–755`) that is
`CountModel.rate(h, ratio) × target_arl` per unit, time-weighted — the **false-alarm rate of the negative-binomial CUSUM
Markov chain** (`arl_count`) at the frozen `h`, with the frozen `mu0` per load bin and `size`, counts drawn
independently interval by interval as NB(mean = R × mu0, size), R = 1.043 the upper bound of the count check's rate
ratio. Reproduced: per node 0.143–0.156, time-weighted 0.1512 (= `verdict.json`); at R = 1 it is 0.050, at `h0` 0.98
(`h0` is solved for exactly 1.0; `h = 1.27 h0`). **Nothing observed on the test days enters it except R**, the ratio of
observed to expected retransmits summed over the days — a mean, which the model matched (R 1.03). The empirical rate is
not read by any check: the ratio half compares k = 2 excursions on days 7–10 with the reference day 6 (1,717 over
197,815 against 415 over 49,445: ratio 1.03), which had the same bursts, so it passes; the implied half is the model.
Why the model is wrong by four orders of magnitude:
- *Its own cross-check already said so at the freeze.* `ref.predicted_excursions` (written into the model, read by no
  check) against `ref.excursions` on day 6: k = 2 observed 415 vs predicted 55.4 (7.5×); k = 3 observed 302 vs 5.7
  (53×); frozen-threshold alarms observed 145 vs predicted 0.0045 (32,000×).
- *Retransmits arrive in bursts the NB does not have.* Frozen `size` 9.0–22.0 (fitted by moments on the usable rows of
  days 4–5); moment `size` on days 7–10 6.3–8.8; Pearson dispersion 2.2–3.2. On rows with μ0 ≥ 2: n ≥ 3 μ0 in
  0.62–0.76 % of intervals (NB: 0.09–0.23 %); n ≥ 10 μ0 in 0.011–0.043 % (NB: 0.00000 %). Largest n per node
  127–221 against μ0 ≈ 7. Lag-1 autocorrelation of the Pearson residual 0.09–0.17 (the chain assumes 0).
- *The alarms are single-interval events.* 419 of 518 (81 %) crossed on the onset interval alone (ℓ ≥ h: one interval's
  likelihood ratio exceeds the whole threshold; the NB model predicts 0.000 such intervals per node, 60–121 observed;
  the largest single increment is 4.8–7.5 × h). Median n at onset 31 against median μ0 4.3; median φ one row before
  the onset 0.00. The CUSUM's accumulation plays no part; the threshold is a per-interval burst detector here.

**(d) When the alarms happen** (`alarms.csv`; rates per 1,000 exposure intervals, overall 2.62).
- *Load step:* 80–95 % steps 5.4–11.1 per 1,000 (the 95 % steps alone: 133 alarms, 25.7 %, in 6.8 % of the exposure);
  5–40 % steps 0.3–1.3. By segment: spikes 5.9, trough 4.1, diurnal 3.4, repair 3.4, block 2.35, sweep 2.1,
  hotspot 0.35, burst 0.
- *Seconds since the load step started:* **0–10 s: 184 alarms in 4,434 intervals, 41.5 per 1,000** (35.5 % of the
  alarms in 2.2 % of the exposure); 10–60 s: 40 alarms; **first 60 s in all: 432 of 518 (83 %) in 15.4 % of the
  exposure, 14.2 per 1,000 against 0.51 outside (28×)**. Those 60 s are the step transient, which `usable` excludes
  — the frozen curves and the NB `size` were fitted on `usable ∧ valid` rows (`PartSet`), so the model never saw
  them — while `fa_set` keeps them. The same frozen CUSUM on the usable rows alone, days 7–10: 109 alarms over
  167,417 intervals (39.4 per CUSUM-week, 354× the budget): the transients are the largest cluster, not the whole gap.
- *Stall windows* (the 24 October deviation's rule): 53 of 518 in 1,386 intervals, 38.2 per 1,000 against 2.37
  outside (16×) — the same 53 the stall analysis counted.
- *Compaction:* bytes compacted > 0 in the onset interval 29 of 518 (6.2 vs 2.5 per 1,000, 2.4×); compactions
  pending 51 (1.7×); compaction active at some interval of the excursion 78 of 518.
- *Repair:* onset inside the repair run 25 of 518 in 485 intervals (51.6 per 1,000, 21×). Hotspot intervals 1 (0.1×).
- *Duration:* rows from onset to re-arm (φ < k − 1) median 3, 90th percentile 34, maximum 180; 20.7 % last one row,
  55.6 % at most three, 6.4 % more than 60 rows (10 min). Wall clock: median 30 s, 90th percentile 340 s, maximum
  2,320 s. To the first φ < k: median 2 rows.

**(e) For information only: the threshold the budget would have set empirically on days 4–6.** Exposure 148,369
intervals over six nodes; budget × exposure = 0.273, floored → **zero excursions allowed**, so the SPEC §3.4 procedure
gives k\* = the smallest 0.1 step above the largest training φ: **k\* = 166.3** (one excursion allowed: 156.8). At the
frozen k the training days themselves show 413 alarms (168 per CUSUM-week, 1,515× the budget). The eight largest
training excursions (peak φ 110–166, lasting 75–140 rows) all start 6–16 s into the **daily repair step** (days 4,
5, 6, `nodetool repair` at 50 % load), with the largest n 69–163 against μ0 5–8. Excursions on days 4–6 by k: 2 →
1,263; 3 → 908; 6 → 422; 10 → 170; 20 → 39; 50 → 17; 100 → 11; 150 → 3; 157 → 1; 167 → 0.
- At k\* = 166.3 on days 7–10: **0 alarms** on every node (the budget allows 0.36 over this exposure).
- The 22 fault episodes at k\* against the frozen k (F11 recomputed as `_fault_field` does, every other field frozen):
  the four net episodes stay detected and named network, with F11's T_D **8.2 → 98.2 s** (ep 1, d01 60 %; the episode's
  T_D becomes 88.2 s through LINKR), **6.0 → 116.0 s** (ep 5), **12.7 → 92.7 s** (ep 11), **6.9 → 116.9 s** (ep 14); F11's
  network component falls from 1,338–1,612 to 1,178–1,451 and still leads by far. No other episode changes: F11 was
  not the detecting field anywhere else (ep 2's F11 crossing at 551 s is behind F7's 31 s), so detection, the episode
  T_D and the named resource are identical in the other 18, and the attribution confusion matrix is unchanged.

**What this says about the description and the protocol (no decision here).** F11's "go" on the false-alarm check
means two things the checks measure: the test days were no worse than the reference day at k = 2 (ratio 1.03), and the
negative-binomial model, given the measured mean rate ratio, predicts a rate under the budget. It does not mean the
per-pair budget was met at the frozen threshold: the empirical rate is about 1,400× the budget, and over the test
exposure the budget allows 0.36 alarms, so any observed alarm count above zero is a budget miss that neither check is
built to see. The per-signal budget as described ("one alarm per node in 60 weeks") is the model's number; the
archive's number is 158 per node-week, with 83 % of them in the first 60 s after a load change (where the model was
never fitted), 10 % in the repair hour and in client stalls, and 81 % crossing on a single 10-s burst. For the campaign
protocol: a threshold solved from the chain at `target_arl` inherits the model's tail; the training-day excursion
count at the candidate threshold (the §3.4 procedure for `stale.k`) is the empirical check, and on this archive it
meets the budget only at k ≈ 166, where the net faults are still detected but in 93–117 s instead of 6–13 s.
Whether the false-alarm set should include step transients and repair, and whether the burst structure wants a
different count model, are the author's questions; nothing here changes ktlib, the model or the archive.

## 2026-10-31 — φ_stale corrected (SPEC §3.4), the step-3 choices accepted and the spec text aligned

**φ_stale (the author's fix, adopted in the spec and the code).** Frozen setting: the baseline — mean and SD of
`ln(1 + age)` and `stale.k` — is estimated on the training days, stored in the model's `meta.stale` (per pair with
≥ `stale.n_min` training arrivals, else pooled; with the 99.9th-percentile age) and never learned online; with no
baseline φ_stale is absent (counter `stale_no_baseline`; `stale.mu`/`stale.sd` give an explicit baseline for tests and
local runs). Learning setting: the window learns only under the pre-and-post gate **and** for ages at most the training
days' 99.9th-percentile age (`stale.age_max_ms` = 20,000 when the model has none), so a stopped collector's growing
ages are never learned (`not_learned_above_cap`); below `n_min` samples the frozen baseline serves. Code:
`StaleBaseline` (fit, pooling, the excursion count with hysteresis, the §3.4 k procedure, `meta.stale` JSON),
`StaleWindow` (the two settings), `ModelFile.stale()`, `CoreConfig` (`staleMu`, `staleSd`, `staleAgeMaxMs`,
`staleModel`; `stale.k` from the model when present), `Core.newStaleWindow`, and the new command
`calibrate-stale --trace MONITOR=DIR[,…] --out stale.json` (`StaleCalibration`: ages reconstructed from `hb` + `sig`
lines, or `row` lines of a replay-raw trace, exactly as the core holds the newest boundary; baselines per pair and
pooled; k by the budget over the observed pair-weeks). Tests (`StaleWindowTest` 6, `StaleCalibrationTest` 1): on the
healthy sawtooth (ages 1.5–10.5 s) a frozen baseline has μ = mean of ln(1 + age) over the ten ages, SD ≈ 0.6,
p999 = 10.5 s; **a collector that stops is suspected within 2 minutes at k = 3** (frozen and learning settings; the
uncapped window of revision 4 is pinned as never suspected, the finding of the step-3 log); **a single signature one
interval late is not suspected** (peak φ between 1 and 3); a collector suddenly a minute late is suspected at once;
no learning in the frozen setting (`samples` = 0), nothing above the cap in the learning setting; the k procedure's
floor and allowed counts on hand-made series; `calibrate-stale` on a recorded trace of monitor n1 gives the pair's
1,200 ages (2.0–11.0 s), k = 3.0 (the floor; 20 minutes of one pair allow no excursion), and the core built from a
model carrying that `meta.stale` suspects a stopped agent (heartbeats continue, signatures stop) in the frozen setting
with Φ_stop untouched, and in the learning setting learns the sawtooth (≥ 200 samples) and nothing above the cap.
`mvn -q test`: **59 tests, 0 failures** (51 + 8 new or rewritten). Recorded in SPEC "Changes" as a correction of §3.4
found by simulation; §1.1, §4.1, §4.2, §7.1 and D14 updated. **Archive regression after the change** (31 October
01:43–01:51 UTC, jar rebuilt from `aca6140`; `replay-raw --core`, frozen setting, days 7–10 with fault day 11, 6
threads, 398 s; `compare_core_path.py` against the batch path `out/exact2`): 108 units, 3,561,624 rows, every bin,
validity, residual, increment, path, φ, alarm and `peers_used` identical (largest difference 0), 2,503 alarms on both
sides — **IDENTICAL**; every monitor's counters equal the step-3 run's, plus the new `stale_no_baseline` = 5 (the
archive model carries no `meta.stale`; `replay-raw --core` feeds no heartbeats, so φ_stale was absent before and after).
Erratum fixed in SPEC §3.2's worked example: `dt = 10.003 s` is `0x2713`, not `0x271B` (found by the agent's codec test;
the Java test had the right bytes).

**Implementation choices (all five accepted) — the spec made to match:** §4.4 count fields learn
`ln((n + 1)/(μ₀ + 1))` and the learning gate includes φ_stale's state; §4.6 after an adoption the shifted newest
residual becomes the next innovation's predecessor and `G` stays 0 (revision 4 said to drop `e_{g−1}`), a count
field's increment is reapplied, and a `rebaseline` record is written at every execution of the three conditions;
§1.1/§1.5 the `partial` flag of the early verdict. No code change was needed for these (the code already did them).

## 2026-10-31 — Step 3b: the node agent (`sigphi/agent`, SPEC §1.2), its unit tests (§7.1) and the §7.3 comparisons

**Layout.** `sigphi/agent/kt_collector.py` — a **byte-identical copy** of `killtest/node/kt_collector.py` (`diff -q`
empty; `killtest/` untouched); `sigphi_agent.py` (standard library only, Python 3.8+ syntax, run here under 3.12.3)
imports it and adds the rest; `sigphi-agent.service` (the collector's unit with the agent's path, started before
Cassandra); `agent.json` (configuration example); `tests/` (pytest, run with `killtest/.venv/bin/python -m pytest`).

**What the agent adds, and where the definitions come from.**
- *Interval builder:* `flatten` and `interval` are ports of `ingest.flatten` / `records_to_intervals` for one pair of
  consecutive boundary records (deltas of every cumulative counter, negative → NaN, gauges carried, `dt`, `g =
  round(s0/10)`, `ok` = same PID ∧ same device ∧ 5 ≤ dt ≤ 15); `quantities` is `Quantities.fromRaw` (centiseconds,
  microseconds, half-even rounding; `req` from the host's counters, NaN when either side lacks them); `dt_ms` rounds
  half-up as `Math.round`.
- *Codec:* `u16h_encode/decode`, `encode_signature/decode_signature` are `U16h`/`Signature` (L34) line for line.
- *Links:* `ss_per_peer` + `link_rows` are `ingest.link_intervals` (outbound sockets only, common sockets with monotone
  counters, RTT over the ones that sent); peers are reported by IP, the adapter maps them.
- *Nine signals* for `/metrics`: the September `SignatureCollector` rules (PSI `some avg10`, runnable tasks − 1 per
  core, steal %, swap-in KiB/s, weighted I/O time per completed I/O, in flight, drops/s, retransmits/s), un-aged.
- *The hook:* TCP on **127.0.0.1 only** (`Agent(...)` raises for any other address, 0.0.0.0 included), one connection
  at a time (a second is answered `{"k":"error","reason":"busy"}` and closed), JSON lines; `hello` (its PID takes
  precedence over the collector's rule), `work` paired by `s`, `status` (a payload = the adapter's status to serve;
  none = a request for the agent's). The boundary record is held until the host's `work` for that `s` arrives or
  `hook_deadline_ms` (default 3,000) after the boundary; then the signature (`sig`: `s`, `g`, `b64`, `dt_ms`, `ages`,
  decoded `fields`, `valid`, `req_absent`, the hook outcome) and `links` go out and the record is written with the
  counters in `jmx` and `hook: {late_ms, absent, deadline_ms}`. A missing or late report leaves `req` **absent, never
  zero**, and (as ktlib differences it) the next interval's `req` too; `hook_absent` counts boundaries without a
  report, `hook_late` reports that arrived after the deadline (a late arrival moves its boundary from absent to late,
  once); both are in `/health` and `status`. A report that arrives before the boundary is sampled (the host's clock
  leads) is kept for it. Jolokia is not read unless `jolokia_url` is set (no error counted).
- *HTTP* on the internode interface's address (`bind: auto` → SIOCGIFADDR of `iface`; a wildcard is refused):
  `/metrics`, `/health` (`ok`, writers `dropped: 0`, `hook_late`, `hook_absent`), `/status` (agent + the adapter's
  forwarded status), `/recent`.
- *Raw files:* the collector's writer and rotation; the boundary record is written when assembled, and rotation
  follows the latest time written so a record up to 3 s late never reopens the previous hour's file; the header
  carries `version: sigphi-agent 0.1.0` and `collector: kt-collector 1.0`.
- *Invalid interval* (PID or data device changed, or dt outside 5–15 s): the signature is still sent with every
  quantity absent and `dt` as measured; counted (`invalid_intervals`).
- *Ages:* seconds from the boundary sample to the assembly (0–14); a resource whose source could not be read is 15
  (all its fields absent).

**§7.1 agent unit tests (`tests/test_agent_units.py`, 8 tests, all pass):** codec vectors (2,345 exact; 184,000 →
code 35,755 → 183,977; absent; clamp; round trip over the code range; `dt` 10,003 ms = `0x2713`; age 15 forces its
group absent; NaN → absent code, 0 → code 0) and **the Java decoder** (`java -jar sigphi-core.jar decode` on three
random signatures: every code identical); **the interval builder and the link table against ingest.py on the archive**
(two consecutive hourly files of d01: every column of `records_to_intervals` — the deltas, dt, g, ok, gauges — equal
NaN-for-NaN on all rows, > 100,000 cells; `link_intervals` rows equal in rtt_ms, d_retrans, d_segs with the same row
set); `parse_ss` and the outbound-active rule (an idle outbound socket and the inbound one do not enter the RTT; a
counter reset gives no common socket); **the hook protocol** on a fake /proc tree with a 300-ms deadline: signatures
and links on time, the deltas equal the tree's hand-known values (`req` 900), a withheld report → the signature at the
deadline (measured 0.25–2 s) with `req` absent and the other thirteen present, the late report counted once, the next
interval's `req` absent as well, a second connection refused, status request and adapter status, reconnect, a report
ahead of its boundary kept; **absent, never zero** (a counter reset makes that field alone absent; an identical tree
gives code 0 on every quantity including `req`; `/proc/net/snmp` unreadable → net age 15 and the five net fields
absent); **the PID change** (valid false, all absent, `dt_ms` 10,000); `/health`; **bind refusals** (hook: 0.0.0.0 and
a VPC address; HTTP: 0.0.0.0, ::, empty) and the HTTP endpoints with the **nine signals** checked against the tree's
deltas; Jolokia off and the hello PID's precedence; rotation and gzip with the header.

**§7.3 (first half) synthetic /proc tree (`tests/test_synthetic_proc.py`, passes):** the **original**
`killtest/node/kt_collector.py` and the agent sample the same tree for 12 boundaries at the same fake instants; the tree
advances by known deltas; an `ss` stub prints a table that changes per boundary (a socket appears at k = 2 and resets
at k = 7); a stub host sends `work` over the real hook and withholds it at boundaries 4 and 9. Result: the agent's
decoded signatures equal, field for field, the quantities derived from the collector's records by ktlib's
`records_to_intervals` (the builder §7.2 showed equal to the Java one on the archive) for every Linux counter delta,
`dt` and `ok`; the codes equal `encode()` of those deltas; the links equal `link_intervals` on the collector's records;
`req` is 900 where both reports exist and the **absent code** (not zero) at boundaries 4, 5, 9 and 10; the agent's own
raw files, read back through `records_to_intervals`, give the same intervals as the collector's. *Implementation
note:* the spec says "through `replay-raw`'s interval builder"; the test uses ktlib's builder in-process (`replay-raw`
needs runner steps, hosts and a model that a synthetic tree does not have); the two builders were shown equal on the
archive's 39,802 rows per node in §7.2.

**§7.3 (second half) 30 minutes against a real Java process on this machine** (`tests/host_test.py`; run detached 31
October 02:03:17–02:33:18 UTC; outputs `sigphi/tests/out/agent-host-test/{report.md,report.json,sigs.jsonl,raw-*}`,
git-ignored). A small Java 11 class named `org.apache.cassandra.service.CassandraDaemon` (five threads named like
Cassandra's stages, allocating and sleeping) was the host (PID 18513); the **original** `killtest/node/kt_collector.py`
(Jolokia unreachable, `cassandra_unit` empty so the cmdline scan found the PID) and the agent (hook 127.0.0.1:19116,
HTTP 127.0.0.1:19114, deadline 3,000 ms, the hello PID) ran side by side for 1,800 s against the real `/proc` (iface
`eth0`, data device `loop0` — this container's root is an overlay); a stub host sent `work` 50 ms after every boundary.
Result: **180 boundaries each; the PID identical on 180/180 and equal to the Java PID; devices identical on 180/180; `ok`
identical on 179/179 intervals (all true); largest |dt difference| 1.0 ms.** Counter deltas on the 179 common intervals
(107 columns; the 10 `d_sl_*` columns have no rows, `loop0` has no slave): **97 columns exactly equal on every
interval**; the other ten differ by at most one second of the counter's own activity — `d_cpu_idle` and `d_cpu_softirq`
(1 jiffy, 2 of 179 intervals), `d_vm_pgfault` (≤ 2 faults), `d_net_rx_pkts`/`d_net_rx_bytes` (1 packet), `d_cg_usage_us`
(≤ 9.1 ms), the thread `run` nanoseconds (`request`, `compaction`, `all`: ≤ 57 µs) — all within one second's activity
on 100 % of intervals, no NaN mismatch (the two processes read `/proc` about a millisecond apart; `d_self_*`, each
process's own CPU, excluded). The hook: 180 reports sent, 179 signatures and 179 `links` received, no errors;
`late_ms` median 150.7, 99th percentile 246.9, maximum 250.2 ms (the stub's 50 ms plus the agent's sampling and the
Python server's turnaround); `hook_late` 0, `hook_absent` 0; `req` present and equal to 4,200 on all 179 intervals of
the agent's own records; `/health` ok with writers `dropped: 0` throughout (the only error counter: `chrony` 29, no
chronyc in the container, as the collector counts it too). The run used the agent as committed at `d3460f5`; the only
later change (`8fb16c6`) is the disjoint `hook_late`/`hook_absent` counting, which this run (0 and 0) does not exercise.

**What did not match, and why.** (1) SPEC §3.2's worked example had `dt = 10.003 s → 0x271B`; the agent's codec test
found it is `0x2713` (fixed as an erratum; the Java test was already right). (2) §7.3 says "through `replay-raw`'s
interval builder"; the synthetic test compares through ktlib's builder in-process (equal to the Java one on the archive,
§7.2) because `replay-raw` needs runner steps, hosts and a model. (3) The 30-minute run could not exercise the data
device (overlay root; `loop0` carries zero I/O) or `ss` sockets on port 7000 (none here); those paths are covered by the
synthetic tree and the archive comparison. (4) No test of the hook's lateness under a CPU throttle yet — that is §7.4's
local three-node test, the adapter step. Nothing in `killtest/` was changed.

## 2026-10-31 — Erratum pointer and EXPLORE-11 (the confirmatory record; the script lives here)

The author's erratum on the count fields' implied false-alarm rate is appended to `killtest/results/confirm/CONFIRM_REPORT_ERRATA.md`
(31 Oct) with a pointer in `killtest/results/confirm/LOG.md`; no registered file changed. EXPLORE-11 — how the campaign
could set F11's and LINKR's thresholds honestly, five fixed variants thresholded on the training days by the budget rule
— has its plan (with expectations, committed before the run) in `killtest/results/confirm/explore/PLAN-11.md`, its
report in `explore/EXPLORE-11.md`, and its script here: `sigphi/tests/x11_thresholds.py` (ktlib read-only; outputs in
`sigphi/tests/out/explore-11/`, git-ignored; the first run with the V2/V5 clip bug kept in `out/explore-11-run1/`).
Headline: the self-consistent clip (V2) changes nothing; the repair-run mask (V3) costs 0.25 % of the exposure, brings
F11's training-day threshold from 166.3 to 41.2 and the network faults' detection from 93–117 s to 23–37 s, and leaves
2 alarms in four days (5.5× the budget); the load-change mask (V4) costs 22–25 % of the exposure. Nothing decided.

## 2026-10-31 — Step 4a: the Cassandra adapter (`sigphi/cassandra`, SPEC §1.4, §6.2) and its §7.1 tests

**Layout** (`sigphi/cassandra`, Maven module `sigphi-cassandra` 0.1.0; `cassandra-all:4.1.9` provided scope, never shaded;
`sigphi-core` 0.1.0 shaded into `target/sigphi-cassandra-0.1.0-all.jar`, 286 KB; the core is installed into `~/.m2` with
`mvn -q -DskipTests install` in `sigphi/core` first):

- `SigPhiFailureDetector` — the wrapper named in `cassandra.yaml` (`failure_detector: io.sigphi.cassandra.SigPhiFailureDetector`).
  The public no-argument constructor creates the stock `FailureDetector` as the inner detector (its constructor registers the
  FailureDetector MBean; the wrapper registers none and implements `FailureDetectorMBean` by delegation, so `nodetool
  gossipinfo`/`failuredetector` and `PendingHintsTable` keep working), reads the `-Dsigphi.*` properties and starts the
  bootstrap thread. *Shadow:* every `IFailureDetector` and MBean call is forwarded to the inner detector, which keeps the
  Gossiper's listeners and convicts exactly as an unmodified node; per `report()`/`interpret()` the wrapper adds one
  synchronous call on **its own `StopDetector`** (the core library's class, Cassandra's constants `fd_initial_value_ms`,
  `fd_max_interval_ms`, `max_local_pause_in_ms` and `phi_convict_threshold` read from `DatabaseDescriptor`, in milliseconds)
  and one O(1) `offer` to the core thread. *Convict:* the wrapper keeps the listeners (adapted to the core's
  `ConvictPath.Listener`, node name → endpoint), `interpret()` convicts through `ConvictPath.consider(StopVerdict)` when
  φ_time exceeds the threshold under the pause guard, the inner detector has no listeners and cannot convict;
  `forceConviction` goes to the wrapper's listeners. The core thread recomputes Φ_stop from the same instants (ms) with the
  same constants, so the logged Φ_stop equals the synchronous one by construction. `setPhiConvictThreshold` over JMX
  changes both (core: `StopDetector.setThreshold`, a two-line change). Every wrapper action runs inside a catch of
  Throwable counted by call (`wrapper_errors`); the stock delegation always proceeds.
- `CoreThread` — the bounded queue (`-Dsigphi.queue.capacity`, default 65,536) and the consumer thread; `offer(kind, task)`
  never blocks: a full queue drops and counts by kind (`dropped_inputs`); a task that throws is counted (`core_errors`). Tasks
  run against the core's `Trace.Recorder`, so the trace holds every input in consumption order. The queue exists from the
  constructor, so `report()`s before the bootstrap are kept.
- `SigPhiRuntime` — the wiring (`start(fd, GossipView, node, Settings)`, so the whole runtime runs against a fake view in
  tests): `Config`/`ModelFile` → `CoreConfig.fromKillTest` (+ the `-Dsigphi.learn/rebase/stale_*/record_intervals/detectors`
  settings; the stop constants copied from the wrapper), `Core` with a `StatusSink` over the `EventsSink`; writers `trace`
  and `events` rotated hourly and gzipped, `oob`/`echo`/`overhead` plain; the agent link; the X1 subscription (peers only;
  our own publish is fed from the agent); the 1-s tick at whole seconds (resynchronised if more than 5 s behind), the
  status snapshot built on the core thread after each tick; the `work` report at every 10-s boundary (one-shot tasks
  re-armed from the wall clock, 20 ms after the boundary, never before it) with the platform MBeans under kt_collector's
  Jolokia keys (`WorkCounters`; a bean the server lacks yields no key → absent at the agent, never zero); the status
  exchange with the agent every boundary; shutdown hook. **Without a model file** (the first run of a local cluster) the
  runtime says so (`model_missing`) and runs Φ_stop, φ_stale and the baselines only, recording the trace that the flat-model
  tool fits from.
- `AgentLink` — the hook client: one persistent connection to 127.0.0.1:port, newline JSON, `hello` (host cassandra, PID,
  Cassandra's release version) on every (re)connect, reconnect about a second after a loss; inbound `sig` → published in X1
  (`Gossiper.addLocalApplicationState`, unless `/control/signature/off`) and fed to the core as the monitor's own
  signature, plus an `agent` audit line in the trace with the agent's `hook` object (late_ms, absent); `links` → `onLink`
  per peer IP resolved by the nodemap; `status`; `error`.
- `CassandraGossip` (the only other class importing Cassandra: `endpointStateMap`, `addLocalApplicationState`, `register`
  of an `IEndpointStateChangeSubscriber` whose `onChange` only resolves the name and hands the value on,
  `MessagingService.sendWithCallback(ECHO_REQ)`), `GossipView`/`NodeNames` (September's, the nodemap first — loopback
  aliases all resolve to "localhost"), `OobScraper` and `EchoProber` (September's, feeding the core thread; the scraper
  reads the **agent's** `/metrics` on `sigphi.agent_port`), `OverheadRecorder` (sig bytes against the gossip state, the
  wrapper's dropped/errors/queue/latency counters, the agent's hook counts), `HttpStatus` (`/status`, `/health` on the
  node's address only; test controls `/control/signature/on|off`, `/control/req_factor/<x>`, `/control/work/skip`),
  `tools.FlatModel` (SPEC §7.4's "tiny synthetic model": flat curves at the median healthy level per node and field from
  the recorded signatures, links from the recorded link lines, x100 = twice the median x_req, φ_stale's pooled baseline
  from the signature ages, h = k ln 10; and the matching config.json).

**§7.1 cassandra tests (`src/test`, 8 tests, all pass; `mvn -q test`, about 45 s):** compile against cassandra-all 4.1.9
(the build); shadow mode forwards every `IFailureDetector` and MBean method to a mock inner in order and convicts nothing
through the wrapper (the Gossiper's listener on the inner receives the stock `forceConviction` once); convict mode keeps the
listeners, convicts a 60-s-silent node from Φ_stop at an interpret instant with the scripted clock, and `forceConviction`
reaches the wrapper's listeners; `SlowVerdict` has no route to `convict()` (reflection over `ConvictPath` and the wrapper:
`consider` takes `StopVerdict` only); every core input is written to the trace in consumption order (a mixed script of hb,
interp, sig, link, work, scrape, probe, tick offered before and while the core thread runs: trace equals the offered
sequence); robustness — with the core thread stopped, 10× the queue capacity offered from a gossip-like thread: every call
returned (10,000 calls, slowest under 200 ms), exactly the capacity accepted and the excess dropped and counted by kind,
the stock detector saw every call; with inputs that throw on every call, in both modes: every method returns the stock
result, `wrapper_errors` counts each call by name, nothing propagates; a fake GossipView run with three nodes and one
degrading peer (c3's CPU per request fivefold from interval 12): Φ_slow S on c3 named cpu, the others trusted, Φ_stop
unmoved; the whole runtime against a fake GossipView and a fake agent for two real boundaries: hello then work at every
boundary with the platform MBeans, the agent's sig published as X1 (48 characters) and fed to the core, the peers' X1
consumed, links, ticks and samples, the peers' `/metrics` scraped and probed, `/health` ok and `/status` complete, the
controls, and the hourly-rotated gzipped trace holding every kind.

**First real bring-up (31 Oct 05:52 UTC, before the §7.4 driver):** three Cassandra 4.1.9 nodes on 127.0.0.1–3 with the
adapter in `lib/` and `failure_detector` set, one agent per node — all three UN, `nodetool gossipinfo | grep -c X1` = 3
with 48-character values ending `==`, every adapter `/health` ok (core thread alive, agent connected, dropped 0, errors 0),
X1 received from both peers, Φ_stop φ ≈ 0.2 at the 1-s cadence, `model_missing` true as intended. One fix from it: the
first work scheduler (fixed rate) could fire a few ms before the boundary (`late_ms` −14); replaced by one-shot tasks that
never report before the boundary.

## 2026-10-31 06:05 UTC — Step 4 paused at a safe point (the author needs the machine); how to resume

**Done and committed.** EXPLORE-11 (plan `747ce92`, results `aa035d0`); the adapter, its 8 unit tests and the local3
scripts (`6553d6a` and this commit). The runtime changes after `6553d6a` in this commit: the work report fires 20 ms after
each boundary and never before it (one-shot tasks; the first fixed-rate scheduler gave `late_ms` −14); a missing model
file is tolerated (Φ_stop, φ_stale and the baselines only, `model_missing` in the status) so the first local run can record
the traces the flat model is fitted from; the test controls `/control/work/skip` and `/control/req_factor/<x>`; the
`StopDetector.setThreshold` change in the core. The driver `sigphi/local3/run_7_4.py` (phases calib, p1–p6 for SPEC §7.4
checks 1–6 and §7.6) and `throttle.py` are committed **untested beyond a syntax check and a partial dry run**.

**Where §7.4 stopped.** The cluster bring-up worked (05:52 UTC entry above: three nodes UN, X1 on all three, adapters
healthy, no drops or errors). The driver's first dry run (`--phases calib,p1 --calib-s 150`) found one script bug —
`cluster.sh stop` returned before the JVMs had drained and `start` took the draining processes for the new ones — fixed in
`cluster.sh` (stop waits on `pgrep -f "java.*node<i>/conf"` up to 90 s, start refuses while an old JVM lives, PIDs by the
same pattern). The second dry run with the fix had only reached `restart: mode shadow run calib` when the stop came; no
§7.4 check has produced a result yet. Nothing under `sigphi/tests/out/local3*` is a result. The cluster, the agents and the
stress tool are stopped; the Cassandra distribution and the node directories stay at `/home/kt/cassandra-local/`
(`dist/apache-cassandra-4.1.9`, `node{1,2,3}`; `node*/sigphi/<run>/` holds the traces of the bring-up and the aborted runs;
no `model.json` yet).

**What remains (SPEC §7.4 and §7.6), in order, from a fresh session:**
1. `cd sigphi/core && mvn -q -DskipTests install; cd ../cassandra && mvn -q test` (8 tests) `&& mvn -q -DskipTests package`.
2. `sigphi/local3/agents.sh start`, then the dry run `OUT=sigphi/tests/out/local3-dry python3 sigphi/local3/run_7_4.py
   --phases calib,p1 --calib-s 150`; fix the driver until calib (flat model written to `/home/kt/cassandra-local/model.json`,
   `config.json`) and p1 (X1 check, arrivals within 3 s, work per boundary, req against `nodetool tablestats`, one dropped
   work → req absent) pass their own asserts.
3. The full run, detached: `python3 sigphi/local3/run_7_4.py --phases calib,p1,p2,p3,p4,p5,p6 --calib-s 600 --throttle-s 1800
   --stop-all` (about 90 minutes; `sigphi/tests/out/local3/{report.md,results.json,driver.log}`). p3's lateness measurement
   uses `throttle.py` (SIGSTOP/SIGCONT duty cycle 0.2 at 100 ms) **because the container's cgroup v2 filesystem is
   read-only** — to be reported as not matching SPEC §7.4's `cpu.max`; p5 uses `n_min 5, n_bin 5` so a 60-s suspicion can
   adopt; p6 compares `replay-trace` of the p1 run with the live events line for line.
4. Record the results in this log (what matched, what did not: cgroup, the shared kernel's `ss` table attributing other
   nodes' sockets to every agent, the three nodes' identical system-level fields), add the §7.4/§7.6 lines to SPEC
   "Changes", commit, `killtest/tools/backup.sh`.
5. Then the final report of step 4 to the author.

## 2026-10-31 — Step 4b: SPEC §7.4 (the local three-node Cassandra test) and §7.6 (live verdicts equal replayed verdicts)

**State at the start (11:35 UTC).** HEAD `e308468`, tree clean; JDK 11.0.32.1 and Maven 3.8.7 still installed (nothing
reinstalled). `sigphi/core`: `mvn -q -DskipTests install`; `sigphi/cassandra`: `mvn -q test` → **8 tests, 0 failures**
(WrapperTest 3, RobustnessTest 2, RuntimeWiringTest, TraceOrderTest, DegradingPeerTest), `mvn -q -DskipTests package` →
`sigphi-cassandra-0.1.0-all.jar`. The container's cgroup v2 filesystem is mounted read-only (`mount | grep cgroup` →
`cgroup2 (ro,…)`, `/sys/fs/cgroup/cpu.max` = `max 100000` and unwritable), so check 4's CPU throttle is `throttle.py`
(SIGSTOP/SIGCONT at duty 0.2, period 100 ms) **in place of SPEC §7.4's `cpu.max` — a deviation**, reported in SPEC "Changes".

**Three dry runs of `run_7_4.py` (calib 150 s + p1), 11:39–12:09 UTC**, each finding something the real cluster showed
and the unit tests could not:

1. The stress client died with the cluster: at a restart its driver lost every host and backed off into "no host was
   tried" for good, so p1's `req` check passed trivially on counters of 0. `restart()` now stops the client before and
   starts it after every cluster restart and waits for c3's write count to move; the `req` check requires moving counters.
2. The live `trace-….jsonl.gz.part` was a 10-byte gzip header for minutes: nothing flushed before the 64 KB buffer filled
   (`events` looked alive only because its lines are long). `JsonlWriter` now opens the gzip stream with a sync flush and
   flushes at most once a second (`FLUSH_EVERY_MS`), so a `.part` is readable up to the last second and at most a second
   of lines is lost on `kill -9`. The first version initialised `lastFlushMs = Long.MIN_VALUE` and `wall − MIN_VALUE`
   overflowed, so the flush never fired (the second dry run showed the same 10 bytes); fixed, and `JsonlWriterTest`
   reads a live `.part` after one line.
3. p1's dropped-work assert also requires that every field of c3 has `ell` null at the skipped boundary (SPEC §1.2: no bin,
   no evidence), which the records already showed.

After the fixes the p1 dry run passed all five asserts (12:04–12:09).

**The full run, 12:09:52–14:19:30 UTC** (`--phases calib,p1,p2,p3,p4,p5,p6 --calib-s 600 --throttle-s 1800 --p1-hold-s
2700 --stop-all`; `sigphi/tests/out/local3/{driver.log,results.json,report.md}`, git-ignored like every test output). The
p1 shadow run was held for 45 min after its checks so that §7.6's replay covers one hour of shadow mode (`--p1-hold-s`,
added today). Two phases were then recomputed or repeated from a trusted state (14:25–14:59 and 15:00–15:17 UTC); both
results are given for each.

*Calibration (600 s, stress at 300 writes/s, 3 nodes, no model).* `FlatModel` from the three traces: 88/88/83
signatures, x100 801.4/799.8/801.4 (`meta.x100`), k = 8 → `/home/kt/cassandra-local/model.json`, `config.json`.
This first model (kept as `model-p1.json`, `config-p1.json`; p1–p4 and the first p5 ran on it) had two flaws found later
and described under check 6: the calib directory still held the bring-up's and the dry runs' files (21 of the 88
signatures were theirs), and the tool pooled the wrong ages for φ_stale.

*Check 1 (X1 in gossip; arrivals) — pass.* `nodetool gossipinfo`: 3 endpoints carry X1; four samples 10.5 s apart gave
4 distinct values per endpoint; every value 48 characters ending `==` (`p1.x1`). Signature arrivals in the adapters'
traces (`sig` lines, `t − B·1000`), 12 per directed pair: medians 207–1,036 ms, maxima 1,069–1,301 ms, 100 % within
3 s on all six pairs (`p1.sig_arrival_ms`).

*Check 2 (hook) — pass.* c3's trace has a `work` line at every one of 12 boundaries, `late_ms` median 23.5 ms, max
39 ms (`p1.work`). At boundary 1793449580 `nodetool tablestats keyspace1.standard1` on c3 read 80,243 writes just
before and 85,126 just after; the agent's `tbl_write_count` for that boundary was 82,898 and equals the adapter's
`work` line (`p1.req_vs_tablestats`, `adapter_work_equals_agent_jmx` true). `/control/work/skip` on c3 for boundary
1793449600: the agent's signature for that boundary has `req_absent` true and `req` null (`hook.reason` deadline,
`hook_absent` 63 → 64); c1's interval records for c3 at that interval: F2–F5 invalid, F7/F10/F11/LINK/LINKR valid but
every `ell` null (no bin, no evidence); no transition on c1 for c3 within ±25 s (`p1.dropped_work`).

*Check 3 (shadow mode against stock) — pass under the collapsed comparison, adopted after the first full run; fail under
the comparison as first written.* Script on the hour-long p1 run (shadow): STOP c3 40 s, CONT, 90 s, twice (13:12:03–
13:16); then a restart with the stock detector (`failure_detector` line removed) and the same script (13:19:54–13:22:43).
As first written the driver compared the raw `… is now DOWN|UP` line sequences: c1 had 43 lines in shadow against 40 in
stock, c2 31 against 43 — **fail** (`p2_first_rule`). Every one of those lines is the stock Gossiper's own
`Gossiper.java:1412 - InetAddress /127.0.0.3:7000 is now UP`, logged once per ECHO response, and a node resumed after a
40-s pause answers 17–26 queued ECHO_REQs within 50 ms on both arms, a count that varies run to run. The comparison was
changed to collapse consecutive identical states (`collapse()`), recomputed from the same logs with the recorded instants
(`p2r`, 14:25; the stock script's instants came from the driver log at 1-s resolution): DOWN → UP → DOWN → UP on both
monitors in both arms; DOWN 18.6 and 18.2 s after the STOPs in shadow against 19.1 and 18.3 s in stock, UP 0.0–0.1 s after
CONT in shadow against 0.1–1.0 s in stock (the 1 s is the resolution of the recovered instants) — within the 3-s line
(`p2.shadow_vs_stock`). The core's Φ_stop transitions against Cassandra's own lines on the shadow run: S −4, −1, −3 and
−1 ms from the DOWN lines (the wrapper's window is evaluated in the same `interpret` call that convicts), T +550, +35,
+650 and +929 ms from the UP lines (the core's T is at its next `interpret` after the heartbeat; the log's UP is the ECHO
response) — all within a gossip round (`p2.core_vs_log`).

*Check 4 (convict mode) — STOP/CONT pass; capacity fault pass when applied from a trusted state (second attempt), fail
on the first attempt; the lateness measured.* Convict run (`-Dsigphi.mode=convict`): `kill -STOP` c3 at 13:27:07 →
c1's Φ_stop S after 19.319 s and `… is now DOWN` in c1's `system.log` after 19.323 s (the wrapper's conviction;
`core.convictions` 1); `-CONT` → UP after 0.069 s (`p3.stop_cont`). Stock detection time with the 1-s gossip interval is
about 8 ln 10 ≈ 18.4 s plus a round. Capacity fault, first attempt (`/control/req_factor/0.5` on c3 at 13:28:11): the
verdict was already S with resource network — the restart into convict mode had produced retransmissions and F11 and
LINKR@c1>c3 had gone to S at 13:26:01/13:26:11, two minutes before the fault; F2 (cpu) then went to S 101 s after the
fault, F5 (memory) 220 s after, but the resource stayed network → **fail on the resource name** (`p3.capacity_req_factor`;
no DOWN, status UN). Second attempt (`p3c`, 14:27–14:37): convict run restarted, the fault applied only after c3 had
been free of Φ_slow and Φ_stop suspicion for 120 s (250 s after the start): Φ_slow S after 140.1 s with resource **cpu**
(F2 at 14:34:11; F5 memory followed at 14:34:51, the stub halves `req` so every per-request field shifts), no DOWN line,
`nodetool status` UN → **pass** (`p3c.capacity_req_factor`). **Hook lateness under the throttle** (`throttle.py` on c3's
JVM, duty 0.2, period 100 ms, 1,800 s, 17,491 cycles, 13:34:18–14:04:18; `p3.throttle`): 186 boundaries, `late_ms`
median 57.1 ms, 99th percentile 107.6 ms, maximum 270.4 ms, share above 3,000 ms 0, absent boundaries 0; the agent's
`hook_late` stood at 3 before and 3 after (the three are the one pending work task fired on each of the three resumes
earlier — two CONTs in check 3's shadow script, one in this check — one report per pause, as the one-shot scheduler
implies), `hook_absent` 125 → 125. Φ_stop on the throttled node stayed below 0.66 at 31 polls, no UP/DOWN line on c1.
First datum for the deadline: a fivefold CPU starvation of the JVM moved the hook's median from 23 ms to 57 ms and its
maximum to 0.27 s, two orders below the 3,000-ms default.

*Check 5 (agent stop/start) — pass twice; the first start was not trusted.* First (`p4` on the convict run at 14:05:59,
after the throttle): c3's φ_stale on c1 was already 9.14 (S, from the throttle) when the agent stopped and rose to 24.1
over 115 s; no other transition on c1 for c3; the adapter reconnected 1.641 s after the agent restarted (`p4`). Second
(`--p4-fresh`, shadow restart, agent stopped after c3 had been free of every suspicion for 120 s): on the corrected model (below) c3 was trusted with φ_stale 0.39 for 120 s before the stop at 15:04:56; φ_stale crossed k = 3 after 28 s (3.01) and reached 6.48 at 105 s, no other transition on c1 for c3, S → T at 15:07:11 after the agent restarted; the adapter reconnected 1.438 s after the restart (`p4`, final `results.json`) — **pass**.

*Check 6 (re-baselining, `rebase.enabled`, `t_rebase_s` 60, `n_min` 5, `n_bin` 5) — fail on the first attempt, pass
on the second (with a stale-k override) and pass on the third (default k = 3 with the corrected stale baseline).*
First (`p5`, 14:09–14:18): the fault met a verdict already S (network, the restart) and φ_stale in S from 14:10:01 on;
F2 went to S 116 s after the fault and F5 90 s later, but no `rebaseline` record in 420 s — adoption is refused while
φ_stale is S (S-A3c), as specified. Why φ_stale was S: **a defect of the `FlatModel` test tool**, not of the core.
SPEC §3.4 evaluates φ_stale at each heartbeat arrival from the age of the newest signature held, a healthy sawtooth of
about 1–11 s; the tool pooled each signature's age at its own arrival (`t_sig − B`, 0.1–1 s: the bottom of the
sawtooth), so the model's `meta.stale` (μ 4.907, s 0.666, n 259, p999 3,004 ms) called every mid-interval heartbeat
stale, and φ_stale flapped between about 3.5 and 8.5 every five seconds on every pair — visible at k = 3 and still at
k = 8. The tool now walks each monitor's trace in order and pools `t_hb − B` of the newest signature of that peer
exactly as `StaleWindow.onArrival` does (the core's `calibrate-stale` already did). Regenerated from the full run's
calib hour alone (67/67/64 signatures, x100 800.9/799.8/801.5): `meta.stale` μ 8.542, s 0.619, n 3,883, p999 11,700 ms.
Second (`p5` with `-Dsigphi.stale_k=8`, 14:37–14:58): the settle never saw 120 s free of the flapping (timed out at
900 s; the fault was applied with φ_slow 6.8, φ_stale 7.8, both T); Φ_slow S after 111 s (cpu, F2; F3 and F11 at
+11 s, F5 at +60 s); one `rebaseline` record 60 s after the suspicion (14:57:01, `suspicion_s` 60, attribution cpu)
adopting F2 (bin 3 shift 1.165), F3 (3.529), F5 (1.117) and F11, six shadow samples each; c3 trusted again 4.1 s after
the record, no further record in the next 90 s (`p5`, first rerun; the results file keeps it in `results.json` of
the run of 14:25). Third (`p5` at the default k = 3 on the corrected model, 15:08–15:17, the definitive result): the settle reached 120 s of trust 200 s after the start (φ_stale 0.18 at the fault); Φ_slow S after 98.9 s (cpu, F2 8.19); one `rebaseline` record 60 s later (15:15:41, `suspicion_s` 60, attribution cpu) adopting F2 alone (bin 3, shift 0.756, 7 shadow samples, φ 14.31 → 0) and clearing every other field's shadow; c3 trusted again 6.4 s after the record; F5 (memory) then went to S 50 s later as the stub's shift continued, with no second record within the driver's 90-s tail (its adoption would have been due at 15:17:31, 9 s after the poll ended) — **pass**. The driver's pass criterion was changed from "exactly one record" to "at least one record,
no field adopted twice, the node trusted again": the stub shifts every per-request field at once and each is adopted when
it alarms, which is the specified behaviour, not a double adoption.

*§7.6 (live equals replay) — pass.* First run of `p6` compared all files of the p1 directory: 81,654 live lines against
73,696 replayed, first difference at line 0 — because the directory still held the dry runs' hour-11 files (same run
name). The hour-11 trace was one line, `{"k": "hb", "t": 1793447999939, "target": "c2"}`, 61 ms before the hour: the
second writer defect. `JsonlWriter` rotated on each record's own time, so a heartbeat stamped on the gossip thread
before the boundary and consumed by the core thread after the tick rotated the writer *back* to hour 11, and the rename
on closing (`REPLACE_EXISTING`) replaced that hour's whole file with the late lines alone — on p1 the three nodes'
hour-11 traces were left with 1, 4 and 2 lines. The replay read that one heartbeat, and its first `interpret` for c2
22.9 min later gave φ 297.9 at the initial 2-s mean (= 1,371,904 ms / 2,000 × 0.4343): exactly the spurious
transition. Rotation is now forward-only (a late record goes into the current file; `JsonlWriterTest` covers a record
61 ms before the boundary), and the driver moves an existing run directory aside before every restart. Recomputed on
the full run's files alone (`--replay-from 20261031T120000`: `trace-…T120000`, `…T130000`; events the same hours):
**73,693 live lines = 73,693 replayed, identical line for line** (`stop` 6,424, `sample` 9,668, `baseline` 48,320,
`baseline_transition` 36, `interval` 7,978, `slow` 1,193, `transition` 74; 25,994 trace lines applied; frozen setting;
53 min from the JVM's start at 12:22:51 to 13:16, including check 3's two STOP/CONT episodes). The same trace replayed
under the learning + S-A3 setting (`--learn --tau-s 600 --drift-rate 0.1 --rebase --t-rebase-s 600`) runs to 73,693
lines and differs from the frozen replay, as it should (`p6.learning_setting_replay`). The live run and both replays
used `model-p1.json`. The hour-long run on c1: 25,633 inputs accepted = applied, `dropped_inputs` 0, `wrapper_errors` 0,
`core_errors` 0, queue depth 0; `report()` 84 µs median / 0.40 ms p99 / 10.4 ms max over 6,331 calls, `interpret()`
25 µs / 0.24 ms / 5.9 ms over 6,438; 322 signatures of 48 bytes in a 716-byte gossip state; `hook_late` 0 on c1.

**What did not match SPEC §7.4, and why.**
- `cpu.max` → stop/continue duty cycle (read-only cgroup fs). Same period and quota semantics, applied by signals.
- Check 3's comparison: collapsed states and times instead of raw line counts (above; both results given).
- Check 4's "expected resource": the stub's `req` scaling shifts every per-request field; cpu (F2) alarms first (101–140 s),
  memory (F5) 40–90 s later, F3 and F11 too in the sustained run. The first attempt was confounded by the restart's
  retransmissions. A pure CPU fault needs the throttle; under the throttle the verdict stayed the pre-existing network S.
- Check 5's first attempt started from φ_stale already S; the fresh attempt is the clean one.
- Check 6: the test tool's stale baseline (fixed) and the pass criterion (above).
- Loopback artefacts (the same kernel): every agent's own-IP set on `lo` is {127.0.0.1}, so c2 and c3 drop every socket
  towards c1 and `LINK/LINKR c2>c1, c3>c1` have 0 rows in the flat model; the shared `ss` table credits other nodes'
  sockets to every agent (c2>c3 includes c1's sockets to c3); the three nodes' system-level fields are the same numbers
  (F7 median y 0.3840 on all three; F10 rate 1e-6 on all three). Plumbing checks only, as §7.4 says.
- `peers_used` is 0 on every target (`peer_min` 3 in the generated config; only two peers exist), so the peer-relative
  rule never applies and `scope` stays `node`.
- `hook_absent` counts are cumulative over each agent's life and include every restart gap (c3: 47 → 125).

**Code changed in this step** (all under `sigphi/`): `core/io/JsonlWriter.java` (sync flush once a second; forward-only
rotation) + `core/io/JsonlWriterTest.java` (new; core 59 → 60 tests); `cassandra/tools/FlatModel.java` (heartbeat-time
stale ages); `local3/run_7_4.py` (stress around restarts, moving counters, `collapse()` + `p2r`, `p3c`, `--p4-fresh`
with settle, p5 settle/`--p5-stale-k`/criterion, `--p1-hold-s`, `--replay-from`, fresh run directories, `no_evidence_any_field`).
No change to `detector/`, `analysis/`, `docs/PROTOCOL.md` or any registered file. The Cassandra distribution, node
directories, `model.json`, `model-p1.json` and the test outputs stay under `/home/kt/cassandra-local` and
`sigphi/tests/out/local3` (ignored).

## 2026-11-03 — The fix round after the independent review (`sigphi/REVIEW-sigphi.md`, `ae1edaa`)

**Corrections of the record first (review finding 10).** (1) The core's test count at the step-4b checkpoint
(`fcd0e07`, the entry above and the commit message) was **57**, not 60: 57 `@Test` methods, surefire 57. (2) The step-3
archive check 2 ("the live schedule reproduces ktlib's arithmetic on real data") was computed on the FA-set rows of days
7–10 with every node present at every interval (`CoreReplay` feeds `fa_set` rows only); the schedule's own parts — the
deadline, the partial verdict, the evaluate-alone case — were never reached on that data and have unit tests only, as the
same entry says two sentences later; the headline should be read with that qualification. (3) The live attribution path
(`Core.attribute`: peak excess since onset, candidates below threshold at the onset step) is unit-tested only
(`SlowAttributionTest`); the archive comparison of the 22 fault-day attributions covers the batch path (`Faults.java`),
not the live one.

**The work list** was the review's findings table; each fix was committed with a test that fails on the code before it
(checked by running the test against the stashed old code where the change is not a compile-time difference):

| # | Fix | Commit | Test (fails on the old code) |
| --- | --- | --- | --- |
| 1 | `JsonlWriter`: files named by their first record's time (the collector's rule), `CREATE_NEW`, a rename that never replaces, a dead writer's `.part` recovered at the next construction, plain files appended; `Trace.readLines` drains a killed file's bytes before splitting (a reader that decodes on the fly loses the chunk at the gzip cut) | `5a974ef`, `bb06658` | `JsonlWriterRestartTest` (4: clean restart, kill + restart, plain append, same-second names) — 4 failures before (5 of 605 lines survived) |
| 2 | Φ_stop on `MonotonicClock.Global.preciseTime` (ns) in the wrapper; every `hb`/`interp` input and trace line carries `t` (ms label) and `tn`; the core's detector in ns; replay on `tn` | `4de8df1` | `StopDetectorTest.nanosecondInstantsFeedTheWindow…`, `WrapperTest.synchronousWindowRunsOnTheMonotonicClock`, `TraceStateTest.replayUsesTheMonotonicInstantsAndTheInitLine` |
| 3 | The shadow follows Φ_slow's state alone (SPEC §4.5) | `ef27e32` | `LearningRebaseTest.shadowFollowsPhiSlowAloneNotStopOrStale` — before: "expected 0 but was 9" |
| 4 | `hook_silent` (two consecutive misses, cleared at the next match), `agent_down` (link down/up), `late_source`, `remove` → the core, `forceConviction` → the core; all as trace lines the replay reproduces; counts in `/status` | `4de8df1` (core inputs), `bb06658` (runtime), `1a10de5` (corrected, below) | `AdapterInputsTest` (3), `AdapterEventsTest` (fake agent answering req-absent; the agent stopped and restarted on its port) |
| 5 | No name resolution on gossip threads (an unmapped endpoint is named by its address text); the synchronous window and the convict listeners keyed by endpoint | `4c48177` | `WrapperTest.convictionsAreKeyedByEndpointNotByName` |
| 6 | The guard starts at the construction instant (`init` trace line, both detectors); listeners get the unscaled `t / mean` | `4de8df1` | `StopDetectorTest.guardStartsAtConstructionAndListenersGetTheUnscaledPhi`; `RuntimeWiringTest` (the first trace line is `init`) |
| 7 | The agent's `/health` reports the raw writer's real dropped count | `3f843a2` | `test_health_reports_the_raw_writers_real_dropped_count` |
| 8 | `peer_min` defaults to 3; the `stale.k` fallback of 8 recorded in SPEC "Changes" | `383ae46` | `ConfigTest` |
| 9 | The `n_bin` translation choice recorded | SPEC "Changes" of this date | — |
| 10 | This entry | — | — |

Unit tests after the round: core **69** (57 → 69), cassandra **11** (8 → 11), agent **10** (9 → 10), all passing
(JDK 11.0.32.1, Maven 3.8.7, 3 November 2026).

**Re-check on the local three-node cluster** (`sigphi/local3/run_fix_check.py`; shadow mode, the model of 31 October,
stress at 300 writes/s; outputs `sigphi/tests/out/local3-fix/`, the two result files copied to `sigphi/review/out/`).

*First run, 18:10–18:26 UTC, jar from `383ae46`* (`local3-fix-check-run1.json`): it found a defect in the first fix of
finding 4. The Gossiper calls `FailureDetector.remove(ep)` at **every generation change of a peer** (its restart;
`handleMajorStateChange`), before the new generation's first `report`, and the stock `remove` drops only the endpoint's
arrival window. `Core.onRemove` as first written dropped the whole target, so a restarted peer lost the monitor's
capacity state and Φ_stop's S→T transition was swallowed (a fresh target starts T): c1's core showed no T for c3 after
either restart. Also `forceConviction` (the Gossiper's `markAsShutdown` on the clean stop) set S for 60 ms until the next
interpret's φ overrode it. Corrected in `1a10de5`: `remove` resets Φ_stop's window only; `forceConviction` holds S until
the target's next heartbeat, as `isAlive` stays false until the next applied state. The rest of that run already passed
(writer, replays of three of four lives, the STOP/CONT script).

*Second run, 18:30–18:46 UTC, jar from `1a10de5`* (`local3-fix-check.json`), **pass on every line**:

- *The script* (STOP c3 40 s, CONT, 90 s, twice): c1's and c2's core Φ_stop against Cassandra's own lines for c3,
  collapsed as in check 3 — DOWN/S −4, −1, −3, −1 ms; UP/T +290, +360, +265, +339 ms (the core's T at its next
  interpret after the heartbeat; the log's UP at the ECHO response): all within a gossip round.
- *Restart 1 (clean, `TERM` at 18:36:51, up again after 107 s):* no `.part` left by the shutdown hook; c1's log DOWN
  18:36:51.373 / core S +1 ms (the forced conviction of `markAsShutdown`, now held); UP 18:38:35.645 / core T +113 ms.
- *Restart 2 (`kill -9` at 18:41:08, up again after 113 s):* the killed life left `trace-20261103T183828.jsonl.gz.part`
  and `events-20261103T183835.jsonl.gz.part`; the next JVM's writers recovered both to `.jsonl.gz` and opened files of
  their own (`…184245`, `…184256`); after the cluster stop no `.part` remained. c1's log DOWN 18:41:26.798 / core S
  +0 ms; UP 18:42:56.856 / core T +991 ms.
- *No trace line lost:* before each restart every file's line count was taken and after the run none had shrunk or
  vanished (6 and 8 files); c3's last trace line before the kill was **432 ms** before it (the sync flush once a second);
  the clean life's trace ran to the JVM's exit (38.6 s after `TERM`, Cassandra's drain). c3 had exactly three lives (2,646,
  1,216 and 1,241 trace lines, each beginning with `init`), c1 one (6,942).
- *SPEC 7.6 for every JVM life:* c1's life (20,320 event lines) and c3's first and third lives (9,368 and 3,514) replay
  **byte for byte**; c3's killed life replays to 3,434 lines of which the live file holds the first 3,415 byte for byte
  and the 19 missing lines are the last second before the kill (every one within 1.5 s of it) — the loss SPEC §1.1
  allows ("at most a second of lines is lost on `kill -9`"), and the replay recovers them from the trace.

**Not covered by the re-check:** the shadow gate (finding 3) runs only with `rebase.enabled`, off in this shadow run;
its evidence is the unit test. Nothing in `detector/`, `analysis/`, `killtest/` or any registered file changed; no cloud,
nothing pushed. Bundle: `killtest/tools/backup.sh` after the docs commit (path in the day's report).

## 2026-11-03 — After the confirmation (`REVIEW-sigphi.md` "Confirmation", `868ca28`): two residual items and a record

- **`hook_silent` fires only when the host's work message was missing.** `SigPhiRuntime.workMissing(sig)` reads the
  agent's `hook.absent` alone; `req_absent` (a report that arrived without the table's counters, or none) is counted on
  its own as `req_absent_count` in the agent summary of `/status`. The fix round's version had counted `req_absent` as a
  miss too, so a cold start before the keyspace exists could have raised `hook_silent` with the hook alive. Test:
  `HookSilenceRuleTest`.
- **The trace reader over a killed writer's file has a unit test**: `TraceCutFileTest` writes 3,000 ticks through a
  rotating writer, flushes without closing, truncates the file inside the last deflate block, and asserts that
  `Trace.readLines`/`Trace.replay` apply every whole line (at most the cut line skipped; the chunk being decoded at the
  cut not lost) and that the recovered `.jsonl.gz` reads the same.
- **Record.** The committed tests of the fix round for findings 2, 4 (the wrapper's inputs) 5 and 6 use interfaces that
  did not exist before the fix (`onHeartbeat(target, tMs, tNs)`, `phiRaw`, the six-argument `StopDetector`,
  `setClocks`, `Inputs.forceConviction`, `FakeAgentServer(port)`), so against the old code they do not compile rather
  than fail; the behavioural evidence that the old code was wrong is the reviewer's probes in the old API, recorded in
  the "Confirmation" section (window in ms not ns, replay ignoring `tn`, no guard from an `init` line, the scaled φ to
  listeners, a conviction at the other endpoint, "localhost" for 127.0.0.1). The entry of this date above said "each
  failed on the code before its fix"; read it with this qualification.

Suites: core 70, cassandra 12, agent 10, all passing. No cloud, nothing pushed in this step.

## 2026-12-02 — EXPLORE-14 to -16 (the dynamic-baseline replay): the plan committed (session 1; the confirmatory record)

The author's plan for three exploratory replays on the confirmatory archive — Part A (EXPLORE-14) three changes on the
frozen curves, Part B (EXPLORE-15) the learning mode as built (`replay-raw --core --learn` on a derived model), Part C
(EXPLORE-16) a walk-forward design with no training days — was checked against the repository and committed as
`killtest/results/confirm/explore/PLAN-14-16.md` before any computation (the full entry is in
`killtest/results/confirm/LOG.md`; exploratory, decides nothing). Two findings concern the code here: (1)
`ReplayRaw.java` reads `--fields` only in the batch path, so in `--core` mode the Φ_slow set is the config's
`cusum_fields` restricted to the model's fields (`Core.java` skips a field absent from the model), and the learning gate
(`Core.learnPhase`: Φ_slow, Φ_stop and φ_stale all T) is gated by that set; Part B therefore restricts the set through
a derived model under `sigphi/tests/out/` that carries F7, F11 and LINKR only, the registered model untouched. (2) Part
B's replication target is the 31 October archive check 2 (`replay-raw --core`, frozen setting, 2,503 alarms on days
7–10 over 108 units), and its grid includes the smoke run's setting (`tau_s` 21,600, `drift_rate` 0.05). The scripts
will live here as `sigphi/tests/x14_*.py`, `x15_*.py` and `x16_*.py` on the model of `x11_thresholds.py` (ktlib
read-only; outputs under `sigphi/tests/out/`, git-ignored). Nothing run; nothing decided; no cloud.

## 2026-12-02 — EXPLORE-14 done (Part A; session 2; the confirmatory record, the script lives here)

Part A of the dynamic-baseline replay was run and reported: `killtest/results/confirm/explore/EXPLORE-14.md`, tables
`explore/tables/x14_report.md` and `x14_summary.json`, script here as `sigphi/tests/x14_frozen_curves.py` (ktlib
read-only; outputs in `sigphi/tests/out/explore-14/`, the first run kept in `explore-14-run1/`, both git-ignored;
62 s, peak 2.44 GB). The full entry is in `killtest/results/confirm/LOG.md` of this date. For the sessions that
follow: A1 met its criterion (k 24.6, network faults in 22.7–28.2 s), so Part C uses the A1 adjustment for F11; A0's
pooled k for F7-rel is 183.3, which is the F7 threshold of Part B's derived model (h = 183.3 ln 10) and detects no
disk-delay fault; the cap left detection times unchanged for A1, V1 and F7 and changed one for V3 (episode 1). Nothing
decided; no cloud; not pushed.

## 2026-12-03 — EXPLORE-16 done (Part C1; session 4; the confirmatory record, the scripts live here)

Part C1 of the dynamic-baseline replay was run and reported: `killtest/results/confirm/explore/EXPLORE-16.md`, tables
`explore/tables/x16_report.md`, `x16_summary.json` and `x16_replication.md`, scripts here as
`sigphi/tests/x16_walkforward.py` (stages `prep`, `replicate`, `run`, `scale`, `report`; ktlib read-only) and
`sigphi/tests/x16_selfcheck.py`; outputs in `sigphi/tests/out/explore-16/` (git-ignored; 14 runs, the m = 1.25,
W = 8,640 run 121 s and 0.26 GB). The full entry is in `killtest/results/confirm/LOG.md` of this date. For the sessions
that follow: the gate of PLAN §6 is not met at m = 1.25 and W = 8,640 (alarm onsets on days 7–10: F11 3 against 0,
F7-rel 9 against 1; all eight claimed faults detected, in 16–37 s and 71–110 s), so session 5 runs C3 and not C2; the
`Walk` class and the grid cache (`explore-16/grid.pkl`, rebuilt by `prep`) are there for C3. For the core, should the
design be taken further: the threshold rule k = m × the window's largest φ ratchets on detected faults at m ≥ 2, and
the A1 adjustment keeps common bursts out of the CUSUM but not out of the curve's window. Nothing decided; no cloud;
not pushed.

## 2026-12-03 — EXPLORE-16 Part C3 done (slow ramps; session 5; the confirmatory record, the script lives here)

Part C3 of the dynamic-baseline replay was run and appended to `killtest/results/confirm/explore/EXPLORE-16.md` as a
dated section, with tables `explore/tables/x16c3_report.md` and `x16c3_summary.json`. The script is
`sigphi/tests/x16_ramps.py` (stages `run` and `report`; it imports `x16_walkforward.py` unchanged and adds a resumable
form of `Walk.run`'s loop with saved state; ktlib read-only); outputs in `sigphi/tests/out/explore-16/c3/`
(git-ignored; 1,440 ramp runs, 60 minutes on 10 processes, 0.35 GB each). The full entry is in
`killtest/results/confirm/LOG.md` of this date. C2 was not run (the gate is not met). For the core, should the design
be taken further: with a 24-hour window the curve follows about a fifth of a slow drift in 12 hours; that cost
detection only for F11 at 0.2 Δ0 an hour (3 of 48 against the frozen curves' 32), and the count test with design
ratio 3 gains no evidence below 1.82 times the expected rate in either design. Nothing decided; no cloud; not pushed.

## 2026-12-03 — EXPLORE-15 done (Part B; session 3, run after sessions 4 and 5; the confirmatory record, the script lives here)

Part B of the dynamic-baseline replay was run and reported: `killtest/results/confirm/explore/EXPLORE-15.md`, tables
`explore/tables/x15_report.md` and `x15_summary.json`, script here as `sigphi/tests/x15_learning.py` (stages `model`,
`run`, `report`; it runs the jar as built and reads its per-unit CSVs; no core source changed). Outputs in
`sigphi/tests/out/explore-15/` (git-ignored; ten replays, 63 minutes, 7.7–8.9 GB each). The full entry is in
`killtest/results/confirm/LOG.md` of this date. `mvn -q test`: 70 tests, no failure; the archive check of 31 October
reproduces (2,503 alarms, 108 per-unit files identical). For the core, should the learning mode be taken further:
(1) `replay-raw` needs `--config` as JSON (`work/config.json`); SPEC §1.1's usage line names `confirm.yaml`. (2) In
core mode the program writes node units from the first monitor's core only, and no offsets; they were recovered from
the raw residuals of a run and of its frozen twin. (3) The learning gate held on the archive (no step on a suspected
row). (4) Re-baselining at `t_rebase_s` 1,200 adopted every 15-minute network fault as F11's baseline, up to +2.35
log units, and an adoption at the next fault undid part of an earlier one. (5) A fault the thresholds never detect
is learned at the drift cap. Nothing decided; no cloud; not pushed.

## 2026-12-03 — Independent review of EXPLORE-14 to -16 (session 6) and the errata (the confirmatory record)

The independent review of the dynamic-baseline replay is `killtest/results/confirm/explore/REVIEW-14-16.md`
(`0b065cf`); its scripts are under `sigphi/tests/out/review-14-16/` (git-ignored) and appended to the review. Every
headline number recomputed equals the reported one, the gate stays not met, and `mvn -q -o test` gave 70 tests with
no failure and the jar's hash unchanged. Its wording points are recorded as dated errata at the top of
`EXPLORE-14.md` (the expectation-3 tally is 6 longer and 2 shorter; "LINKR alarms in no network episode" holds for
the judged links only) and of `EXPLORE-16.md` (the cap accounts for one of d01's six F7-rel onsets of day 9 and a
threshold falling at a refit for one; uncapped, 3 and 8 onsets on days 7–10; two precisions; EXPLORE-15 is now in the
repository). The full entry is in `killtest/results/confirm/LOG.md` of this date. No script, test or core source
changed; nothing run. Nothing decided; no cloud; pushed to `origin/main`.

## 2026-12-03 — EXPLORE-17 and -18 (the revised dynamic design): the plan committed (session 1; the confirmatory record)

The plan for the revised dynamic design is `killtest/results/confirm/explore/PLAN-17-18.md`, checked against the
repository and committed before any computation. RD is C1 of EXPLORE-16 with six changes (per-node thresholds; a long
suspicion withheld from its excursion's start; no onset from a falling threshold; re-arm below 0.75 k; a week of
memory over closed excursions; a curve window per signal). EXPLORE-17 develops it on the confirmatory archive with a
new script `sigphi/tests/x17_*.py` (`x16_walkforward.py` stays unedited; outputs under `sigphi/tests/out/explore-17/`);
EXPLORE-18 checks the frozen RD once on the kill-test archive. The full entry is in `killtest/results/confirm/LOG.md`
of this date. For the sessions that follow: the plan's §10 lists sixteen points for the author's reading, eight of
them definitions that need a dated note before the script is written; session 3's replication on the kill-test
archive needs F7 without the peer transform and the kill test's own detection rule (`td_s`, no `td_unit`). No script,
test or core source changed; nothing run. Nothing decided; no cloud; not pushed.

## 2026-12-03 — PLAN-17-18 §11: the author's readings before session 2 (the confirmatory record)

The author's dated note on the sixteen points of the plan's §10 is recorded word for word as
`killtest/results/confirm/explore/PLAN-17-18.md` §11, in a commit of its own, before any script of EXPLORE-17 was
written. The text above it is unchanged. The full entry is in `killtest/results/confirm/LOG.md` of this date.
`4a3c8fa` is now pushed. No script, test or core source changed; nothing run. Nothing decided; no cloud; pushed to
`origin/main` at the author's word.

## 2026-12-03 — EXPLORE-17 done (session 2; the confirmatory record, the scripts live here)

`sigphi/tests/x17_rd.py` runs the revised dynamic design of `PLAN-17-18.md` for any archive, arm, node count and peer
minimum, with each of R1–R6 as an argument (`--changes C1 | RD | R1,…`); `sigphi/tests/x17_selfcheck.py` recomputes
φ, the state, the trusted rows, the live record and k from a saved run's rows. `x16_walkforward.py` is imported
unedited. Both replications passed before the script was committed (EXPLORE-16's saved run on every row; the kill
test's registered alarms and `td_s` on both arms). The bar of the plan's §3 is not met for RD at m = 1.25: D2 fails
for F7-rel (10 transitions on days 7–10 against 9, suspected share 1.393 % against 1 %); D1, D3 and F11 hold. Report
and tables: `killtest/results/confirm/explore/EXPLORE-17.md`, `tables/x17_report.md`, `tables/x17_summary.json`; the
full entry is in `killtest/results/confirm/LOG.md` of this date. Outputs under `sigphi/tests/out/explore-17/`
(git-ignored), with the grid caches `grid_confirm_dedicated.pkl`, `grid_killtest_dedicated.pkl` and
`grid_killtest_shared.pkl`. Nothing tagged, RD not revised. Nothing decided; no cloud; not pushed.

## 2026-12-03 — PLAN-17-18 §12: revision 1 of RD (R7) recorded (the confirmatory record)

The author's note revising RD after EXPLORE-17 (for F7-rel a design shift of 2 Δ0, with a clip of d/2 + 4.5/d where
the standardised shift d is above 3) is `killtest/results/confirm/explore/PLAN-17-18.md` §12, in a commit of its own.
The full entry is in `killtest/results/confirm/LOG.md` of this date. EXPLORE-17's commit `007cba3` is pushed. No
script changed in this commit; nothing run. Nothing decided; no cloud.

## 2026-12-03 — EXPLORE-17, revision 1: R7 in `x17_rd.py` (the confirmatory record, the script lives here)

`sigphi/tests/x17_rd.py` now has `--r7` (PLAN-17-18 §12: for F7-rel a design shift of 2 Δ0 and a clip of
d/2 + 4.5/d where d is above 3; off calls ktlib's `cont_increments` unchanged) and the stage `replicate-saved`.
`--changes RD` alone is still R1–R6; RD of §12 is `--changes RD --r7`, and `report --r7` writes
`report_<archive>_<arm>_R7.md`. With R7 off the script reproduces RD's saved run on every row. The bar of the plan's
§3 is met for RD with R7 at m = 1.25 (F7-rel 7 transitions on days 7–10 and a share of 0.446 %; disk delay in
21–90 s). Report: the section "Revision 1" of `killtest/results/confirm/explore/EXPLORE-17.md`, with
`tables/x17r7_report.md` and `tables/x17r7_summary.json`; the full entry is in `killtest/results/confirm/LOG.md` of
this date. Nothing tagged. Nothing decided; no cloud; pushed to `origin/main`.

## 2026-12-04 — PLAN-17-18 §13: the freeze of RD recorded (the confirmatory record)

The author's freeze note is `killtest/results/confirm/explore/PLAN-17-18.md` §13: RD is R1–R7 at m = 1.25,
`sigphi/tests/x17_rd.py` as at `c14394c` (identical to `c160f45`), run with `--changes RD --r7`. The tag `rd-frozen`
follows only if the note's two checks pass. Full entry in `killtest/results/confirm/LOG.md` of this date.

## 2026-12-04 — RD frozen: tag `rd-frozen` (the confirmatory record, the scripts live here)

`sigphi/tests/x17_r7check.py` holds the two checks of PLAN-17-18 §13: `increments` (R7's arithmetic recomputed apart
from `x17_rd.py`; equal on all 469,683 rows, largest difference 1.4e-14 nats) and `crash3-full` (three nodes, peer
minimum 2, RD with R7 on days 2–11: ran to the end). Both pass. `x17_rd.py` is unchanged since `c160f45`. The tag
`rd-frozen` is on the commit with the note in `killtest/results/confirm/explore/EXPLORE-17.md`; the full entry is in
`killtest/results/confirm/LOG.md` of this date. Pushed with the tag.

## 2026-12-04 — EXPLORE-18: the held-out check of RD (the confirmatory record, the scripts live here)

`sigphi/tests/x17_rd.py` ran as tagged at `rd-frozen` on both arms of the kill-test archive (`--changes RD --r7`,
three nodes, peer minimum 2), after the frozen replication passed on both. `sigphi/tests/x17_heldout.py` (`2e41633`,
committed before the runs) reads H1–H3 from the saved summaries. Result: RD does not carry over; on the dedicated arm
H2 fails for F7-rel's λ_M (0.800 against 0.616), everything else holds there. Report:
`killtest/results/confirm/explore/EXPLORE-18.md`; the full entry is in `killtest/results/confirm/LOG.md` of this date.
Outputs in `sigphi/tests/out/explore-18/` (git-ignored). Not pushed.

## 2026-12-04 — Independent review of EXPLORE-17 and -18 (the confirmatory record, the scripts live here)

The independent review of the revised dynamic design is `killtest/results/confirm/explore/REVIEW-17-18.md`
(`1472d17`). Its own walk with R1–R7 equals the saved runs of `sigphi/tests/x17_rd.py` on every row in 21 runs, and
the tag's file run again on the kill-test archive gives identical output. Every headline number equals the reported
one; both verdicts stand (the bar met for RD with R7; RD does not carry over); five points, none changing a number.
The review's scripts and outputs are in `sigphi/tests/out/review-17-18/` (git-ignored) and appended to the review.
The full entry is in `killtest/results/confirm/LOG.md` of this date. Not pushed.

## 2026-12-04 — PLAN-17-18 closed after the review (the confirmatory record)

Errata after `REVIEW-17-18.md` at the top of `killtest/results/confirm/explore/EXPLORE-18.md` (the onset behind
"I2 holds"; one day-8 onset outside the fault windows) and `EXPLORE-17.md` (three day-11 onsets outside the fault
windows), and the author's closing note as `PLAN-17-18.md` §14. No analysis run, no number changed, no script
touched; RD does not carry over and frozen stays primary. The full entry is in `killtest/results/confirm/LOG.md` of
this date.

## 2026-12-08 — PLAN-19-20: the capacity ledger on the two archives (the confirmatory record)

The plan for EXPLORE-19 and -20 is `killtest/results/confirm/explore/PLAN-19-20.md`, committed before any
computation: how much of each node's CPU, memory and disk is taken by something other than Cassandra, computed from
the two archives. Nothing in `sigphi/` as built changes; the scripts will live in `sigphi/tests/` (`x19_ledger.py`,
`x20_ledger_raw.py`), outputs under `sigphi/tests/out/explore-19/` and `explore-20/` (git-ignored). The full entry
is in `killtest/results/confirm/LOG.md` of this date.

## 2026-12-08 — EXPLORE-19 stopped at the replication (the confirmatory record)

`sigphi/tests/x19_ledger.py` is written and not committed. Its replication (PLAN-19-20 §7 item 2) fails on the third
check: the eight `/proc/stat` columns sum to 0.91–0.97 of two vCPUs per node-day on both archives, against the
plan's 0.98–1.02. No measure was computed on a judged or fault day. The full entry is in
`killtest/results/confirm/LOG.md` of this date.

## 2026-12-08 — PLAN-19-20 §13: author's note 1 after the stop (the confirmatory record)

The author's note after EXPLORE-19's stop at the replication is `killtest/results/confirm/explore/PLAN-19-20.md` §13,
word for word: the divisor K = dt × 2 × `clk_tck`, a third CPU form C-I (the idle-clock form), the go-on rule for CPU
in the order C-S, C-U, C-I, the withdrawn replication check replaced by one on the idle steps, and E11. Nothing run;
`sigphi/tests/x19_ledger.py` is changed to the note next and committed before its first full run. The full entry,
with the readings taken, is in `killtest/results/confirm/LOG.md` of this date.

## 2026-12-08 — EXPLORE-19: the capacity ledger on the interval tables (the confirmatory record, the script lives here)

`sigphi/tests/x19_ledger.py` (`f359fd2`, committed before its first full run; changed to PLAN-19-20 §13) ran on both
archives after its replication passed. On the confirmatory archive the go-on rule for CPU is met with C-S, the first
form in the order C-S, C-U, C-I (detection 13.9–19.8 s, rises within ±15% of the injected share, 2 onsets on the
judged days); C-U meets it too, C-I fails quiet. On the kill-test archive C-S fails quiet on both arms and the rule
reads "met with C-U". Report: `killtest/results/confirm/explore/EXPLORE-19.md`, with `tables/x19_*` and
`figs/x19_cpu_ledger.png`; the full entry is in `killtest/results/confirm/LOG.md` of this date. Outputs in
`sigphi/tests/out/explore-19/` (git-ignored). Nothing in `sigphi/` as built changes. Nothing decided; not pushed.

## 2026-12-08 — PLAN-19-20 §14: author's note 2 before session 2 (the confirmatory record)

The author's note 2, written after EXPLORE-19, is `killtest/results/confirm/explore/PLAN-19-20.md` §14, word for
word: the CPU line of the outcome (met with C-S by the rule; the author's reading that C-U is the form to carry
forward), two short sections for EXPLORE-20 from the interval tables (C-S's rises in the `ddelay` and `disk`
episodes; days 2 and 3), and the finer windows also for M-A, M-F and D-F. Nothing run;
`sigphi/tests/x20_ledger_raw.py` is written next. The full entry, with the readings taken, is in
`killtest/results/confirm/LOG.md` of this date.

## 2026-12-08 — EXPLORE-20: the capacity ledger on the raw 1-s records (session 2)

`sigphi/tests/x20_ledger_raw.py` (committed before its first full run, `e1f69d5`; one subcommand, `note2-load`, added
after it and disclosed). Replication passed on both archives. Outcome by the go-on rule on the confirmatory archive:
**go on** — CPU met with C-S (the author's reading: C-U is the form to carry forward), memory met with M-F, disk met
with D-F. E8 held; E9 not held by one part; E10 not held as read. Report:
`killtest/results/confirm/explore/EXPLORE-20.md` with `tables/x20_*`; the full entry is in
`killtest/results/confirm/LOG.md` of this date. Outputs in `sigphi/tests/out/explore-20/` (git-ignored). Nothing in
`sigphi/` as built changes. Nothing decided; not pushed.

## 2026-12-08 — Independent review of EXPLORE-19 and -20 (the confirmatory record, the scripts live here)

The independent review of the capacity ledger is `killtest/results/confirm/explore/REVIEW-19-20.md` (`f02e6cd`),
written by a session that took no part in sessions 1 and 2. Every headline number recomputed with its own scripts
equals the reported one; the committed `sigphi/tests/x19_ledger.py` and `x20_ledger_raw.py`, run again, give the
saved outputs byte for byte. The outcome stands: go on by the rule. Seven points, none changing a number of the
rule or an expectation. The review's scripts and outputs are in `sigphi/tests/out/review-19-20/` (git-ignored) and
appended to the review. The full entry is in `killtest/results/confirm/LOG.md` of this date. Not pushed.

## 2026-12-08 — PLAN-19-20 closed after the review (the confirmatory record)

The author's closing note is `killtest/results/confirm/explore/PLAN-19-20.md` §15, word for word. Errata after
`REVIEW-19-20.md` at the top of `EXPLORE-20.md` (two digits; the finer windows' fault-day onsets outside the
faults, from the committed tables; the day-3 column of §10.2 is a mix), two deviations added to its §2, and the
finer windows' onset lists of C-S, C-U, M-A, M-F and D-F committed under `explore/tables/`. No analysis run, no
number of the rule changed, no script touched. The outcome decides only that the capacity-heartbeat proposal gets a
design and new runs; nothing in `sigphi/` as built changes and the frozen design stays the registered design. The
full entry is in `killtest/results/confirm/LOG.md` of this date. Not pushed.

## 2026-12-08 — PLAN-21-22 committed: slowed resources read passively (the confirmatory record)

The plan for EXPLORE-21 and -22 is `killtest/results/confirm/explore/PLAN-21-22.md`: the time per I/O of the data
device, the peers' round-trip time and the retransmitted share, each against a fixed level, on the two archives. It
was checked against the repository and the data and committed before any computation; corrections in its §11,
readings in its §12. The full entry is in `killtest/results/confirm/LOG.md` of this date. The scripts will live here
(`sigphi/tests/x21_slowdown.py`, `x22_slowdown_raw.py`). Nothing in `sigphi/` as built changes. Exploratory;
decides nothing; not pushed.

## 2026-12-08 — EXPLORE-21: slowed resources read passively, interval and link tables (the confirmatory record, the script lives here)

`sigphi/tests/x21_slowdown.py` (committed `17e610b` before its first full run, unchanged since) replicated ktlib's
field parts row for row and ran on both archives. By the plan's rule on the confirmatory archive all three classes
(disk delay, network delay, network loss) are "not met": each meets speed and size in its four episodes and fails
only the quiet condition (D-S 369, N-P 614, N-L 8 onsets on days 7–10). Full outputs under
`sigphi/tests/out/explore-21/` (git-ignored); report, tables and figure under `killtest/results/confirm/explore/`.
The full entry is in `killtest/results/confirm/LOG.md` of this date. Nothing in `sigphi/` as built changes.
Exploratory; decides nothing; not pushed.

## 2026-12-08 — PLAN-21-22 §13: author's note 1 before session 2 (the confirmatory record)

The author's note after EXPLORE-21 is `killtest/results/confirm/explore/PLAN-21-22.md` §13, word for word: the
outcome stands; the probe line of §5 cannot be carried out for loss; five additions (a to e) to session 2, each
without a rule. Nothing run. The full entry is in `killtest/results/confirm/LOG.md` of this date. Not pushed.

## 2026-12-08 — `x22_slowdown_raw.py` committed (EXPLORE-22, session 2; the script lives here)

`sigphi/tests/x22_slowdown_raw.py`: the builder of per-node 1-s tables and connection rows, and the analysis of
PLAN-21-22 §8 with the five additions of the author's note 1 (§13). Built and replicated on the reference days only
(all three arms passed); dry runs on the reference days. Committed before any judged or fault day is read. The
readings taken are in `killtest/results/confirm/LOG.md` of this date. Not pushed.

## 2026-12-08 — EXPLORE-22: slowed resources read passively, the raw 1-s records (session 2; the script lives here)

`sigphi/tests/x22_slowdown_raw.py` built the per-node 1-s tables and connection rows, replicated the interval and
link tables on every day built, and ran PLAN-21-22 §8 with the five additions of §13 on both archives. It changes no
outcome of §5. E14 to E16 held. Beside the rule: the smallest `rtt` per pair has no judged-day onset and detects the
four `net` episodes in 12.7–18.2 s; N-F (retransmissions without tail-loss probes) has no judged-day onset. One line
of the script was changed after the first full run (a column 100 times too large in one table; nothing else moved).
The full entry is in `killtest/results/confirm/LOG.md` of this date. Nothing in `sigphi/` as built changes. Not pushed.
