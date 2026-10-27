#!/bin/bash
# 27 Oct: the masked verdict of the 24 Oct stall deviation ((b), reported only; DAY11.md), after the registered verdict
# (6032600), with every complete-day stall file (author's decision, DAY9.md). Same caps as stall_freeze.sh:
# single-threaded BLAS, 10 GB address-space cap, .venv/bin/python; stall_mask_rerun.py calls every kt stage with
# --config config/confirm.yaml. Writes only results/confirm/work-stall and results/confirm/stalls/compare.json.
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10000000
cd /home/kt/sigphi-experiment/killtest
echo "start $(date -u) head $(git rev-parse --short HEAD) dirty=$(git status --porcelain --untracked-files=no | wc -l)"
env | grep -E '^(OPENBLAS|OMP|MKL)_'; ulimit -v
M='import resource,subprocess,sys,time; t=time.time(); r=subprocess.run(sys.argv[1:]).returncode; print("JOB rc=%d %.0f s maxrss %.0f MB" % (r, time.time()-t, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024), flush=True); sys.exit(r)'
.venv/bin/python -c "$M" .venv/bin/python results/confirm/tools/stall_mask_rerun.py verdict \
  --windows results/confirm/stalls/stalls-d4-8.json results/confirm/stalls/stalls-d8.json \
  results/confirm/stalls/stalls-d9.json results/confirm/stalls/stalls-d10.json || { echo "stall verdict FAILED $(date -u)"; exit 1; }
echo "stall verdict done $(date -u)"
.venv/bin/python results/confirm/tools/stall_mask_rerun.py compare --out results/confirm/stalls/compare.json \
  || { echo "compare FAILED $(date -u)"; exit 2; }
echo "stall verdict job end $(date -u)"
