# Adroit results (frozen)

Everything measured on `adroit-h11g1` on 2026-10-31, exactly as produced. **Do not modify** (see `FROZEN`).
`SHA256SUMS` lists every file under `raw_results/`, `processed_results/` and `logs/`
(`sha256sum -c SHA256SUMS` from this directory).

```
raw_results/        one directory per experiment; one CSV row per transfer, kernel launch or request
processed_results/  per-question tables produced by analysis/, plus manifest.csv and three hand-written notes
logs/               driver logs (sweep.log, post_sweep.log, rq10_*.log), analysis logs, install log
```

## raw_results

| Path | Experiment | Files per run |
|---|---|---|
| `rq1_baseline.csv`, `rq1_baseline_meta.json` | RQ1 baseline (1,600 trials) | columns `direction, exec_side, size_name, bytes, round, host_ms, event_ms, gbps_host, t_wall` |
| `nvbandwidth.json`, `.err`, `nvbandwidth_testlist.txt` | nvbandwidth cross-check | — |
| `smoke_*` | first two-tenant smoke test | as below |
| `rq2/`, `rq3/`, `rq4/`, `rq5/`, `rq6/`, `rq7/`, `falsA/`, `extra/` | multi-tenant runs (`tenants.py`) | `<run>_cfg.json` (configuration), `<run>_<tenant>.csv`, `<run>_meta.json` |
| `rq4b/` | shared transfer engine | `queue_A{64MB,256MB}.csv` with `policy, chunk, trial, arrival_s, A_fct_ms, B_fct_ms, B_GBps, …` |
| `phase2_nccl/` | NCCL transports | `<run>_cfg.json`, `<run>_<tenant>.csv` (sender), `_rank1.csv` (receiver), `<run>_nccl.<host>.<pid>.log` (NCCL debug log), `<run>_meta.json` |
| `rq10/` | SGLang | `<condition>.csv` (one row per request), `.meta.json`, Prometheus snapshots `.metrics_{before,after}_<port>.txt`, background configurations `bg_*.json`, server logs, `logs_ucxcheck/`, `logs_ablation_pagesize/` |
| `rq10_attempt1_failed/`, `rq10_attempt_ipc_failed/` | failed SGLang attempts | kept as evidence |

Tenant CSV columns (`tenants.py`): `tenant, i, t_sched, t_issue, t_done` (seconds from the run's common start),
`late_ms` (issue time minus scheduled time), `bytes`, `host_ms` (wall-clock completion time), `event_ms` (CUDA-event
time), `stream, chunk_i`, and for compute/prefill tenants `kernel, flops, compute_ms, mode, layers`.
Tenant names: `A` foreground, `B`, `B0…` background, `C` compute, `P` prefill.

Run names: `<condition>_r<repeat>`. `A256MB_Bcont4GB_r0` = foreground 256 MB against continuous 4 GB background
transfers, repeat 0. The label of every run is in its `_cfg.json` (`_label`) and in `processed_results/manifest.csv`.

SGLang request CSV columns (`rq10_client.py`): `tag, phase` (warmup/measure), `target_tokens, prompt_tokens,
ttft_ms, e2e_ms, itl_mean_ms, itl_ms_json, http_status, …`.

**Contaminated conditions:** `rq10/comp4.csv` and `rq10/nocomp2.csv` (leftover background processes). See
`processed_results/ANOMALIES.md`.

## processed_results

Tables written by the analysis scripts (mapping in `analysis/README.md`), plus:

| File | Origin |
|---|---|
| `manifest.csv` | written by the sweep drivers: every run with wall-clock start/end, return code, GPU temperature/clock/power before and after |
| `ANOMALIES.md` | hand-written log of failures and anomalies |
| `rq10_feasibility.md` | pre-run study of SGLang's disaggregation code (file:line citations into 0.5.23) |
| `rq10_ucx_check.txt` | which UCX protocol NIXL selected; the failed attempt to force `cuda_ipc` |

Paths inside logs and metadata refer to the old project directory; see `experiments/adroit/README.md` for the map.
