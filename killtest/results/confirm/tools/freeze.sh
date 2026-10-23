#!/bin/bash
# 23 Oct: the freeze (DAY6.md, Friday's step 5). Single-threaded BLAS, 10 GB address-space cap (author's decision),
# every kt call with --config config/confirm.yaml. Interpreter .venv/bin/python, as the rehearsal and harness.
# Each stage is timed with its children's peak RSS (as in the rehearsal).
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10000000
cd /home/kt/sigphi-experiment/killtest
echo "start $(date -u) head $(git rev-parse --short HEAD) dirty=$(git status --porcelain --untracked-files=no | wc -l)"
env | grep -E '^(OPENBLAS|OMP|MKL)_'; ulimit -v
M='import resource,subprocess,sys,time; t=time.time(); r=subprocess.run(sys.argv[1:]).returncode; print("STAGE rc=%d %.0f s maxrss %.0f MB" % (r, time.time()-t, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024), flush=True); sys.exit(r)'
K=".venv/bin/python bin/kt --config config/confirm.yaml"; W=results/confirm/work
n=0
for st in ingest power choose freeze; do
  n=$((n+1))
  echo "== $st $(date -u +%H:%M:%S)"
  case $st in
    ingest) a="ingest --work $W --raw results/confirm/raw --runner results/confirm/runner --hosts results/confirm/hosts.json --capacity-dir results/confirm --days 2 3 4 5 6";;
    *) a="$st --work $W";;
  esac
  .venv/bin/python -c "$M" $K $a || { echo "$st FAILED $(date -u)"; exit $n; }
  echo "$st done $(date -u)"
done
echo "freeze job end $(date -u)"
