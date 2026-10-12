"""Kill-test reproduction harness (IMPLEMENT_A10.md section 2). Proves that the current code, run with the untouched
config/killtest.yaml, still reproduces the kill test's frozen model, verdict, fault checks and final verdict exactly.

It works on a copy of results/killtest/work/ outside the repository and never writes to results/killtest/.

  R0  config hash of config/killtest.yaml == frozen/model.json meta.config_sha256
  R1  pytest tests/ (unchanged tests pass)
  R2  freeze rebuilt on days 2-3 from the frozen choose.json == frozen/model.json (arms exact; meta: stable keys)
  R3  verdict on the committed test days (write=False) == stages/verdict.json
  R4  faults stage on the committed fault day == stages/faults.json, and the final stage == stages/final.json
  R5  (--ingest) `kt ingest` of the committed days into a fresh dir == the committed interval and link tables, byte
      for byte, and ingest.json; --code <dir> runs another checkout's bin/kt (unchanged ingest code)

Comparison: JSON values equal exactly (floats compared bit-for-bit as parsed), keys and list lengths included; the
number of numeric differences beyond 1e-9 (relative) is reported too. Exactly two keys are ignored (IGNORED: the
ingest record and write_stage's re-run counter). The provenance keys that differ by construction (run time, git state,
the harness's declared deviation, the code hash) are not ignored: each is checked against what this run must write
(PROVENANCE_RULES). Any other key, anywhere, is compared exactly; a key in neither list is a difference.
Each check's result is written to <out>.json as soon as it is done.

Run from killtest/ (detached, single-threaded):
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python results/confirm/tools/reproduce_killtest.py \
      --label <name> [--only R0,R2,...] [--ingest [--code <dir>]] [--keep]
"""
from __future__ import annotations

import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import glob  # noqa: E402
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]                 # killtest/
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from ktlib import config as KC                             # noqa: E402
from ktlib.analysis import stages as ST                    # noqa: E402

WORK = ROOT / "results" / "killtest" / "work"
FAULTS_LOG = ROOT / "results" / "killtest" / "faults" / "faults.jsonl"
OUT_DIR = ROOT / "results" / "confirm" / "repro"
DEVIATION = "A10 reproducibility check (results/confirm/tools/reproduce_killtest.py): copy of the work dir, code may differ"
# The only keys whose value is not checked: the ingest record at run time (the copy holds the later ingests of days
# 4-8) and write_stage's re-run counter. Top level of the stage files and of the model's meta only.
IGNORED = ("ingest_log", "previous_runs")
CODE_CHANGED = "analysis code changed since the freeze"


def provenance_rules(h) -> dict:
    """Keys that differ from the kill test's record by construction, each checked against what this run must write.
    Returns {key: (description, check(new, ref) -> bool)}. Top level of the stage files and of the model's meta."""
    code = ST.code_hash()
    frozen_code = load(WORK / "frozen" / "model.json")["meta"]["code_sha256"]
    t_ok = (lambda n, r: isinstance(n, (int, float)) and h.t0 - 1 <= n <= time.time() + 1)
    return {
        "time": ("a number within this harness run", t_ok),
        "frozen_at": ("a number within this harness run", t_ok),
        "git": ("== stages.git_state() now", lambda n, r: n == ST.git_state()),
        "deviation": ("== the harness's declared deviation", lambda n, r: n == DEVIATION),
        "issues": (f"[] if the code hash equals the frozen one, else exactly [{CODE_CHANGED!r}]",
                   lambda n, r: n == ([] if code["code_sha256"] == frozen_code else [CODE_CHANGED])),
        "code_sha256": ("== stages.code_hash() now", lambda n, r: n == code["code_sha256"]),
        "files": ("== stages.code_hash() now (number of hashed files)", lambda n, r: n == code["files"]),
        "forced": ("True (the harness re-freezes with force)", lambda n, r: n is True),
        "breach": ("== stages._sealed_breach(copy) (the copy holds days 4-8)",
                   lambda n, r: n == ST._sealed_breach(str(h.work), h.cfg)),
        "days_seen": ("== stages.ingested_days(copy), containing the reference's days",
                      lambda n, r: n == ST.ingested_days(str(h.work)) and set(r) <= set(n)),
    }


def compare(new: dict, ref: dict, rules: dict, applies, path="") -> dict:
    """Exact diff of new vs ref at the top level, except IGNORED keys and the provenance keys named in `applies`,
    which are checked by rule. Returns the diff dict plus 'ignored' and 'rules' (key -> description, pass)."""
    keep = [k for k in sorted(set(new) | set(ref), key=str) if k not in IGNORED and k not in applies]
    d = diff({k: new[k] for k in keep if k in new}, {k: ref[k] for k in keep if k in ref}, path)
    d["ignored"] = [k for k in IGNORED if k in new or k in ref]
    d["rules"] = {}
    for k in applies:
        desc, ok = rules[k]
        if k not in new or k not in ref:
            d["n"] += 1
            d["first"].append(f"{path}/{k}: key only in {'new' if k in new else 'reference'}")
            d["rules"][k] = {"rule": desc, "pass": False}
            continue
        good = bool(ok(new[k], ref[k]))
        d["rules"][k] = {"rule": desc, "pass": good}
        if not good:
            d["n"] += 1
            d["first"].append(f"{path}/{k}: rule failed ({desc}): {str(new[k])[:120]!r}")
    return d


STAGE_RULES = {"verdict": ("time", "git", "deviation", "issues"), "faults": ("time", "deviation", "issues"),
               "final": ("time",)}
META_RULES = ("frozen_at", "git", "code_sha256", "files", "forced", "breach", "days_seen")


def diff(a, b, path="", out=None, limit=50):
    """Exact structural comparison. Returns {'n': all differences, 'n_num_1e9': numeric beyond 1e-9, 'first': [...]}."""
    if out is None:
        out = {"n": 0, "n_num_1e9": 0, "first": []}

    def note(msg, numeric_big=False):
        out["n"] += 1
        out["n_num_1e9"] += int(numeric_big)
        if len(out["first"]) < limit:
            out["first"].append(msg)

    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                note(f"{path}/{k}: key only in {'new' if k in a else 'reference'}")
            else:
                diff(a[k], b[k], f"{path}/{k}", out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            note(f"{path}: length {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", out, limit)
    elif isinstance(a, bool) or isinstance(b, bool) or not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        if a != b:
            note(f"{path}: {str(a)[:80]!r} vs {str(b)[:80]!r}")
    else:
        if a != b and not (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b)):
            big = not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
            note(f"{path}: {a!r} vs {b!r}", big)
    return out


def strip(d: dict, keys) -> dict:
    return {k: v for k, v in d.items() if k not in keys}


def roundtrip(obj):
    """What the stage would have written (stages.write_json: _clean, then _jdefault), read back."""
    return json.loads(json.dumps(ST._clean(obj), default=ST._jdefault))


def load(p):
    with open(p) as f:
        return json.load(f)


class Harness:
    def __init__(self, label, keep, code=None):
        self.label, self.keep, self.code = label, keep, code
        self.tmp = Path(tempfile.mkdtemp(prefix=f"repro-{label}-", dir=os.environ.get("REPRO_TMP")))
        self.work = self.tmp / "work"
        shutil.copytree(WORK, self.work)
        self.cfg = KC.load(ROOT / "config" / "killtest.yaml")
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        self.out_p = OUT_DIR / f"{label}.json"
        self.t0 = time.time()
        head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", "ktlib", "bin", "node",
                                "config"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        self.res = {"label": label, "started": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "head": head,
                    "frozen_paths_dirty": bool(dirty), "code_sha256": ST.code_hash()["code_sha256"],
                    "copy": str(self.work), "ignored_keys": list(IGNORED), "checks": {}}
        self.save()

    def save(self):
        with open(self.out_p, "w") as f:
            json.dump(self.res, f, indent=1)

    def record(self, name, ok, **kw):
        self.res["checks"][name] = {"pass": bool(ok), **kw}
        self.save()
        print(f"{name}: {'PASS' if ok else 'FAIL'} {json.dumps({k: v for k, v in kw.items() if k != 'first'})[:400]}",
              flush=True)

    def r0(self):
        frozen = load(WORK / "frozen" / "model.json")["meta"]["config_sha256"]
        now = ST.config_hash(self.cfg)
        self.record("R0", now == frozen, config_sha256=now, frozen=frozen)

    def r1(self):
        t = time.time()
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                           capture_output=True, text=True, cwd=ROOT)
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
        self.record("R1", r.returncode == 0, summary=tail, seconds=round(time.time() - t))

    def r2(self):
        t = time.time()
        ref = load(WORK / "frozen" / "model.json")
        new = roundtrip(ST.stage_freeze(str(self.work), self.cfg, force_days=True))
        rules = provenance_rules(self)
        d = diff(strip(new, ["meta"]), strip(ref, ["meta"]))
        dm = compare(new["meta"], ref["meta"], rules, META_RULES, "/meta")
        # restore the committed model in the copy for R3/R4
        shutil.copy2(WORK / "frozen" / "model.json", self.work / "frozen" / "model.json")
        shutil.copy2(WORK / "frozen" / "model.sha256", self.work / "frozen" / "model.sha256")
        self.record("R2", d["n"] == 0 and dm["n"] == 0, differences=d["n"], numeric_beyond_1e9=d["n_num_1e9"],
                    meta_differences=dm["n"], first=d["first"] + dm["first"], seconds=round(time.time() - t),
                    ignored=dm["ignored"], rules=dm["rules"])

    def r3(self):
        t = time.time()
        ref = load(WORK / "stages" / "verdict.json")
        new = roundtrip(ST.stage_verdict(str(self.work), self.cfg, ref["test_days"], ci=ref["ci"], reps=ref["reps"],
                                         deviation=DEVIATION, write=False))
        d = compare(new, ref, provenance_rules(self), STAGE_RULES["verdict"])
        self.record("R3", d["n"] == 0, test_days=ref["test_days"], differences=d["n"], numeric_beyond_1e9=d["n_num_1e9"],
                    first=d["first"], issues_now=new.get("issues"), seconds=round(time.time() - t),
                    ignored=d["ignored"], rules=d["rules"])

    def r4(self):
        t = time.time()
        reff = load(WORK / "stages" / "faults.json")
        reffin = load(WORK / "stages" / "final.json")
        for s in ("faults", "final"):
            p = self.work / "stages" / f"{s}.json"
            if p.exists():
                p.unlink()
        newf = roundtrip(ST.stage_faults(str(self.work), self.cfg, str(FAULTS_LOG), deviation=DEVIATION,
                                         day=int(reff["day"])))
        newfin = load(self.work / "stages" / "final.json")
        rules = provenance_rules(self)
        d = compare(newf, reff, rules, STAGE_RULES["faults"])
        d2 = compare(newfin, reffin, rules, STAGE_RULES["final"], "/final")
        self.record("R4", d["n"] == 0 and d2["n"] == 0, day=reff["day"], differences=d["n"],
                    numeric_beyond_1e9=d["n_num_1e9"], final_differences=d2["n"], first=d["first"] + d2["first"],
                    seconds=round(time.time() - t), ignored=sorted(set(d["ignored"]) | set(d2["ignored"])),
                    rules={**d["rules"], **{f"final/{k}": v for k, v in d2["rules"].items()}})

    def r5(self):
        """Re-ingest the committed days into a fresh work dir through `kt ingest` (the kill test's raw, runner, hosts and
        capacity inputs; no --unsealed-ok) and compare every interval and link table byte for byte (decompressed) and
        ingest.json exactly. The fresh dir holds the reference's frozen model, power and verdict stages, so the sealing
        gate opens the days as it did after the verdict. --code <dir> runs that checkout's bin/kt (e.g. a worktree of
        an earlier commit: R5 on unchanged ingest code)."""
        t = time.time()
        rec = load(WORK / "ingest.json")
        days = sorted({int(d) for v in rec.values() for d in (v.get("days") or [])})
        kt_root = Path(self.code).resolve() if self.code else ROOT
        rev = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=kt_root).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", "ktlib", "bin"],
                               capture_output=True, text=True, cwd=kt_root).stdout.strip()
        fresh = self.tmp / "work-ingest"
        (fresh / "stages").mkdir(parents=True)
        shutil.copytree(WORK / "frozen", fresh / "frozen")
        for n in ("power", "verdict"):
            shutil.copy2(WORK / "stages" / f"{n}.json", fresh / "stages" / f"{n}.json")
        kres = ROOT / "results" / "killtest"
        cmd = [sys.executable, str(kt_root / "bin" / "kt"), "--config", str(ROOT / "config" / "killtest.yaml"),
               "ingest", "--work", str(fresh), "--raw", str(kres / "raw"), "--runner", str(kres / "runner"),
               "--hosts", str(kres / "hosts.json"), "--capacity-dir", str(kres), "--days", *map(str, days)]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=kt_root)
        info = dict(days=days, code_dir=str(kt_root), code_rev=rev, code_dirty=bool(dirty),
                    stdout_tail=r.stdout[-800:], stderr_tail=r.stderr[-800:])
        if r.returncode != 0:
            self.record("R5", False, error=f"kt ingest exit {r.returncode}", seconds=round(time.time() - t), **info)
            return
        bad, n = [], 0
        rd = (lambda x: gzip.open(x).read() if x.endswith(".gz") else open(x, "rb").read())
        for sub in ("intervals", "links"):
            ref = sorted(os.path.basename(p) for p in glob.glob(str(WORK / sub / "*")))
            new = sorted(os.path.basename(p) for p in glob.glob(str(fresh / sub / "*")))
            bad += [f"{sub}/{x} (extra)" for x in sorted(set(new) - set(ref))]
            for x in ref:
                n += 1
                q = fresh / sub / x
                if not q.exists() or hashlib.sha256(rd(str(WORK / sub / x))).digest() != \
                        hashlib.sha256(rd(str(q))).digest():
                    bad.append(f"{sub}/{x}")
        same_rec = load(fresh / "ingest.json") == rec
        if not same_rec:
            bad.append("ingest.json")
        self.record("R5", not bad, files_compared=n, ingest_json_equal=same_rec, differing_files=bad,
                    seconds=round(time.time() - t), **info)

    def finish(self):
        self.res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        self.res["all_pass"] = all(c["pass"] for c in self.res["checks"].values())
        self.save()
        if not self.keep:
            shutil.rmtree(self.tmp, ignore_errors=True)
        print(f"ALL {'PASS' if self.res['all_pass'] else 'FAIL'}: {self.out_p}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--only", default="R0,R1,R2,R3,R4")
    ap.add_argument("--ingest", action="store_true", help="also R5")
    ap.add_argument("--keep", action="store_true", help="keep the work-dir copy")
    ap.add_argument("--code", default=None, help="R5 only: a killtest/ checkout whose bin/kt runs the ingest")
    a = ap.parse_args()
    h = Harness(a.label, a.keep, a.code)
    steps = [s.strip() for s in a.only.split(",") if s.strip()] + (["R5"] if a.ingest else [])
    for s in steps:
        try:
            getattr(h, s.lower())()
        except SystemExit as e:                                  # a stage's refusal is a failed check, not a crash
            h.record(s, False, error=f"SystemExit: {e}")
        except Exception as e:  # noqa: BLE001
            h.record(s, False, error=f"{type(e).__name__}: {e}")
    h.finish()


if __name__ == "__main__":
    main()
