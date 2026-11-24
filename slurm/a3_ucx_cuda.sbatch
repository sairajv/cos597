#!/bin/bash
#SBATCH --job-name=dnf-a3-ucx-cuda
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=4
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --time=00:15:00
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase A4 with UCX: GPU-memory tag_bw/tag_lat between two nodes (UCX_PROTO_INFO shows whether rc_mlx5 reads the GPU
# buffer directly = GPUDirect RDMA, or stages through cuda_copy).  Also host tag_bw for a like-for-like comparison.
source "$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")/common.sh"
cd "$REPO"; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
for n in "${NODES[@]}"; do [ -d "environment/della/$n" ] || step topology "$n" bash scripts/discover_topology.sh "environment/della/$n"; done
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${HCA:-$DNF_IB_HCA}; export UCX_NET_DEVICES=${DNF_IB_HCA}:1
mkdir -p "$ROOT/raw_results/a3_ucx"
banner "ucx tag_bw cuda memory"; t0=$(date +%F' '%T); bash benchmarks/rdma/ucx_perf.sh "$N1" "$N0" "$ROOT/raw_results/a3_ucx/ucx" cuda "65536,1048576,16777216,67108864,268435456,1073741824"; manifest ucx_cuda "$N0,$N1" "$t0" $? "ucx_perf.sh cuda (tag)"
grep -hE 'rendezvous|zero-copy|copy-in|copy-out|cuda_copy|gdr_copy|rc_mlx5|rc_verbs|tcp/' "$ROOT"/raw_results/a3_ucx/ucx_bw_*_cuda.log 2>/dev/null | sed 's/^ *//' | sort | uniq -c | sort -rn | head -20 | tee "$ROOT/raw_results/a3_ucx/ucx_cuda_protocols.txt"
banner "ucx tag_bw host memory (same test, for comparison)"; t0=$(date +%F' '%T); MEM=host; export DNF_UCX_FORCE_TAG=1
bash -c 'sed -e "s/^BWTEST=ucp_put_bw; LATTEST=ucp_put_lat/BWTEST=tag_bw; LATTEST=tag_lat/" benchmarks/rdma/ucx_perf.sh' > "$TMPDIR/ucx_perf_tag.sh"
bash "$TMPDIR/ucx_perf_tag.sh" "$N1" "$N0" "$ROOT/raw_results/a3_ucx/ucxtag" host "65536,1048576,16777216,67108864,268435456,1073741824"; manifest ucx_host_tag "$N0,$N1" "$t0" $? "ucx_perf.sh host (tag)"
log "a3_ucx_cuda done"
