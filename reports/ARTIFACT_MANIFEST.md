# Artifact manifest

What is preserved, where, and how to verify it. Written 2026-11-24.

## 1. In this repository

| Artifact | Location | Files | Size | Integrity |
|---|---|---|---|---|
| Raw measurements (241 benchmark runs, 21 SGLang conditions, failed attempts, NCCL and server logs) | `results/adroit/raw_results/` | 1,330 | 48 MB | `results/adroit/SHA256SUMS` |
| Processed tables, run manifest, anomaly log, SGLang feasibility study, transport check | `results/adroit/processed_results/` | 28 | 0.5 MB | same |
| Driver, analysis and install logs | `results/adroit/logs/` | 32 | 0.5 MB | same |
| Figures (12 PNG + 12 PDF) | `figures/adroit/` | 24 | 3.8 MB | PNGs regenerate byte-identically (`scripts/check_repo.sh`) |
| Hardware topology and software versions | `environment/adroit/` | 20 | 0.3 MB | two files redacted, see below |
| Scripts exactly as run | `experiments/adroit/as_run/scripts/` | 39 | 0.3 MB | `experiments/adroit/as_run/SHA256SUMS` |
| Experiment configurations | beside each run: `results/adroit/raw_results/<experiment>/<run>_cfg.json` | 239 + SGLang `bg_*.json` | — | regenerated identically by the sweep drivers (`scripts/check_configs.py`) |
| Related-work ledger, per-paper notes, sources | `related_work/` | see directory | 0.4 MB | — |
| Reports | `reports/` | — | — | original memo unedited in `reports/adroit_original/` |

Nothing was dropped for size: the largest file is 2.4 MB and the whole repository is about 60 MB.

Per-experiment raw data: rq2 72 runs (282 files), rq3 28 (136), rq4 50 (190), rq5 13 (45), rq6 27 (105),
rq7 8 (32), falsA 4 (28), extra 13 (54), rq4b 2 (4), phase2_nccl 24 (213, including 117 NCCL debug logs),
rq10 21 result files (160 files with metrics and logs), rq10_attempt1_failed (39), rq10_attempt_ipc_failed (34).

The copy was verified against the source directory by SHA-256 of all 1,390 files before any other step.

## 2. Outside the repository

| Artifact | Location (Princeton Adroit) | Size | Checksum / how to rebuild |
|---|---|---|---|
| Complete snapshot of the original project directory (everything above in its original layout, **plus** nvbandwidth source and binary, nccl-tests source, unredacted environment files; excludes `.cache/` and `__pycache__`) | `/scratch/network/sv4318/archives/pd_comm_fairness_adroit_snapshot_2026-11-24.tar.zst` | 10.2 MB, 1,966 entries | SHA-256 `4cf669c5f0a737618683c7f85bea276b794d86638ddfe6b4c3b0bae57e83f6ab` |
| Original project directory (unmodified) | `/scratch/network/sv4318/pd_comm_fairness/` | 73 MB | same content as the snapshot plus JIT caches |
| Benchmark environment | `/scratch/network/sv4318/venvs/latagg` (1.4 GB) extending `/scratch/network/sv4318/venvs/faiss` (7 GB) | — | rebuild: `environment/README.md` §1; freeze `environment/adroit/pip_freeze_latagg.txt` |
| SGLang environment | `/scratch/network/sv4318/venvs/sglang` | 12 GB | rebuild: `environment/README.md` §2; freeze `environment/adroit/pip_freeze_sglang_full_2026-11-24.txt` |
| Model weights, Qwen2.5-0.5B-Instruct revision `7ae557604adf67be50417f59c2c2f167def9a775` | `/scratch/network/sv4318/hf_cache/` | 1 GB | re-download from Hugging Face |
| nvbandwidth v0.10.0 (`82fc4e8`), nccl-tests (`afd59ab`) | inside the snapshot (`environment/third_party/`) | 13 MB | clone upstream at those commits |

Adroit's `/scratch/network` is not backed up. The snapshot is a convenience copy; the repository is the primary
record. Verify the snapshot with

```bash
sha256sum /scratch/network/sv4318/archives/pd_comm_fairness_adroit_snapshot_2026-11-24.tar.zst
zstd -dc <file> | tar -tf - | wc -l      # 1966
```

## 3. Not preserved (and why it does not matter)

* SGLang/Triton JIT caches (`.cache/`, 6.8 MB): regenerated at server start.
* `pip` download cache: deleted during the campaign to save quota.
* Output of `nvidia-smi nvlink -R/-p/-c` and of the first interactive discovery commands: read on screen, summarised
  in `environment/adroit/TOPOLOGY.md`; `scripts/discover_topology.sh` now saves them.
* The first peer-copy sanity measurement (22.6 GB/s) made before the harness existed: superseded by RQ1.
* The other user's GPU activity on the shared node: never observable.

## 4. Redactions

For the repository copy only: GPU serial numbers in `environment/adroit/nvidia-smi-q.txt` and hardware (MAC/GID)
addresses in `environment/adroit/ip-br-link.txt` were replaced by placeholders. GPU UUIDs, PCI bus IDs, the node
name and the private IP address of the InfiniBand interface remain because logs refer to them. The unredacted
files are in the snapshot.

## 5. Known gaps

* `environment/adroit/pip_freeze_sglang.txt` was taken before NIXL and Mooncake were installed; the complete
  freeze is `pip_freeze_sglang_full_2026-11-24.txt`, taken from the same, unmodified environment.
* The exact commands that created the benchmark environment (`latagg`/`faiss`) predate this project and are not
  recorded; only its freeze is.
* One repeat only for the extra runs, the shared-engine experiment, the NCCL runs and all SGLang runs.
