#!/usr/bin/env python3
"""A CPU throttle for one process by a stop/continue duty cycle (SPEC.md 7.4 check 4, in place of cpu.max where the
cgroup filesystem is read-only, as in this container): every `period_ms` the process runs for duty × period and is
SIGSTOPped for the rest — what cpu.max does with its 100-ms period and quota, applied by signals instead of the
scheduler. Ends with SIGCONT, also on Ctrl-C.

    throttle.py PID DUTY PERIOD_MS SECONDS      e.g. throttle.py 12345 0.2 100 1800
"""
import os
import signal
import sys
import time


def main() -> int:
    pid, duty, period_ms, seconds = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
    run_s, stop_s = duty * period_ms / 1000.0, (1.0 - duty) * period_ms / 1000.0
    end = time.time() + seconds
    cycles = 0
    try:
        while time.time() < end:
            os.kill(pid, signal.SIGCONT)
            time.sleep(run_s)
            os.kill(pid, signal.SIGSTOP)
            time.sleep(stop_s)
            cycles += 1
    except ProcessLookupError:
        print("process gone", file=sys.stderr)
        return 1
    finally:
        try:
            os.kill(pid, signal.SIGCONT)
        except ProcessLookupError:
            pass
    print(f"throttled pid {pid} for {seconds:.0f} s at duty {duty} period {period_ms} ms: {cycles} cycles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
