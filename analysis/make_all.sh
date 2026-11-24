#!/bin/bash
# make_all.sh — regenerate every processed table and figure from saved raw results (no GPU needed).
# Derived 2026-11-24 from experiments/adroit/as_run/scripts/make_all.sh: paths configurable, fill_ledger opt-in,
# non-zero exit status when an analysis fails.
#   DNF_SITE [adroit]        which results/<site>/ to analyse
#   DNF_ANALYSIS_OUT=<dir>   write tables to <dir>/processed_results, figures to <dir>/figures, logs to <dir>/logs
#                            (REQUIRED for a frozen baseline such as results/adroit; see scripts/check_repo.sh)
#   DNF_PYTHON [python]      interpreter with numpy, pandas, matplotlib
#   DNF_FILL_LEDGER=1        also run fill_ledger.py (rewrites the our_result columns of related_work/evidence_ledger.csv)
set -u
REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}; A=$REPO/analysis
PY=${DNF_PYTHON:-python}; SITE=${DNF_SITE:-adroit}; ROOT=${DNF_RESULTS_DIR:-$REPO/results/$SITE}
if [ -n "${DNF_ANALYSIS_OUT:-}" ]; then LOGDIR=$DNF_ANALYSIS_OUT/logs; FIGDIR=$DNF_ANALYSIS_OUT/figures
else LOGDIR=$ROOT/logs; FIGDIR=${DNF_FIGURES_DIR:-$REPO/figures/$SITE}; fi
mkdir -p "$LOGDIR"
LIST="kv_mapping fig1_rq1 fig2_rq2 fig3_rq3 fig4_rq4 fig4b_queue fig5_rq6 rq7_direction fig8_rq5 extra_analysis fig6_rq8 fig7_rq9 fig_phase2 drift_check"
[ -f "$ROOT/raw_results/rq10/nocomp.csv" ] && LIST="$LIST fig_rq10"
[ "${DNF_FILL_LEDGER:-0}" = 1 ] && LIST="$LIST fill_ledger"
fail=0
for f in $LIST; do
  echo "== $f"
  "$PY" "$A/$f.py" > "$LOGDIR/analysis_$f.log" 2>&1 || { echo "   FAILED (see $LOGDIR/analysis_$f.log)"; tail -3 "$LOGDIR/analysis_$f.log"; fail=1; }
done
echo "all analyses done (failures: $fail)"; ls "$FIGDIR"/*.png 2>/dev/null | wc -l | sed 's/^/figures: /'
exit $fail
