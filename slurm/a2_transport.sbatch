#!/bin/bash
#SBATCH --job-name=dnf-a2-transport
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
# one GPU per node is enough for the transport checks and schedules sooner on the busy queue (2026-11-24 evening)
#SBATCH --gres=gpu:1
#SBATCH --mem=64G
#SBATCH --time=00:40:00
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase A, second pass (after job 18306577): the two steps that failed or were inconclusive there.
#   - ucx_perftest host and GPU memory between the nodes (ucx_perf.sh had a set -u bug)
#   - NCCL across nodes with GPUDirect forced (NCCL_NET_GDR_LEVEL=SYS): on della-l09g5/6 the GPUs are on NUMA node 1 and
#     the NIC on NUMA node 0, so NCCL's default GDR distance (PXB) chose host staging (5.5 GB/s, "GDR 0").
# Also records the topology of whichever nodes this job lands on.
source "$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")/common.sh"
cd "$REPO"; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
export DNF_PYTHON
for n in "${NODES[@]}"; do [ -d "environment/della/$n" ] || step topology "$n" bash scripts/discover_topology.sh "environment/della/$n"; done
on_node "$N0" nvidia-smi topo -m | head -6
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${HCA:-$DNF_IB_HCA}; export UCX_NET_DEVICES=${DNF_IB_HCA}:1
mkdir -p "$ROOT/raw_results/a3_ucx" "$ROOT/raw_results/a5_nccl_xnode"
banner "ucx_perftest host memory"; t0=$(date +%F' '%T); bash benchmarks/rdma/ucx_perf.sh "$N1" "$N0" "$ROOT/raw_results/a3_ucx/ucx" host; manifest ucx_host "$N0,$N1" "$t0" $? "ucx_perf.sh host"
banner "ucx_perftest cuda memory (GPUDirect?)"; t0=$(date +%F' '%T); bash benchmarks/rdma/ucx_perf.sh "$N1" "$N0" "$ROOT/raw_results/a3_ucx/ucx" cuda "1048576,16777216,67108864,268435456,1073741824"; manifest ucx_cuda "$N0,$N1" "$t0" $? "ucx_perf.sh cuda"
grep -hE 'rendezvous|zero-copy|copy-in|copy-out|cuda_copy|gdr_copy|rc_mlx5|rc_verbs|tcp/' "$ROOT"/raw_results/a3_ucx/ucx_putbw_*_cuda.log 2>/dev/null | sed 's/^ *//' | sort | uniq -c | sort -rn | head -20 | tee "$ROOT/raw_results/a3_ucx/ucx_cuda_protocols.txt"
for gdr in on; do
  banner "NCCL cross-node gdr=$gdr (GPU 0 of the allocation)"; t0=$(date +%F' '%T)
  srun --nodes=2 --ntasks=2 --ntasks-per-node=1 --export=ALL,MASTER_ADDR=$N0,MASTER_PORT=29519,CUDA_VISIBLE_DEVICES=0 "$DNF_PYTHON" benchmarks/xnode/nccl_xnode_check.py --out "$ROOT/raw_results/a5_nccl_xnode/xnode_gdr_${gdr}_${JOB}" --rounds 10 --gdr $gdr
  manifest nccl_xnode_$gdr "$N0,$N1" "$t0" $? "nccl_xnode_check.py --gdr $gdr"
  if [ "${SLURM_GPUS_ON_NODE:-1}" -ge 2 ]; then   # 2nd GPU of the allocation, in case its NUMA placement relative to the NIC differs
    banner "NCCL cross-node gdr=$gdr (GPU 1 of the allocation)"; t0=$(date +%F' '%T)
    srun --nodes=2 --ntasks=2 --ntasks-per-node=1 --export=ALL,MASTER_ADDR=$N0,MASTER_PORT=29521,CUDA_VISIBLE_DEVICES=1 "$DNF_PYTHON" benchmarks/xnode/nccl_xnode_check.py --out "$ROOT/raw_results/a5_nccl_xnode/xnode_gdr_${gdr}_gpu1_${JOB}" --rounds 10 --gdr $gdr
    manifest nccl_xnode_${gdr}_gpu1 "$N0,$N1" "$t0" $? "nccl_xnode_check.py --gdr $gdr (GPU1)"
  fi
done
grep -h '"nccl_transports_seen"\|Connected all rings' "$ROOT"/raw_results/a5_nccl_xnode/*_${JOB}_meta.rank0.json | head
log "a2_transport done"
