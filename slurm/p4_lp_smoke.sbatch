#!/bin/bash
#SBATCH --job-name=dnf-p4-lp-smoke
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:1
#SBATCH --mem=160G
#SBATCH --time=00:50:00
#SBATCH --requeue
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase IV step 4: smoke test of layer-pipelined KV transfer (SGLang fork branch clarkliucs/feature/disagg-layer-pipeline-pr @ 2c88fb2,
# installed in venvs/sglang-lp; NOT the pinned 0.5.23 stack, no DNF instrumentation patch).  Prefill N0 GPU 0 -> decode N1 GPU 0, Mooncake RDMA.
# Stacks: (a) LP off, (b) LP on (--enable-disagg-layer-pipeline --disagg-layer-group-size 4), each with chunked prefill 8192 (one chunk per 8 k
# prompt) and 2048 (does LP engage with chunked prefill?).  Per stack: 12 x 8 k greedy requests, 32 tokens, one every 5 s (no queueing), plus 6 x 2 k;
# outputs saved for a text-equality check (LP must not change the result); prefill /metrics scraped for kv_transfer_layer_group_chunks_total;
# server time stats give forward and transfer times per request.  Verdict in processed_results via analysis/p4_lp_smoke.py.
SBDIR=$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")
export DNF_RESULTS_DIR=${DNF_RESULTS_DIR:-$(cd "$SBDIR/.." && pwd)/results/della_p4}
source "$SBDIR/common.sh"
cd "$REPO"; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
export DNF_SGLANG_PYTHON=/scratch/gpfs/MPMILANO/sv4318/venvs/sglang-lp/bin/python
SPY=$DNF_SGLANG_PYTHON; SG=serving/sglang; MODEL=$RQ10_MODEL_8B
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${HCA:-$DNF_IB_HCA} PD_PREFILL_NODE=$N0 PD_DECODE_NODE=$N1 PD_PREFILL_GPU=0 PD_DECODE_GPU=0 PD_IB_DEVICE=${HCA:-$DNF_IB_HCA} PD_BACKEND=mooncake PD_MODEL=$MODEL PD_TIME_STATS=1
OUT=$ROOT/raw_results/p4_lp_smoke; mkdir -p "$OUT"
"$SPY" -c "import importlib.metadata as m; print('sglang', m.version('sglang'), 'mooncake', m.version('mooncake-transfer-engine'), 'torch', m.version('torch'))" > "$OUT/versions.txt" 2>&1; git -C /scratch/gpfs/MPMILANO/sv4318/src/sglang-lp log -1 --format='%H %cd' >> "$OUT/versions.txt"; cat "$OUT/versions.txt"
unset PYTHONPATH DNF_KV_SCHED DNF_KV_LOG DNF_KV_CTL
SEQ='[{"name":"L","period_s":5.0,"start_s":1.0,"duration_s":61,"prompt_tokens":[8192],"max_tokens":32,"seed":5},{"name":"M","period_s":5.0,"start_s":3.5,"duration_s":31,"prompt_tokens":[2048],"max_tokens":32,"seed":6}]'
run_stack() {  # run_stack <tag> <chunked_prefill_size> <lp:0|1>
  local tag=$1 cps=$2 lp=$3; local lpargs=""; [ "$lp" = 1 ] && lpargs="--enable-disagg-layer-pipeline --disagg-layer-group-size 4 --disagg-layer-pipeline-min-prefill-len 1024"
  export PD_TAG=p4_lp_$tag PD_EXTRA_ARGS="--mem-fraction-static 0.7 --attention-backend triton --sampling-backend pytorch --chunked-prefill-size $cps $lpargs"
  banner "stack $tag (chunked_prefill $cps, LP=$lp)"; local t1; t1=$(date +%F' '%T)
  local url; url=$(bash $SG/pd_launch_xnode.sh start 2>&1 | tee "$OUT/launch_$tag.out" | tail -1)
  if [[ "$url" != http* ]]; then manifest "lp_launch_$tag" "$N0,$N1" "$t1" 1 "LAUNCH FAILED: $(grep -iE 'error|unrecognized|Traceback' "$ROOT/logs/${PD_TAG}_prefill.log" | tail -2 | tr '\n' ' ' | cut -c1-200)"; bash $SG/pd_launch_xnode.sh stop >/dev/null 2>&1; return 1; fi
  manifest "lp_launch_$tag" "$N0,$N1" "$t1" 0 "cps=$cps lp=$lp"
  "$SPY" $SG/tenant_trace_client.py --url "$url" --tokenizer "$MODEL" --tag warm_$tag --tenants '[{"name":"W","period_s":2,"duration_s":7,"prompt_tokens":[2048,8192],"max_tokens":8,"seed":1}]' --out "$OUT/warm_$tag.csv" 2>&1 | tail -1
  local pip; pip=$(srun --overlap -N1 -n1 -w "$N0" bash -c "ip -4 -o addr show ib0 | awk '{print \$4}' | cut -d/ -f1 | head -1")
  curl -s -m 5 "http://$pip:30000/metrics" | grep -E "layer_group|kv_transfer" | head -8 > "$OUT/metrics_${tag}_before.txt"
  "$SPY" $SG/tenant_trace_client.py --url "$url" --tokenizer "$MODEL" --tag "$tag" --tenants "$SEQ" --out "$OUT/$tag.csv" 2>&1 | tail -2
  # generated texts for the equality check (same greedy prompts through the plain /generate API, non-streaming)
  "$SPY" - "$url" "$OUT/texts_$tag.json" <<'PY'
import sys, json, requests
url, out = sys.argv[1], sys.argv[2]; res = {}
for i, L in enumerate([64, 400, 1500, 3000]):
    prompt = ("The committee reviewed item %d. " % i) * (L // 8)
    r = requests.post(f"{url}/generate", json={"text": prompt, "sampling_params": {"max_new_tokens": 24, "temperature": 0, "ignore_eos": True}}, timeout=120).json()
    res[str(L)] = r.get("text"); print(L, repr(r.get("text", ""))[:60])
json.dump(res, open(out, "w"), indent=1)
PY
  curl -s -m 5 "http://$pip:30000/metrics" | grep -E "layer_group|kv_transfer" | head -12 > "$OUT/metrics_${tag}_after.txt"; cat "$OUT/metrics_${tag}_after.txt" | cut -c1-120
  cp "$ROOT/logs/${PD_TAG}_prefill.log" "$OUT/${tag}_prefill.log"; cp "$ROOT/logs/${PD_TAG}_decode.log" "$OUT/${tag}_decode.log"
  bash $SG/pd_launch_xnode.sh stop 2>&1 | tail -1; for n in "${NODES[@]}"; do on_node "$n" bash -c "pkill -u $USER -f sglang 2>/dev/null; sleep 2" || true; done; sleep 5
}
run_stack lp0_c8192 8192 0 || true
run_stack lp1_c8192 8192 1 || true
run_stack lp1_c2048 2048 1 || true
run_stack lp0_c2048 2048 0 || true
log "lp smoke done"
