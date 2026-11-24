#!/bin/bash
# RQ10 driver — runs ON the node (srun --overlap). Launches the SGLang 1P1D stack (prefill GPU0, decode GPU1, NIXL/UCX),
# then probes TTFT/ITL at several prompt lengths under: no competing communication; one competing context (4 GB flows
# GPU0->GPU1, same direction as the KV transfer); four competing processes x 4 streams.  Stops the stack at the end.
set -u
REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}; source "$REPO/scripts/dnf_env.sh"; dnf_guard_write
SG=$REPO/serving/sglang; SPY=${DNF_SGLANG_PYTHON:?set DNF_SGLANG_PYTHON (python of the SGLang venv)}
OUT=$ROOT/raw_results/rq10; mkdir -p $OUT; cd $ROOT
export RQ10_BACKEND=${RQ10_BACKEND:-nixl}
export RQ10_UCX_TLS=${RQ10_UCX_TLS:-cuda_copy,cuda_ipc,tcp,sm,self}
export RQ10_EXTRA_ARGS="${RQ10_EXTRA_ARGS:---mem-fraction-static 0.55 --attention-backend triton --sampling-backend pytorch}"
export PATH=$(dirname "$SPY"):$PATH   # ninja for any JIT (flashinfer) that still runs
LENGTHS=${LENGTHS:-512,2048,4096,8192,16384,30000}; N=${N:-6}
echo "=== RQ10 start $(date +%H:%M:%S) backend=$RQ10_BACKEND ==="
bash $SG/rq10_launch_pd.sh start 2>&1 | tail -30 || { echo "LAUNCH FAILED"; bash $SG/rq10_launch_pd.sh stop; exit 1; }
URL=http://127.0.0.1:${RQ10_LB_PORT:-8000}
bash $SG/rq10_launch_pd.sh status 2>&1 | tail -8
# smoke
$SPY $SG/rq10_client.py --url $URL --tag smoke --lengths 512 --n 2 --warmup 1 --out $OUT/smoke.csv 2>&1 | tail -5
NOK=$(grep -c ",200," $OUT/smoke.csv 2>/dev/null || echo 0)
if [ "$NOK" -lt 1 ]; then echo "SMOKE FAILED (no HTTP 200)"; tail -30 logs/rq10_prefill.log; bash $SG/rq10_launch_pd.sh stop; exit 1; fi
run_cond () {  # $1 = tag, $2 = background config json (or "")
  tag=$1; cfg=$2; bpid=""
  if [ -n "$cfg" ]; then
    echo "$cfg" > $OUT/bg_${tag}.json
    $PY $REPO/benchmarks/common/tenants.py --config $OUT/bg_${tag}.json --out $OUT/bg_${tag} > $OUT/bg_${tag}.log 2>&1 &
    bpid=$!; sleep 12   # let the background tenants initialise and reach steady state
  fi
  echo "--- condition $tag $(date +%H:%M:%S)  gpu-apps-before: $(nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | tr '\n' ';')"
  $SPY $SG/rq10_client.py --url $URL --tag $tag --lengths $LENGTHS --n $N --warmup 1 --out $OUT/${tag}.csv 2>&1 | tail -12
  if [ -n "$bpid" ]; then kill $bpid 2>/dev/null; bash $SG/kill_bg.sh; fi
}
GB=4294967296; GB1=1073741824
B1='{"_duration_s": 900, "_label": "rq10 bg 1 context", "B": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 4294967296, "chunk": 0, "streams": 1}}'
B4='{"_duration_s": 900, "_label": "rq10 bg 4 proc x 4 str", "B0": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 1073741824, "chunk": 0, "streams": 4}, "B1": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 1073741824, "chunk": 0, "streams": 4}, "B2": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 1073741824, "chunk": 0, "streams": 4}, "B3": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 1073741824, "chunk": 0, "streams": 4}}'
run_cond nocomp ""
run_cond comp1 "$B1"
run_cond comp4 "$B4"
run_cond nocomp2 ""          # repeat baseline after the competing runs (drift / warm state check)
cp logs/rq10_*.log $OUT/ 2>/dev/null
bash $SG/rq10_launch_pd.sh stop 2>&1 | tail -3
echo "=== RQ10 done $(date +%H:%M:%S) ==="
