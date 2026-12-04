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

# Phase III H follow-up artifacts (results/della_p3h, 2026-11-26; report §12)

| Item | Where |
|---|---|
| Jobs | results/della_p3h/.jobs_submitted.txt (IDs and what each tested, incl. failed launches), logs/job_*_env.txt, processed_results/slurm_manifest.csv, xnode_manifest.csv |
| Raw data | raw_results/xnode_b17 (3 nodes, path-share pacing, 2 reps), xnode_b18, xnode_b18b (4 nodes), xnode_b19 (credits; xnode_b19_nocontroller = the first run, static pacing), xnode_b20 / xnode_b20b (allowance), xnode_calib, p3_tenants (two stacks), p3_path (3-node serving), p3_shape (chunk schedules) |
| Anomalies | results/della_p3h/processed_results/ANOMALIES.md (A_full foreign-traffic stall) |
| Two tenants | analysis/p3_allowance.py (prospective choice: p3_allowance_pred_keff{2.3,4.0}.md), p2_fairness via scripts/p3_analyse.sh (p3_tenants_* for A vs A_iso; p3_tenants_B_* for B vs B_alone_B), analysis/p3_tenants.py → p3_tenants_summary.md, p3_tenants_B.csv; fig_p3_11_tenants.png |
| Path-share pacing / composition | analysis/p3_bottleneck.py (DNF_P3_BLOCK; `predict_graph`, `predict_timeslice`) → p3_b17_*, p3_b18_*, p3_b18b_*, p3_b19_*; fig_p3_12_xnode_b17/b18/b18b.png; serving: p3_path_* (reference B_third) |
| Burst allowance (harness) | analysis/p3_allow_harness.py → p3_b20_*, p3_b20b_*; fig_p3_13_allowance_harness(_b20b).png |
| Chunk schedules | analysis/p3_shape.py (offline: p3_shape_pred.csv/.md), serving plan `shape` (DNF_P3_SCHEDS) → p3_shape_<sched>_* per schedule against its own B_half_<sched>; injector serving/sglang/dnf_patch/dnf_kv_sched.py `patch_scheduler` (ctl keys chunk_max / chunk_tail / chunk_ratio) |
| Classical checks | analysis/p3_theory.py → p3_theory.md (Kingman, critical path / decode slack); analysis/p3_models.py model S → p3_models_h5_* |
| Receiver credits | benchmarks/xnode/credit_controller.py (100 ms loop on the receiver), xnode_tenants.py `pace_file` / demand files |
| Regeneration | `export DNF_SITE=della DNF_RESULTS_DIR=$PWD/results/della_p3h DNF_FIGURES_DIR=$PWD/figures/della_p3`, then the scripts above |

# Phase IV artifacts (results/della_p4, frozen 2026-11-26; report reports/PHASE4_REPORT.md, plan reports/PHASE4_PLAN.md)

| Item | Where |
|---|---|
| Jobs | results/della_p4/.jobs_submitted.txt (18448243–5 primary, 18449960 layer-wise smoke, 18450553 layer-wise cross), logs/job_*_env.txt, processed_results/slurm_manifest.csv |
| Raw data | raw_results/p4_multi_rep{1,2,3}/ (per condition: A and B<k> request / token CSVs, prefill / decode log slices, per-stack KV logs, NIC samples and counters, ctl_*, traces.json, topo.txt, versions.txt, commit.txt, wire.json), p4_lp_smoke/, p4_lpcross_rep1/ |
| Prospective model | analysis/p4_predict.py → p4_pred.csv / .md (committed before the data; appended to the plan) |
| Primary analysis | analysis/p4_multi.py (p2_fairness per schedule and reference: p4_rep<k>_<S>_{h,q}_*) → p4_multi_conditions.csv, p4_multi_summary.md, p4_multi_requests_overlap.csv; figures/della_p4/fig_p4_1_lateness_vs_overlap.png, fig_p4_2_request_overlap.png |
| Layer-wise transfer | fork branch clarkliucs/sglang feature/disagg-layer-pipeline-pr @ 2c88fb2 (PR #28529, closed unmerged) in /scratch/gpfs/MPMILANO/sv4318/venvs/sglang-lp (source src/sglang-lp); slurm/p4_lp_smoke.sbatch + analysis/p4_lp_smoke.py → p4_lp_smoke.md; slurm/p4_lp_cross.sbatch + analysis/p4_lp_cross.py → p4_lp_cross.{csv,md} |
| Erratum | PHASE3_REPORT §12.4 and PHASE3_MEMO item 10: the geometric schedule's per-class compute cost |
