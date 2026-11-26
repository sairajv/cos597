#!/bin/bash
#SBATCH --job-name=dnf-p3-xnode
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:2
#SBATCH --mem=128G
#SBATCH --time=00:50:00
#SBATCH --requeue
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase III (2026-11-25): two-node harness jobs for the burst-duration boundary (blocks b14v, b14, b14x) with the sender-driven burst
# generator; results in results/della_p3 (DNF_RESULTS_DIR).  Derived from b_xnode.sbatch:
# Phase B (RESEARCH_PLAN.md B1-B6): cross-node contention with the NCCL-based tenant harness, victim and competitor on
# SEPARATE GPUs of each node (GPU 0 and GPU 1) sharing the node's NIC and PCIe root.  Blocks are selectable with
# DNF_XNODE_ONLY=b1,b2,...; DNF_XNODE_LINK_GBPS must be the uncontended cross-node GB/s measured in Phase A (used for
# the paced fair-share baselines).  Resumable: finished runs are skipped.
SBDIR=$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")
export DNF_RESULTS_DIR=${DNF_RESULTS_DIR:-$(cd "$SBDIR/.." && pwd)/results/della_p3}
source "$SBDIR/common.sh"
cd "$REPO"; cancel_twins; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
{ echo; for n in "${NODES[@]}"; do echo "chrony $n: $(on_node "$n" chronyc tracking 2>&1 | grep -E 'System time|Last offset|RMS offset|Stratum' | tr '\n' ';')"; done; } >> "$ENVF"
# Non-exclusive allocations (2026-11-25): if another job of mine is already running on one of these nodes (its NCCL neighbour
# would share the NIC with this job's measurements), exclude these nodes and requeue instead of measuring a contaminated run.
MINE=$(squeue -h -u "$USER" -t RUNNING -w "$SLURM_JOB_NODELIST" -o "%i" 2>/dev/null | grep -v "^$SLURM_JOB_ID$" | tr "\n" " ")
if [ -n "$MINE" ]; then
  log "another job of mine ($MINE) is running on $SLURM_JOB_NODELIST: excluding these nodes and requeueing"
  manifest self_requeue "$N0,$N1" "$(date +%F' '%T)" 0 "co-located own jobs: $MINE"
  scontrol update JobId="$SLURM_JOB_ID" ExcNodeList="$SLURM_JOB_NODELIST" 2>&1 | head -2; sleep 5; scontrol requeue "$SLURM_JOB_ID" 2>&1 | head -2; sleep 30; exit 0
fi
export DNF_PYTHON
for n in "${NODES[@]}"; do [ -d "environment/della/$n" ] || step topology "$n" bash scripts/discover_topology.sh "environment/della/$n"; done
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${DNF_IB_HCA_OVERRIDE:-${HCA:-$DNF_IB_HCA}}
export DNF_XNODE_LINK_GBPS=${DNF_XNODE_LINK_GBPS:-0}   # 0 = calibrate in-job
# 10-second diagnostic: why does ucx_perftest refuse cuda<->cuda on the compute nodes? (jobs 18312279, 18314076)
mkdir -p "$ROOT/raw_results/a3_ucx"
on_node "$N0" bash -c "UCX_LOG_LEVEL=debug ucx_perftest -t tag_bw -m cuda -s 1048576 -n 50 -l 2>&1 | grep -iE 'module|cuda|perftest|Unsupported|error|libcudart|Final|bandwidth' | head -40; echo; ldd /usr/lib64/ucx/libucx_perftest_cuda.so.0 2>&1 | grep -iE 'cuda|not found'; ls -d /usr/local/cuda* 2>&1" > "$ROOT/raw_results/a3_ucx/ucx_cuda_loopback_debug_$JOB.log" 2>&1; tail -12 "$ROOT/raw_results/a3_ucx/ucx_cuda_loopback_debug_$JOB.log"
export DNF_XNODE_A_GPU=${DNF_XNODE_A_GPU:-0} DNF_XNODE_B_GPU=${DNF_XNODE_B_GPU:-1}
DNF_XNODE_ONLY=${DNF_XNODE_ONLY//[+:]/,}   # sbatch --export splits on commas: pass block lists as b1+b2+b3
for n in "${NODES[@]}"; do echo "== $n GPUs visible to this job"; on_node "$n" nvidia-smi topo -m 2>&1 | head -12; done   # b10 needs --gres=gpu:4 (third tenant on GPU 2)
log "HCA=$DNF_IB_HCA link_gbps=$DNF_XNODE_LINK_GBPS blocks=${DNF_XNODE_ONLY:-all} A_gpu=$DNF_XNODE_A_GPU B_gpu=$DNF_XNODE_B_GPU"
t0=$(date +%F' '%T)
"$DNF_PYTHON" benchmarks/xnode/run_xnode_sweep.py --reps "${DNF_XNODE_REPS:-1}" ${DNF_XNODE_ONLY:+--only $DNF_XNODE_ONLY} 2>&1 | tee -a "$ROOT/logs/xnode_sweep_$JOB.log"
manifest xnode_sweep "$N0,$N1" "$t0" "${PIPESTATUS[0]}" "run_xnode_sweep.py --only ${DNF_XNODE_ONLY:-all}"
for n in "${NODES[@]}"; do on_node "$n" nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | sed "s/^/stray GPU app on $n: /"; done
log "b_xnode done"
