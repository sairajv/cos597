# Phase II report — end-to-end token-latency isolation with a measured fair-share baseline (Della, 2026-11-25 →)

**Question.** Is enforcing a tenant's fair share of communication resources sufficient to preserve its token-latency
isolation in prefill/decode-disaggregated serving, or is additional coordination between communication and inference
scheduling necessary?

**Status.** In progress. Jobs and outcomes: [EXPERIMENT_STATUS.md](../EXPERIMENT_STATUS.md) §D; raw data `results/della_p2/`;
code `serving/sglang/dnf_patch/` (instrumented, paceable, schedulable KV sender), `slurm/p2_serving.sbatch`,
`slurm/p2_incast.sbatch`, `benchmarks/xnode/` (blocks b11–b13), `analysis/p2_*.py`. The frozen Adroit and Della campaigns
([ADROIT_REPORT.md](ADROIT_REPORT.md), [DELLA_REPORT.md](DELLA_REPORT.md)) are untouched; where a Phase II result corrects
an earlier reading, the correction is stated here and the earlier text is left as written.

Conventions as before: hypothesis · configuration · baseline · measured result · evidence · alternatives · limitations.
"Measured" and "proposed explanation" are kept apart.

---

## 0. Setup shared by the serving experiments

Stack: SGLang 0.5.23, Qwen3-8B (144 KiB of KV per token: 78 MB / 300 MB / 1.15 GB per 512 / 2 k / 8 k-token request),
prefill on node N0 GPU 0, decode on node N1 GPU 0, Mooncake 0.3.14 over RDMA (`mlx5_0`, HDR100, GPU memory registered),
`--chunked-prefill-size 8192` (default), triton attention, two exclusive A100-SXM nodes per job. Tenant A: the deterministic
trace of the first campaign (Poisson 1 req/s, prompts 512 / 2048 / 8192 tokens cycled, 48 output tokens, 90 s, seed 11, unique
prompts per request and per run — prefix cache verified per request). Neighbour: `xnode_tenants.py` NCCL GPUDirect flows
on GPU 1 of both nodes, same direction as the KV traffic.

**The KV sender.** SGLang's Mooncake connector enqueues one `TransferKVChunk` per prefill chunk into a `FastQueue` chosen by
the destination session, so with one decode peer every request goes through **one worker thread**, which issues the whole
chunk (all layers' K and V blocks, 72 blocks for 8 k tokens) as **one synchronous `batch_transfer_sync_write`**; nothing is
interleaved and nothing is paced (`conn.py` `transfer_worker` → `_send_kvcache_generic` → `process_layers`). Phase II adds,
without modifying the installed package, a `sitecustomize` hook (`serving/sglang/dnf_patch/dnf_kv_sched.py`) that wraps
`_transfer_data` and `add_transfer_request`: it logs enqueue / dequeue / start / per-sub-batch / end timestamps per request,
splits a request's blocks into sub-batches of `chunk_mb`, paces all sub-batches of the process through one virtual-clock
leaky bucket (`rate_gbps`, `burst_mb`), and can route them through a dispatcher thread that orders the sub-batches of the
*active* requests (fifo / rr / srtf / edf / slack). A JSON control file switches these between conditions without a relaunch.
Measured wire capacity C (10 s NCCL GPUDirect stream in the same job) defines the entitlement C/2 of each of two tenants.

## 1. RQ5 first: where a request waits inside the uncontended stack (frozen data, re-analysed)

*(analysis/p2_rq5_timeline.py; processed_results/p2_rq5_timeline_summary.md; 602 requests from the seven uncontended 8B runs
of the first campaign)*

**Hypothesis (first campaign, DELLA_REPORT §5.4).** The uncontended bimodal first-token time of 512-token requests (63–81 ms,
or 600–920 ms when arriving within ~0.25 s after an 8 k-token request) is "FIFO in the KV sender": the 78 MB send waits behind
the 1.15 GB send of the same tenant.

**Measured.** The SGLang `Finish` lines give per request `request_received_ts`, `forward_entry_time`, `prefill_finished_time`
on the prefill server and `forward_entry_time` (decode start) on the decode server. For the 112 slow 512-token requests
(first token > 150 ms, all of which arrived while an 8 k request's forward pass was running):

| stage | idle-arrival median | excess of the slow requests (median / p90) | share of the summed excess |
|---|---|---|---|
| prefill scheduling wait (received → forward entry) | 3.1 ms | **+495 / +645 ms** | **76 %** |
| forward (co-batched with the long request's last chunk) | 47.5 ms | +34 / +307 ms | 20 % |
| KV stage (prefill finished → decode start) | 8.8 ms | +26 / +28 ms (max +80) | **4 %** |

The same attribution over all 237 requests more than 100 ms slower than their idle median: 512-token 76 / 20 / 4 %, 2 k-token
61 / 33 / 5 %, 8 k-token 64 / 35 / 1 % (scheduling / forward / KV). The prefill server's own `request_finished_ts` *overstates*
the KV stage by up to one forward pass (it is written when the event loop polls the inflight queue, e.g. 575 ms "KV stage" for an
8 k request whose KV had reached the decode 513 ms earlier), which is how the first campaign's reading arose.

**Mechanism (confirmed by the code path, SGLang 0.5.23 `prefill.py`).** The prefill event loop pops the bootstrap queue only
between iterations, and chunked prefill (`chunked_prefill_size = 8192`, `enable_mixed_chunk` off) runs the 8 k request's
single 8192-token chunk as a batch of its own (~0.72 s on one A100); a short request that arrives during that forward is
admitted only when it ends, then co-batched with the long request's 18–29-token remainder (its forward 82 ms instead of 47), and
finally its 78 MB send waits ~20–30 ms behind the tail of the 1.15 GB send in the single FIFO worker.

**Correction.** The within-tenant head-of-line wait reported in DELLA_REPORT §5.4 and §8 Q2/Q5 ("FIFO in the KV sender, up to
0.7 s") is a prefill-scheduling wait with a ~25 ms KV-sender component. The KV-sender FIFO does matter when several requests
pile up (2 k-token requests arriving into an "idle" sender with a backlog: KV stage p90 683 ms in the sender's view, but the
decode-side view shows 32–110 ms; see the table in the summary), and under a neighbour that stretches the long transfer (§2).
**Consequence for the mechanisms:** the first remedy for the uncontended stall is on the compute side (smaller prefill chunks or
admission between chunks), not in the transfer engine; request-level transfer scheduling can only address the ≤ 5 % KV share
uncontended. The Phase II plan `chunk` (`--chunked-prefill-size 2048`) tests this directly.

## 2. RQ1 — measured fair-share isolated baseline *(pending: job 18368794 `validate`)*

## 3. RQ2 — violations against the measured baseline *(pending: job 18368795 `main`)*

## 4. RQ3 — is tenant bandwidth fairness sufficient? *(pending: harness block b12, job 18367810; serving plan `fairshare`)*

## 5. RQ4 — equal average bandwidth vs predictable service *(pending: block b11; plan `fairshare`)*

## 6. RQ5 (continued) — controlled sequences and transfer-order policies *(pending: plan `sched`)*

## 7. RQ6 — hierarchical scheduling *(pending: plan `sched`)*

## 8. RQ7 — three-node incast *(pending: `p2_incast.sbatch`)*

## 9. Limitations (running list)

1. The pacer is a software leaky bucket at sub-batch granularity (default 32 MB ≈ 2.6 ms of wire); the measured "isolated
   half-capacity" execution is therefore an emulation of a dedicated C/2 pipe with on–off service at that granularity, not a
   hardware rate limiter. Its accuracy and its effect on small transfers are measured in plan `validate`.
2. One worker thread per decode peer is SGLang's design; the `spread` option that lets the dispatcher see several requests at
   once changes the queue sharding (by room instead of by destination), which SGLang does for early abort on failed sessions.
3. All Phase II serving runs use Qwen3-8B; the 0.5B negative control of the first campaign is not repeated here.
