#!/usr/bin/env python3
"""Offline test of run_campaign.py: plan + run/smoke/overhead/collect in --dry-run
mode on a temporary results dir, then validate manifest.json,
ground_truth.jsonl, clock.jsonl and overhead.jsonl against the shapes in
docs/DATA_FORMATS.md.

    python3 -m unittest orchestration/tests/test_dry_run.py -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "run_campaign.py"
FAULTS = {"cpu", "mem", "disk", "net"}
CONTROLS = {"crash", "spike", "spike-single"}
SEVERITIES = {"low", "med", "high"}

MANIFEST_KEYS = {"campaign_id", "created", "git_hash", "cassandra_version", "sigphi_version", "seed",
                 "nodes", "cassandra_nodes", "params", "episodes"}
PARAM_KEYS = {"baseline_s", "fault_s", "recovery_s", "clock_gate_ms", "workload_rate", "detectors"}
DETECTORS = {"sigphi", "phi-cassandra", "phi-normal", "timeout", "phi-oob", "iaso"}
EPISODE_KEYS = {"episode_id", "target", "fault", "severity"}
GT_KEYS = {"episode_id", "campaign_id", "target", "fault", "severity", "mechanism", "params",
           "t_episode_start", "t_start", "t_end", "t_episode_end", "verified", "status", "notes"}
CLOCK_KEYS = {"t", "episode_id", "node", "offset_ms", "stratum", "ok"}
PORT7000_KEYS = {"kind", "t", "node", "window_s", "signature_enabled", "bytes_in", "bytes_out"}


def run_cli(*argv, results_dir):
    cmd = [sys.executable, str(SCRIPT), *argv, "--results-dir", str(results_dir), "--dry-run",
           "--nodes-file", str(results_dir / "no-such-nodes.json")]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False,
                       env={**os.environ, "PYTHONUNBUFFERED": "1"})
    return p


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class DryRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="sigphi-dry-")
        cls.results = Path(cls.tmp.name)
        p = run_cli("plan", "--campaign-id", "c1", "--seed", "20260922", results_dir=cls.results)
        assert p.returncode == 0, p.stdout + p.stderr
        # episode 3 fails at inject, episode 5 never becomes quiescent (aborted, re-queued once)
        p = run_cli("run", "--campaign-id", "c1", "--dry-fail-inject", "3", "--dry-abort", "5",
                    results_dir=cls.results)
        cls.run_out = p.stdout + p.stderr
        assert p.returncode == 1, cls.run_out[-2000:]  # 1 because one episode failed
        cls.dir = cls.results / "c1"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # -- manifest ---------------------------------------------------------
    def test_manifest_shape(self):
        m = json.loads((self.dir / "manifest.json").read_text())
        self.assertTrue(MANIFEST_KEYS <= set(m), MANIFEST_KEYS - set(m))
        self.assertEqual(m["campaign_id"], "c1")
        self.assertEqual(m["seed"], 20260922)
        self.assertIsInstance(m["created"], int)
        self.assertTrue(PARAM_KEYS <= set(m["params"]))
        self.assertEqual(set(m["params"]["detectors"]), DETECTORS)
        self.assertEqual(m["params"]["detectors"]["sigphi"],
                         {"window": 200, "fusion": "max", "tau_s": 3.0, "gamma": 0.5, "threshold": 8.0})
        self.assertEqual((m["params"]["baseline_s"], m["params"]["fault_s"], m["params"]["recovery_s"]), (60, 120, 90))
        self.assertEqual(m["params"]["clock_gate_ms"], 5)
        self.assertEqual(len(m["cassandra_nodes"]), 12)
        for n in m["cassandra_nodes"]:
            self.assertIn(n, m["nodes"])
        self.assertIn("w0", m["nodes"])

    def test_manifest_episodes(self):
        m = json.loads((self.dir / "manifest.json").read_text())
        eps = m["episodes"]
        # 12 cells x 5 + 10 crash + 10 spike + 5 spike-single = 85 (PROTOCOL section 11, A1)
        self.assertEqual(len(eps), 85)
        self.assertEqual([e["episode_id"] for e in eps], list(range(1, 86)))
        cells = {}
        targets = {}
        for e in eps:
            self.assertEqual(set(e), EPISODE_KEYS)
            self.assertIn(e["fault"], FAULTS | CONTROLS)
            if e["fault"] in FAULTS:
                self.assertIn(e["severity"], SEVERITIES)
                self.assertIn(e["target"], m["cassandra_nodes"])
            elif e["fault"] in ("crash", "spike-single"):
                # a spike-single's target is its healthy coordinator
                self.assertIsNone(e["severity"])
                self.assertIn(e["target"], m["cassandra_nodes"])
            else:
                self.assertIsNone(e["severity"])
                self.assertIsNone(e["target"])
            cells[(e["fault"], e["severity"])] = cells.get((e["fault"], e["severity"]), 0) + 1
            if e["target"]:
                targets[e["target"]] = targets.get(e["target"], 0) + 1
        for r in FAULTS:
            for s in SEVERITIES:
                self.assertEqual(cells[(r, s)], 5, (r, s))
        self.assertEqual(cells[("crash", None)], 10)
        self.assertEqual(cells[("spike", None)], 10)
        self.assertEqual(cells[("spike-single", None)], 5)
        # round-robin over 12 nodes for the 75 targeted episodes (60 faults + 10 crash
        # + 5 spike-single): every node is hit, 6 or 7 times each
        self.assertEqual(sum(targets.values()), 75)
        self.assertEqual(set(targets), set(m["cassandra_nodes"]))
        self.assertTrue(all(v in (6, 7) for v in targets.values()), targets)
        # the spike-single coordinators take slots of the same round-robin, so they
        # are spread over distinct nodes
        coords = [e["target"] for e in eps if e["fault"] == "spike-single"]
        self.assertEqual(len(set(coords)), 5, coords)
        # the order is not the generation order (it was shuffled)
        self.assertNotEqual([e["fault"] for e in eps[:15]], ["cpu"] * 15)

    def test_plan_is_deterministic_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            a = run_cli("plan", "--campaign-id", "x", "--seed", "20260922", results_dir=Path(d))
            self.assertEqual(a.returncode, 0, a.stderr)
            ma = json.loads((Path(d) / "x" / "manifest.json").read_text())
            b = run_cli("plan", "--campaign-id", "x", "--seed", "20260922", results_dir=Path(d))
            self.assertNotEqual(b.returncode, 0)  # manifest exists, no --force
            c = run_cli("plan", "--campaign-id", "x", "--seed", "20260922", "--force", results_dir=Path(d))
            self.assertEqual(c.returncode, 0, c.stderr)
            mc = json.loads((Path(d) / "x" / "manifest.json").read_text())
            self.assertEqual(ma["episodes"], mc["episodes"])
            self.assertEqual(json.loads((self.dir / "manifest.json").read_text())["episodes"], mc["episodes"])

    # -- ground truth -----------------------------------------------------
    def test_ground_truth_shape(self):
        m = json.loads((self.dir / "manifest.json").read_text())
        recs = read_jsonl(self.dir / "ground_truth.jsonl")
        # 85 episodes + 1 re-queued attempt of the aborted one
        self.assertEqual(len(recs), 86)
        by_id = {}
        for r in recs:
            self.assertEqual(set(r), GT_KEYS, set(r) ^ GT_KEYS)
            self.assertEqual(r["campaign_id"], "c1")
            self.assertIn(r["status"], ("ok", "aborted", "failed"))
            self.assertIsInstance(r["verified"], bool)
            self.assertIsInstance(r["params"], dict)
            self.assertIsInstance(r["notes"], str)
            ep = m["episodes"][r["episode_id"] - 1]
            self.assertEqual((r["target"], r["fault"], r["severity"]), (ep["target"], ep["fault"], ep["severity"]))
            if r["status"] == "ok":
                self.assertTrue(r["verified"])
                self.assertIsNotNone(r["mechanism"])
                for k in ("t_episode_start", "t_start", "t_end", "t_episode_end"):
                    self.assertIsInstance(r[k], int, k)
                self.assertLessEqual(r["t_episode_start"], r["t_start"])
                self.assertLess(r["t_start"], r["t_end"])
                if r["fault"] in ("spike", "spike-single"):
                    # t_end is computed (t_start + 60 s), so with 10 ms dry-run sleeps it
                    # lies after t_episode_end; only the arithmetic is checked here
                    self.assertEqual(r["t_end"] - r["t_start"], 60000)
                    self.assertEqual(r["params"]["duration_s"], 60)
                    self.assertEqual(r["params"]["node"], "w0")
                    if r["fault"] == "spike":
                        self.assertIsNone(r["target"])
                        self.assertEqual(r["mechanism"], "workload-spike")
                    else:
                        self.assertIn(r["target"], m["cassandra_nodes"])
                        self.assertEqual(r["mechanism"], "workload-spike-single")
                        self.assertEqual(r["params"]["coordinator"], r["target"])
                        self.assertEqual(r["params"]["coordinator_ip"], m["nodes"][r["target"]])
                else:
                    self.assertLessEqual(r["t_end"], r["t_episode_end"])
                    self.assertEqual(r["mechanism"], {
                        "cpu": "cgroup-cpu.max", "mem": "cgroup-memory.high", "disk": "dm-delay",
                        "net": "tc-netem", "crash": "systemctl-kill"}[r["fault"]])
            by_id.setdefault(r["episode_id"], []).append(r["status"])
        self.assertEqual(by_id[3], ["failed"])
        self.assertEqual(by_id[5], ["aborted", "aborted"])  # re-queued once, aborted again
        self.assertEqual(sum(1 for r in recs if r["status"] == "ok"), 83)
        ss = [r for r in recs if r["fault"] == "spike-single"]
        self.assertGreaterEqual(len(ss), 5)
        self.assertTrue(all(r["verified"] for r in ss if r["status"] == "ok"), ss)
        failed = [r for r in recs if r["status"] == "failed"][0]
        self.assertIn("dry-run injected failure", failed["notes"])
        self.assertIsNone(failed["t_start"])

    def test_run_log_and_revert_on_failure(self):
        log = (self.dir / "orchestrator.log").read_text()
        self.assertIn("pre-check ok", log)
        self.assertIn("revert.sh all on n", log)  # best-effort revert after the failed inject
        self.assertIn("re-queued at the end", log)
        self.assertIn("run c1 finished", log)
        self.assertIn("episode 85", log)

    def test_spike_single_touches_only_w0(self):
        m = json.loads((self.dir / "manifest.json").read_text())
        log = (self.dir / "orchestrator.log").read_text().splitlines()
        ss = [e for e in m["episodes"] if e["fault"] == "spike-single"]
        self.assertEqual(len(ss), 5)
        for e in ss:
            eid, tgt = e["episode_id"], e["target"]
            start = next(i for i, ln in enumerate(log) if f"episode {eid} spike-single/- on {tgt}: start" in ln)
            end = next(i for i, ln in enumerate(log) if i > start and f"episode {eid} spike-single/- on {tgt}: ok" in ln)
            body = log[start:end]
            self.assertTrue(any(f"ssh w0 /opt/sigphi/workload.sh spike-single {m['nodes'][tgt]} && date +%s%3N" in ln
                                for ln in body), body)
            self.assertFalse(any(("inject.sh" in ln or "revert.sh" in ln) for ln in body), body)
            self.assertTrue(any("mech=workload-spike-single" in ln for ln in log[end:end + 1]), log[end])

    def test_clock_jsonl(self):
        recs = read_jsonl(self.dir / "clock.jsonl")
        self.assertTrue(recs)
        for r in recs:
            self.assertTrue(CLOCK_KEYS <= set(r), set(r))
            self.assertIsInstance(r["t"], int)
            self.assertIsInstance(r["ok"], bool)
            self.assertLessEqual(abs(r["offset_ms"]), 5.0)
        # 13 gated nodes (12 Cassandra + w0) per episode attempt
        self.assertEqual(len(recs), 13 * 86)

    def test_resume_skips_ok_episodes(self):
        p = run_cli("run", "--campaign-id", "c1", "--resume", results_dir=self.results)
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        self.assertIn("resume: 83 episodes already ok", p.stdout)
        recs = read_jsonl(self.dir / "ground_truth.jsonl")
        self.assertEqual(len(recs), 88)  # 86 + the two re-run episodes (3 and 5), now ok
        last = {}
        for r in recs:
            last[r["episode_id"]] = r["status"]
        self.assertEqual(set(last.values()), {"ok"})

    # -- other subcommands --------------------------------------------------
    def test_smoke(self):
        with tempfile.TemporaryDirectory() as d:
            p = run_cli("smoke", "--campaign-id", "smoke", results_dir=Path(d))
            self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
            m = json.loads((Path(d) / "smoke" / "manifest.json").read_text())
            self.assertEqual(m["params"]["fault_s"], 60)
            kinds = sorted((e["fault"], e["severity"]) for e in m["episodes"])
            self.assertEqual(kinds, sorted([("cpu", "high"), ("mem", "high"), ("disk", "high"), ("net", "high"),
                                            ("crash", None), ("spike", None), ("spike-single", None)]))
            ss = [e for e in m["episodes"] if e["fault"] == "spike-single"]
            self.assertEqual(len(ss), 1)
            self.assertIn(ss[0]["target"], m["cassandra_nodes"])
            recs = read_jsonl(Path(d) / "smoke" / "ground_truth.jsonl")
            self.assertEqual([r["status"] for r in recs], ["ok"] * 7)
            ssr = [r for r in recs if r["fault"] == "spike-single"][0]
            self.assertEqual(ssr["mechanism"], "workload-spike-single")
            self.assertTrue(ssr["verified"])
            self.assertEqual(ssr["target"], ss[0]["target"])
            self.assertEqual(ssr["t_end"] - ssr["t_start"], 60000)
            # the orchestrator started it on w0 with the coordinator's private ip
            self.assertIn(f"workload.sh spike-single {m['nodes'][ssr['target']]} && date +%s%3N", p.stdout)

    def test_overhead(self):
        with tempfile.TemporaryDirectory() as d:
            p = run_cli("overhead", "--campaign-id", "ov", results_dir=Path(d))
            self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
            recs = read_jsonl(Path(d) / "ov" / "overhead.jsonl")
            self.assertEqual(len(recs), 5 * 2 * 12)
            for r in recs:
                self.assertTrue(PORT7000_KEYS <= set(r), set(r))
                self.assertEqual(r["kind"], "port7000")
                self.assertEqual(r["window_s"], 60)
                self.assertIsInstance(r["signature_enabled"], bool)
                self.assertIsInstance(r["bytes_in"], int)
            self.assertEqual(sum(1 for r in recs if r["signature_enabled"]), 60)
            out = p.stdout
            self.assertIn("workload.sh stop", out)
            self.assertIn("/control/signature/off", out)
            self.assertIn("/control/signature/on", out)
            self.assertLess(out.rindex("workload.sh stop"), out.rindex("workload.sh background"))

    def test_collect_rsync_fallback(self):
        p = run_cli("collect", "--campaign-id", "c1", results_dir=self.results)
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        for n in json.loads((self.dir / "manifest.json").read_text())["cassandra_nodes"]:
            self.assertTrue((self.dir / "nodes" / n).is_dir())
        c = json.loads((self.dir / "collected.json").read_text())
        self.assertEqual(c["campaign_id"], "c1")
        self.assertEqual(c["failed"], [])


if __name__ == "__main__":
    unittest.main()
