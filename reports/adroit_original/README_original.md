# Does token-latency fairness survive the communication path in disaggregated LLM inference?
### Overnight evidence package, 2026-10-31 → 2026-11-01, two A100 80GB PCIe on Princeton Adroit (adroit-h11g1)

Start with **SUMMARY.md** (research memo) and **EVIDENCE.md** (claim-by-claim evidence matrix).
`related_work/README.md` answers "what is already known and what exact question remains open".

## Layout
```
environment/        hardware + software record: TOPOLOGY.md (read this first), versions.txt, nvidia-smi/lspci dumps,
                    env_record.json, pip freezes, third_party/ (nvbandwidth source+build, nccl-tests source)
scripts/            everything that produced the numbers (see below)
raw_results/        one CSV row per transfer / kernel launch, per tenant, per run (+ _cfg.json, _meta.json)
processed_results/  per-RQ summary tables (CSV/JSON) and manifest.csv (every run, wall time, GPU temps/clocks)
plots/              fig1..fig8 (PNG + PDF); every figure states units, trial counts, path, and its CSV
related_work/       evidence_ledger.csv (68 claims), README.md, sources.md, model_configs.json
logs/               sweep logs, install logs
EVIDENCE.md         evidence matrix (SUPPORTED / WEAK EVIDENCE / NOT SUPPORTED / INCONCLUSIVE / CANNOT TEST)
SUMMARY.md          morning research memo
```

## Scripts
| file | role |
|---|---|
| `commlib.py` | ctypes binding of `cudaMemcpyPeerAsync` with explicit stream/device, CUDA-event + host timing, P2P enable, env record |
| `rq1_baseline.py` | RQ1: size sweep, both directions, push (src copy engine) and pull (dst copy engine) |
| `tenants.py` | multi-process tenant runner (kinds: comm arrivals/continuous/single, compute kernels, synthetic prefill bulk/layerwise) |
| `run_sweep.py` | the serialized, resumable run queue for RQ2–RQ7 + falsification-A (202 runs, 2 interleaved repeats) |
| `run_extra.py` | extra copy-engine runs: 4 GB / 16 MB foregrounds, pull-side variants, CUDA stream priority |
| `queue_engine.py` | RQ4b: one process/context serving both tenants (shared software transfer engine): bulk FIFO vs chunked vs priority |
| `nccl_tenants.py`, `run_phase2.py` | the same two-tenant experiment over NCCL on three transports: SM-kernel P2P, host SHM, InfiniBand loopback (real RDMA QPs) |
| `run_post_sweep.sh`, `rq10_run.sh` | chained drivers that ran on the node after the main sweep |
| `drift_check.py`, `extra_analysis.py`, `fig4b_queue.py`, `fig_phase2.py`, `fig_rq10.py`, `fill_ledger.py` | remaining analyses; `fill_ledger.py` writes our_result into the related-work ledger |
| `analysis_common.py`, `plotstyle.py` | loaders, statistics (bootstrap CI of medians), shared figure style |
| `fig1_rq1.py` … `fig8_rq5.py`, `rq7_direction.py`, `kv_mapping.py` | one analysis + figure script per RQ; each writes its processed CSV |
| `rq10_launch_pd.sh`, `rq10_client.py` | SGLang 1P1D stack (prefill GPU0, decode GPU1, NIXL/UCX cuda_ipc, sglang-router) and the CPU-only streaming TTFT/ITL probe (see processed_results/rq10_feasibility.md) |
| `rq10_run.sh`, `rq10_ablation.sh`, `rq10_pagesize.sh` | RQ10 drivers: main conditions; ablation (context-only, CPU-spin, reverse, pull, chunked, clean 4-process); page-size 64 |
| `kill_bg.sh`, `hold_ctx.py`, `cpu_spin.py` | background-process cleanup (kills multiprocessing children, reports stray GPU apps) and ablation helpers |

## Re-running
All GPU work ran inside the user's SLURM allocation via `srun --jobid=<id> --overlap`; compute nodes have no internet.
```bash
PY=/scratch/network/sv4318/venvs/latagg/bin/python            # torch 2.8.0+cu128, NCCL 2.27.3
srun --jobid=<job> --overlap --ntasks=1 $PY scripts/rq1_baseline.py --rounds 40
srun --jobid=<job> --overlap --ntasks=1 $PY scripts/run_sweep.py --reps 2      # skips runs whose _meta.json exists
srun --jobid=<job> --overlap --ntasks=1 $PY scripts/run_phase2.py
for f in scripts/fig*.py scripts/rq7_direction.py; do $PY $f; done            # analysis + figures (no GPU needed)
```
Each run's exact tenant configuration is in `raw_results/<rq>/<run>_cfg.json`; a tenant row carries scheduled,
issue and completion timestamps (seconds from the run's common t0), host wall-clock time and CUDA-event time.

## Methodology notes
* Tenants are separate OS processes with separate CUDA contexts (as serving workers are).  Foreground transfers are
  issued at scheduled times; the first arrival and any arrival issued >5 ms late are excluded (counts recorded).
* Baselines are re-measured in every block and both repeats; the whole sweep is interleaved (rep 0 of all blocks, then
  rep 1) so slow drift on the shared node hits all conditions.
* Δ_comm is computed per trial against the pooled baseline median of the same transfer size.  Every analysis script
  recomputes its statistics from the raw rows; the RQ1 script asserts it reproduces the run's own printed medians.
* Negative results are kept; no configuration was re-run to get a nicer number.  Failures are recorded in
  `raw_results/*/*_FAILED.log` and `logs/`.
