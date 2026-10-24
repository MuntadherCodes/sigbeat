"""Load-generator stall windows, from client data only (AMENDMENT_A10, Deviations, 24 October 2026). Reported only.

Inputs: w1's runner steps.jsonl (schedule days, or the fault day's hold steps, seq 9000 + episode) and the
cassandra-stress stdout of each step (<stress>/d<day>-s<seq:03d>.out). Nothing else is read; no collector data.

Rule (option D), per non-idle step with a positive offered_rate:
  rows       every stdout line starting "total," with numeric op/s (field 3), max (field 11, ms) and time (field 12, s).
             The run's closing summary line is also a "total," line and counts as a row. Unparseable lines are skipped.
  interval   a row covers (time of the previous row, its own time]; the first row starts at 0.
  T          the time of the last row.
  edges      a row is considered only if its interval starts at >= 10 s and ends at <= T - 10 s.
  slow       a row with max >= 500 ms. A slow run is a maximal sequence of consecutive slow rows (over all rows,
             edges included).
  flagged    a considered row with op/s < 50% of the step's offered_rate (one fixed rate per step, so this is the
             scheduled rate of every interval), or with max >= 1,000 ms when its slow run is at most 5 rows long.
  wall clock stress time 0 lies between the runner's logged `start` and `end - T` (JVM start-up and shutdown). A
             flagged row's window opens at start + interval start (earliest) and closes at
             (end - T) + interval end + 60 s (latest).
  windows    windows are merged when one opens at or before the previous one closes (over all steps, in time order).

Descriptive count (not part of the rule): events = clusters of considered rows with max >= 800 ms or op/s < 50%,
a new cluster when the gap from the previous one's end is more than 10 s; counted per day, and before and after
22 Oct 16:12:10 UTC (w1's TSC marked unstable), by the latest wall-clock time of the cluster's last row.

(c) With --faults <faults.jsonl>: episodes whose baseline (baseline_start-fault_start) or fault window
(fault_start-fault_end) overlaps a window.

  python3 stall_rule.py --steps steps.jsonl --stress <dir> --days 4 5 6 7 8 --out stalls-d4-8.json [--faults f.jsonl]
"""
import argparse
import datetime as dt
import hashlib
import json
import os

RATE_FRAC, EDGE_S, TAIL_S = 0.5, 10.0, 60.0
SLOW_MS, LAT_MS, RUN_MAX = 500.0, 1000.0, 5
EVENT_MS, EVENT_GAP_S = 800.0, 10.0
TSC_SWITCH = 1792685530.0          # 2026-10-22 16:12:10 UTC, w1 kernel: "Marking clocksource 'tsc' as unstable"


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y-%m-%d %H:%M:%S")


def read_rows(path):
    rows = []
    with open(path, errors="replace") as f:
        for line in f:
            if not line.startswith("total,"):
                continue
            p = [x.strip() for x in line.split(",")]
            try:
                rows.append({"t": float(p[11].replace(",", "")), "ops": float(p[2].replace(",", "")),
                             "max": float(p[10].replace(",", ""))})
            except (ValueError, IndexError):
                pass
    return rows


def step_result(st, path):
    rows = read_rows(path)
    if not rows:
        return {"rows": 0, "flagged": [], "windows": [], "events": []}
    T, rate = rows[-1]["t"], float(st["offered_rate"])
    slow = [r["max"] >= SLOW_MS for r in rows]
    run = [0] * len(rows)
    i = 0
    while i < len(rows):
        j = i
        while j < len(rows) and slow[j]:
            j += 1
        for k in range(i, j):
            run[k] = j - i
        i = max(j, i + 1)
    t0_early, t0_late = float(st["start"]), float(st["end"]) - T
    flagged, events, prev = [], [], 0.0
    for k, r in enumerate(rows):
        a, b = prev, r["t"]
        prev = b
        if a < EDGE_S or b > T - EDGE_S:
            continue
        low = r["ops"] < RATE_FRAC * rate
        lat = r["max"] >= LAT_MS and run[k] <= RUN_MAX
        if low or lat:
            flagged.append({"a": a, "b": b, "ops": r["ops"], "ratio": r["ops"] / rate, "max_ms": r["max"],
                            "slow_run": run[k], "why": "+".join(w for w, x in (("rate", low), ("latency", lat)) if x),
                            "open": t0_early + a, "close": t0_late + b + TAIL_S})
        if low or r["max"] >= EVENT_MS:
            if events and a - events[-1]["b"] <= EVENT_GAP_S:
                e = events[-1]
            else:
                e = {"a": a, "b": b, "max_ms": 0.0, "t": t0_early + a}
                events.append(e)
            e["b"] = b
            e["t_late"] = t0_late + b
            e["max_ms"] = max(e["max_ms"], r["max"])
    return {"rows": len(rows), "T": T, "t0_skew_s": t0_late - t0_early, "flagged": flagged, "events": events}


def merge(spans):
    out = []
    for o, c, tag in sorted(spans):
        if out and o <= out[-1]["close"]:
            out[-1]["close"] = max(out[-1]["close"], c)
            out[-1]["steps"] = sorted(set(out[-1]["steps"]) | {tag})
        else:
            out.append({"open": o, "close": c, "steps": [tag]})
    for w in out:
        w["open_utc"], w["close_utc"], w["length_s"] = iso(w["open"]), iso(w["close"]), w["close"] - w["open"]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--steps", required=True)
    ap.add_argument("--stress", required=True)
    ap.add_argument("--days", type=int, nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--faults", default=None)
    a = ap.parse_args(argv)
    steps, spans, inputs, missing, events = [], [], {}, [], []
    with open(a.steps) as f:
        recs = [json.loads(line) for line in f if line.strip()]
    for st in recs:
        if st.get("day") not in a.days or st.get("idle") or not st.get("offered_rate") or st.get("dry_run"):
            continue
        tag = f"d{st['day']}-s{st['seq']:03d}"
        path = os.path.join(a.stress, tag + ".out")
        if not os.path.exists(path):
            missing.append(tag)
            continue
        with open(path, "rb") as f:
            inputs[tag + ".out"] = hashlib.sha256(f.read()).hexdigest()
        r = step_result(st, path)
        r.update(step=tag, day=st["day"], seq=st["seq"], seg=st.get("seg"), level_pct=st.get("level_pct"),
                 offered_rate=st["offered_rate"], start=st["start"], end=st["end"], p99_ms=st.get("p99_ms"))
        steps.append(r)
        spans += [(x["open"], x["close"], tag) for x in r["flagged"]]
        events += [dict(e, step=tag, day=st["day"]) for e in r["events"]]
    windows = merge(spans)
    per_day = {d: {"steps": sum(1 for s in steps if s["day"] == d),
                   "flagged_steps": sum(1 for s in steps if s["day"] == d and s["flagged"]),
                   "windows": sum(1 for w in windows if any(t.startswith(f"d{d}-") for t in w["steps"])),
                   "events": sum(1 for e in events if e["day"] == d)} for d in a.days}
    res = {"rule": {"rate_frac": RATE_FRAC, "edge_s": EDGE_S, "tail_s": TAIL_S, "slow_ms": SLOW_MS, "latency_ms": LAT_MS,
                    "run_max": RUN_MAX, "event_ms": EVENT_MS, "event_gap_s": EVENT_GAP_S},
           "days": a.days, "steps_file_sha256": hashlib.sha256(open(a.steps, "rb").read()).hexdigest(),
           "last_step": max(((s["day"], s["seq"]) for s in steps), default=None),
           "missing_outputs": missing, "per_day": per_day,
           "events_before_after_tsc_switch": [sum(1 for e in events if e["t_late"] < TSC_SWITCH),
                                              sum(1 for e in events if e["t_late"] >= TSC_SWITCH)],
           "windows": windows,
           "flagged_steps": [{k: s[k] for k in ("step", "seg", "level_pct", "offered_rate", "p99_ms", "t0_skew_s",
                                                "flagged")} for s in steps if s["flagged"]],
           "events": [{"step": e["step"], "utc": iso(e["t"]), "rows_s": e["b"] - e["a"], "max_ms": e["max_ms"]}
                      for e in events],
           "inputs_sha256": inputs}
    if a.faults:
        eps = []
        with open(a.faults) as f:
            for line in f:
                e = json.loads(line)
                if e.get("event") != "episode":
                    continue
                hit = {}
                for name, o, c in (("baseline", e.get("baseline_start"), e.get("fault_start")),
                                   ("fault", e.get("fault_start"), e.get("fault_end"))):
                    if o is None or c is None:
                        continue
                    ws = [w for w in windows if w["open"] < c and w["close"] > o]
                    if ws:
                        hit[name] = [f"{w['open_utc']} - {w['close_utc']}" for w in ws]
                if hit:
                    eps.append({"n": e["n"], "fault": e["fault"], "level_pct": e["level_pct"], "node": e["node"], **hit})
        res["episodes_overlapping"] = eps
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)
    print(f"steps {len(steps)} (last {res['last_step']}), missing outputs {len(missing)}, windows {len(windows)}")
    for d, v in per_day.items():
        print(f"day {d}: {v}")
    print("events before/after the TSC switch:", res["events_before_after_tsc_switch"])
    for w in windows:
        print(f"  {w['open_utc']} - {w['close_utc']} ({w['length_s']:.0f} s) {', '.join(w['steps'])}")
    if a.faults:
        print("episodes overlapping a window:", res["episodes_overlapping"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
