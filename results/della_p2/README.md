# Phase II results (Della, started 2026-11-25)

End-to-end token-latency isolation campaign (measured fair-share baseline, re-evaluation of violations, tenant-level
fair sharing, burstiness / service lag, KV-engine blocking, hierarchical scheduling, incast).  Every job writes here
with `DNF_RESULTS_DIR=$REPO/results/della_p2`; the frozen two-node campaign in `results/della/` is untouched.
Layout as before: `raw_results/<experiment>/`, `processed_results/`, `logs/`; job manifest `processed_results/slurm_manifest.csv`.
