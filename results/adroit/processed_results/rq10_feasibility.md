# RQ10 feasibility: real SGLang prefill/decode disaggregation on the 2×A100 PCIe node

Prepared 2026-10-31 on the login node only (no GPU access). Everything marked **unverified** needs the first GPU run.

Paths used below: `SGL = /scratch/network/sv4318/venvs/sglang/lib/python3.12/site-packages/sglang/srt`.
Installed: sglang 0.5.23, torch 2.14.1+cu130, flashinfer-python 0.7.2, transformers 5.19.0, triton 3.8.0;
installed by this task: **sglang-router 0.3.2** (30.7 MB wheel), **mooncake-transfer-engine 0.3.13.post1** (97.9 MB wheel, 322 MB installed),
**nixl 1.5.2 + nixl-cu13 1.5.2** (11 kB + 77.4 MB wheels, ~280 MB installed; the `nixl` meta-package was installed with `--no-deps`
because it otherwise also pulls `nixl-cu12`). Wheels kept in `/scratch/network/sv4318/pip_cache/rq10_wheels/`.
Model snapshot (complete: config.json, generation_config.json, tokenizer.json, tokenizer_config.json, vocab.json, merges.txt, model.safetensors; 1.1 GB):
`/scratch/network/sv4318/hf_cache/hub/models--Qwen--Qwen2.5-0.5B-Instruct/snapshots/7ae557604adf67be50417f59c2c2f167def9a775`
(24 layers, 2 KV heads × head_dim 64, bf16, max_position_embeddings 32768 → **KV = 12 KiB/token**: 512 tok = 6 MiB, 8192 = 96 MiB, 30000 ≈ 352 MiB).

## 1a. Launch commands (1 prefill on GPU0 + 1 decode on GPU1 + LB), sglang 0.5.23

Relevant CLI (defaults): `--disaggregation-mode {null,prefill,decode}` (`SGL/arg_groups/fields/disagg.py:55-58`),
`--disaggregation-transfer-backend {mooncake,nixl,ascend,fake,mori,mooncake_tcp}` default **mooncake** (`fields/disagg.py:65-70`, choices `arg_groups/choices.py:122-129`),
`--disaggregation-bootstrap-port` default **8998** (`fields/disagg.py:81-83`), `--disaggregation-ib-device` (`fields/disagg.py:84-87`).
The bootstrap server (aiohttp, routes `/route`, `/register_dp_rank`, `/query_dp_ranks`, `/health`) runs **inside the prefill process**
(`SGL/managers/disagg_service.py:21-51`, `SGL/disaggregation/common/conn.py:3015-3073`); the Rust registry is off by default (`SGLANG_RUST_SERVER`, `environ.py:2160`).

**There is no `mini_lb.py` / `launch_lb.py` inside the sglang 0.5.23 package** (checked with `find`). The PD load balancer is the separate
`sglang-router` pip package: `python -m sglang_router.launch_router --pd-disaggregation --prefill URL [BOOTSTRAP_PORT] --decode URL ...`
(docs single-node example; `sglang_router/launch_router.py:76-93`), with `--mini-lb` selecting the Python `MiniLoadBalancer`
(`sglang_router/mini_lb.py`: routes `/generate`, `/v1/chat/completions`, `/v1/completions`, `/health`, `/health_generate`, `/v1/models`;
injects `bootstrap_host`, `bootstrap_port`, `bootstrap_room` into every request, lines 387-437). The Rust router is the default.

Exact commands (what `scripts/rq10_launch_pd.sh start` executes; env shown once):

```bash
export HF_HOME=/scratch/network/sv4318/hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export SGLANG_CACHE_DIR=/scratch/network/sv4318/pd_comm_fairness/.cache/sglang   # JIT caches off /home (see risks)
export FLASHINFER_WORKSPACE_BASE=$SGLANG_CACHE_DIR TRITON_CACHE_DIR=$SGLANG_CACHE_DIR/triton XDG_CACHE_HOME=/scratch/network/sv4318/pd_comm_fairness/.cache/xdg
MODEL=/scratch/network/sv4318/hf_cache/hub/models--Qwen--Qwen2.5-0.5B-Instruct/snapshots/7ae557604adf67be50417f59c2c2f167def9a775
PY=/scratch/network/sv4318/venvs/sglang/bin/python

# prefill, GPU0 (default gpu mode "base_gpu_id": both GPUs visible, as in the official docs)
CUDA_VISIBLE_DEVICES=0,1 SGLANG_DISAGGREGATION_NIXL_BACKEND=UCX $PY -m sglang.launch_server \
  --model-path $MODEL --served-model-name rq10-qwen2.5-0.5b --disaggregation-mode prefill \
  --host 127.0.0.1 --port 30000 --disaggregation-bootstrap-port 8998 \
  --disaggregation-transfer-backend nixl --base-gpu-id 0 --enable-metrics --log-requests --log-requests-level 0
# decode, GPU1
CUDA_VISIBLE_DEVICES=0,1 SGLANG_DISAGGREGATION_NIXL_BACKEND=UCX $PY -m sglang.launch_server \
  --model-path $MODEL --served-model-name rq10-qwen2.5-0.5b --disaggregation-mode decode \
  --host 127.0.0.1 --port 30001 \
  --disaggregation-transfer-backend nixl --base-gpu-id 1 --enable-metrics --log-requests --log-requests-level 0
# load balancer (Rust sglang-router, PD mode); add --mini-lb for the Python MiniLoadBalancer
$PY -m sglang_router.launch_router --pd-disaggregation --prefill http://127.0.0.1:30000 8998 \
  --decode http://127.0.0.1:30001 --host 127.0.0.1 --port 8000 --policy round_robin \
  --worker-startup-timeout-secs 600 --worker-startup-check-interval 5
```

`RQ10_GPU_MODE=cvd` gives the strict one-GPU-per-process variant (`CUDA_VISIBLE_DEVICES=0` for prefill, `=1` for decode, no `--base-gpu-id`).
Default is `base_gpu_id` because every intra-node GPU→GPU path here (UCX `cuda_ipc`, Mooncake intra-node transport) uses `cudaIpcOpenMemHandle`
+ peer access, and a device hidden by `CUDA_VISIBLE_DEVICES` cannot be peer-mapped; the docs' single-node examples use `--base-gpu-id 1` for the same reason.
No `--disable-cuda-graph`: the PD role hook already disables the irrelevant phase's graphs (prefill server: decode graphs off; decode server:
prefill graphs off; `SGL/arg_groups/cuda_graph_hook.py:557-575`). Radix cache is forced off on the decode server (`pd_disaggregation_hook.py:127`).
`fake` is rejected on prefill (`pd_disaggregation_hook.py:146`), so it cannot serve a real 1P1D run.

## 1b. Which transfer backend can work here (no GPUDirect RDMA, no internet at runtime)

| backend | what it needs | verdict for this node |
|---|---|---|
| **nixl** (recommended) | pip `nixl` + `nixl-cu13`; UCX is **bundled** in the wheel (`nixl_cu13.libs/libucp,libuct,libucs`, `ucx/libuct_cuda.so`, `libucm_cuda.so`, `libuct_ib*.so`). Agent created with backend from `SGLANG_DISAGGREGATION_NIXL_BACKEND` (default `UCX`, `environ.py:766`), `nixl_agent(...)` + `create_backend(backend, params)` (`SGL/disaggregation/nixl/conn.py:542-629`). KV GPU buffers registered with the agent (`register_buffer_to_engine`, :1972). Intra-node GPU→GPU goes through UCX's `cuda_ipc` transport = CUDA IPC + `cudaMemcpy` P2P over PCIe (our RQ1–RQ8 path); UCX falls back to `cuda_copy` (host-staged) if IPC is not possible. Without `nvidia_peermem`, UCX's IB memory domain will not register CUDA memory, so the HCA is not used for KV (host control traffic may use `rc_mlx5` or `tcp`). | **Most likely to work**; pure pip, import OK on login node, official single-node docs path. Knobs: `--disaggregation-ib-device` only sets UCX `device_list` (:564-594); `UCX_NET_DEVICES` overrides it (:565-569); `UCX_TLS=cuda_copy,cuda_ipc,tcp,sm,self` (env `RQ10_UCX_TLS`) to keep UCX off IB if init misbehaves. |
| **mooncake_tcp** | sglang alias: sets `MC_FORCE_TCP=1`, rewrites backend to `mooncake`, clears ib device (`pd_disaggregation_hook.py:27-44`); wrapper passes empty device name (`SGL/distributed/device_communicators/mooncake_transfer_engine.py:131-136`). Engine init uses metadata `"P2PHANDSHAKE"` (**no etcd/metadata server**, `mooncake_transfer_engine.py:211-217`, `environ.py:885`); Mooncake `transfer_engine_impl.cpp:236-249` installs **only** `TcpTransport` when `MC_FORCE_TCP` is set. Binary confirms strings `MC_FORCE_TCP is set, using TCP transport only`, `TcpTransport`, `cudaMemcpy`, and a device→host staging path (`tcp_transport.cpp` `staging_buffer_allocation_count`). | **Should work** as the conservative fallback; data goes GPU0→host→TCP(loopback)→host→GPU1, so it does *not* exercise the PCIe P2P link under study. Import OK on login node. |
| mooncake_p2p (experimental) | `--disaggregation-transfer-backend mooncake` + `MC_INTRANODE_NVLINK=1` + `SGLANG_MOONCAKE_CUSTOM_MEM_POOL=INTRA_NODE_NVLINK` (docs "recommended for A100"). Mooncake installs `IntraNodeNvlinkTransport` whenever the env var is set (`transfer_engine_impl.cpp:412-449`); despite the name it only requires `cudaDeviceCanAccessPeer()==1` and uses `cudaIpcOpenMemHandle` + `cudaMemcpyBatchAsync` (`intranode_nvlink_transport.cpp:313-360, 175-290`), i.e. exactly the cudaMemcpyPeer path our microbenchmarks measured; sglang keeps the default allocator for this mode (`mooncake/utils.py:94-95`). | **Plausible, unverified**: unknown whether aux/host-memory slices are routed over TCP correctly in this combination (docs say "auxiliary data still via TCP"). Try after nixl works. |
| mooncake (RDMA, `--disaggregation-ib-device mlx5_0`) | Protocol hint `MOONCAKE_PROTOCOL` default `rdma` (`environ.py:887`); with an HCA present Mooncake installs the RDMA transport and must `ibv_reg_mr` the **GPU** KV buffers. Without `nvidia_peermem` that only works via `ibv_reg_dmabuf_mr` (string present in `engine.so`), which needs driver/rdma-core dmabuf support. | **Likely to fail at buffer registration** (`register_buffer_to_engine`, `mooncake/conn.py:424-428`). Kept as an option (`RQ10_BACKEND=mooncake`) only for a quick negative test. |
| fake | moves no KV; decode-only | **Not usable** for prefill (`pd_disaggregation_hook.py:146`). |

Import tests on the login node (import only, no CUDA init; `libcuda.so.1` exists on the login node so loading succeeded):
`import mooncake.engine` OK; `from nixl._api import nixl_agent, nixl_agent_config, nixl_thread_sync_t` OK; `import sglang_router, sglang_router.mini_lb` OK.
Not testable here: `nixl_agent(...)`/`create_backend("UCX")` and `TransferEngine.initialize(...)` (both touch devices).

## 1c. Layerwise / chunked / batched transfer in 0.5.23

* **Granularity = chunked-prefill chunk, all layers at once; not layer-by-layer.** The prefill scheduler enqueues one `TransferKVChunk` per
  chunked-prefill chunk (`SGL/disaggregation/prefill.py:1119-1126` overlap mode `send_kv_chunk(req, last_chunk=False, end_idx=req.tmp_end_idx)`;
  final chunk `:1067-1074`; `_send_kv_chunk` aligns non-final chunks to page boundaries, `:1528-1550`; `CommonKVSender.send` → `add_transfer_request(room, kv_indices, index_slice, is_last_chunk, ...)`, `common/conn.py:2303-2341`).
  `chunked_prefill_size` defaults to **8192** on 60–90 GB GPUs (`arg_groups/memory_hook.py:134-139`), so a 30000-token prompt is 4 chunks → 4 KV transfers; ≤8192 tokens = 1 transfer.
* **Mooncake**: `_send_kvcache_generic` (`mooncake/conn.py:1019-1279`) groups contiguous token slots (`group_concurrent_contiguous`, :1047), builds `(src,dst,len)` blocks
  for **every layer's K and V buffer** (:1155-1169), and by default sends them in **one `batch_transfer_sync_write` call** (`process_layers`, :1200-1204 → `_transfer_data`, :817-824; comment :1221-1223
  "Combining all layers' params in one batch transfer is more efficient"). Per-layer parallel futures exist only with a custom mem pool (:1206-1219, `_await_transfer_futures` :1327-1344), and
  `SGLANG_MOONCAKE_MAX_TRANSFER_BATCH_INDICES>0` slices the index array into ordered sub-batches (:1224-1279; docs call it "one synchronous all-layer Mooncake transfer batch"). Aux/metadata buffers go separately (`send_aux`, :1780).
  Prefill side runs `SGLANG_DISAGGREGATION_QUEUE_SIZE`=4 worker queues (`environ.py:754`) over a thread pool of min(max(4, 0.5·cpu//8), 12) threads (`mooncake/conn.py:324-337`).
* **NIXL**: `_send_kvcache_generic` (`nixl/conn.py:2090-2300`) builds one descriptor list covering all layers (or reuses prepared handles, `make_prepped_xfer`) and posts **one asynchronous NIXL transfer per chunk per peer**
  (`initialize_xfer` + `_post_xfer`); `transfer_worker` (:1602) awaits the handles. Number of underlying UCX operations = number of contiguous runs × 2·layers (48 for this model if the slot range is contiguous; page size default 1, `fields/schedule.py:143-145`).
* **Staging / hetero-TP path** (`SGLANG_DISAGG_STAGING_BUFFER`, `common/staging_buffer.py`, `mooncake/conn.py:688-816`) only applies when prefill/decode TP differ — not here.
* Transfer-size accounting: `get_transfer_metric` = indices × `kv_item_lens_sum` (`common/conn.py:2238-2246`).

## 1d. Timing instrumentation available

* **Request-level timestamps (scheduler, `perf_counter`-based)**: `SGL/observability/req_time_stats.py` — prefill: `set_prefill_bootstrap_queue_entry_time` (`managers/scheduler.py:3501`), `set_bootstrap_done_time` (`prefill.py:436`),
  `set_wait_queue_entry_time`, `set_forward_entry_time` (`scheduler.py:4332`), `set_prefill_transfer_queue_entry_time` (`prefill.py:1074`), `set_prefill_kv_transfer_finish_time` (`prefill.py:1235`), `set_completion_time` (`prefill.py:1245`);
  decode: `set_decode_prealloc_queue_entry_time` (`scheduler.py:3505`), `set_bootstrap_done_time` (`decode.py:1157`), `set_decode_transfer_queue_entry_time` (`decode.py:1875`), `set_wait_queue_entry_time` (`decode.py:2776`), `set_forward_entry_time` (`decode.py:3426`).
  `compute_and_observe_kv_transfer_metrics` (`req_time_stats.py`) yields `latency_ms`, `total_mb`, `speed_gb_s` per request; for NIXL the latency is the real transfer time (`nixl/conn.py:517 reports_transfer_latency=True`, `common/conn.py:2373-2381`),
  for Mooncake it is `completion_time − prefill_transfer_queue_entry_time` ("only captures the last chunk time").
* **`--log-requests`** (`fields/observability.py:36-56`; `--log-requests-level 0..3`, `--log-requests-format text|json`, `--log-requests-target stdout|dir`): prefill-side finish line prints
  `bootstrap_duration, queue_duration, forward_duration, entry_time, transfer_speed=… GB/s, transfer_total=… MB` (`req_time_stats.py:1112-1157`).
* **`--enable-metrics` Prometheus (`/metrics` on each server)**, `observability/metrics_collector.py`: histograms `sglang:kv_transfer_speed_gb_s` (:637), `sglang:kv_transfer_latency_ms` (:643, buckets 1…5000 ms),
  `sglang:kv_transfer_bootstrap_ms` (:682), `sglang:kv_transfer_alloc_ms` (:688), `sglang:kv_transfer_total_mb` (:694), `sglang:decode_deferred_kv_release_seconds` (:626); gauges `num_prefill_bootstrap_queue_reqs`, `num_prefill_inflight_queue_reqs`,
  `num_decode_prealloc_queue_reqs`, `num_decode_transfer_queue_reqs` (:583-607); counters `num_bootstrap_failed_reqs_total`, `num_transfer_failed_reqs_total`, `num_prefill_retries_total` (:668-679). `rq10_client.py` snapshots `/metrics` of both servers before/after each run.
* **Client-visible**: OpenAI streaming chunks carry **no server timestamps**; with `stream_options.include_usage=true` a final `usage` chunk (prompt/completion tokens) is emitted (`entrypoints/openai/serving_chat.py:2767-2797`, `openai/utils.py:250-264`).
  The native `/generate` stream returns `meta_info` with `prompt_tokens`, `completion_tokens`, `finish_reason` and, on the last chunk, `e2e_latency` (`managers/tokenizer_manager.py:2509-2510, 2753`). `rq10_client.py` timestamps every chunk itself (TTFT = first content chunk, ITL = deltas) and supports both APIs (`--api chat|generate`).

## Recommendation

**`nixl` (UCX) as default**, `mooncake_tcp` as the guaranteed-no-RDMA fallback, `mooncake_p2p` as the experimental variant closest to the project's cudaMemcpyPeer measurements.
Reason: nixl is pip-only with UCX bundled, is the documented single-node path, needs neither GPUDirect RDMA nor a metadata server, and its intra-node GPU→GPU path (UCX `cuda_ipc`) is the PCIe P2P copy this project studies; Mooncake's default (RDMA) would need GPU memory registration through the HCA, which this node cannot do.

## Known risks

1. **UCX transport selection (nixl)**: if UCX tries `rc_mlx5` for CUDA memory and fails registration, or `cuda_ipc` is rejected, set `RQ10_UCX_TLS=cuda_copy,cuda_ipc,tcp,sm,self` (and optionally `UCX_NET_DEVICES=lo`); check `UCX_LOG_LEVEL=info` output in `logs/rq10_prefill.log`. `SGLANG_DISAGGREGATION_ENGINE_INIT_TIMEOUT` is 60 s (`environ.py:765`).
2. **CUDA IPC + `CUDA_VISIBLE_DEVICES`**: one-GPU-per-process masking (`RQ10_GPU_MODE=cvd`) can break IPC peer mapping; default mode keeps both GPUs visible and uses `--base-gpu-id` (docs layout).
3. **/home is at 95 % of quota**: sglang/flashinfer/triton/inductor default their JIT caches to `~/.cache/...` (`environ.py:1383`, `2308-2321`); the launch script redirects all of them (`SGLANG_CACHE_DIR`, `FLASHINFER_WORKSPACE_BASE`, `TRITON_CACHE_DIR`, `XDG_CACHE_HOME`) to `/scratch/.../pd_comm_fairness/.cache`. First start pays flashinfer JIT compilation (minutes; nvcc comes from the venv); no internet is needed for sm80 kernels but any attempt to download cubins would fail offline — if the attention backend errors, add `RQ10_EXTRA_ARGS="--attention-backend triton"`.
4. **Ports**: 30000/30001 (servers), 8998 (bootstrap), 8000 (LB); the script aborts if any is in use. The decode server reaches the bootstrap server via the host in the prefill URL given to the router (127.0.0.1). Transfer-engine hostnames come from `get_local_ip_auto()` (`utils/network.py:391-431`; override with `RQ10_HOST_IP` → `SGLANG_HOST_IP`).
5. **Bootstrap/transfer timeouts**: `SGLANG_DISAGGREGATION_BOOTSTRAP_TIMEOUT`/`WAITING_TIMEOUT` = 300 s (`environ.py:759,763`); fine for a 0.5B model.
6. **Router policy/health**: Rust router PD mode with `--policy round_robin`; `/health` on sglang servers runs a health generation (`entrypoints/http_server.py:721-722`), so readiness polling uses 30 s curl timeouts. If the Rust router misbehaves, `RQ10_LB_MODE=mini_lb` uses the Python MiniLoadBalancer with the same CLI.
7. **`ignore_eos`** is passed as an sglang extra field in OpenAI requests (`openai/protocol.py:407`) so exactly `max_tokens` are generated; verify `completion_tokens==32` in the CSV.
8. Mooncake TCP data path is host-staged (not the PCIe P2P link); Mooncake RDMA via `mlx5_0` expected to fail without `nvidia_peermem` unless dmabuf registration works (string `ibv_reg_dmabuf_mr` present).

## Not verifiable without a GPU

Engine initialisation and the transport UCX/Mooncake actually pick; whether `cuda_ipc` is used in `cvd` mode; Mooncake TCP/P2P with GPU buffers; flashinfer JIT compile time and offline behaviour on sm80; router end-to-end streaming; `/metrics` label sets; real TTFT/ITL numbers.

## Login-node validation done (no GPU)

* `bash -n rq10_launch_pd.sh` OK; `rq10_launch_pd.sh env` renders correct commands for nixl / mooncake_tcp / mooncake_p2p / mooncake × {base_gpu_id, cvd}; `fake` is rejected with an explanation; `status`/`stop` run without a stack.
* `rq10_client.py --dry-run` (chat and generate APIs): tokenizer loads offline from the snapshot; prompts hit targets within ±2 tokens
  (512/2047/4094/8192/16384/30000; chat-template overhead = 29 tokens incl. Qwen's default system prompt; 40000 is capped to 32720 = 32768−32−16). ~10 s CPU.
* `python -m sglang_router.launch_router --help` confirms `--pd-disaggregation --prefill URL [BOOTSTRAP_PORT] --decode URL --mini-lb --policy ...` in router 0.3.2.

## Files written

* `scripts/rq10_launch_pd.sh` — start/stop/status/env; backend via `RQ10_BACKEND` (default nixl); prints every command; logs `logs/rq10_{prefill,decode,lb,launch}.log`, pids `logs/rq10_pids.txt`, meta `logs/rq10_launch_meta.json`.
* `scripts/rq10_client.py` — CPU-only streaming probe (chat or generate API), per-chunk timestamps, CSV + `.meta.json` + `/metrics` snapshots.
* `processed_results/rq10_feasibility.md` — this document. Docs consulted: https://docs.sglang.io/docs/advanced_features/pd_disaggregation.md and https://docs.sglang.io/docs/advanced_features/sgl_model_gateway.md (fetched 2026-10-31); Mooncake sources from github.com/kvcache-ai/Mooncake (main).
