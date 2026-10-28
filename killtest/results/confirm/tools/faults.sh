#!/bin/bash
# 28 Oct: fault-day analysis and the report (DAY10.md step 9). Same caps as verdict.sh: single-threaded BLAS,
# 10 GB address-space cap (KT_VMEM_KB overrides it for a re-run), .venv/bin/python, kt with --config
# config/confirm.yaml. Each stage timed with its children's peak RSS (as stall_freeze.sh).
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v ${KT_VMEM_KB:-10000000}
cd /home/kt/sigphi-experiment/killtest
K=".venv/bin/python bin/kt --config config/confirm.yaml"; W=results/confirm/work
F=results/confirm/faults/faults.jsonl
echo "start $(date -u) head $(git rev-parse --short HEAD) dirty=$(git status --porcelain --untracked-files=no | wc -l)"
env | grep -E '^(OPENBLAS|OMP|MKL)_'; ulimit -v
M='import resource,subprocess,sys,time; t=time.time(); r=subprocess.run(sys.argv[1:]).returncode; print("JOB rc=%d %.0f s maxrss %.0f MB" % (r, time.time()-t, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024), flush=True); sys.exit(r)'
.venv/bin/python -c "$M" $K ingest --work $W --raw results/confirm/raw --runner results/confirm/runner \
    --hosts results/confirm/hosts.json --capacity-dir results/confirm --days 2 3 4 5 6 7 8 9 10 11 || exit 1
echo "ingest done $(date -u)"
.venv/bin/python -c "$M" $K faults --work $W --faults-log $F || exit 2
echo "faults done $(date -u)"
.venv/bin/python -c "$M" $K attribution --work $W || exit 3
echo "attribution done $(date -u)"
.venv/bin/python -c "$M" $K reports --work $W --raw results/confirm/raw --faults-log $F \
    --captures results/confirm/captures || exit 4
echo "reports done $(date -u)"
.venv/bin/python -c "$M" $K report --work $W --out results/confirm/CONFIRM_REPORT.md || exit 5
echo "report done $(date -u)"
