#!/bin/bash
#SBATCH --job-name=dnf-a-validate
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --gres=gpu:2
#SBATCH --mem=64G
#SBATCH --time=00:59:00
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase A (RESEARCH_PLAN.md A1-A6, EXPERIMENT_STATUS.md B0): hardware and transport validation on two A100-80GB nodes.
#   1. topology record of both nodes (scripts/discover_topology.sh)                         -> environment/della/<node>/
#   2. host-memory RDMA bandwidth and latency between the nodes (ucx_perftest)               -> results/della/raw_results/a3_ucx/
#   3. GPU-memory transfers between the nodes with UCX: is GPUDirect RDMA selected?           -> same directory, *_cuda.*
#   4. NCCL across the nodes: transport line (GDRDMA or host staging) and bandwidth vs size    -> results/della/raw_results/a5_nccl_xnode/
#   5. smoke test of the organised two-tenant runner on the same-node GPU pair (B0)           -> results/della/raw_results/smoke_*
#   6. RQ1 uncontended baseline on the same-node pair (A6, part 1)                            -> results/della/raw_results/rq1_baseline.csv
# Every step is recorded in results/della/processed_results/slurm_manifest.csv with its exit code; a failing step does not stop the job.
source "$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")/common.sh"
cd "$REPO"; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
export DNF_PYTHON

# ---- 1. topology (both nodes)
for n in "${NODES[@]}"; do step topology "$n" bash scripts/discover_topology.sh "environment/della/$n"; done
# the first node's record also tells us the RDMA device name to use below
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/ibv_devices.txt" "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${HCA:-$DNF_IB_HCA}; log "RDMA device on $N0: $DNF_IB_HCA (all: $(grep -h -oE 'mlx5_[0-9]+' environment/della/$N0/rdma-link.txt 2>/dev/null | sort -u | tr '\n' ' '))"
export UCX_NET_DEVICES=${DNF_IB_HCA}:1

# ---- 2+3. UCX host and cuda memory between the nodes
mkdir -p "$ROOT/raw_results/a3_ucx"
banner "ucx_perftest host memory $N0 <- $N1"
t0=$(date +%F' '%T); bash benchmarks/rdma/ucx_perf.sh "$N1" "$N0" "$ROOT/raw_results/a3_ucx/ucx" host; manifest ucx_host "$N0,$N1" "$t0" $? "benchmarks/rdma/ucx_perf.sh host"
banner "ucx_perftest cuda memory $N0 <- $N1 (GPUDirect check)"
t0=$(date +%F' '%T); bash benchmarks/rdma/ucx_perf.sh "$N1" "$N0" "$ROOT/raw_results/a3_ucx/ucx" cuda "1048576,16777216,67108864,268435456,1073741824"; manifest ucx_cuda "$N0,$N1" "$t0" $? "benchmarks/rdma/ucx_perf.sh cuda"
grep -hE 'rendezvous|zero-copy|copy-in|copy-out|cuda_copy|rc_mlx5|rc_verbs|tcp/' "$ROOT"/raw_results/a3_ucx/ucx_putbw_*_cuda.log 2>/dev/null | sed 's/^ *//' | sort | uniq -c | sort -rn | head -20 | tee "$ROOT/raw_results/a3_ucx/ucx_cuda_protocols.txt"

# ---- 4. NCCL across nodes (one GPU per node): default GDR level, then forced host staging for comparison
mkdir -p "$ROOT/raw_results/a5_nccl_xnode"
for gdr in auto off; do
  banner "NCCL cross-node check gdr=$gdr"
  t0=$(date +%F' '%T)
  srun --nodes=2 --ntasks=2 --ntasks-per-node=1 --export=ALL,MASTER_ADDR=$N0,MASTER_PORT=29517,CUDA_VISIBLE_DEVICES=0 \
     "$DNF_PYTHON" benchmarks/xnode/nccl_xnode_check.py --out "$ROOT/raw_results/a5_nccl_xnode/xnode_gdr_$gdr" --rounds 10 --gdr $gdr
  manifest nccl_xnode_$gdr "$N0,$N1" "$t0" $? "benchmarks/xnode/nccl_xnode_check.py --gdr $gdr"
done
grep -h '"nccl_transports_seen"' -A3 "$ROOT"/raw_results/a5_nccl_xnode/*_meta.rank0.json | head

# ---- 5. smoke test of tenants.py on the same-node pair of node 0 (B0)
step smoke "$N0" "$DNF_PYTHON" benchmarks/common/tenants.py --config configs/smoke_cfg.json --out "$ROOT/raw_results/smoke"
# ---- 6. RQ1 baseline on the same-node pair of node 0
step rq1_baseline "$N0" bash -c "$DNF_PYTHON benchmarks/cuda_p2p/rq1_baseline.py --rounds 40 2>&1 | tee $ROOT/logs/rq1_baseline.log | tail -45"
on_node "$N0" nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | sed 's/^/stray GPU app on node0: /'
log "a_validate done"
