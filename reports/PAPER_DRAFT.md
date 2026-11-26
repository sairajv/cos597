# Does Token-Latency Fairness Survive the Network? Measuring and Predicting End-to-End Isolation in Disaggregated LLM Serving

*COS 597L course paper — working draft, started 2026-11-26.  Every number below is from a frozen or Phase III results directory of
this repository; sections marked **[Phase III, in progress]** are being filled as jobs complete and contain no results that have
not been measured.  Established (frozen) results: Adroit (31 Oct 2026), Della (24–25 Nov), Phase II (25 Nov).*

## Abstract (draft)

FairInference defines performance isolation for multi-tenant LLM serving at the token level: a well-behaved tenant's k-th token
must arrive within δ of the time it would take in an isolated execution on the tenant's fair share of resources.  Its mechanisms
cover one GPU.  Prefill/decode disaggregation adds a shared communication path — the KV-cache transfer — that no part of that
contract covers.  We ask whether token-latency fairness survives this path, and, if it does not, whether existing resource-level
abstractions (average bandwidth; bandwidth plus bounded service lag) are enough to predict and restore it.  On two A100 clusters we
measured the communication path from PCIe and NVLink inside one node to GPUDirect RDMA over HDR InfiniBand across nodes, and ran a
real SGLang/Mooncake deployment of Qwen3-8B with a *measured* isolated fair-share execution as the reference.  We find: (1) the
hardware arbitrates among queue pairs, contexts and processes, not tenants, so a tenant that multiplies lanes takes a
disproportionate share and pushes 86–92 % of a neighbour's tokens more than 50 ms past their isolated time; (2) against a lane-equal
neighbour the per-token bound holds at every burstiness; (3) holding the competing tenant to its aggregate entitlement restores the
bound, but only if its burst allowance is shorter than roughly half of the protected tenant's fair-share transfer time — an
empirical boundary we measure from 5 ms to 1 s; (4) the exposed communication term is coupled to the prefill schedule: chunking the
prefill into 2048 tokens cuts the same interference by 4x, so communication and compute budgets do not compose additively; and
(5) **[Phase III, in progress]** a dependency-aware model of prefill chunks feeding a FIFO transfer path predicts first-token excess
and violation rates on held-out burst patterns and chunk sizes where average-bandwidth and rate-latency models do not.

## 1. Introduction and research question

Disaggregated serving (Splitwise, DistServe) runs prefill and decode on different GPUs, often different machines, and moves the
KV cache between them.  Multi-tenant serving systems promise performance isolation; FairInference states it per token:
`T^MT_{i,k} <= T^ISO_{i,k} + δ`, where T^ISO is the token time in an isolated execution on the tenant's fair share.  The KV transfer
is (i) not in FairInference's delay budget, (ii) not controlled by its mechanisms, (iii) arbitrated by hardware and transfer
software among units that are not tenants.  Our question: *does the per-token bound survive the communication path, and can it be
predicted from the resource-level guarantees that networks already offer?*

Contributions (as supported by the evidence so far): a method to measure the isolated fair-share execution of a tenant in a real
P/D deployment and the demonstration that the customary analytical baseline mis-states it by 39–78 ms per request; a
characterisation across three substrates of which communication interference violates the per-token bound and which does not;
the finding that an existing mechanism (aggregate tenant pacing with a bounded burst allowance) restores it, together with the
measured burst-duration boundary; the compute–communication coupling through the prefill chunk size; **[Phase III]** predictive
models and their held-out accuracy.

## 2. Background: FairInference and disaggregated inference

*(from README §1–§4: prefill/decode, KV size 144 KiB/token for Qwen3-8B → 78 MB / 300 MB / 1.15 GB per 512 / 2 k / 8 k-token
request; δ-token fairness; what the KV transfer falls outside of.)*

## 3. A resource-sharing model of the communication path

The unit of arbitration decides the share.  Measured laws: one competing CUDA context = exactly 1/2 of a PCIe or NVLink copy path;
k processes → 1/(k+1); k streams in one process → no change (Adroit, Della same-node).  Across nodes the HCA serves active queue
pairs round-robin with max-min semantics: k QPs → the victim at 1/(k+1) of the wire (2.9x / 4.6x / 7.6x for k = 2 / 4 / 8,
reproduced to 0.02x); a flow below its share keeps its demand; service levels arbitrate before queue pairs and protect a class
against other classes only (two usable classes on this fabric).  Lane multiplication is a property of the *shared sending HCA*: a
multi-QP sender on another node into the same receiver leaves the victim exactly its per-sender half (three-node incast).
A fitted lane weight w ≈ 1.3 for the KV engine's single QP describes the victim's slight advantage (2.7 vs 2.4 GB/s predicted).

## 4. Methodology: the measured fair-share baseline

Tenants as separate processes; deterministic request traces replayed per condition (unique prompts per request and run); in-job
wire calibration; the isolated execution = the tenant alone with dedicated GPUs and its KV sender paced to C/2 by an aggregate
leaky bucket (32 MB sub-batches; rate error ≤ 4 % for transfers ≥ 300 MB; instrumentation overhead ≤ 2 ms); noise floor from a
repeat of the baseline (p99 +14 ms, 0 % of tokens beyond δ = 25 ms, with a structural exception: 3 of 86 requests whose admission
before or after an 8192-token chunk is a race, 248–609 ms).  The analytical baseline T^alone + (N−1) × exposed tail was 39 ms too
optimistic for 8 k-token requests and up to 78 ms for short requests queued behind them; the first campaign's single-QP violations
(14 % > 50 ms) disappear against the measured baseline.

## 5. Characterisation across PCIe, NVLink and InfiniBand

Table of the one-competitor law, the k-unit law, head-of-line blocking inside one engine (102x, removed by 64 MB chunks at 1 %
cost), kernel-based transports (10–13x), reverse-direction traffic (free on PCIe, NVLink and the HCA for copy-engine/RDMA paths),
host-staged vs GPUDirect (host-staged flows do not contend with each other; mixed cases follow per-QP max-min).

## 6. Real token-latency isolation violations

Against the measured baseline (Qwen3-8B, Mooncake, HDR100): single-QP saturating neighbour 1.2 % > 50 ms (= floor); 4 QPs 86–88 %
> 50 ms, 18–25 % > 250 ms (first token +213–222 ms); 8 QPs 92 / 74 / 65 % at 50 / 250 / 500 ms.  Later tokens follow the first.
A compute co-tenant (prefill queueing) produces violations of the same order with 3.5 % of the link in use.

## 7. Why average bandwidth is insufficient

Lane-equal neighbours: no temporal pattern at ≤ 100 % load moves a token past the bound.  Lane-multiplying neighbour at the same
~5.5 GB/s average: smooth 0 %, 250 ms–1 s bursts 36–43 % > 50 ms (Phase II, old generator).  Phase III, repaired generator
(windows realized within 5 %, 50 % duty): windows ≤ 50 ms 0 % at δ = 50; 100 ms 0.6 %; 250 ms 12 %; 500 ms 29 %; 1 s 35 %; at δ = 100 ms
windows ≤ 250 ms are tolerated (0 %) and 500 ms are not (19 %).  The harness gives the per-transfer law behind it: a 4-QP neighbour's
window costs a 256 MB transfer (43 ms at C/2) nothing up to 25 ms, +19 ms (max) at 50 ms, and the full per-QP loss (+44 ms) for the
fraction of transfers that start inside a window from 100–250 ms on; 1 QP costs nothing at any duration; 8 QPs cost +84; the
threshold scales with the victim's transfer time (64 MB: 25 ms; 1 GB: 250 ms).  The service-deficit L(s,t) = max(0, r(t−s) − B(s,t))
separates these cases where average bandwidth cannot.

## 8. Where communication interference originates

Shared sending HCA (per-QP), not the receiver or the fabric (incast gives per-sender halves regardless of lanes); within one tenant,
prefill admission (76 % of the short-request stall), not the KV sender FIFO (4 %).

## 9. Existing mechanisms and their limitations

Aggregate pacing of the competing tenant (Justitia-style token bucket) or a fabric class: 0 % violations at δ ≥ 25 ms; QP parity:
partial and double-edged; bounded messages: no; deadline/slack ordering of the tenant's own transfers: nothing beyond fairness;
TENT: untested (no code in the pinned wheel).  The burst allowance of the pacer is the open parameter (§7).

## 10. Compute–communication interaction

Chunked prefill 2048 vs 8192: exposed KV stage of an 8 k request 67 → 2.4 ms; the 4-QP neighbour costs +49 instead of +234 ms per
request (tokens > 250 ms: 22 → 0 %), at +12 % forward time; the admission stall is unchanged (+678 ms).  **[Phase III, in progress:
chunk sizes 512–8192 x prompts 2–32 k; arrival rates 0.5–3 req/s.]**

## 11. Predictive modelling **[Phase III, first validation round done; chunk / rate / bottleneck families pending]**

Three predictors of a request's first-token excess over its measured isolated execution, all sharing the measured service law
(per-QP max-min on the sending HCA with a lane weight of 1.3 for the KV engine's single queue pair) and a single FIFO KV sender:
**A** average bandwidth (the competitor's run average, whole KV exposed after the forward); **B** rate plus bounded service lag (the
competitor's on/off windows and amplitude as a time-varying rate at a random phase, i.e. a latency-rate server whose lag is the
window); **C** the dependency-aware recurrence (each prefill chunk's KV released when its compute ends, from a per-chunk compute
profile fitted on the isolated runs, FCFS admission from the arrival times).  Prospective mode uses nothing from the predicted run.

Calibration: Phase II (chunk 8192 and 2048; continuous 1/4/8-QP, paced, 250 ms / 1 s bursts).  Held out: the seven burst windows
of the Phase III sweep (10 ms–1 s), a second node pair, and chunk 2048 under the neighbour.  Mean absolute error of the predicted
token-violation fraction over the held-out conditions, in points:

| δ | A | B | C |
|---|---|---|---|
| 50 ms | 10.1 | 5.1 | **3.6** |
| 100 ms | 8.3 | 5.0 | **1.7** |
| 250 ms | 3.6 | 3.4 | **2.9** |

A predicts zero violations for every bursty competitor (it sees a 50 % average); B predicts the bursty single-transfer cases within
~5 points but gives +209 ms for the chunk-2048 condition where +59 was measured (90 % vs 60 % at δ = 50); C predicts both (53 % vs
60 %).  In the harness the time-varying per-QP model explains per-transfer completion to 5 ms (average bandwidth: 16 ms, p95 error
70 ms).  The prospective medians of all three models are biased low by a within-tenant scheduler effect: a short request arriving
during a long request's chunk completes at the end of the long request's transfer whether or not its own transfer queued, a ±100 ms
coin-flip per request that the explanatory mode (measured admission, realized competitor intervals) removes and that never produces a
violation.  The phase-maximum of B/C covers about two thirds of requests at +5 ms: a bound on the service term, not a deterministic
end-to-end bound.

## 12. Discussion, limitations, related work

Limitations: non-exclusive nodes for most serving runs (exclusive replication in progress), one model, one workload family so far,
software pacer as the isolated execution, scheduler race in the noise floor, no RoCE.  Related work: see
related_work/POSITIONING.md, PHASE2_MECHANISMS.md, PHASE3_ABSTRACTIONS.md.
