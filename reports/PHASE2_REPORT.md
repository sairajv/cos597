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

## 4. RQ3 in the NCCL harness — aggregate pacing of a lane-multiplying neighbour (block b12, job 18385526, della-l09g3 → della-l09g5, non-exclusive nodes)

*(analysis/p2_xnode_servicelag.py; processed_results/p2_xnode_servicelag.csv; figure p2_xnode_servicelag.png)*

**Setting.** Victim A: 256 MB GPUDirect transfers, random arrivals (period 0.25 s ± 0.15 s, 43 clean arrivals); wire C calibrated
in-job at 11.54 GB/s (lower than the 12.2–12.3 GB/s of the exclusive-node jobs: these nodes each host another user's single-GPU
job whose GPFS reads cross the same HCA, measured at 0.17–0.20 GB/s inbound on the receiving node and 0.001 GB/s on the sending
node; recorded per run as `foreign_*_gbps`). Measured fair-share reference: A alone paced to C/2 = 5.77 GB/s → **46.1 ms** (p99
46.9). Entitlement of each tenant r = C/2; deficit = completion time − bytes / r.

| neighbour B (GPUDirect, continuous 1 GB unless stated) | B average GB/s (busy fraction) | A median / p90 / p99 (ms) | deficit median / p90 / max (ms) | reading |
|---|---|---|---|---|
| 4 QPs, unpaced | 10.5 (1.00) | 103.1 / 105.7 / 107.0 | **+57 / +59 / +61** | lane multiplication: A at 1/5 of the wire (as §3.2/§3.6 of the Della report) |
| **4 QPs, paced to C/2 in aggregate** | 5.78 (1.00) | **41.4 / 43.9 / 49.5** | −5 / −3 / +4 | **entitlement restored** whatever the lane count |
| 8 QPs, paced to C/2 in aggregate | 5.78 (1.00) | 41.5 / 46.4 / 49.2 | −5 / 0 / +3 | same |
| A paced to C/2 **and** B 4 QPs paced to C/2 (static split) | 5.78 (1.00) | 46.3 / 47.5 / 49.1 | 0 / +1 / +3 | equals the paced reference: no borrowing, no loss |
| 4 QPs, paced to 3/4 C | 8.66 (1.00) | 75.9 / 78.8 / 83.3 | +29 / +32 / +38 | max-min: A gets the remainder (~3.4 GB/s) |
| 4 QPs, bursts 250 ms on / 250 ms off (same average as C/2) | 6.51 (0.60) | **62.0 / 103.4 / 104.1** | +16 / **+57** / +58 | average within entitlement, but every transfer that meets a burst is at 1/5 of the wire |
| 4 QPs, "50 ms on / 50 ms off" with 1 GB messages | 10.8 (0.99) | 101.9 / 103.8 / 104.3 | +55 / +57 / +58 | **not a 50 % pattern** (see the correction below): a 1 GB message takes 87 ms |
| 4 QPs, 50 ms on / 50 ms off with **256 MB** messages (block b11b, job 18386532, C = 12.02, paced-half reference 44.2 ms) | 7.53 (0.67) | 45.8 / **67.0** / 70.0 | +1 / **+22** / +26 (35 % of transfers > reference + 10 ms; L p90 134 MB) | same mechanism at the 50 ms scale: median unharmed, every transfer that meets a burst pays |

**Result.** Mechanism 2 of the plan — holding the neighbour to its tenant entitlement by pacing its aggregate across all its QPs
— gives the victim its fair share exactly (within −5…+4 ms of the paced reference at p99) against 4 and 8 lanes, at no cost to
the neighbour's entitled throughput; it is the sender-side counterpart of the per-class service level of the Della report §3.7,
without needing a fabric class. **But average entitlement is not enough**: the neighbour that respects its average (6.5 GB/s over
the run, within a 250 ms burst allowance) still takes the victim to 1/5 of the wire for the transfers that overlap its bursts
(p90 +57 ms = the unpaced loss), i.e. the victim's service deficit over a burst, L = r·Δt − B = 5.77 GB/s × 0.25 s − 0.25 s × C/5
≈ 0.86 GB per burst (measured per-transfer L up to 334 MB for a 256 MB transfer), is what the transfer pays, not the average.
The static split (both paced) is lossless here because A never needs more than C/2; borrowing is not exercised by this workload.

## 5. RQ4 in the NCCL harness — equal average, different burstiness (block b11, same job)

Lane-equal neighbours (1 QP each) at ~50 % average load, victim as above (paced-half reference 46.1 ms; uncontended 22.0 ms
median but p99 57.9 / max 71.9 ms on these shared nodes — the uncontended run, not the paced one, carried the node's noise):

| neighbour pattern | B average GB/s (busy fraction) | A median / p90 / p99 / max (ms) | ratio to paced-half (median) | deficit p90 / max (ms) |
|---|---|---|---|---|
| continuous (100 %) | 10.4 (1.00) | 43.6 / 45.2 / 48.1 / 48.2 | 0.95 | −1.4 / +1.6 |
| smooth, paced to C/2 | 5.78 (1.00) | **41.1** / 43.8 / 47.6 / 48.2 | 0.89 | −2.7 / +1.6 |
| 250 ms on / off | 6.44 (0.66) | 43.5 / 45.6 / 50.3 / 51.4 | 0.94 | −0.9 / +4.9 |
| 1 s on / off | 5.84 (0.56) | 42.1 / 44.1 / 46.5 / 47.7 | 0.91 | −2.4 / +1.2 |
| synchronised 2 GB batches every 0.37 s | 5.85 (0.59) | 43.3 / 45.3 / 47.4 / 47.4 | 0.94 | −1.2 / +0.9 |
| synchronised 4 GB batches every 0.74 s | 5.92 (0.59) | 43.4 / 45.0 / 50.1 / 52.5 | 0.94 | −1.5 / +6.0 |
| "50 ms on / off", 1 GB messages | 9.52 (0.95) | 43.6 / 46.6 / 53.0 / 53.8 | 0.95 | +0.1 / +7.3 |
| 50 ms on / off, **256 MB** messages (b11b, C = 12.02, reference 44.2 ms) | 7.53 (0.68) | 39.8 / 45.0 / 45.4 / 45.5 | 0.90 | +0.3 / +0.8 |

**Result.** With one lane per tenant, no temporal pattern at equal average pushes the victim's 256 MB transfers more than
4–7 ms (p99) beyond the measured C/2 time: whenever the two QPs are both active the HCA gives the victim at least C/2, and when
the neighbour is idle the victim gets the wire. Short-term service variability of a *lane-equal* neighbour therefore stays
inside the fair-share allowance at this transfer size (the first campaign's b4 conclusion, now with a real 50 % duty cycle,
5 ms counters and the deficit metric). The service-deficit model distinguishes the two cases of §4 and §5 where average bandwidth
cannot: the bursty 4-QP neighbour and the smooth C/2 neighbour deliver the same average, and only L separates them.

**Correction to the first campaign.** The "50 ms on / 50 ms off" conditions of the Della report (harness b4 `Bburst50_50ms`, b4h,
and the serving condition `nicburst` in §5.2–5.3) used 1 GB messages, which take 87 ms (206 ms host-staged) and are not
interrupted by the window boundary; their neighbours were **88–97 % busy at 10.5–10.7 GB/s** (measured from the neighbours' own
rows), so those rows describe a near-continuous neighbour, not a 50 % bursty one. The conclusions drawn from them ("bursts
cost the same as continuous") are consistent with this; the label was wrong. Phase II uses 256 MB messages for 50 ms bursts
(block b11b, plan `fairshare`) and reports the busy fraction with every bursty condition. 20 ms windows could not be run: the
harness's burst pattern lets sender and receiver choose windows from their own clocks and the two sides diverge at that scale
(`processed_results/ANOMALIES.md`).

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
