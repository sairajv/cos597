# Phase III artifacts (results/della_p3, frozen 2026-11-26)

| Item | Where |
|---|---|
| Plan, hypotheses, decision rules | reports/PHASE3_PLAN.md |
| Evidence report (§1–§11, limitations) | reports/PHASE3_REPORT.md |
| Research memo (Q1–Q12, recommendation) | reports/PHASE3_MEMO.md |
| Course paper draft | reports/PAPER_DRAFT.md |
| Status table | EXPERIMENT_STATUS.md §E; CHANGELOG.md (26 Nov) |
| Jobs | results/della_p3/logs/slurm-*.out, job_*_env.txt (nodes, co-tenant jobs, chrony offsets), processed_results/slurm_manifest.csv, .jobs_submitted.txt |
| Raw data | raw_results/xnode_b14v,b14,b14x,b14d (harness bursts), xnode_b15 (three nodes), xnode_calib, nvlink_b16, p3_burst, p3_replicate, p3_replicate_excl, p3_chunk_8192_4096, p3_chunk_2048_1024, p3_chunk_512, p3_rate, p3_admit, p3_admit_failed_18400204 |
| Anomalies | results/della_p3/processed_results/ANOMALIES.md |
| Harness boundary | analysis/p3_burst.py → p3_b14_runs.csv, p3_b14_transfers.csv, p3_b14_summary.md; fig_p3_b14_boundary.png, fig_p3_b14_validation.png |
| Serving per-token fairness | analysis/p2_fairness.py via scripts/p3_analyse.sh → p3_burst_*, p3_replicate_*, p3_replicate_excl_*, p3_chunk_*_c<N>_*, p3_chunk_*_L_c<N>_*, p3_rate_r<r>_c<N>_*, p3_admit_spf<N>_* (violations / requests / tokens / stages / pacer / summary.md) |
| Chunk x context | analysis/p3_chunk.py → p3_chunk_long.csv, p3_chunk_long_summary.md; fig_p3_4_chunk.png, fig_p3_6_timeline.png |
| Sequences (admission) | analysis/p2_sequences.py → p3_admit_sequences.csv/_summary.md |
| Models A/B/C | analysis/p3_models.py → p3_models_h4_{requests,conditions}.csv, _summary.md, _profile.json (h1–h3 earlier rounds); fig_p3_models_violation.png |
| Offline search (H1) | analysis/p3_optimize.py → p3_optimize_grid.csv, p3_optimize_summary.md |
| Multiple bottlenecks | analysis/p3_bottleneck.py → p3_b15_runs.csv, p3_b15_summary.md; fig_p3_9_bottlenecks.png |
| NVLink | analysis/p3_nvlink.py → p3_nvlink_runs.csv, _summary.md; fig_p3_10_nvlink.png |
| Publication figures | analysis/p3_figures.py → fig_p3_1_boundary, fig_p3_2_heatmap, fig_p3_3_allowance, fig_p3_4b_chunk_trace, fig_p3_5_replication, fig_p3_7_deficit (+ the per-analysis figures above) |
| Related work | related_work/PHASE3_ABSTRACTIONS.md, POSITIONING.md §7 |
| Regeneration | `scripts/p3_analyse.sh harness|serving|models`, `DNF_SITE=della DNF_RESULTS_DIR=results/della_p3 DNF_ANALYSIS_OUT=<dir> python analysis/p3_*.py` (frozen directory refuses in-place writes) |
