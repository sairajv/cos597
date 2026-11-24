# common.sh — sourced by every sbatch script in slurm/.  Resolves the repository, the site configuration and the
# per-job results directory, and defines helpers.  Nothing here starts GPU work.
set -u
REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
export DNF_REPO=$REPO
source "$REPO/configs/sites/${DNF_SITE:-della}.env"
ROOT=${DNF_RESULTS_DIR:-$REPO/results/$DNF_SITE}
if [ -e "$ROOT/FROZEN" ] && [ "${DNF_ALLOW_FROZEN_WRITE:-0}" != 1 ]; then echo "refusing to write into frozen $ROOT" >&2; exit 1; fi
mkdir -p "$ROOT/raw_results" "$ROOT/processed_results" "$ROOT/logs"
JOB=${SLURM_JOB_ID:-nojob}
NODES=($(scontrol show hostnames "${SLURM_JOB_NODELIST:-$(hostname -s)}"))
N0=${NODES[0]}; N1=${NODES[1]:-}
export TMPDIR=${DNF_SCRATCH}/dnf_runs/tmp_$JOB; mkdir -p "$TMPDIR"
export PYTHONUNBUFFERED=1
log() { echo "[$(date +%F' '%T) job=$JOB] $*"; }
banner() { echo; echo "================ $* ================"; }
# run a command on one node of the allocation (one task, all GPUs of that node's allocation visible)
on_node() { local node=$1; shift; srun --overlap -N1 -n1 -w "$node" --export=ALL "$@"; }
# append a row to the job manifest (what ran, where, when, exit code)
MANIFEST=$ROOT/processed_results/slurm_manifest.csv
[ -f "$MANIFEST" ] || echo "job_id,job_name,step,node,start,end,rc,note" > "$MANIFEST"
manifest() { echo "$JOB,${SLURM_JOB_NAME:-},$1,$2,$3,$(date +%F' '%T),$4,\"$5\"" >> "$MANIFEST"; }
step() {  # step <name> <node> <cmd...>   runs on_node, records manifest, never aborts the job
  local name=$1 node=$2; shift 2; local t0; t0=$(date +%F' '%T)
  banner "$name on $node"; on_node "$node" "$@"; local rc=$?
  manifest "$name" "$node" "$t0" "$rc" "$*"; log "$name rc=$rc"; return $rc
}
record_job_env() {  # Slurm view of the allocation, saved beside the results
  local f=$ROOT/logs/job_${JOB}_env.txt
  { echo "date: $(date)"; echo "job: $JOB name=${SLURM_JOB_NAME:-} nodes=${SLURM_JOB_NODELIST:-} gpus=${SLURM_JOB_GPUS:-} gres=${SLURM_GPUS_ON_NODE:-} cpus=${SLURM_CPUS_PER_TASK:-} partition=${SLURM_JOB_PARTITION:-} account=${SLURM_JOB_ACCOUNT:-} qos=${SLURM_JOB_QOS:-}";
    scontrol show job "$JOB" 2>/dev/null; echo; env | grep -E '^(DNF_|RQ10_|SLURM_|CUDA_|NCCL_|UCX_)' | sort; } > "$f"
  echo "$f"
}
