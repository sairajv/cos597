#!/bin/bash
#SBATCH --job-name=dnf-d-sglang-check
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:2
#SBATCH --mem=128G
#SBATCH --time=00:59:00
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase D1 / A5 for the serving stack: SGLang prefill on node 0, decode on node 1, for each transfer backend in
# DNF_PD_BACKENDS (default "mooncake nixl"): launch, verify the transport the engine really uses (Mooncake log lines,
# UCX protocol tables), run a short latency probe with the small model (and the 8B model if DNF_PD_8B=1), stop.
# Produces results/della/raw_results/pd_check/<backend>_*.csv and logs/pdchk_<backend>_{prefill,decode,lb}.log.
source "$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")/common.sh"
cd "$REPO"; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
export DNF_PYTHON DNF_SGLANG_PYTHON
for n in "${NODES[@]}"; do [ -d "environment/della/$n" ] || step topology "$n" bash scripts/discover_topology.sh "environment/della/$n"; done
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${DNF_IB_HCA_OVERRIDE:-${HCA:-$DNF_IB_HCA}}
OUT=$ROOT/raw_results/pd_check; mkdir -p "$OUT"
export PD_PREFILL_NODE=$N0 PD_DECODE_NODE=$N1 PD_PREFILL_GPU=0 PD_DECODE_GPU=0 PD_IB_DEVICE=$DNF_IB_HCA
export PD_EXTRA_ARGS=${PD_EXTRA_ARGS:---mem-fraction-static 0.6 --attention-backend triton --sampling-backend pytorch}
SG=serving/sglang; SPY=$DNF_SGLANG_PYTHON
probe() {  # probe <tag> <model> <lengths> <n>
  local tag=$1 model=$2 lengths=$3 n=$4
  "$SPY" $SG/rq10_client.py --url "$LB_URL" --tokenizer "$model" --tag "$tag" --lengths "$lengths" --n "$n" --warmup 1 --out "$OUT/$tag.csv" \
     --metrics-urls "http://$N0:30000,http://$N1:30001" 2>&1 | tail -8
}
for be in ${DNF_PD_BACKENDS:-mooncake nixl}; do
  for mdl in small ${DNF_PD_8B:+8b}; do
    model=$RQ10_MODEL; [ "$mdl" = 8b ] && model=$RQ10_MODEL_8B
    tag=${be}_${mdl}; export PD_TAG=pdchk_$tag PD_BACKEND=$be PD_UCX_PROTO_INFO=1
    banner "SGLang $be $mdl: prefill $N0 -> decode $N1"
    t0=$(date +%F' '%T)
    if LB_URL=$(PD_MODEL=$model bash $SG/pd_launch_xnode.sh start 2>&1 | tee "$OUT/${tag}_launch.out" | tail -1) && [[ "$LB_URL" == http* ]]; then
      manifest "pd_launch_$tag" "$N0,$N1" "$t0" 0 "backend=$be model=$mdl"
      probe "$tag" "$model" "512,2048,8192" 4
      # transport evidence from the server logs
      { echo "== mooncake/transport lines (prefill)"; grep -iE "rdma|transport|protocol|mlx5|ib_device|register|tcp|GDR|nvidia_peermem|dmabuf" "$ROOT/logs/${PD_TAG}_prefill.log" | grep -viE "server_args|warning: .*deprecat" | sort | uniq -c | sort -rn | head -25;
        echo "== (decode)"; grep -iE "rdma|transport|protocol|mlx5|ib_device|register|tcp|GDR" "$ROOT/logs/${PD_TAG}_decode.log" | grep -viE "server_args" | sort | uniq -c | sort -rn | head -25;
        echo "== UCX protocol tables (prefill, if nixl)"; grep -E "rc_mlx5|rc_verbs|cuda_copy|gdr_copy|cuda_ipc|tcp/|rendezvous|zero-copy|copy-in|copy-out" "$ROOT/logs/${PD_TAG}_prefill.log" | sed 's/^ *//' | sort | uniq -c | sort -rn | head -20;
        echo "== ReqTimeStats lines (decode: transfer_duration)"; grep -h "ReqTimeStats" "$ROOT/logs/${PD_TAG}_decode.log" | tail -5; grep -h "ReqTimeStats" "$ROOT/logs/${PD_TAG}_prefill.log" | tail -3; } > "$OUT/${tag}_transport_evidence.txt" 2>&1
      cat "$OUT/${tag}_transport_evidence.txt" | head -60
    else
      manifest "pd_launch_$tag" "$N0,$N1" "$t0" 1 "backend=$be model=$mdl LAUNCH FAILED"; log "launch failed for $tag"
    fi
    bash $SG/pd_launch_xnode.sh stop 2>&1 | tail -4
    cp "$ROOT/logs/${PD_TAG}"_*.log "$OUT/" 2>/dev/null
  done
done
log "d_sglang_check done"
