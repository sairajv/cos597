#!/bin/bash
# p3_analyse.sh — run the Phase III analyses for one serving plan directory (per stack, against its own in-stack baseline), the
# harness burst blocks, and the models.  No GPU.  Usage:
#   scripts/p3_analyse.sh serving <plan_dir_name> [<stack_suffix_regex> <baseline_cond>]...   e.g. serving p3_replicate "" B_half "_c2k" B_half_c2k
#   scripts/p3_analyse.sh harness [blocks]        e.g. harness xnode_b14v,xnode_b14,xnode_b14x,xnode_b14d
#   scripts/p3_analyse.sh models "<sets>" [tag]   e.g. models "calib:...;heldout:..." p3_models_h2
set -u
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd); cd "$REPO"
source configs/sites/della.env
export DNF_SITE=della DNF_RESULTS_DIR=${DNF_RESULTS_DIR:-$REPO/results/della_p3} DNF_FIGURES_DIR=${DNF_FIGURES_DIR:-$REPO/figures/della_p3}
PY=$DNF_ANALYSIS_PYTHON
case ${1:-} in
  serving)
    plan=$2; shift 2
    [ $# -eq 0 ] && set -- "" B_half
    while [ $# -ge 2 ]; do
      sfx=$1; base=$2; shift 2
      if [ -z "$sfx" ]; then re='^(?!.*_c(512|1024|2048|4096|8192|2k)|.*_spf).*'; tag=$plan; else re=".*${sfx}\$"; tag=${plan}${sfx}; fi
      case $base in L_half*) re="^L_.*${sfx}\$"; tag=${plan}_L${sfx};; esac   # long-prompt sequence conditions against their own paced reference
      echo "== $plan stack '$sfx' baseline $base -> $tag"
      DNF_P2_PLAN=$plan DNF_P2_DIR=$DNF_RESULTS_DIR/raw_results/$plan DNF_P2_TAG=$tag DNF_P2_BASE=$base DNF_P2_CONDS="$re" DNF_P2_BOOT=${DNF_P2_BOOT:-300} "$PY" analysis/p2_fairness.py 2>&1 | grep -v Warning | sed -n '1,/## Fraction of requests/p' | head -40
    done ;;
  harness)
    DNF_P3_XBLOCKS=${2:-xnode_b14v,xnode_b14,xnode_b14x,xnode_b14d} "$PY" analysis/p3_burst.py 2>&1 | grep -v Warning | tail -40 ;;
  models)
    DNF_P3_SETS="$2" DNF_P3_TAG=${3:-p3_models} DNF_P3_PHASES=${DNF_P3_PHASES:-16} "$PY" analysis/p3_models.py 2>&1 | grep -v Warning | tail -60 ;;
  *) echo "usage: $0 serving|harness|models ..."; exit 2 ;;
esac
