#!/bin/bash
#SBATCH --job-name=dnf-p3-incast
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=3
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:3
#SBATCH --mem=128G
#SBATCH --time=00:45:00
#SBATCH --requeue
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase III F (2026-11-26): block b15 (multiple shared bottlenecks) on three nodes; results in results/della_p3.  Derived from p2_incast.sbatch:
# Phase II RQ7 (2026-11-25): THREE exclusive nodes for the incast block b13 — victim A sends N0 -> N2, neighbour B sends
# N1 -> N2 (contention at the receiver's NIC or in the fabric, not at a shared sender NIC); controls with the neighbour on
# N0 (shared sender) and with the receiver's outgoing traffic.  Derived from b_xnode.sbatch; DNF_XNODE_NODES=3 makes the
# harness use per-tenant src_node/dst_node roles.  Resumable: finished runs are skipped.
SBDIR=$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")
export DNF_RESULTS_DIR=${DNF_RESULTS_DIR:-$(cd "$SBDIR/.." && pwd)/results/della_p3}
source "$SBDIR/common.sh"
cd "$REPO"; cancel_twins; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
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
export DNF_XNODE_A_GPU=${DNF_XNODE_A_GPU:-0} DNF_XNODE_B_GPU=${DNF_XNODE_B_GPU:-1} DNF_XNODE_NODES=${DNF_XNODE_NODES:-3} DNF_XNODE_ONLY=${DNF_XNODE_ONLY:-b15}
for n in "${NODES[@]}"; do echo "node $n: $(on_node "$n" bash -c 'for p in /sys/class/infiniband/*/ports/*; do echo "$(basename $(dirname $(dirname $p))) lid=$(cat $p/lid) sm_lid=$(cat $p/sm_lid)"; done' | tr "\n" " ")"; done
DNF_XNODE_ONLY=${DNF_XNODE_ONLY//[+:]/,}   # sbatch --export splits on commas: pass block lists as b1+b2+b3
for n in "${NODES[@]}"; do echo "== $n GPUs visible to this job"; on_node "$n" nvidia-smi topo -m 2>&1 | head -12; done   # b10 needs --gres=gpu:4 (third tenant on GPU 2)
log "HCA=$DNF_IB_HCA link_gbps=$DNF_XNODE_LINK_GBPS blocks=${DNF_XNODE_ONLY:-all} A_gpu=$DNF_XNODE_A_GPU B_gpu=$DNF_XNODE_B_GPU"
t0=$(date +%F' '%T)
"$DNF_PYTHON" benchmarks/xnode/run_xnode_sweep.py --reps "${DNF_XNODE_REPS:-1}" ${DNF_XNODE_ONLY:+--only $DNF_XNODE_ONLY} 2>&1 | tee -a "$ROOT/logs/xnode_sweep_$JOB.log"
manifest xnode_sweep "$N0,$N1" "$t0" "${PIPESTATUS[0]}" "run_xnode_sweep.py --only ${DNF_XNODE_ONLY:-all}"
for n in "${NODES[@]}"; do on_node "$n" nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | sed "s/^/stray GPU app on $n: /"; done
log "b_xnode done"
