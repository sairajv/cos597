# Phase III results (Della, started 2026-11-25 22:30 EST)

Predictive end-to-end performance isolation: controlled replication of the Phase II findings, burst-duration isolation
boundary (repaired burst generator), prefill chunk-size / context-length sweep with dependency instrumentation, Models A/B/C
(average bandwidth, rate-latency service curve, dependency-aware), held-out validation, multiple bottlenecks, substrates.
Every job writes here with `DNF_RESULTS_DIR=$REPO/results/della_p3`; `results/adroit/`, `results/della/` and `results/della_p2/`
are frozen and untouched. Layout: `raw_results/<experiment>/`, `processed_results/`, `logs/`; job manifest
`processed_results/slurm_manifest.csv`; failed and contaminated runs: `processed_results/ANOMALIES.md`.
