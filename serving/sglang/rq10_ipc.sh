#!/bin/bash
# RQ10 forced-cuda_ipc attempt: same stack with tcp removed from UCX_TLS (FAILED on Adroit: NIXL endpoint creation needs tcp/rc).
set -u
REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}; source "$REPO/scripts/dnf_env.sh"; dnf_guard_write
SG=$REPO/serving/sglang; SPY=${DNF_SGLANG_PYTHON:?set DNF_SGLANG_PYTHON (python of the SGLang venv)}
OUT=$ROOT/raw_results/rq10; mkdir -p $OUT; cd $ROOT
export RQ10_BACKEND=${RQ10_BACKEND:-nixl}; export RQ10_UCX_TLS=${RQ10_UCX_TLS:-cuda_copy,cuda_ipc,sm,self}
export RQ10_EXTRA_ARGS="${RQ10_EXTRA_ARGS:---mem-fraction-static 0.55 --attention-backend triton --sampling-backend pytorch}"
export UCX_PROTO_INFO=y UCX_PROTO_ENABLE=y
export PATH=$(dirname "$SPY"):$PATH
LENGTHS=${LENGTHS:-512,2048,8192,30000}; N=${N:-6}
echo "=== RQ10 cuda-ipc-forced start $(date +%H:%M:%S) ==="
bash $SG/rq10_launch_pd.sh start 2>&1 | tail -5
URL=http://127.0.0.1:${RQ10_LB_PORT:-8000}
$SPY $SG/rq10_client.py --url $URL --tag smoke_ipc --lengths 512 --n 2 --warmup 1 --out $OUT/smoke_ipc.csv 2>&1 | tail -2
NOK=$(grep -c ",200," $OUT/smoke_ipc.csv 2>/dev/null || echo 0)
if [ "$NOK" -lt 1 ]; then echo "SMOKE FAILED (no HTTP 200)"; tail -30 logs/rq10_prefill.log; bash $SG/rq10_launch_pd.sh stop; exit 1; fi
run_cond () {
  tag=$1; cmd=$2; bpid=""
  echo "--- condition $tag $(date +%H:%M:%S)  gpu-apps-before: $(nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | tr '\n' ';')"
  if [ -n "$cmd" ]; then eval "$cmd" > $OUT/bg_${tag}.log 2>&1 & bpid=$!; sleep 12; fi
  $SPY $SG/rq10_client.py --url $URL --tag $tag --lengths $LENGTHS --n $N --warmup 1 --out $OUT/${tag}.csv 2>&1 | tail -3
  if [ -n "$bpid" ]; then kill $bpid 2>/dev/null; bash $SG/kill_bg.sh; fi
}
run_cond ipc_nocomp ""
run_cond ipc_comp1 "$PY $REPO/benchmarks/common/tenants.py --config $OUT/bg_comp1b.json --out $OUT/bg_ipc_comp1"
run_cond ipc_comp4 "$PY $REPO/benchmarks/common/tenants.py --config $OUT/bg_comp4b.json --out $OUT/bg_ipc_comp4"
run_cond ipc_nocomp2 ""
bash $SG/rq10_launch_pd.sh stop 2>&1 | tail -2
echo "=== RQ10 cuda-ipc-forced done $(date +%H:%M:%S) ==="
