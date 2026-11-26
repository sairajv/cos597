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

## 2. RQ1 — a measured fair-share isolated baseline (plan `validate`, job 18385527, della-l08g2 prefill → della-l09g5 decode, non-exclusive nodes)

*(analysis/p2_fairness.py with DNF_P2_PLAN=validate DNF_P2_BASE=paced_half; tables processed_results/p2_validate_*; figures
figures/della_p2/p2_validate_*.png)*

**Construction.** The tenant's KV sender is paced to r = C/2 by the aggregate leaky bucket of `dnf_kv_sched` (32 MB sub-batches,
one 32 MB burst), with the GPUs, model, trace and prompts of every other condition and **no competing traffic**: this is the
isolated execution of a tenant that owns its GPUs and half of the network, i.e. FairInference's isolated configuration extended to
partitioned GPUs plus a shared link (not a reproduction of its single-GPU theorem). C was calibrated in-job with a 10 s NCCL
GPUDirect stream: 11.17 GB/s on GPU 1 of this allocation, which sits on the other socket than the HCA; the KV GPU (GPU 0, NIC-local)
moves 1.15 GB uncontended at **11.8 GB/s** (p10 11.6, p90 11.9; 300 MB at 11.9), so C/2 = 5.59 GB/s is 5 % below half of the KV
path's own capacity — a slightly generous baseline (it lengthens T^ISO by ≤ 10 ms for the 8 k request). Later jobs calibrate on GPU 0.

**Validation of the pacer (per-request rates from the sender log; 86 requests per condition).**

| condition | set rate (GB/s) | sub-batch | achieved, 1.15 GB (median, p10–p90) | 300 MB | 78 MB | first token vs 32 MB pacing (8 k / 2 k / 512, median) |
|---|---|---|---|---|---|---|
| `alone_orig` (pinned SGLang, no patch) | — | — | (not instrumented) | | | 815.6 / 200.5 / 302.2 ms |
| `alone_instr` (patched, unrestricted) | 0 | 32 MB | **11.77** (11.55–11.92) | 11.9 | 11.7 | 811.9 / 200.4 / 304.3 ms: **overhead ≤ 2 ms** (KV stage 67.5 vs 67.5 ms) |
| `paced_half` | 5.586 | 32 MB | **5.80** (5.79–5.80) | 6.4 | 10.7 | 916.8 / 220.2 / 405.5 ms |
| `paced_half_rep` | 5.586 | 32 MB | 5.80 (5.80–5.80) | 6.4 | 10.7 | −0.3 / −0.1 / +0.0 ms (noise floor, below) |
| `paced_half_c8` | 5.586 | 8 MB | 5.64 | 5.7 | 6.5 | +3.8 / +5.1 / +3.6 ms |
| `paced_half_c128` | 5.586 | 128 MB | 6.42 | 11.2 | 11.8 | −14.3 / −12.3 / −1.5 ms |
| `paced_quarter` | 2.793 | 32 MB | 2.91 | 3.3 | 3.4 | +211 / +50 / +207 ms vs paced_half (1.15 GB at C/4: predicted +207) |

The pacer delivers the set rate to within the one-chunk burst allowance (+3.8 % at 32 MB because the first chunk of every transfer
is free; 8 MB chunks give +1 %, 128 MB +15 %); on the wire each 32 MB sub-batch takes 2.8 ms (11.4 GB/s), so the paced transfer
is on–off at the 2.8 ms scale and the link is busy 51 % of the transfer's duration. Transfers shorter than a few chunks (78 MB) are
barely paced at 32 MB and fully paced at 8 MB: the granularity decides which transfer sizes the baseline slows, and a 78 MB
request's first token moves by at most 4 ms between 8 and 128 MB. **The baseline is therefore an emulation of a dedicated C/2
pipe with ≤ 32 MB of burst tolerance, not a hardware rate limiter**; its accuracy for the transfers that matter (≥ 300 MB) is
within 4 % of the entitlement, and the instrumentation itself costs nothing measurable.

**Noise floor.** Two paced-half runs 20 minutes apart (same trace, unique prompts): per-token Δ median −0.1 ms, p95 +9 ms,
p99 +14 ms, max +19 ms; first tokens median −0.1, p95 +8.5; **0 % of tokens beyond δ = 25 ms**. Everything below δ = 25 ms is
inside the floor of this metric on these nodes.

**How wrong was the analytical baseline (memo Q1)?** The first campaign used T^ISO = T^alone + (N−1) × (exposed KV tail). Against
the measured C/2 execution, per request (first token):

| prompt | T^alone | exposed tail alone | analytical T^ISO | **measured T^ISO** (C/2) | measured − analytical: median (p10 … p90) |
|---|---|---|---|---|---|
| 512 tokens | 304 ms | 15 ms | 341 ms | **406 ms** | −7 ms (−24 … **+78**) |
| 2048 | 200 | 31 | 228 | **220** | −9 (−36 … +2) |
| 8192 | 812 | 68 | 880 | **917** | **+39** (−68 … +54) |

For the 8 k request the analytical estimate was **39 ms too optimistic**: at half rate the *whole* 1.15 GB transfer is exposed
(208 ms instead of 103 ms, +106 ms), whereas the estimate only doubled the 68 ms tail that is exposed at full rate — the
pipelining of the chunk's send behind the next chunk's compute does not scale with the rate. For short requests the sign depends
on the arrival state: a 512-token request whose send queues behind a long request's transfer inherits the *doubled* long transfer
in the isolated execution (p90 +78 ms), which the additive estimate ignored; requests arriving into an idle sender are ≈ 7 ms
*slower* in the estimate than measured. The first campaign's violation counts for 8 k requests at δ = 50 ms (14 % against a 1-QP
neighbour, §5.4 of the Della report) are therefore inflated by a ~39 ms baseline error; §3 re-evaluates them.

**First re-evaluation (1-QP neighbour, instrumented engine, same job).** Against the measured baseline the saturating single-QP
neighbour produces **0 % violations at every δ ≥ 25 ms** (first tokens: 8 k −22 ms median, 2 k −2, 512 −1; all tokens p95 +5 ms,
max +10 ms): the KV path received 6.4 GB/s (more than its 5.6 GB/s entitlement, because the single-QP neighbour's demand leaves it
that much under per-QP max-min), so the tenant is strictly *inside* its fair share. The first campaign's "14 % > 50 ms, 1.2 % > 250 ms"
for this neighbour were artefacts of the analytical baseline.

## 3. RQ2 — do the violations survive the measured baseline? (plan `main`, job 18385528, della-l09g3 → della-l09g6, non-exclusive)

*(analysis/p2_fairness.py, DNF_P2_PLAN=main DNF_P2_BASE=B_half; tables p2_main_*; figures fig_p2_2_excess_qps.png, p2_main_violation_vs_delta.png)*

**Configuration.** One instrumented stack; wire C calibrated on the KV GPU at 11.04 GB/s (Mooncake alone moves 1.15 GB at 10.7–11.3 GB/s
on this pair; one and two other users' single-GPU jobs on the two nodes); baseline B = tenant alone, KV sender paced to C/2 = 5.52 GB/s
(achieved 5.73). Conditions in order: B, A (alone, unpaced), C (1-QP neighbour), D (4 QPs), E (8 QPs), H (repeat of B), C2, D2, A2.
Same trace (86 requests, 4128 tokens) in every condition, every request uncached; neighbour throughput 10.5–10.8 GB/s alone.

**Fraction of tokens with T^MT_k > T^ISO_k + δ (all tokens; first-token and later-token rates are within 2 points of each other in every row):**

| condition | δ = 25 | 50 | 100 | 250 | 500 | 1000 ms | first-token Δ median / p95 (ms) | requests with ≥ 1 violation at 50 / 250 ms |
|---|---|---|---|---|---|---|---|---|
| **H** repeat of the baseline (noise floor) | 3.5 % | 3.5 | 3.5 | 0.8 | 0.3 | 0 | −0.1 / +12 | 3.5 % / 1.2 % |
| A alone, full capacity | 1.2 | 1.2 | 1.1 | 0.8 | 0.3 | 0 | −25 / +4 | 1.2 / 1.2 |
| A2 (repeat) | 1.2 | 1.2 | 1.1 | 0.8 | 0.3 | 0 | −24 / +7 | 1.2 / 1.2 |
| **C** 1-QP neighbour (10.8 GB/s alone) | **1.2** | **1.2** | 1.1 | 0.8 | 0.3 | 0 | −4 / +10 | 1.2 / 1.2 |
| C2 (repeat) | 1.2 | 1.2 | 1.1 | 0.8 | 0.3 | 0 | −7 / +12 | 1.2 / 1.2 |
| **D** 4-QP neighbour | 90.9 | **88.3** [95 % CI 82–94] | 63.9 | **25.1** [17–34] | 1.0 | 0 | **+222 / +318** | 91.9 / 30.2 |
| D2 (repeat) | 90.1 | 86.3 [79–92] | 63.9 | 17.8 [11–26] | 1.1 | 0 | +213 / +307 | 90.7 / 23.3 |
| **E** 8-QP neighbour | 96.5 | **91.6** [85–96] | 90.0 | **73.9** [64–83] | **65.1** | 0.1 | **+525 / +729** | 91.9 / 74.4 |

CIs are request-level (cluster) bootstraps over the 86 requests. Per prompt length (first-token Δ, median):

| condition | 512 tokens (78 MB) | 2048 (300 MB) | 8192 (1.15 GB) | KV rate of the tenant (GB/s) | 8 k KV on the wire (ms) |
|---|---|---|---|---|---|
| B (baseline) | 0 | 0 | 0 | 5.7 (paced) | 211 |
| A full | −2 | −24 | −98 | 10.8–11.8 | 107–112 |
| C 1 QP | +1 (p90 +12) | −3 | −18 | **6.3** | 193 |
| D 4 QPs | **+241** (p90 +281) | +63 (p90 +316) | **+236** (p90 +260) | **2.7** | 453 |
| E 8 QPs | **+539** | +284 (p90 +763) | **+525** | **1.6** | 736 |

**The noise floor has a structure.** Three of the 86 requests (idx 50, 51, 73) differ by 248, 248 and 609 ms between the two baseline
repeats: each is a 512- or 2 k-token request arriving 0.14–0.24 s before an 8 k request, and whether it is admitted before or after
that request's 8192-token chunk is a race in SGLang's bootstrap/admission path (the 2 k request of idx 73 arrives 140 ms *earlier*
than the 8 k request and still loses in 8 of 9 runs). These three requests set the 1.2–3.5 % floor at δ ≤ 100 ms and the 0.8 % at
250 ms; every neighbour-free and 1-QP condition sits exactly on that floor. The floor is a property of the compute-side scheduler
(§1), not of the network.

**Result (memo Q2).** Against the measured baseline, **meaningful token-latency violations remain only when the neighbour multiplies
lanes**. A saturating single-QP neighbour produces nothing above the floor at any δ ≥ 25 ms (in two independent runs; the tenant's
KV path keeps 6.3 GB/s > C/2 under per-QP max-min). A 4-QP neighbour makes 86–88 % of tokens more than 50 ms and 18–25 % more than
250 ms late (first tokens +213–222 ms median; the 1.15 GB transfer at 2.7 GB/s takes 453 ms instead of 211); an 8-QP neighbour
makes 65 % of tokens more than 500 ms late. The first campaign's counts were therefore right in kind and wrong in degree for the
lane-multiplying neighbour (44 % > 250 ms against the analytical baseline, 18–25 % against the measured one; 71 % vs 86–88 % at
50 ms — the measured baseline also removed the analytical estimate's short-request optimism), and wrong in kind for the single-QP
neighbour (14 % > 50 ms became 0). Later tokens follow the first token (decode is unaffected; the whole output shifts by the
first-token delay).

**Evidence.** Per-request pairing by trace index; prefix cache 0 % in every condition; sender log per transfer (achieved KV rate
per request as in the table); neighbour rows (10.5–10.8 GB/s); NIC counters on both nodes; co-located jobs recorded
(`logs/job_18385528_env.txt`). **Limitations.** Non-exclusive nodes (foreign GPFS traffic ≤ 0.2 GB/s inbound; C = 11.0 rather
than 12.2 GB/s); one node pair; the within-job repeat (D vs D2: 88 vs 86 % at 50 ms, 25 vs 18 % at 250 ms) is the only repetition of
the 4-QP condition in this plan — the first campaign's three runs of the same condition on other pairs gave the same first-token
cost (+332 ms vs the *analytical* baseline; +236 here vs the measured one, the 96 ms difference being the baseline correction).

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

### 4.1 Mechanisms 3 and 4 in the serving system: fabric service level and QP parity, each against its own measured baseline (plan `mech`, job 18386529, della-l07g3 → della-l07g5, non-exclusive; C = 10.46 GB/s, two other users' jobs per node)

*(analysis/p2_fairness.py with DNF_P2_CONDS; tables p2_mech_sl1_*, p2_mech_qp4_*)*

Two stacks, each with its own paced-half baseline (the plan requires policy-specific isolated references so that a mechanism
cannot look good by worsening the reference): `MC_IB_SL=1` (the KV engine's queue pairs on InfiniBand service level 1, the neighbour
on SL 0) and `MC_NUM_QP_PER_EP=4` (the KV engine with four queue pairs per endpoint, lane parity with the 4-QP neighbour).

| stack | condition | KV rate of the tenant (GB/s) | 8 k first-token Δ vs own baseline, median (p90) | 512 / 2 k Δ | tokens > 50 / 100 / 250 ms |
|---|---|---|---|---|---|
| SL 1 | alone, unpaced | 11.9 | −119 | −6 / −27 | 1.2 % / 1.1 / 0.8 (floor) |
| SL 1 | baseline: alone at C/2 (5.23 set, 5.4 achieved) | 5.4 | 0 | 0 / 0 | 0 |
| **SL 1** | **4-QP neighbour** | **6.1** | **−21 (−1)** | −4 / −4 | **1.2 / 1.1 / 0.8 (floor)** |
| SL 1 | 1-QP neighbour | 6.1 | −24 (+0.4) | −2 / −3 | 1.2 / 1.1 / 0.8 (floor) |
| QP ×4 | alone, unpaced | 10.1 | −108 | −11 / −24 | 0 / 0 / 0 |
| QP ×4 | baseline: alone at C/2 | 5.4 | 0 | 0 / 0 | 0 |
| **QP ×4** | **4-QP neighbour** | **4.2** | **+59 (+71)** | +60 / +17 | **53 % / 2.4 / 1.6** |
| QP ×4 | 1-QP neighbour | **7.9** (over its share) | −73 (−5) | −6 / −16 | 0 / 0 / 0 |

**Reading.** The fabric class is a complete remedy against lane multiplication *by another class*: on SL 1 the 4-QP neighbour costs
the tenant exactly what a 1-QP neighbour costs, and both leave it with 6.1 GB/s > C/2 — nothing above the noise floor at any δ, the
same picture as the 1-QP neighbour in §3. (Its limits are those established in the first campaign and not re-measured here: two
tenants inside one class are back to per-QP arbitration, and the fabric exposed two classes.) Lane parity inside the KV engine is
partial and double-edged, as before: the four-QP engine gets 4.2 GB/s of the 5.2 it is entitled to against the 4-QP neighbour
(the engine's two worker threads do not keep four lanes busy with one request's slices), so 53 % of tokens are still more than
50 ms late (first token +59 ms), while against the ordinary 1-QP neighbour it takes 7.9 GB/s — i.e. it becomes the lane multiplier
and the neighbour the victim. **Memo Q3 (first half)**: a per-tenant lane budget or a per-class arbiter restores the bound; parity
chosen by one tenant does not.

### 4.2 Mechanism 2 in the serving system: the neighbour held to its aggregate entitlement (plan `fairshare`, job 18386528, della-l08g2 → della-l09g5, non-exclusive; C = 11.25 GB/s)

*(analysis/p2_fairness.py with DNF_P2_BASE_DIR=p2_validate: the baseline is the `paced_half` run of the validate job on the SAME node pair,
same trace; tables p2_fairshare_*)*

The neighbour's single NCCL flow with 4 or 8 QPs is paced in software to C/2 = 5.63 GB/s in aggregate (32 MB chunks) — the
sender-side realisation of "allocate bandwidth to logical tenants, independently of their QP count". The tenant's KV sender is
unrestricted (it may borrow).

| neighbour | neighbour average (GB/s) | tenant KV rate, 8 k (GB/s) | first-token Δ vs measured baseline: 8 k / 2 k / 512 median (p90) | tokens > 25 / 50 / 250 ms |
|---|---|---|---|---|
| 4 QPs unpaced (§3, other job) | 10.5 | 2.7 | +236 / +63 / +241 | 91 / 88 / 25 % |
| **4 QPs paced to C/2** | 5.70 | **6.4** | **−14 / −3 / −3** (−2 / +4 / +4) | **0 / 0 / 0** |
| **8 QPs paced to C/2** | 5.71 | 6.3 | −14 / −2 / −4 (−2 / +6 / +4) | 0 / 0 / 0 |
| 4 QPs paced to C/2, **tenant also paced to C/2** (static split) | 5.70 | 5.8 | −1 / +2 / +2 (+9 / +7 / +7) | 1.1 / 0 / 0 |
| 4 QPs, 50 ms on / 50 ms off, 256 MB messages (50 % average) | 5.79 | 6.8 (512-token transfers: **3.0**) | −20 / +2 / −3 (+1 / +17 / **+19**) | 0.8 / 0 / 0 |

**Result (memo Q3).** Holding the lane-multiplying neighbour to its tenant entitlement — by aggregate pacing at the sender, without
touching the victim, the fabric or the engine — **eliminates the violations entirely**: 0 % of tokens beyond δ = 25 ms against the
measured baseline, with the tenant at 6.3–6.4 GB/s (above C/2, because the paced neighbour leaves it the remainder). The static
split (both paced) reproduces the baseline to within the floor (median +2 ms, p90 +9). The 50 ms-bursty 4-QP neighbour at the same
average is still inside the bound (0 % at δ = 50; 0.8 % at 25): over the 200 ms of a 1.15 GB transfer its bursts average out, and
only the 78 MB transfers that fall entirely inside a burst are slowed (their KV rate 3.0 instead of 6.5 GB/s, +15–19 ms at p90) —
too little to cross δ = 25 ms for more than 1 % of tokens. The harness (§4) showed the damaging case is a *longer* burst (250 ms, a
whole victim transfer inside it); the serving-side test of that case is plan `fairshare2` (§5.1).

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

### 5.1 RQ4 in the serving system: lane-equal neighbours at equal average load (plan `fairshare`, same job and baseline as §4.2)

| neighbour (1 QP, ~5.5–6.4 GB/s average unless stated) | busy fraction | tenant KV rate, 8 k (GB/s) | first-token Δ vs measured baseline: 8 k / 2 k / 512 median (p90) | tokens > 25 / 50 ms |
|---|---|---|---|---|
| continuous, unpaced (100 %, 10.7 GB/s) | 1.00 | 6.3 | −19 / −1 / −4 (−2 / +3 / +3) | 0 / 0 |
| smooth, paced to C/2 | 1.00 | 6.4 | −14 / −1 / −2 (+8 / +11 / +9) | 2.3 / 0 |
| 50 ms on / off, 256 MB messages | ≈0.68 | 8.2 | −52 / −5 / −2 (−2 / +7 / +5) | 0.7 / 0 |
| 250 ms on / off | ≈0.60 | 7.3 | −20 / −3 / −4 (0 / +2 / +4) | 0 / 0 |
| 1 s on / off | ≈0.55 | 9.4 | −17 / −2 / −3 (−1 / +4 / +5) | 0 / 0 |
| synchronised 2 GB batches every 0.38 s | ≈0.60 | 6.9 | −26 / −2 / −3 (−2 / +6 / +5) | 0 / 0 |
| synchronised 4 GB batches every 0.76 s | ≈0.60 | 6.8 | −22 / −4 / −5 (−3 / −1 / +3) | 0 / 0 |

**Result (memo Q4, lane-equal part).** With one lane per tenant, *no* temporal pattern of the neighbour at ≤ 100 % load pushes any
token beyond the measured fair-share time by more than the noise floor: per-QP max-min guarantees the tenant at least C/2 whenever
both are active and the whole wire otherwise, so burstiness can only help it (the 1 s-bursty neighbour leaves the tenant 9.4 GB/s on
average). The smooth C/2-paced neighbour is the one with the most tokens past δ = 25 ms (2.3 %, p90 +11 ms): a neighbour that is
*always* present at exactly the entitlement is the tightest case for a tenant whose baseline is exactly that entitlement. The
NIC counters (5 ms samples, 100 ms windows) confirm the neighbours' duty cycles and the tenant's share; foreign traffic on these
nodes ≤ 0.2 GB/s.

### 5.2 RQ4 in the serving system, the decisive case: a lane-multiplying neighbour with long bursts at equal average (plan `fairshare2`, job 18391211, della-l08g4 → della-l09g4, non-exclusive, C = 10.66 GB/s)

*(own baseline `B_half_f2` (5.33 GB/s set, 5.48 achieved) and repeat `H_half_f2`; tables p2_fairshare2_*)*

| 4-QP neighbour | average GB/s | tenant KV rate, 8 k (median; p10) | first-token Δ vs baseline: 512 / 2 k / 8 k median (p90) | tokens > 25 / 50 / 100 / 250 ms |
|---|---|---|---|---|
| baseline repeat (no neighbour) | — | 5.5 | −2 / −1 / 0 (+2 / +5 / +6) | 1.3 / 0 / 0 / 0 % |
| **paced to C/2, smooth** (repeat of §4.2) | 5.3 | 6.0 (5.7) | 0 / −4 / −16 (+6 / +4 / +1) | **0 / 0 / 0 / 0 %** |
| **250 ms on / 250 ms off** (same average) | ≈5.5 | 4.3 (3.4) | +11 / +11 / +27 (**+139 / +70 / +154**) | **48 / 39 / 18.5 / 1.6 %** |
| **1 s on / 1 s off** | ≈5.5 | 6.6 (2.7) | +17 / +50 / +3 (**+258 / +84 / +252**) | 49 / 43 / 29 / **13.9 %** |
| **synchronised 4 GB batches every 0.8 s** | ≈5.5 | 5.1 (3.2) | +14 / −4 / +24 (+151 / +80 / +172; max +1.4…+5.4 s) | 42 / 36 / 21 / 3.5 % |
| paced to 3/4 C, smooth (over its entitlement) | 8.0 | 3.9 | +91 / +23 / +90 (+127 / +115 / +122) | 77 / 69 / 7 / 1 % |

**Result (memo Q4, the lane-multiplying part).** Equal average bandwidth is *not* sufficient when the neighbour has more lanes and
bursts: at the same ~5.5 GB/s average the smooth neighbour costs the tenant nothing at any δ, while 250 ms, 1 s or 4 GB bursts put
36–43 % of its tokens more than 50 ms and 14 % (1 s bursts) more than 250 ms past the measured bound. The medians stay near zero
(most requests fall into the neighbour's idle half and get the whole wire), the tails carry the damage (p90 +139…+258 ms): every
transfer that overlaps a burst runs at 1/5 of the wire, exactly the per-transfer service deficit the harness measured (§4). A
smooth neighbour *above* its entitlement (3/4 C) is a different failure — the tenant's share is simply too small (3.9 GB/s) — and
is separated from the bursty case by the same deficit metric: steady deficit on every transfer versus a bimodal one. The bounded-
service-lag reading is therefore the one that predicts the token outcome where average bandwidth cannot: a tenant is safe when
the neighbour's aggregate is held within its entitlement **over intervals shorter than the tenant's transfers** (a token bucket
with a small burst allowance), not merely on average over seconds. **Evidence.** 7 × 86 requests; neighbour rows (busy fraction and
average per condition); the baseline and its repeat on the same stack (noise floor 1.3 % at δ = 25 ms, 0 at 50); sender log per
transfer (p10 KV rate 2.7–3.4 GB/s under bursts vs 5.7 smooth). **Limitation.** One run per pattern; the 4 GB-batch condition
contains two requests delayed by seconds (a batch of the neighbour queued behind the tenant's own back-to-back transfers), which
drive its 3.5 % tail; non-exclusive nodes.

**Correction to the first campaign.** The "50 ms on / 50 ms off" conditions of the Della report (harness b4 `Bburst50_50ms`, b4h,
and the serving condition `nicburst` in §5.2–5.3) used 1 GB messages, which take 87 ms (206 ms host-staged) and are not
interrupted by the window boundary; their neighbours were **88–97 % busy at 10.5–10.7 GB/s** (measured from the neighbours' own
rows), so those rows describe a near-continuous neighbour, not a 50 % bursty one. The conclusions drawn from them ("bursts
cost the same as continuous") are consistent with this; the label was wrong. Phase II uses 256 MB messages for 50 ms bursts
(block b11b, plan `fairshare`) and reports the busy fraction with every bursty condition. 20 ms windows could not be run: the
harness's burst pattern lets sender and receiver choose windows from their own clocks and the two sides diverge at that scale
(`processed_results/ANOMALIES.md`).

## 6. RQ5 (continued) — controlled sequences and transfer-order policies (plan `sched`, job 18386530, della-l09g3 → della-l09g6, non-exclusive, uncontended)

*(analysis/p2_sequences.py; processed_results/p2_sched_sequences*.csv/.md; figure p2_sched_sequences.png)*

**Configuration.** One request per "tenant" at an exact time (open loop), 32 output tokens; L = 8192-token request (1.15 GB of KV,
~0.71 s forward), S = 512 tokens (78 MB), M = 2048 (300 MB); no network neighbour. Scenarios: s0 S alone; s1 L alone; s2 S at
L + 0.10 s (early in L's prefill); s3 S at L + 0.60 s (late in L's prefill); s4 S at L + 0.84 s and s5 at + 0.90 s (during L's KV
transfer, 0.71–0.81 s); s6 three S at + 0.82 / 0.85 / 0.88 s; s7 S at + 0.30 and M at + 0.50; s8 S then L 50 ms later; s9 two L
50 ms apart, S at + 0.95 s; s10 L, S at + 0.40 and + 0.95 s. The same 25-request sequence was replayed under seven sender
configurations: SGLang's default order (twice, 20 min apart), and the dispatcher with `spread=1` ordering the active requests'
32 MB sub-batches fifo / round-robin / shortest-remaining-first / earliest-deadline / least-slack.

**Short requests' first-token excess over the same request alone (ms):**

| scenario (arrival of S relative to L) | default | default (repeat) | fifo | rr | srtf | edf | slack |
|---|---|---|---|---|---|---|---|
| s2: +0.10 s, during L's prefill | **659** | 683 | 673 | 649 | 701 | 691 | 653 |
| s3: +0.60 s, during L's prefill | 177 | 176 | 175 | **128** | 138 | 139 | 190 |
| s7: +0.30 s, during L's prefill (M follows) | 559 | 580 | 589 | 597 | 586 | 588 | 588 |
| s10: +0.40 s, during L's prefill | 379 | 381 | 379 | **335** | 341 | 343 | 355 |
| s9: +0.95 s, behind two L (2.3 GB queued) | 537 | 528 | 537 | 507 | **494** | 498 | 537 |
| s4: +0.84 s, during L's KV transfer | 1 | 2 | 1 | 5 | −8 | 2 | −6 |
| s5: +0.90 s, during L's KV transfer | 0 | 0 | −2 | −7 | 0 | 2 | 0 |
| s6: three S during L's KV transfer | 26 / 7 / 27 | 27 / 10 / 32 | 24 / 14 / 24 | 29 / **44** / 34 | 27 / **42** / 32 | 25 / 10 / 32 | 26 / 8 / 30 |
| s8: S arrives 50 ms *before* L | −1 | 1 | −4 | 22 | −1 | 1 | −1 |
| s10 second S: +0.95 s | −1 | 1 | −2 | 1 | 4 | 5 | −4 |

Long requests pay nothing for any policy except where two long requests queue (s9: +570–700 ms for both under every policy, the
second L's forward waiting for the first) and s7 (+90–100 ms: L's remainder chunk is co-batched with the M request).

**Reading (confirms §1 with controlled timing).** (i) A short request that arrives while the long request's 8192-token chunk is in
its forward pass waits for that forward to end — 660–700 ms when it arrives early, 130–190 ms when late — under *every* sender
policy: the wait is in the prefill scheduler, and the KV sender's order cannot touch it. (ii) A short request that arrives while the
long request's 1.15 GB transfer is on the wire is **not delayed at all** (+1…+5 ms): its own 50–80 ms forward runs while the 101 ms
transfer completes, and by the time its KV is ready the sender is free. Even three short requests during the transfer lose at most
27–32 ms. (iii) Request-level transfer ordering therefore buys 30–50 ms at best (s3, s10, s9 under rr / srtf / edf — the KV-FIFO
share of the stall) and can cost 20–40 ms (s6, s8 under rr / srtf: interleaving two active transfers delays the one that would have
finished first), with no effect on the dominant term. (iv) The repeat of the default order reproduces every scenario within 5–25 ms.
**Memo Q5**: the short-request blocking in SGLang is prefill admission behind a running 8192-token chunk, with a ≤ 50 ms
KV-sender FIFO component; its remedy is on the compute side (smaller prefill chunks or admission between chunks — plan `chunk`),
not in the transfer engine. **Evidence.** 7 × 25 requests, per-request stage split (sequence tables), sender log with policy tag
per transfer (`S_*_della-l09g3.kvlog.csv`; 204 of 528 fifo sub-batches were issued with two requests active, so the dispatcher
did see concurrent requests). **Limitation.** Uncontended only; under a lane-multiplying neighbour the transfer stage is 4x longer
and the FIFO component grows accordingly (§7, H6 designs).

### 6.1 The compute-side knob: chunked prefill 2048 (plan `chunk`, job 18386531, della-l07g5 → della-l09g5, non-exclusive, C = 10.20 GB/s)

*(same stack with `--chunked-prefill-size 2048`; own paced-half baseline `B_half_c2k` (5.10 GB/s set) and repeat `H_half_c2k`;
tables p2_chunk_*, p2_chunk_sequences*)*

| | chunked prefill 8192 (default; §3, §6) | chunked prefill 2048 |
|---|---|---|
| 8 k request alone: forward / exposed KV stage | 711 / **67 ms** (one 1.15 GB send after the forward) | 795 / **2.4 ms** (4 × 288 MB sends, each behind the next chunk's compute) |
| 8 k isolated fair-share first token (own C/2 baseline) | 917 ms | **828 ms** |
| 4-QP neighbour, 8 k first-token Δ vs own baseline (median / p90) | **+234 / +245** | **+49 / +71** |
| 4-QP neighbour, 2 k / 512 Δ median | +64 / +238 | +60 / +23 |
| 4-QP neighbour, tokens > 50 / 100 / 250 ms | 86 / 64 / 22 % | 64 / **1.3 / 0 %** |
| 1-QP neighbour, tokens > 50 ms | 1.2 % (floor) | 0.3 % |
| baseline repeat H vs B, tokens > 25 / 50 ms | 3.5 / 3.5 % | 0 / 0 % (one race request fewer) |
| short request 0.10 s into a long prefill (s2S) | +659…+683 ms | **+678 ms** |
| short request 0.40 / 0.60 s into a long prefill (s10S / s3S) | +379 / +177 | **+381 / +202** |
| 512-token requests, Poisson trace: median prefill-scheduling wait | 72–99 ms | **174–181 ms** |
| 4-QP neighbour + least-slack sender | — | +67 / +63 / +19 (no gain over FIFO) |

**Reading.** (i) *GPU–communication coupling is first order.* The same neighbour, the same bytes and the same per-QP arbitration
cost the tenant 234 ms per 8 k request with 8192-token chunks and 49 ms with 2048-token chunks, because the smaller chunks let
three quarters of the KV leave while the GPU is still computing: the exposed communication term is not a property of the network
share alone but of how the prefill scheduler slices the request. A delay model with an independent communication budget would
mis-predict either configuration by a factor of ~4; the measured C/2 execution absorbs this automatically (its own isolated time
also falls by 90 ms), which is one more reason to measure T^ISO rather than estimate it. (ii) *The compute-side knob does not fix
the admission stall.* With 2048-token chunks the long request still occupies every scheduler iteration until its last chunk
(SGLang gives the in-progress chunked request the whole token budget of the next batch and admits new requests only when it
leaves budget), so a short request arriving during its prefill waits exactly as long (+678 ms), and under the Poisson trace the
512-token requests' median scheduling wait *doubles* (more iterations to wait behind). Removing the stall needs admission between
chunks — a budget reserved for new arrivals or a time-based batch budget in FairBatching's style — which is a change to the prefill
scheduler, not to the transfer engine. (iii) The least-slack sender again adds nothing (+67 vs +49 ms for 8 k).
**Evidence.** 8 conditions, own baseline and repeat, sequences; sender log per chunk (4 main transfers per 8 k request, 288 MB
each). **Limitation.** One chunk size besides the default; the throughput cost of smaller chunks (8 k forward 795 vs 711 ms,
+12 %) is part of the trade-off and is reported, not optimised.

## 7. RQ6 — is a hierarchical scheduler necessary? (plan `sched`, job 18386530, della-l09g3 → della-l09g6, non-exclusive, C = 11.08 GB/s)

*(analysis/p2_fairness.py with DNF_P2_BASE_DIR=p2_main — the measured baseline B of §3 on the same node pair; and with
DNF_P2_BASE=H6_slack_half — the policy-specific isolated reference; tables p2_sched_* and p2_sched_slackref_*)*

Four designs on the standard trace against the 4-QP neighbour (the one case in which violations survive the measured baseline):

| design | between tenants | within the tenant | tenant KV rate (GB/s) | first-token Δ vs B: 512 / 2 k / 8 k median | tokens > 25 / 50 / 100 / 250 ms (common reference B) | vs the slack policy's own C/2 reference: > 50 / 250 |
|---|---|---|---|---|---|---|
| default | per-QP arbitration | SGLang FIFO, whole request | 2.7 | +238 / +64 / +234 | 91 / **86** / 64 / **22 %** | 83 / 21 |
| deadline only | per-QP arbitration | least slack first, 32 MB sub-batches, rooms spread over 8 workers | 2.6 | +218 / +65 / **+274** | 86 / **82** / 60 / **34 %** | 81 / 36 |
| **fair sharing only** | neighbour paced to C/2 in aggregate | SGLang FIFO | 6.0 | −3 / −6 / −11 | **1.2 / 1.2 / 1.1 / 0.8 %** (floor) | 6.7 / 0 |
| combined | neighbour paced to C/2 | least slack first | 5.9 | −1 / +0 / −2 | 5.7 / 1.2 / 1.1 / 0.8 % | 1.1 / 0 |
| policy-specific references | — | least slack, alone unpaced / alone at C/2 | 9.4 / 5.6 | −3 / −20 / −82 (unpaced) | 0 / 0 / 0 / 0 (unpaced, vs B) | — |

**Result (memo Q6).** Request-level transfer scheduling adds nothing that tenant-level fairness does not already provide, and on
its own it cannot help: with the neighbour taking four lanes the tenant has 2.6–2.7 GB/s whatever order it sends in, and the
least-slack policy merely moves the delay from the short requests (512-token Δ 238 → 218 ms) onto the long ones (8 k Δ 234 → 274
ms; 72 % of their tokens > 250 ms instead of 3 %), leaving the token-violation fraction unchanged at δ = 50 ms and raising it at
δ = 250 ms (22 → 34 %). Once the neighbour is held to its entitlement, the FIFO engine is already at the noise floor (1.2 % at
δ ≥ 25 ms); adding the dispatcher on top costs a few points at δ = 25 ms (5.7 %, the interleaving overhead of §6) and nothing
else. Against the slack policy's *own* isolated reference the ordering is the same (the slack reference is 2–4 ms faster per token
than B, so "fair sharing only" shows 6.7 % at δ = 50 against it and "combined" 1.1 % — a reference effect, not a mechanism effect;
both are reported so that neither design is favoured by its reference). **The hierarchical design is not needed for this
workload**: the simplest mechanism that removes the measured problem is one that gives the tenant its aggregate share of the
link (sender-side pacing of the neighbour, or a fabric class), and no scheduling inside the tenant was found that improves on
FIFO once that holds. **Evidence.** 6 × 86 requests; sender logs with policy per transfer; neighbour rows; B from job 18385528 on the
same pair (its repeat H agrees with it to the 1.2–3.5 % floor, §3). **Limitations.** One workload (Poisson 1 req/s, three prompt
lengths); one neighbour type; the within-tenant policies could only act on the KV stage, which §6 showed to be a minor part of the
tenant's own queueing — a workload whose transfers queue behind each other for longer (higher rate, longer prompts) might
separate the policies; see §10.

## 8. RQ7 — three-node incast (block b13, job 18392997, N0 = della-l08g4, N1 = della-l09g4, N2 = della-l09g5; non-exclusive, 3 GPUs per node; C = 12.18 GB/s N0 → N1)

*(analysis/p2_xnode_servicelag.py; table p2_xnode_servicelag.csv rows `xnode_b13`; figure fig_p2_8_incast.png)*

**Setting.** Victim A: 256 MB GPUDirect transfers N0 GPU 0 → N2 GPU 0 (random arrivals, period 0.25 ± 0.15 s, 43 clean arrivals);
references alone (22.1 ms) and paced to C/2 (43.3 ms). Neighbour B sends into the same receiver N2 either from the **third node N1**
(contention at N2's ingress or in the fabric, not at A's NIC) or, as control, from A's own node N0 GPU 1 (the shared-sender case of
every earlier block). HCA LIDs 0xd2 / 0xde / 0xe1, SM LID 0xba; the switch path between them is not observable from the hosts.

| neighbour | from | A median / p99 (ms) | ratio to measured C/2 | B GB/s | reading |
|---|---|---|---|---|---|
| 1 GB continuous, 1 QP | N1 (incast) | 43.5 / 43.8 | **1.00** | 11.4 | per-sender half at the receiver |
| 1 GB continuous, **4 QPs** | N1 (incast) | **43.5 / 44.0** | **1.00** | 11.4 | **lane multiplication by another sender takes nothing** |
| 1 GB continuous, **8 QPs** | N1 (incast) | **43.5 / 44.0** | **1.00** | 11.4 | same |
| 4 QPs paced to C/2 | N1 | 41.7 / 42.1 | 0.96 | 6.1 | |
| bursts 50 ms on/off (1 GB msgs, ≈ 95 % busy) / 250 ms on/off | N1 | 43.4 / 45.3 ; 43.3 / 44.1 | 1.00 ; 1.00 | 10.7 ; 6.4 | no burst effect |
| 4 MB messages continuous | N1 | 39.2 / 39.8 | 0.90 | 9.2 | gap filling, as before |
| A on SL 1 vs 4-QP B on SL 0 | N1 | 38.0 / 39.6 | 0.88 | 11.1 | class gives A slightly more than half |
| B from the receiver node N2 → N1 (A's receiver sending) | N2 | 22.2 / 23.7 | 0.51 | 10.7 | full duplex: receiver's egress is free |
| **control: 1 GB continuous, 1 QP** | **N0 (shared sender)** | 43.5 / 44.7 | 1.00 | 10.1 | two-node result reproduced |
| **control: 4 QPs** | **N0 (shared sender)** | **102.4 / 103.8** | **2.36** (1/5 of the wire) | 10.4 | the per-QP effect, as in §3 and the first campaign |
| B from N1 **and** B2 from N0 (three flows into N2) | both | 86.6 / 87.5 | 2.00 (1/4 of the wire) | 6.1 + … | A shares N0's egress with B2 per QP (1/2) and N2's ingress with N1 per sender (1/2 of that) |

**Result (memo Q7).** The two-node findings generalise with one important refinement: **per-queue-pair arbitration is a property of the
shared sending HCA, not of the fabric or the receiver.** When the lane-multiplying neighbour sends from another node into the same
receiver, the victim gets exactly its per-sender half whatever the neighbour's QP count (1, 4 or 8 lanes: 43.5 ms, ratio 1.00 to
the paced reference), and neither burstiness nor message size nor a service level changes that by more than ±10 %. The whole
lane-multiplication problem of §3–§4 is reproduced on the same trio the moment the neighbour moves onto the victim's node (4 QPs
from N0: 102 ms, 1/5 of the wire). With both present, the victim pays both arbiters in sequence (1/4). **Where the receiver-side
arbiter sits cannot be established from end hosts** (switch egress port towards N2, or N2's HCA receive side; both are credit-based
on InfiniBand and both would be per-input-port / per-source fair); the hosts' counters show only the result. The consequence for a
disaggregated deployment: a decode node fed by several prefill nodes is protected per prefill node by the fabric; a prefill node
whose NIC is shared by several tenants' engines (or by a tenant and another tenant's bulk traffic) is where tenant-level mediation
is needed — and it is the sender side, where Justitia-style pacing and the KV engine's own queue pairs live. **Evidence.** 14 runs,
43 clean arrivals each, per-process NCCL logs (transport and QP count), neighbour rows, 5 ms NIC samples on all three nodes.
**Limitations.** One repetition; non-exclusive nodes (one other user's single-GPU job on N0 and on N1); three GPUs per node, so
the N0-side neighbour used GPU 1 (NIC-local on these nodes) and B2's receiver GPU 2; two senders only (no larger fan-in); no
RoCE; the first two attempts at this block failed for harness reasons (`ANOMALIES.md`) and were not measurements.

## 9. Limitations

1. **The baseline is an emulation.** The pacer is a software leaky bucket at sub-batch granularity (32 MB ≈ 2.8 ms of wire, one
   free chunk per transfer): the measured "isolated half-capacity" execution is a dedicated C/2 pipe with on–off service at that
   granularity and a 32 MB burst tolerance, not a hardware rate limiter. Its rate error is ≤ 4 % for transfers ≥ 300 MB and it barely
   paces 78 MB transfers (§2); the first token of a 78 MB request moves ≤ 4 ms between 8 and 128 MB chunks.
2. **Non-exclusive nodes.** No two fully idle A100 nodes became available in 5 h; every Phase II job shared each node with 1–2 other
   users' single-GPU jobs. Their GPFS traffic on the same HCA was measured at ≤ 0.2 GB/s inbound in the serving runs (up to 0.8 GB/s in one harness
   run) and ≤ 0.002 GB/s outbound (`foreign_*_gbps`), the calibrated C varied 10.2–11.3 GB/s between jobs (vs 12.2–12.3 on the exclusive nodes of the first
   campaign), and the uncontended harness run of job 18385526 carried a 72 ms outlier. Every plan carries its own in-job baseline
   and co-located jobs are recorded; the one cross-plan baseline (fairshare vs validate) uses the same node pair.
3. **Capacity C.** Jobs 18385526/18385527 calibrated on GPU 1 (cross-socket on those allocations: 11.2–11.5 GB/s vs the KV GPU's
   11.8); later jobs calibrate on the KV GPU. The entitlement C/2 is therefore 2–5 % generous in the early jobs, which lengthens
   T^ISO by ≤ 10 ms for the 8 k request.
4. **Noise floor includes a scheduling race.** Three of 86 trace requests are admitted before or after an 8 k request's chunk at
   random (Δ 248–609 ms between two baseline repeats); they set a 1.2–3.5 % floor at δ ≤ 100 ms and 0.8 % at 250 ms in every
   comparison. Violation fractions at or below that floor are not evidence of anything.
5. **Repetition.** Key conditions were repeated once within a job (B/H, C/C2, D/D2, A/A2; the sequence trace twice) and the 4-QP
   and 1-QP neighbours across 4–5 jobs on 4 node pairs with consistent results; most mechanism conditions have one run.
6. **One workload, one model.** Poisson 1 req/s, 512 / 2 k / 8 k prompts, 48 output tokens, Qwen3-8B; the 0.5B negative control, higher
   rates, 16–32 k prompts, mixed tenants and multiple inference tenants (the compute co-tenant of the first campaign) were not
   repeated here. Within-tenant policies were tested on a workload whose transfers rarely queue behind each other; a heavier one
   could separate them (§7).
7. **Engine scope.** The `spread` option changes SGLang's queue sharding (by room instead of destination); the dispatcher adds ~5
   points at δ = 25 ms from interleaving; neither is production code. TENT remains untested. Mooncake only.
8. **Burst generator.** 20 ms windows could not be run (sender/receiver window disagreement, `ANOMALIES.md`); the first campaign's
   50 ms conditions were ~95 % busy (corrected in §5).
9. **Fabric.** InfiniBand HDR100 with two usable service-level classes; no RoCE; the switch-level path is unknown (no UMAD access).

## 10. What was not done

Workload generalisation (context 16–32 k, output lengths, arrival rates, three or more tenants, unequal entitlements), the
Nuska-style borrowing mediator (work-conserving tenant allocation; only static pacing of the neighbour was tested, with the
victim free to borrow), admission-between-chunks in the prefill scheduler (identified as the remedy for the dominant within-tenant
term), and RoCE. All planned blocks ran; the first two incast attempts failed in the harness (ANOMALIES.md) and were repeated.
