# The Adroit campaign: runbook and path map

What ran, in what order, with which commands. Times are from the node's clock on **2026-10-31 (EDT)**.
Results: [../../reports/ADROIT_REPORT.md](../../reports/ADROIT_REPORT.md).

## Contents of this directory

| Path | Content |
|---|---|
| `as_run/scripts/` | the 39 files that were in the project's `scripts/` directory at the end of the campaign, byte for byte (hardcoded Adroit paths) |
| `as_run/SHA256SUMS` | their checksums |
| `as_run/derive_reorganized.py` | the complete, asserted list of edits that turns them into the organised code under `benchmarks/`, `serving/`, `analysis/`, `scripts/`, `configs/` |

## Allocation

All GPU work ran inside one SLURM job used as a holder, entered with `srun --overlap`:

```bash
# submitted 12:22, started 12:49 on adroit-h11g1, 48 h limit
sbatch -J gpu-hold -p gpu --nodes=1 --ntasks=1 --cpus-per-task=16 --mem=128G --time=48:00:00 \
       --gres=gpu:nvidia_a100:2 -o ~/gpu-hold-%j.out --wrap="sleep infinity"          # job 3444078
# every command below was run as
srun --jobid=3444078 --overlap --ntasks=1 --export=ALL <command>
```

Inside the job the two GPUs appear as CUDA devices 0 (bus 61:00.0) and 1 (bus CA:00.0). Compute nodes have no
internet; packages and the model were downloaded on the login node `adroit5`.

`ROOT=/scratch/network/sv4318/pd_comm_fairness`, `PY=/scratch/network/sv4318/venvs/latagg/bin/python`.

## Timeline

| Time | Step | Command (relative to `ROOT`) | Output |
|---|---|---|---|
| 19:47 | Hardware discovery | interactive `nvidia-smi`, `nvidia-smi topo -m`, `nvlink -s/-R/-p/-c`, `lspci`, `rdma link show`, `ip -br link`, `lscpu`, sysfs PCI link queries (now `scripts/discover_topology.sh`) | `environment/` |
| 19:48 | First peer-copy sanity check | inline PyTorch `copy_` between devices | 22.6 GB/s (not saved as data) |
| 19:53–19:55 | RQ1 baseline | `$PY scripts/rq1_baseline.py --rounds 40 > logs/rq1_baseline.log` | `raw_results/rq1_baseline.csv` |
| 19:55 | Build nvbandwidth (login node) | `cmake -DCMAKE_CUDA_ARCHITECTURES=80 .. && make -j8` | — |
| 19:56–19:57 | nvbandwidth, then two-tenant smoke test | `nvbandwidth -t device_to_device_memcpy_read_ce device_to_device_memcpy_write_ce device_to_device_bidirectional_memcpy_read_ce device_to_device_bidirectional_memcpy_write_ce device_to_device_memcpy_read_sm device_to_device_memcpy_write_ce_sm device_to_device_memcpy_write_sm device_to_device_bidirectional_memcpy_read_sm device_to_device_bidirectional_memcpy_write_sm host_to_device_memcpy_ce device_to_host_memcpy_ce device_to_device_latency_sm -j`; `$PY scripts/tenants.py --config scripts/smoke_cfg.json --out raw_results/smoke` | `raw_results/nvbandwidth.json`, `raw_results/smoke_*` |
| 20:00:28–21:27:36 | Main sweep, 202 runs (RQ2–RQ7, falsification A; repeat 0 of every block, then repeat 1 of RQ2–RQ4) | `$PY scripts/run_sweep.py --reps 2 > logs/sweep.log` | `raw_results/{rq2,rq3,rq4,rq5,rq6,rq7,falsA}/`, `processed_results/manifest.csv` |
| 21:27:53–21:33:45 | Extra copy-engine runs, 13 | `bash scripts/run_post_sweep.sh > logs/post_sweep.log` (first stage: `run_extra.py`) | `raw_results/extra/` |
| 21:33:45–21:36:59 | Shared transfer engine, 64 MB and 256 MB victims | second stage: `queue_engine.py --trials 20 --a_bytes ...` twice | `raw_results/rq4b/` |
| 21:36:59–21:49:42 | NCCL on three transports, 24 runs | third stage: `run_phase2.py` | `raw_results/phase2_nccl/` |
| 21:49:52–21:51:28 | SGLang attempt 1 — **failed** (prefill server crash: `ninja` not on `PATH`) | `bash scripts/rq10_run.sh > logs/rq10_run.log` | `raw_results/rq10_attempt1_failed/` |
| 21:57:16–22:00:51 | SGLang main run: `nocomp` 21:58:48, `comp1` 21:59:12, `comp4` 21:59:41, `nocomp2` 22:00:16 (**last two contaminated**) | `bash scripts/rq10_run.sh` after installing ninja and switching to Triton attention | `raw_results/rq10/{nocomp,comp1,comp4,nocomp2}.csv` |
| 22:02:42–22:06:59 | SGLang ablation, 9 conditions (`abl_*`), with per-condition cleanup check | `bash scripts/rq10_ablation.sh > logs/rq10_ablation.log` | `raw_results/rq10/abl_*.csv` |
| 22:08:36–22:10:58 | SGLang with page size 64, 4 conditions (`ps64_*`) | `bash scripts/rq10_pagesize.sh > logs/rq10_pagesize.log` | `raw_results/rq10/ps64_*.csv` |
| 22:13:00–22:14:02 | UCX transport check | `bash scripts/rq10_ucx_check.sh > logs/rq10_ucx_check.log` | `processed_results/rq10_ucx_check.txt`, `raw_results/rq10/logs_ucxcheck/` |
| 22:16:20–22:17:49 | Forced `cuda_ipc` — **failed** (NIXL endpoint creation) | `bash scripts/rq10_ipc.sh > logs/rq10_ipc.log` | `raw_results/rq10_attempt_ipc_failed/` |
| during and after | Analysis | `bash scripts/make_all.sh` | `processed_results/`, `plots/`, `logs/analysis_*.log` |

All 215 runs recorded in `manifest.csv` returned 0. The node was left with no processes; the allocation expired on
2026-11-02.

## Reproducing a step today

Use the organised code (same logic, configurable paths):

| As run | Now |
|---|---|
| `$PY scripts/rq1_baseline.py --rounds 40` | `$DNF_PYTHON benchmarks/cuda_p2p/rq1_baseline.py --rounds 40` |
| `$PY scripts/run_sweep.py --reps 2` | `$DNF_PYTHON benchmarks/contention/run_sweep.py --reps 2` |
| `bash scripts/run_post_sweep.sh` | `bash scripts/run_post_sweep.sh` |
| `bash scripts/rq10_run.sh` (and `_ablation`, `_pagesize`, `_ucx_check`, `_ipc`) | `bash serving/sglang/rq10_run.sh` (…) |
| `bash scripts/make_all.sh` | `bash analysis/make_all.sh` |

with `source configs/sites/<site>.env` first. To reproduce *on Adroit* use a new site name (the baseline is
frozen), for example `DNF_SITE=adroit_rerun` with the interpreters from `configs/sites/adroit.env`.

## Path map (old project directory → this repository)

Logs, metadata and the original memo refer to the old layout under
`/scratch/network/sv4318/pd_comm_fairness/`.

| Old path | Here |
|---|---|
| `raw_results/` | `results/adroit/raw_results/` |
| `processed_results/` | `results/adroit/processed_results/` |
| `logs/` | `results/adroit/logs/` |
| `plots/` | `figures/adroit/` |
| `environment/` | `environment/adroit/` (without `third_party/`; two files redacted) |
| `related_work/` | `related_work/` (extended on 2026-11-24) |
| `SUMMARY.md`, `EVIDENCE.md`, `README.md` | `reports/adroit_original/` (`README_original.md`) |
| `scripts/commlib.py`, `tenants.py` | `benchmarks/common/` |
| `scripts/rq1_baseline.py` | `benchmarks/cuda_p2p/` |
| `scripts/run_sweep.py`, `run_extra.py` | `benchmarks/contention/` |
| `scripts/queue_engine.py` | `benchmarks/chunking/` |
| `scripts/nccl_tenants.py`, `run_phase2.py` | `benchmarks/nccl/` |
| `scripts/rq10_*`, `kill_bg.sh`, `hold_ctx.py`, `cpu_spin.py` | `serving/sglang/` |
| `scripts/fig*.py`, `rq7_direction.py`, `kv_mapping.py`, `drift_check.py`, `extra_analysis.py`, `fill_ledger.py`, `analysis_common.py`, `plotstyle.py`, `make_all.sh` | `analysis/` |
| `scripts/run_post_sweep.sh` | `scripts/` |
| `scripts/smoke_cfg.json` | `configs/` |
| `environment/third_party/` (nvbandwidth, nccl-tests) | not committed; versions in `environment/README.md` |
| `.cache/` (SGLang JIT caches) | not committed |

The old directory still exists on Adroit scratch and was not modified; a compressed snapshot is listed in
`reports/ARTIFACT_MANIFEST.md`.
