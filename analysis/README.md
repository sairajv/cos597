# Analysis

One script per research question. Each reads `results/<site>/raw_results/`, writes tables to
`processed_results/` and figures (PNG + PDF) to `figures/<site>/`. No GPU and no PyTorch are needed.

```bash
DNF_SITE=della bash analysis/make_all.sh                         # a site that is still being worked on
DNF_ANALYSIS_OUT=/some/dir bash analysis/make_all.sh             # the frozen Adroit baseline: outputs go to /some/dir
scripts/check_repo.sh                                            # regenerates Adroit outputs and compares with the baseline
```

`results/adroit` is frozen, so `analysis_common.py` refuses to write there; use `DNF_ANALYSIS_OUT`.
On the Adroit data the scripts reproduce all 24 tables and 12 PNG figures byte-for-byte (numpy 2.0.2, pandas 2.3.3,
matplotlib 3.9.4).

| Script | Question | Reads (raw) | Writes |
|---|---|---|---|
| `kv_mapping.py` | RQ8: KV bytes per token, context length ↔ transfer size | `related_work/model_configs.json` | `rq8_kv_mapping.{csv,json}` |
| `fig1_rq1.py` | RQ1: bandwidth and latency vs size | `rq1_baseline.csv`, `logs/rq1_baseline.log` | `rq1_summary.csv`, `rq1_fits.json`, `fig1_rq1_baseline` |
| `fig2_rq2.py` | RQ2: foreground slowdown; per-trial delays | `rq2/` | `rq2_summary.csv`, `rq2_delta_trials.csv`, `fig2_rq2_slowdown` |
| `fig3_rq3.py` | RQ3: share vs streams/processes | `rq3/` | `rq3_summary.csv`, `rq3_share_runs.csv`, `rq3_A_fct_trials.csv`, `fig3_rq3_share` |
| `fig4_rq4.py` | RQ4: chunking and yield across processes | `rq4/`, `rq2/*alone*` | `rq4_summary.csv`, `rq4_runs.csv`, `fig4_rq4_chunking` |
| `fig4b_queue.py` | RQ4b: shared transfer engine | `rq4b/` | `rq4b_queue_summary.csv`, `fig4b_rq4b_queue_engine` |
| `fig8_rq5.py` | RQ5: bulk vs layerwise | `rq5/` | `rq5_prefill_transfer.csv`, `rq5_foreground_interference.csv`, `fig8_rq5_layerwise` |
| `fig5_rq6.py` | RQ6: compute–communication | `rq6/`, `rq2/A256MB_alone*` | `rq6_compute_slowdown.csv`, `rq6b_comm_under_compute.csv`, `fig5_rq6_compute_slowdown` |
| `rq7_direction.py` | RQ7: direction | `rq7/` | `rq7_direction.csv`, `fig_rq7_direction` |
| `extra_analysis.py` | 4 GB / 16 MB, push/pull, priority | `extra/`, `rq2/` | `extra_summary.csv` |
| `fig6_rq8.py` | interference vs context length | processed RQ1/RQ2 tables, `rq3/`, `falsA/`, `extra/` | `rq8_interference_vs_context.csv`, `fig6_rq8_context_length` |
| `fig7_rq9.py` | RQ9: delta-budget exceedance | processed RQ2 tables, `rq3/`, `falsA/`, `extra/` | `rq9_exceedance.csv`, `fig7_rq9_exceedance` |
| `fig_phase2.py` | NCCL transports | `phase2_nccl/` (CSVs and NCCL logs) | `phase2_nccl_summary.csv`, `fig_phase2_nccl_transports` |
| `fig_rq10.py` | SGLang TTFT | `rq10/`, `rq8_kv_mapping.json`, `rq1_fits.json` | `rq10_summary.csv`, `fig_rq10_sglang_pd` |
| `drift_check.py` | baseline drift, GPU state per run | all `*alone*` runs, `processed_results/manifest.csv` | `drift_baselines.csv`, `drift_gpu_state.json` |
| `fair_share_reframe.py` | **post hoc**: slowdowns against `N x T_alone` | processed tables | `reports/derived/<site>_fair_share_reframe.csv` |
| `fill_ledger.py` | writes our results into `related_work/evidence_ledger.csv` | — | (opt-in: `DNF_FILL_LEDGER=1`) |
| `analysis_common.py`, `plotstyle.py` | loaders, statistics (bootstrap CI of medians), figure style | | |

Order matters: `make_all.sh` runs `kv_mapping`, `fig1`, `fig2` before the scripts that read their tables.

Conventions used by every script
* Foreground statistics drop the first arrival of each run and arrivals issued more than 5 ms late
  (`clean_arrivals`), and report how many were dropped. `fig_phase2.py` keeps all trials and reports `n_late`.
* `Delta = FCT(shared) − median FCT(alone, same size, pooled repeats)`. The baseline is **uncontended**.
* `fig1_rq1.py` asserts that it reproduces the medians the run printed in its own log. Add the same kind of check
  whenever a run saves its own summary.
* Figure captions cite data as `processed_results/<file>`, relative to `results/<site>/`; captions that mention
  `scripts/tenants.py` refer to `benchmarks/common/tenants.py`.
