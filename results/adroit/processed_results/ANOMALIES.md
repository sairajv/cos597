# Anomalies and failures (kept, not deleted)

* **RQ10 attempt 1 (21:49–21:51)**: prefill server crashed during CUDA-graph capture — flashinfer JIT needs `ninja`, absent
  from the venv (`raw_results/rq10_attempt1_failed/`). Fixed by installing ninja and using `--attention-backend triton
  --sampling-backend pytorch`. No measurements from attempt 1 are used.
* **RQ10 attempt 2, conditions `comp4` and `nocomp2` are CONTAMINATED**: the driver killed only the parent of the
  background `tenants.py`; its multiprocessing children kept running. So `comp4` ran with 4 new + 1 leftover competing
  contexts (5), and the "repeat baseline" `nocomp2` ran with 5 leftover contexts — its TTFT equals comp4's, which is how
  the bug was noticed. `nocomp` and `comp1` are clean (nothing ran before them). Fixed with `scripts/kill_bg.sh`
  (kills spawn children, reports GPU apps) and a per-condition `gpu-apps-before` log line; a clean 4-process condition
  (`abl_comp4b`) was added to the ablation run. The contaminated rows are kept in rq10_summary.csv with explicit labels.
* **Phase 2 `B4tenants`** (NCCL, 4 competing communicators): 27–28 of 29 foreground arrivals were issued late because the
  previous transfer was still in flight (first arrival took 1.45 s on P2P/SHM); all trials are kept, n_late is reported.
* **Monitoring/automation**: two wait loops matched their own command lines with `pgrep -f`/`pkill -f` (no data impact).
* **Shared node**: two other A100s on the same root complexes were in use by another job all night; baselines re-measured
  in every block moved ≤0.2 % (drift_baselines.csv).
* **RQ10 transport**: UCX_PROTO_INFO shows NIXL/UCX used "software emulation over tcp/ib0" (host-staged, IP-over-IB loopback)
  for all KV writes; cuda_ipc was allowed but never selected, and forcing it (no tcp) breaks NIXL endpoint creation
  (`raw_results/rq10_attempt_ipc_failed/`). All RQ10 numbers are for that fallback path (processed_results/rq10_ucx_check.txt).
