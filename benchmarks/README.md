# Benchmarks

GPU-to-GPU communication benchmarks. Everything here ran on Adroit; results and interpretation are in
[../reports/ADROIT_REPORT.md](../reports/ADROIT_REPORT.md). The files differ from the as-run scripts
([../experiments/adroit/as_run/](../experiments/adroit/as_run/)) only in path and site handling, and **have not
been re-executed on GPUs since those edits** — start with the smoke test below.

## Map: experiment family → code

| Experiment family | Where | What to run |
|---|---|---|
| CUDA peer-to-peer transfer primitive | `common/commlib.py` | library: `cudaMemcpyPeerAsync` via ctypes with explicit stream/device, CUDA-event and host timing, peer-access setup, environment record |
| Baseline bandwidth vs size (RQ1) | `cuda_p2p/rq1_baseline.py` | `$DNF_PYTHON cuda_p2p/rq1_baseline.py --rounds 40 \| tee <results>/logs/rq1_baseline.log` |
| Multi-tenant runner | `common/tenants.py` | `$DNF_PYTHON common/tenants.py --config <json> --out <prefix>`; one process per tenant |
| Foreground vs competing transfers (RQ2) | `contention/run_sweep.py`, block `rq2` | `$DNF_PYTHON contention/run_sweep.py --reps 2 --only rq2` |
| Process and CUDA-stream multiplicity (RQ3) | block `rq3` (`streams=k` vs k tenants) | `--only rq3` |
| Chunking and software yield across processes (RQ4) | `tenants.py` options `chunk`, `yield_to`; block `rq4` | `--only rq4` |
| Bulk vs layerwise KV transfer (RQ5) | `tenants.py` `kind=prefill`, `mode=bulk\|layerwise`; block `rq5` | `--only rq5` |
| Compute–communication interference (RQ6) | `tenants.py` `kind=compute` (kernels `gemm`, `membw`, `gemv`); block `rq6` | `--only rq6` |
| Bidirectional / directional contention (RQ7) | block `rq7` | `--only rq7` |
| Maximum-load falsification | block `falsA` | `--only falsA` |
| 4 GB and 16 MB foregrounds, push vs pull, stream priority | `contention/run_extra.py` | `$DNF_PYTHON contention/run_extra.py` |
| Shared transfer engine: blocking and chunk sweep (RQ4b) | `chunking/queue_engine.py` | `$DNF_PYTHON chunking/queue_engine.py --trials 20 --a_bytes 67108864 --out <results>/raw_results/rq4b/queue_A64MB.csv` |
| NCCL tenants on three transports (phase 2) | `nccl/nccl_tenants.py`, `nccl/run_phase2.py` | `$DNF_PYTHON nccl/run_phase2.py` |
| Transport and GPUDirect validation | `rdma/README.md` | procedure and log signatures |
| KV sizes, delta-budget exceedance, figures | `../analysis/` | `bash ../analysis/make_all.sh` |
| The chain that ran after the main sweep on Adroit | `../scripts/run_post_sweep.sh` | extra runs → shared engine (64 MB, 256 MB) → NCCL |

Blocks rq5, rq6, rq7 and falsA exist only in repeat 0 of `run_sweep.py`; rq2, rq3 and rq4 run in both repeats.
The sweep is resumable: a run whose `<run>_meta.json` exists is skipped.

## Setup and smoke test

```bash
source configs/sites/<site>.env            # DNF_SITE, DNF_PYTHON, ... (never DNF_SITE=adroit: that baseline is frozen)
mkdir -p results/$DNF_SITE/{raw_results,processed_results,logs}
$DNF_PYTHON benchmarks/common/tenants.py --config configs/smoke_cfg.json --out results/$DNF_SITE/raw_results/smoke
```

The smoke configuration is foreground 256 MB every 100 ms against continuous 4 GB background transfers for six
seconds. On Adroit the foreground took 23.4–24.5 ms (alone: 11.85 ms).

## Tenant configuration format (`tenants.py`)

A JSON object with `_duration_s`, `_label` and one entry per tenant. Tenant fields:

| Field | Meaning |
|---|---|
| `kind` | `comm` (transfers), `compute` (kernels), `prefill` (synthetic prefill + KV transfer) |
| `pattern` | `arrivals` (one operation at scheduled times), `continuous` (back-to-back until the end), `single` (one transfer aligned to another tenant's arrivals, `lead_ms` earlier) |
| `src`, `dst`, `bytes`, `exec_side` | direction, size, and which GPU's copy engine executes (`src` = push, `dst` = pull) |
| `period_s`, `n`, `jitter_s`, `warm_s`, `seed` | arrival schedule |
| `chunk`, `streams`, `yield_to`, `start_offset_s` | chunk size (0 = one copy), concurrent CUDA streams, tenant to yield to, start delay |
| `stream_priority` | CUDA stream priority |
| `kernel`, `dev`, `gemm_n`, `mem_bytes`, `hidden`, `layers`, `batch` | compute tenant |
| `mode`, `kv_bytes`, `layers`, `gemm_n`, `gemm_reps_per_layer` | prefill tenant |

Output: `<prefix>_<tenant>.csv` with one row per completed operation (`t_sched`, `t_issue`, `t_done` in seconds
from the run's common start; `late_ms`; `bytes`; `host_ms` wall-clock; `event_ms` CUDA-event time) and
`<prefix>_meta.json`. Exact configurations of every Adroit run: `results/adroit/raw_results/<experiment>/*_cfg.json`.

## Things to know before running elsewhere

* GPUs 0 and 1 of the visible set are used as source and destination. Set `CUDA_VISIBLE_DEVICES` to the pair you
  mean, and check what connects them (`scripts/discover_topology.sh`).
* Buffers assume 80 GB GPUs (see [../environment/adroit/README.md](../environment/adroit/README.md)).
* Run one experiment at a time per machine. `run_sweep.py` serialises its own runs.
* `tenants.py` waits six seconds for processes to initialise before the common start; `nccl_tenants.py` fifteen.
* Both runners are **single-node**. Cross-node work needs a new launcher (RESEARCH_PLAN.md, Phase B).
* Each tenant spin-waits for the last 1.5 ms before an arrival; give the job at least one CPU core per tenant.
