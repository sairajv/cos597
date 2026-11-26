# Phase IV report — the frozen geometric chunk schedule against independent inference jobs (Della, 2026-11-26)

Plan and frozen parameters: [PHASE4_PLAN.md](PHASE4_PLAN.md) (committed with the model's predictions before any output was read).
Results: `results/della_p4/` (jobs 18448243 rep 1, 18448244 rep 2, 18448245 rep 3; `.jobs_submitted.txt`).  Analysis: `analysis/p4_predict.py`
(prospective), `analysis/p4_multi.py` (→ `processed_results/p4_multi_conditions.csv`, `p4_multi_summary.md`, `figures/della_p4/fig_p4_1_lateness_vs_overlap.png`).

## 1. Setup as run

Two `gpu80` nodes per repetition (4 × A100 80 GB, HDR100 `mlx5_0`; rep 1 della-l09g[1,3], C = 12.24 GB/s GPUDirect).  Sender node: tenant A's
prefill on GPU 0, three independent competitor stacks (own Qwen3-8B, own router, default Mooncake engine settings, uniform 8192 chunks,
unpaced) on GPUs 1–3; receiver node: the four decode servers on GPUs 0–3.  Every KV flow is N0 → N1 through `mlx5_0` (`PD_IB_DEVICE=mlx5_0`
in each stack's `path_record_s<k>.txt`; GPUDirect transports `NET/IB/0/GDRDMA` in the in-job calibration).  GPUs 2–3 are on the other socket
from the NIC on both nodes (`topo.txt`), i.e. competitors B2 and B3 send through the inter-socket link.  Tenants are independent and
equal-weight: A's entitlement is C/2 against one competitor and C/4 against three, and the isolated reference paces A's sender to that share
with the other stacks up and idle.  A: Poisson 1 req/s, 512 / 2 k / 8 k cycling, seed 41 (unused before), 89 requests in 90 s.  Competitors: 44
8 k-prompt requests each in 90 s; *natural* = a Poisson process conditioned on 44 arrivals (uniform order statistics, seeds 101–103),
*aligned* = A's 29 8 k arrivals plus every second 2 k arrival (identical for the three competitors; a labelled stress test with the same
contents, count and mean load).  Schedules on A's stack (the Phase III injector): uniform 2048 (same-compute anchor), uniform 1024
(isolation comparator), geometric 8192 → 1024 (the frozen rule).  Per schedule and repetition: `ref_half`, `ref_quarter`, `nat1`, `nat3`, `ali3`;
rep 1 also repeats `ref_quarter` for the first schedule (noise floor).  Schedule order rotated across the three repetitions.
Per-request instrumentation: client per-token timestamps; server time stats; per-stack KV logs with per-chunk transfer submit/done wall times
on the sender node (one clock for all four stacks, so overlap needs no cross-node correction); NIC counters and 5 ms samples on both nodes.

## 2. Layer-wise KV transfer: not available in this stack (checked before the primary experiment's data)

The pinned stack (SGLang 0.5.23, Mooncake transfer engine 0.3.14, NIXL 1.5.2) sends a request's KV **per completed prefill chunk**: the prefill
scheduler calls `send_kv_chunk(req, last_chunk, end_idx)` after each chunk's forward (`sglang/srt/disaggregation/prefill.py`, call sites at
lines 1073 / 1125 / 1195 / 1444 / 1499), and both connectors then transfer *all layers* of that chunk's pages in one batch
(`mooncake/conn.py` `send_kvcache` → `batch_transfer_sync` over `for layer_id in range(layers_current_pp_stage)`; `nixl/conn.py` likewise).
There is no server flag or environment variable for per-layer streaming (the only "layer" options are pipeline-parallel layer sharding and
NVTX layer markers), and the model forward exposes no per-layer completion hook to the disaggregation layer.  Genuine layer-wise transfer
(a layer's KV leaving the GPU while later layers are still computing) would need (a) a per-layer event in the attention/KV-write path,
(b) per-layer transfer issue with the decode side accepting partially written pages, and (c) decode readiness tracking per layer — an
engine port, not a configuration.  Subdividing a completed chunk's transfer (which the DNF sender could do) does not exercise the mechanism
and was therefore not run.  **Blocker recorded; the layer-wise comparison remains open** (§6).  The Phase III related-work note names it as the
stronger alternative for the same exposed term (PHASE3_ABSTRACTIONS §5: fabric-lib's layer-wise RDMA transfer; DistServe-style chunk-level vs
request-level transfer).
