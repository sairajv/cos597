#!/bin/bash
# Which UCX transport/protocol does NIXL pick for the KV transfer?  Start the stack with UCX protocol info, send 2 requests, stop.
set -u
REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}; source "$REPO/scripts/dnf_env.sh"; dnf_guard_write
SG=$REPO/serving/sglang; SPY=${DNF_SGLANG_PYTHON:?set DNF_SGLANG_PYTHON (python of the SGLang venv)}; cd $ROOT
export RQ10_BACKEND=nixl RQ10_UCX_TLS=cuda_copy,cuda_ipc,tcp,sm,self
export RQ10_EXTRA_ARGS="--mem-fraction-static 0.55 --attention-backend triton --sampling-backend pytorch"
export PATH=$(dirname "$SPY"):$PATH
export UCX_PROTO_INFO=y UCX_PROTO_ENABLE=y
echo "=== UCX check start $(date +%H:%M:%S) ==="
bash $SG/rq10_launch_pd.sh start 2>&1 | tail -3
$SPY $SG/rq10_client.py --url http://127.0.0.1:${RQ10_LB_PORT:-8000} --tag ucxcheck --lengths 512,8192 --n 1 --warmup 1 --out raw_results/rq10/ucxcheck.csv 2>&1 | tail -2
sleep 2; bash $SG/rq10_launch_pd.sh stop 2>&1 | tail -1
mkdir -p raw_results/rq10/logs_ucxcheck; cp logs/rq10_prefill.log logs/rq10_decode.log raw_results/rq10/logs_ucxcheck/
echo "=== proto lines (prefill) ==="; grep -E "cuda_ipc|cuda_copy|rc_mlx5|tcp/|sm/|self/|copy_in|rndv|zcopy|bcopy" logs/rq10_prefill.log | sort | uniq -c | sort -rn | head -15
echo "=== proto lines (decode) ==="; grep -E "cuda_ipc|cuda_copy|rc_mlx5|tcp/|sm/|self/|copy_in|rndv|zcopy|bcopy" logs/rq10_decode.log | sort | uniq -c | sort -rn | head -15
echo "=== UCX check done $(date +%H:%M:%S) ==="
