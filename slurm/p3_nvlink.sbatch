#!/bin/bash
#SBATCH --job-name=dnf-p3-nvlink
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80&sxm
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:2
#SBATCH --mem=128G
#SBATCH --time=00:30:00
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase A6: do the Adroit laws reproduce on a Della same-node A100 pair?  Runs the organised sweep drivers for the
# blocks with the highest information per minute: rq2 (one competitor, 2x?), rq3 (streams vs processes, 1/(k+1)?),
# rq7 (direction), then the shared-engine blocking experiment (rq4b) and the NCCL transport comparison (phase 2).
# Which pair we get (PCIe-only or NVLink-bridged) is read from the topology record, not assumed.
# Phase III G (2026-11-26): burst-duration experiment on a same-node NVLink pair (benchmarks/contention/run_p3_nvlink.py), results in
# results/della_p3/raw_results/nvlink_b16.  Derived from a6_samenode.sbatch (header below).  The pair type is read from the topology record.
SBDIR=$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")
export DNF_RESULTS_DIR=${DNF_RESULTS_DIR:-$(cd "$SBDIR/.." && pwd)/results/della_p3}
source "$SBDIR/common.sh"
cd "$REPO"; cancel_twins; ENVF=$(record_job_env); log "allocation: $N0 ($ENVF)"
export DNF_PYTHON
step topology "$N0" bash scripts/discover_topology.sh "environment/della/${N0}_job$JOB"
grep -A6 "GPU0" "environment/della/${N0}_job$JOB/nvidia-smi-topo.txt" | head -8
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/${N0}_job$JOB/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${HCA:-$DNF_IB_HCA}
if [ ! -f "$ROOT/raw_results/smoke_meta.json" ]; then step smoke "$N0" "$DNF_PYTHON" benchmarks/common/tenants.py --config configs/smoke_cfg.json --out "$ROOT/raw_results/smoke"; fi
[ -f "$ROOT/raw_results/rq1_baseline.csv" ] || step rq1_baseline "$N0" bash -c "$DNF_PYTHON benchmarks/cuda_p2p/rq1_baseline.py --rounds 40 2>&1 | tee $ROOT/logs/rq1_baseline.log | tail -45"
on_node "$N0" nvidia-smi topo -m 2>&1 | head -8
step nvlink_b16 "$N0" bash -c "$DNF_PYTHON benchmarks/contention/run_p3_nvlink.py 2>&1 | tee -a $ROOT/logs/nvlink_b16_$JOB.log | tail -4"
on_node "$N0" nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | sed 's/^/stray GPU app: /'
log "p3_nvlink done"
