#!/bin/bash
# 27 Oct: the registered verdict on days 7-10 (DAY10.md step 3). Same caps as freeze.sh: single-threaded BLAS,
# 10 GB address-space cap, .venv/bin/python, kt with --config config/confirm.yaml. Each stage timed with its
# children's peak RSS (as stall_freeze.sh).
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10000000
cd /home/kt/sigphi-experiment/killtest
K=".venv/bin/python bin/kt --config config/confirm.yaml"; W=results/confirm/work
echo "start $(date -u) head $(git rev-parse --short HEAD) dirty=$(git status --porcelain --untracked-files=no | wc -l)"
env | grep -E '^(OPENBLAS|OMP|MKL)_'; ulimit -v
M='import resource,subprocess,sys,time; t=time.time(); r=subprocess.run(sys.argv[1:]).returncode; print("JOB rc=%d %.0f s maxrss %.0f MB" % (r, time.time()-t, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024), flush=True); sys.exit(r)'
.venv/bin/python -c "$M" $K ingest --work $W --raw results/confirm/raw --runner results/confirm/runner \
    --hosts results/confirm/hosts.json --capacity-dir results/confirm --days 2 3 4 5 6 7 8 9 10 || exit 1
echo "ingest done $(date -u)"
.venv/bin/python -c "$M" $K verdict --work $W --days 7 8 9 10 || exit 2
echo "verdict done $(date -u)"
