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
    for n in $(scontrol show hostnames "$SLURM_JOB_NODELIST"); do echo "ib lid $n: $(srun --overlap -N1 -n1 -w "$n" bash -c 'for p in /sys/class/infiniband/*/ports/*; do echo "$(basename $(dirname $(dirname $p))) lid=$(cat $p/lid) sm_lid=$(cat $p/sm_lid) rate=$(cat $p/rate)"; done' 2>/dev/null | tr "\n" " ")"; done
    scontrol show job "$JOB" 2>/dev/null; echo; echo "other jobs on our nodes (NIC co-tenants):"; squeue -h -w "${SLURM_JOB_NODELIST:-x}" -o "%i %u %j %b %N" 2>/dev/null | grep -v "^$JOB "; echo; env | grep -E '^(DNF_|RQ10_|SLURM_|CUDA_|NCCL_|UCX_|MC_|PD_)' | sort; } > "$f"
  echo "$f"
}
# Twin jobs: the same work submitted once under gpu-test (<1 h, role "short") and once under gpu-short (role "long",
# fallback).  The submitter records "<job_id> <role>" lines in $ROOT/.twins/<group>; whichever job starts first cancels
# the other role so the same results directory is never written by two jobs at once.  Two "short" jobs of one group
# (disjoint block subsets) never cancel each other.
cancel_twins() {
  local group=${DNF_TWIN_GROUP:-}; local f=$ROOT/.twins/$group; [ -n "$group" ] && [ -f "$f" ] || return 0
  local me_role; me_role=$(awk -v j="$JOB" '$1==j{print $2}' "$f"); me_role=${me_role:-short}
  while read -r id role; do
    [ "$id" = "$JOB" ] && continue
    if [ "$me_role" = long ] || [ "$role" = long ]; then scancel "$id" 2>/dev/null && log "twin $id ($role) cancelled by $JOB ($me_role)"; fi
  done < "$f"
}
