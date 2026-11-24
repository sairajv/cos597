#!/bin/bash
# Regenerate every processed table and figure from raw_results/ (no GPU needed).
set -e
PY=/scratch/network/sv4318/venvs/latagg/bin/python; cd /scratch/network/sv4318/pd_comm_fairness
for f in kv_mapping fig1_rq1 fig2_rq2 fig3_rq3 fig4_rq4 fig4b_queue fig5_rq6 rq7_direction fig8_rq5 extra_analysis fig6_rq8 fig7_rq9 fig_phase2 drift_check fill_ledger; do
  echo "== $f"; $PY scripts/$f.py > logs/analysis_$f.log 2>&1 || { echo "   FAILED (see logs/analysis_$f.log)"; tail -3 logs/analysis_$f.log; }
done
[ -f raw_results/rq10/nocomp.csv ] && { echo "== fig_rq10"; $PY scripts/fig_rq10.py > logs/analysis_fig_rq10.log 2>&1 || { echo "   FAILED"; tail -3 logs/analysis_fig_rq10.log; }; }
echo "all analyses done"; ls plots/*.png
