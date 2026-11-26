#!/bin/bash
# check_repo.sh — repository self-test.  No GPU, no network; needs python with numpy, pandas, matplotlib.
#   1. syntax of every Python and shell script
#   2. frozen as-run scripts unchanged (checksums)
#   3. reorganised code vs its recorded derivation from the as-run scripts (informational once development continues)
#   4. sweep drivers regenerate exactly the run configurations saved on Adroit
#   5. analysis regenerates the Adroit tables and figures from raw data into a temporary directory and compares
#   6. checksums of the frozen Adroit results; 6b. of the frozen Della results
#   7. relative links in the Markdown documentation
# Usage: DNF_PYTHON=/path/to/python scripts/check_repo.sh   (default interpreter: python)
set -u
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd); cd "$REPO"
PY=${DNF_PYTHON:-python}; fail=0
step() { echo; echo "=== $* ==="; }
step "1. syntax"
n=0; for f in $(find benchmarks serving analysis scripts experiments -name "*.py"); do "$PY" -m py_compile "$f" 2>&1 || { echo "PY SYNTAX ERROR: $f"; fail=1; }; n=$((n+1)); done; echo "python files compiled: $n"
n=0; for f in $(find benchmarks serving analysis scripts experiments -name "*.sh"); do bash -n "$f" || { echo "SH SYNTAX ERROR: $f"; fail=1; }; n=$((n+1)); done; echo "shell files parsed: $n"
find . -name "__pycache__" -type d -prune -exec rm -rf {} + 2>/dev/null
step "2. frozen as-run scripts"
( cd experiments/adroit/as_run && sha256sum --quiet -c SHA256SUMS ) && echo "as-run scripts match SHA256SUMS" || { echo "AS-RUN SCRIPTS CHANGED"; fail=1; }
step "3. derivation of the reorganised code"
"$PY" experiments/adroit/as_run/derive_reorganized.py --check | tail -1 || echo "(informational: files have diverged from the Adroit derivation)"
step "4. run-configuration equivalence"
DNF_SITE=adroit "$PY" scripts/check_configs.py || fail=1
step "5. analysis regeneration (Adroit baseline)"
TMP=$(mktemp -d "${TMPDIR:-/tmp}/dnf_check.XXXXXX"); mkdir -p "$TMP/related"; cp related_work/model_configs.json "$TMP/related/"
DNF_SITE=adroit DNF_ANALYSIS_OUT="$TMP" DNF_PYTHON="$PY" bash analysis/make_all.sh > "$TMP/make_all.log" 2>&1 || { echo "make_all reported failures:"; grep -A3 FAILED "$TMP/make_all.log"; fail=1; }
tail -2 "$TMP/make_all.log"
"$PY" scripts/compare_outputs.py results/adroit/processed_results figures/adroit "$TMP/processed_results" "$TMP/figures" || fail=1
echo "(regenerated outputs left in $TMP)"
step "6. frozen Adroit results"
( cd results/adroit && sha256sum --quiet -c SHA256SUMS ) && echo "results/adroit matches SHA256SUMS ($(wc -l < results/adroit/SHA256SUMS) files)" || { echo "RESULTS CHANGED"; fail=1; }
step "6b. frozen Della results"
( cd results/della && sha256sum --quiet -c SHA256SUMS ) && echo "results/della matches SHA256SUMS ($(wc -l < results/della/SHA256SUMS) files)" || { echo "DELLA RESULTS CHANGED"; fail=1; }
step "6c. frozen Phase II results"
if [ -f results/della_p2/SHA256SUMS ]; then ( cd results/della_p2 && sha256sum --quiet -c SHA256SUMS ) && echo "results/della_p2 matches SHA256SUMS ($(wc -l < results/della_p2/SHA256SUMS) files)" || { echo "PHASE II RESULTS CHANGED"; fail=1; }; else echo "(results/della_p2 not frozen yet)"; fi
step "6d. frozen Phase III results"
if [ -f results/della_p3/SHA256SUMS ]; then ( cd results/della_p3 && sha256sum --quiet -c SHA256SUMS ) && echo "results/della_p3 matches SHA256SUMS ($(wc -l < results/della_p3/SHA256SUMS) files)" || { echo "PHASE III RESULTS CHANGED"; fail=1; }; else echo "(results/della_p3 not frozen yet)"; fi
step "6f. frozen Phase IV results"
if [ -f results/della_p4/SHA256SUMS ]; then ( cd results/della_p4 && sha256sum --quiet -c SHA256SUMS ) && echo "results/della_p4 matches SHA256SUMS ($(wc -l < results/della_p4/SHA256SUMS) files)" || { echo "PHASE IV RESULTS CHANGED"; fail=1; }; else echo "(results/della_p4 not frozen yet)"; fi
step "6e. frozen Phase III H follow-up results"
if [ -f results/della_p3h/SHA256SUMS ]; then ( cd results/della_p3h && sha256sum --quiet -c SHA256SUMS ) && echo "results/della_p3h matches SHA256SUMS ($(wc -l < results/della_p3h/SHA256SUMS) files)" || { echo "PHASE III H RESULTS CHANGED"; fail=1; }; else echo "(results/della_p3h not frozen yet)"; fi
step "7. relative links in Markdown"
"$PY" scripts/check_links.py | tail -3 || fail=1
echo; [ $fail = 0 ] && echo "CHECK PASSED" || echo "CHECK FAILED"; exit $fail
