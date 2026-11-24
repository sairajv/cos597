# Changelog

Newest first. Record every change of substance: new experiments, changed code, corrected claims.

## 2026-11-24 — Repository organised for handoff (no new GPU experiments)

**Added**
* Repository layout: `benchmarks/`, `serving/sglang/`, `analysis/`, `scripts/`, `configs/`, `experiments/adroit/`,
  `results/adroit/`, `figures/adroit/`, `environment/`, `related_work/`, `reports/`.
* Documents: `README.md`, `AGENTS.md`, `RESEARCH_PLAN.md`, `EXPERIMENT_STATUS.md`, `reports/ADROIT_REPORT.md`,
  `reports/LIMITATIONS.md`, `reports/ARTIFACT_MANIFEST.md`, directory guides.
* `experiments/adroit/as_run/`: the scripts exactly as they ran, with checksums, and `derive_reorganized.py`, the
  asserted list of edits that produces the organised code from them.
* Site configuration: `benchmarks/common/paths.py`, `scripts/dnf_env.sh`, `configs/sites/*.env`
  (`DNF_SITE`, `DNF_RESULTS_DIR`, `DNF_PYTHON`, `DNF_SGLANG_PYTHON`, `DNF_HF_HOME`, `RQ10_MODEL`, `DNF_IB_HCA`).
* Frozen-baseline guard: drivers and analysis refuse to write into a results directory containing `FROZEN`.
* `scripts/check_repo.sh`, `check_configs.py`, `compare_outputs.py`: repository self-test.
* `scripts/discover_topology.sh`: the discovery commands used on Adroit as one script, plus cross-node additions.
* `analysis/fair_share_reframe.py` and `reports/derived/adroit_fair_share_reframe.csv`: slowdowns restated
  against `N x T_alone` (post hoc, derived).
* Related work: per-paper notes for 18 sources (17 read in full or as documentation on 2026-11-24, one —
  Nuska, arXiv 2603.17456 — abstract only); new entries for Delta Fair Sharing, VTC, TENT, KAIROS, Amazon Bedrock
  service tiers and Nuska; ledger extended from 68 to 101 claims (original rows unchanged);
  `related_work/POSITIONING.md`.
* `environment/adroit/pip_freeze_sglang_full_2026-11-24.txt` (the earlier freeze missed NIXL and Mooncake).

**Changed relative to the as-run scripts** (complete list: `experiments/adroit/as_run/derive_reorganized.py`)
* Hardcoded Adroit paths, interpreters, model path and RDMA device replaced by the variables above.
* Old `scripts/` split by topic; `raw_results/`, `processed_results/`, `logs/` now live under `results/<site>/`,
  `plots/` under `figures/<site>/`.
* `kill_bg.sh` patterns follow the new file locations.
* `analysis/make_all.sh`: configurable paths, non-zero exit on failure, `fill_ledger.py` opt-in.
* `rq10_client.py` reports a clear error when no tokenizer directory is configured.
* Docstrings of the NCCL scripts corrected: the InfiniBand loopback runs used GPUDirect RDMA, not host staging.
* Header comment of `rq10_ipc.sh` corrected (it described a different script).

**Verification** (`scripts/check_repo.sh`, run on the Adroit login node)
* 62 Python and 20 shell files pass syntax checks.
* The organised sweep drivers generate all 239 saved run configurations identically.
* The organised analysis regenerates all 24 tables and 12 PNG figures byte-identically from the raw data.
* 1,390 result files match the original directory by SHA-256.
* **Not verified:** execution of the organised benchmark and SGLang drivers on GPUs (no allocation available).

**Corrected claims** (details: `reports/ADROIT_REPORT.md` §7)
* A 2x slowdown with one competing context is the fair share for two tenants, not a violation.
* GPUDirect RDMA was in use on the NCCL InfiniBand loopback runs.
* The SGLang run used a host-staged TCP fallback, not `cuda_ipc`.

**Redacted** GPU serial numbers and hardware addresses in two environment files (`reports/ARTIFACT_MANIFEST.md` §4).

## 2026-10-31 — Adroit campaign (tag `adroit-baseline-v1`)

* Hardware discovery on `adroit-h11g1`; RQ1 baseline; nvbandwidth cross-check.
* Main sweep of 202 runs (RQ2–RQ7, falsification A), two interleaved repeats of RQ2–RQ4.
* 13 extra copy-engine runs; shared transfer-engine experiment (RQ4b); 24 NCCL runs on three transports.
* SGLang 1 prefill + 1 decode: one failed attempt, main run (two conditions contaminated), ablation, page-size
  ablation, transport check, failed attempt to force `cuda_ipc`.
* Analysis, 12 figures, memo (`reports/adroit_original/SUMMARY.md`), evidence matrix, 68-claim related-work ledger.
* Runbook: `experiments/adroit/README.md`.
