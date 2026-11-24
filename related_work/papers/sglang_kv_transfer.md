# SGLang KV transfer — SGLang prefill/decode disaggregation: the KV-cache transfer path (documentation, code, pull requests)
- **Citation:** SGLang project (sgl-project/sglang), "PD Disaggregation" documentation and `python/sglang/srt/disaggregation`. States cited: release 0.5.23 (our run), main at fc32cbff69 (2026-10-31, ledger), main at d90d18da51 (2026-11-24). A system, not a paper.
- **Links:** https://docs.sglang.io/docs/advanced_features/pd_disaggregation ; https://github.com/sgl-project/sglang/tree/main/python/sglang/srt/disaggregation ; https://github.com/sgl-project/sglang/pull/47025 ; pull requests 19931, 23515, 34905, 38309, 40100 under the same /pull/ path
- **Verification status:** Unmarked statements come from the evidence ledger (docs, code and PR bodies read 2026-10-31). "0.5.23" statements cite rq10_feasibility.md (file:line into the installed package, relative to `sglang/srt`; three locations spot-checked today) and rq10_ucx_check.txt from our evidence package. "(re-checked 2026-11-24)" marks today's GitHub API, raw main files and docs page. PR numbers are their authors' measurements.

## Problem it solves
A prefill server must hand each request's KV cache to a decode server before decoding starts; SGLang provides pluggable transfer engines and the queues that drive them.

## Main abstraction
A transfer backend chosen by `--disaggregation-transfer-backend`, and one transfer request per chunked-prefill chunk (room, KV indices, slice, last-chunk flag) placed on a transfer queue. Requests carry no tenant identity.

## Mechanism
**Documented**
- "Currently, we support Mooncake and NIXL as the transfer engine.", plus an Ascend section (unchanged, re-checked 2026-11-24).
- `SGLANG_DISAGGREGATION_QUEUE_SIZE` (default 4): "the number of parallel transfer queues. KVCache transfer requests from multiple decode instances will be sharded into these queues so that they can share the threads and the transfer bandwidth at the same time. If it is set to 1, then we transfer requests one by one according to fcfs strategy".
- `SGLANG_MOONCAKE_MAX_TRANSFER_BATCH_INDICES` (default 0, off): an opt-in bound on "one synchronous all-layer Mooncake transfer batch".
- The default decode-allocation policy overlaps chunked prefill with KV transfer. A GPU staging buffer gathers KV into one contiguous buffer for bulk RDMA under heterogeneous TP.

**Found in code**
- Backends: enum MOONCAKE, MORI, NIXL, ASCEND, FAKE (`disaggregation/utils.py`, main; unchanged, re-checked 2026-11-24). The 0.5.23 CLI adds `mooncake_tcp`, an alias forcing Mooncake's TCP transport (`arg_groups/pd_disaggregation_hook.py:27-44`).
- Granularity (0.5.23): one transfer per prefill chunk covering all layers, not layer by layer (`disaggregation/prefill.py:1119-1126`, `:1067-1074`; `disaggregation/common/conn.py:2303-2341`). `chunked_prefill_size` defaults to 8192 on 60–90 GB GPUs (`arg_groups/memory_hook.py:134-139`).
- Mooncake (0.5.23): every layer's K and V blocks are collected (`disaggregation/mooncake/conn.py:1155-1169`) and sent in one `batch_transfer_sync_write` (`:1200-1204`); comment "Combining all layers' params in one batch transfer is more efficient" (`:1221-1223`). Per-layer futures exist only with a custom memory pool (`:1206-1219`). Four worker queues (`environ.py:754`).
- NIXL (0.5.23): one asynchronous NIXL transfer per chunk per peer over an all-layer descriptor list (`disaggregation/nixl/conn.py:2090-2300`); default backend UCX (`environ.py:766`).
- Layerwise transfer during the forward pass: not found on main (ledger). A keyword search today (layerwise, layer-wise, layer_wise, pipelined) of `prefill.py`, `decode.py`, `utils.py` and four `conn.py` files on main found only an unrelated comment (re-checked 2026-11-24).
- TENT, on main since 2026-11-13 (re-checked 2026-11-24): `SGLANG_MOONCAKE_TRANSFER_ENGINE` selects `te` (default) or `tent`. `TransferIntent` has FOREGROUND and BACKGROUND (`distributed/device_communicators/kv_transfer_engine.py`), a traffic class, not a tenant. All P/D KV writes are tagged FOREGROUND: "Decode waits on every PD write, so all of them ride the foreground lane." (`disaggregation/mooncake/transport.py`). Tagging isolates nothing by itself: "Traffic is isolated only if SGLANG_TENT_CONFIG_OVERRIDE configures separate foreground/background QP pools; otherwise both share the same QPs." (`tent_transfer_engine.py`).

**Pull requests** (states re-checked 2026-11-24)
- #47025 (Mooncake TENT backend): merged 2026-11-13 (open in the ledger).
- Layerwise transfer: #23515 closed unmerged 2026-11-17 for inactivity (open in the ledger); #19931 closed unmerged; #34905, #38309 and #40100 (body not read) open.

## Evaluation
- #47025 body (8x H20, 400 Gb/s RoCE): engine-level "foreground P99 drops from 22.8 ms to 0.84 ms when tagging is combined with QP pools, and background bandwidth stays at about 48 GB/s. Tagging alone has no effect." With another process saturating the prefill-side NIC, 8K-token KV transfer 14.4 → 8.5 ms (classic engine → TENT). Over NVLink, 8K transfer 26.8 → 3.9 ms while mean TTFT moves 1034.6 → 1010.7 ms. Limitation: "No caller emits background traffic yet, so QP-pool isolation is not exercised end to end."
- #23515 body (Qwen2.5-72B, 2x8 H20, TP=4): TTFT 696 → 274 ms at 1024 tokens, +18% at 256. The author's later A/B of a reworked variant reported "no TTFT gain — median 147.0 ms (off) vs 151.1 ms (on)" (PR comment of 2026-08-10, re-checked 2026-11-24).
- Our run (RQ10): SGLang 0.5.23, 1 prefill + 1 decode on two A100s of one node, NIXL/UCX, Qwen2.5-0.5B. UCX reported "software emulation | tcp/ib0" for the KV writes in 29 of 29 protocol tables and never selected `cuda_ipc`: the KV cache went GPU0 → host → TCP over the IPoIB interface → host → GPU1. Removing `tcp` from `UCX_TLS` made NIXL backend creation fail (rq10_ucx_check.txt). On that path one competing transfer process raised TTFT by 11–97 ms and four by 104–336 ms; inter-token latency did not change.

## Relation to our work
SGLang is where a communication term would have to be enforced. RQ3 mirrors the transfer queues, RQ4 the batch-size knob, RQ5 the layerwise proposals. Our in-process result (an 8 GB copy blocks a 64 MB copy 102x; 64 MB chunks restore 1.1–1.4x at about 1% cost) concerns a shared transfer engine like this one, but comes from cudaMemcpy microbenchmarks, not from SGLang. RQ10 did not exercise GPU peer-to-peer copies, Mooncake or RDMA.

## What it already solves — do NOT claim as novel
- Per-chunk and bounded-batch KV transfer, staged bulk transfer, parallel transfer queues.
- Foreground/background traffic classes with separate QP pools (TENT, merged), and a measurement that a busy NIC inflates foreground KV transfer latency.
- Layerwise or pipelined transfer as an idea, proposed in five pull requests, none merged.

## What remains unanswered (relative to our question)
- Every tenant's P/D transfer is foreground; nothing separates tenant A's transfer from tenant B's.
- Queues are sharded by decode instance; no per-tenant share, deadline or chunk budget.
- QP-pool isolation is engine-level only and needs a configuration override.
- None of the docs or PRs read reports end-to-end token latency under a competing tenant's transfers.

## Relevant sections and figures
Docs: "Decode allocation policy", "Prefill Server Configuration", "Heterogeneous TP with GPU Staging Buffer". PR #47025: "Speed Tests and Profiling", "Known limitations". rq10_feasibility.md Secs. 1b–1c; rq10_ucx_check.txt.

## Claims that still require verification
- UNVERIFIED: whether any caller on main emits BACKGROUND traffic; only the files named above were read.
- UNVERIFIED: the 0.5.23 file:line references against main (the code changes daily), and every PR benchmark number.
- UNVERIFIED: behaviour of Mooncake (RDMA or intra-node) and of true `cuda_ipc` on our node; RQ10 measured only the host-staged TCP fallback.
