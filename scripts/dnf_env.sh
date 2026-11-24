# dnf_env.sh — common environment for the shell drivers (source it after setting REPO).
# Added 2026-11-24 (repository organisation); mirrors benchmarks/common/paths.py.
#   DNF_SITE         site name (adroit, della, ...)                               REQUIRED
#   DNF_RESULTS_DIR  results dir holding raw_results/ processed_results/ logs/    [$REPO/results/$DNF_SITE]
#   DNF_PYTHON       benchmark interpreter (PyTorch + CUDA)                        REQUIRED
#   DNF_ALLOW_FROZEN_WRITE=1  allow writing into a results dir that contains a FROZEN marker
: "${REPO:?REPO must be set before sourcing dnf_env.sh}"
: "${DNF_SITE:?set DNF_SITE (e.g. della) or source configs/sites/<site>.env}"
ROOT=${DNF_RESULTS_DIR:-$REPO/results/$DNF_SITE}
PY=${DNF_PYTHON:?set DNF_PYTHON to the benchmark python interpreter (PyTorch with CUDA)}
export DNF_SITE DNF_PYTHON
dnf_guard_write() {
  if [ -e "$ROOT/FROZEN" ] && [ "${DNF_ALLOW_FROZEN_WRITE:-0}" != 1 ]; then
    echo "Refusing to write into frozen results directory $ROOT (see $ROOT/FROZEN). Use another DNF_SITE / DNF_RESULTS_DIR." >&2
    exit 1
  fi
  mkdir -p "$ROOT/raw_results" "$ROOT/processed_results" "$ROOT/logs"
}
