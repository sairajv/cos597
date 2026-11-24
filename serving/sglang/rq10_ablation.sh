#!/bin/bash
# RQ10 ablation (runs ON the node after rq10_run.sh): what in a "competing process" inflates TTFT?
set -u
REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}; source "$REPO/scripts/dnf_env.sh"; dnf_guard_write
SG=$REPO/serving/sglang; SPY=${DNF_SGLANG_PYTHON:?set DNF_SGLANG_PYTHON (python of the SGLang venv)}
OUT=$ROOT/raw_results/rq10; mkdir -p $OUT; cd $ROOT
export RQ10_BACKEND=${RQ10_BACKEND:-nixl}; export RQ10_UCX_TLS=${RQ10_UCX_TLS:-cuda_copy,cuda_ipc,tcp,sm,self}
export RQ10_EXTRA_ARGS="${RQ10_EXTRA_ARGS:---mem-fraction-static 0.55 --attention-backend triton --sampling-backend pytorch}"
export PATH=$(dirname "$SPY"):$PATH
LENGTHS=${LENGTHS:-512,2048,8192,30000}; N=${N:-6}
echo "=== RQ10 ablation start $(date +%H:%M:%S) ==="
bash $SG/rq10_launch_pd.sh start 2>&1 | tail -5 || { echo "LAUNCH FAILED"; bash $SG/rq10_launch_pd.sh stop; exit 1; }
URL=http://127.0.0.1:${RQ10_LB_PORT:-8000}
$SPY $SG/rq10_client.py --url $URL --tag smoke2 --lengths 512 --n 2 --warmup 1 --out $OUT/smoke2.csv 2>&1 | tail -2
run_cond () {  # $1 = tag, $2 = background command (or "")
  tag=$1; cmd=$2; bpid=""
  echo "--- condition $tag $(date +%H:%M:%S)  gpu-apps-before: $(nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | tr '\n' ';')"
  if [ -n "$cmd" ]; then eval "$cmd" > $OUT/bg_${tag}.log 2>&1 & bpid=$!; sleep 12; fi
  $SPY $SG/rq10_client.py --url $URL --tag $tag --lengths $LENGTHS --n $N --warmup 1 --out $OUT/${tag}.csv 2>&1 | tail -3
  if [ -n "$bpid" ]; then kill $bpid 2>/dev/null; bash $SG/kill_bg.sh; fi
}
B01='{"_duration_s": 900, "_label": "bg 0->1 push", "B": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 4294967296, "chunk": 0, "streams": 1}}'
B10='{"_duration_s": 900, "_label": "bg 1->0 push", "B": {"kind": "comm", "pattern": "continuous", "src": 1, "dst": 0, "bytes": 4294967296, "chunk": 0, "streams": 1}}'
B01PULL='{"_duration_s": 900, "_label": "bg 0->1 pull", "B": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 4294967296, "chunk": 0, "streams": 1, "exec_side": "dst"}}'
B01CHUNK='{"_duration_s": 900, "_label": "bg 0->1 push 64MB chunks", "B": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 4294967296, "chunk": 67108864, "streams": 1}}'
echo "$B01" > $OUT/bg_comp1b.json; echo "$B10" > $OUT/bg_comp1_reverse.json; echo "$B01PULL" > $OUT/bg_comp1_pull.json; echo "$B01CHUNK" > $OUT/bg_comp1_chunk64.json
run_cond abl_nocomp ""
run_cond abl_ctx_only "$PY $SG/hold_ctx.py 900"
run_cond abl_cpu_spin "$PY $SG/cpu_spin.py 900"
run_cond abl_comp1_reverse "$PY $REPO/benchmarks/common/tenants.py --config $OUT/bg_comp1_reverse.json --out $OUT/bg_comp1_reverse"
run_cond abl_comp1_pull "$PY $REPO/benchmarks/common/tenants.py --config $OUT/bg_comp1_pull.json --out $OUT/bg_comp1_pull"
run_cond abl_comp1_chunk64 "$PY $REPO/benchmarks/common/tenants.py --config $OUT/bg_comp1_chunk64.json --out $OUT/bg_comp1_chunk64"
run_cond abl_comp1b "$PY $REPO/benchmarks/common/tenants.py --config $OUT/bg_comp1b.json --out $OUT/bg_comp1b"
B4='{"_duration_s": 900, "_label": "bg 4 proc x 4 str", "B0": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 1073741824, "chunk": 0, "streams": 4}, "B1": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 1073741824, "chunk": 0, "streams": 4}, "B2": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 1073741824, "chunk": 0, "streams": 4}, "B3": {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": 1073741824, "chunk": 0, "streams": 4}}'
echo "$B4" > $OUT/bg_comp4b.json
run_cond abl_comp4b "$PY $REPO/benchmarks/common/tenants.py --config $OUT/bg_comp4b.json --out $OUT/bg_comp4b"
run_cond abl_nocomp2 ""
bash $SG/rq10_launch_pd.sh stop 2>&1 | tail -2
echo "=== RQ10 ablation done $(date +%H:%M:%S) ==="
