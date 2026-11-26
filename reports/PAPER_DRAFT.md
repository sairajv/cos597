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
prefill admission (76 % of the short-request stall), not the KV sender FIFO (4 %).  Across two shared links (Phase III, three nodes)
the tenant's share is the product of its local shares (1/4 with a neighbour at the sender and another at the receiver; 0.11 when the
sender-side neighbour has four lanes), not an equal path-level share (1/3); per-link max-min with demands holds, so a per-link
composition predicts every case within 0.03, and pacing the sender-side neighbour to its two-node entitlement does not restore the
tenant when the receiver is also shared.

## 9. Existing mechanisms and their limitations

Aggregate pacing of the competing tenant (Justitia-style token bucket) or a fabric class: 0 % violations at δ ≥ 25 ms; QP parity:
partial and double-edged; bounded messages: no; deadline/slack ordering of the tenant's own transfers: nothing beyond fairness;
TENT: untested (no code in the pinned wheel).  The burst allowance of the pacer is the open parameter (§7).

Two mechanisms built on these results were then tested against the strongest static baselines (report §12).  *A tenant-level mediator
with a model-chosen burst allowance*, between two real Qwen3-8B tenants on one sending NIC: the token bucket binds exactly as modelled
(the second tenant's 1.2 GB transfers go at 5.7 → 9.6 GB/s as the allowance grows from 32 MB to ≥ 600 MB, and its KV stage costs
+92 → 0 ms, absorbed by its own ~1 s decode-side slack), but the protected tenant's violations are 0–3.5 % of tokens at δ = 50 ms at
every allowance *including unpaced*: a prefill-bound tenant producing ~1 GB/s of KV cannot hurt a neighbour on a 12 GB/s link beyond
the noise floor.  The same bucket on a batch-sending four-lane neighbour at 25 % of the wire shows the knob: allowances up to half the
victim's fair-share transfer time are harmless, ≥ 2× it cost the full per-lane loss, while the neighbour's own batch completion falls
177 → 110 ms.  *Pacing to the path share* when the tenant crosses two shared links: pacing the sender-side neighbour to its two-tenant
share changes nothing (54 % of tokens beyond 50 ms vs 55 % unpaced; +81 ms at 8 k), pacing both neighbours to the path share restores
the contract (0 % beyond 25 ms), and it neutralises a four-lane neighbour (+543 ms → 0 % beyond 50 ms) — sufficient, replicated in the
harness (shares stable to ±0.005), and the classic rate allocation computed with the composed entitlement rather than a new mechanism.

## 10. Compute–communication interaction

Chunked prefill 2048 vs 8192 (Phase II, replicated in Phase III on two pairs): the exposed KV stage of an 8 k request falls from 67 to
2.4 ms, the 4-QP neighbour's cost from +234…+251 to +48…+56 ms per request, at +6 % forward time; the admission stall is unchanged.
The Phase III sweep (chunk 512–8192 x prompts 2–32 k, per-chunk wall-clock transfer timelines) gives the mechanism: **the exposed
communication is the last chunk's KV at the available rate minus whatever compute follows it, not the prompt's KV.**  With 8192-token
chunks the neighbour costs 8 k, 16 k and 32 k prompts +250 ms alike (1.15 GB at 2.7 instead of 6 GB/s) although the longer prompts
move 2–4x more KV, all of it hidden behind the next chunk's compute; 4096 halves the cost, 2048 gives +50 (and +2 ms at 32 k, where a
113 ms trailing chunk hides the last 302 MB), 1024 and 512 hide everything.  The compute price is +2 / +6 / +18–25 / +31–55 % for
4096 / 2048 / 1024 / 512: the knee is between 2048 and 1024.  Sensitivity to interference therefore decreases with context length for
a fixed chunk size, and a request shorter than the chunk cannot be protected by chunking at all (+63…+68 ms for 2 k prompts at every
size ≥ 2048).  On the same-node NVLink pair the burst-duration boundary reproduces in units of the transfer's duration (a 45 ms
transfer tolerates 25 ms windows; the same bytes, 5 ms on NVLink, do not).  **[Phase III, pending: arrival rates 0.5–3 req/s;
admission between chunks with SGLang's shortest-prefill-first policy.]**

## 11. Predictive modelling

Three predictors of a request's first-token excess over its measured isolated execution, all sharing the measured service law
(per-QP max-min on the sending HCA with a lane weight of 1.3 for the KV engine's single queue pair) and a single FIFO KV sender:
**A** average bandwidth (the competitor's run average, whole KV exposed after the forward); **B** rate plus bounded service lag (the
competitor's on/off windows and amplitude as a time-varying rate at a random phase, i.e. a latency-rate server whose lag is the
window); **C** the dependency-aware recurrence (each prefill chunk's KV released when its compute ends, from a per-chunk compute
profile fitted on the isolated runs, FCFS admission from the arrival times).  Prospective mode uses nothing from the predicted run.

Calibration: Phase II (chunk 8192 and 2048; continuous 1/4/8-QP, paced, 250 ms / 1 s bursts).  Held out (33 conditions with a
competitor): the seven burst windows of the Phase III sweep (10 ms–1 s), two more node pairs (one exclusive), and the chunk families
512 / 1024 / 4096 with 2–32 k prompts.  Mean absolute error of the predicted token-violation fraction, in points:

| δ | A | B | **C** |
|---|---|---|---|
| 50 ms | 21.9 | 19.2 | **5.7** |
| 100 ms | 22.9 | 20.9 | **2.4** |
| 250 ms | 12.6 | 12.5 | **3.9** |

A predicts zero violations for every bursty competitor (it sees a 50 % average); B predicts the bursty single-transfer cases within
~5 points but, like A, predicts 91 % at δ = 50 ms for every chunk size where 63 / 60 / 7 / 0 % were measured (4096 / 2048 / 1024 / 512);
C gives 86 / 66 / 0 / 0 % and the 8 k requests' excess within 13 ms (+109 / +52 / +14 / +1 vs +122 / +54 / +6 / +4).  In the harness the time-varying per-QP model explains per-transfer completion to 5 ms (average bandwidth: 16 ms, p95 error
70 ms).  The prospective medians of all three models are biased low by a within-tenant scheduler effect: a short request arriving
during a long request's chunk completes at the end of the long request's transfer whether or not its own transfer queued, a ±100 ms
coin-flip per request that the explanatory mode (measured admission, realized competitor intervals) removes and that never produces a
violation.  The phase-maximum of B/C covers about two thirds of requests at +5 ms: a bound on the service term, not a deterministic
end-to-end bound.

Two terms were added after the full held-out round (39 conditions, including the arrival-rate family near serving capacity, where the
errors rise to 9.0 / 4.4 / 5.3 points because the decode stage absorbs part of the KV delay).  The first is the critical-path view: a
request's first token is late only if the KV stage's growth under the neighbour exceeds the decode-side slack the request had in
isolation; the rule "violates δ iff communication-bound and KV growth > δ" reproduces the measured violation fractions at every rate and
chunk size (δ = 50: 0.74 / 0.67 / 0.71 / 0.44 / 0.44 / 0.15 vs 0.74 / 0.64 / 0.71 / 0.41 / 0.45 / 0.15), and as a one-line addition to C
(an excess smaller than the isolated decode-side slack is absorbed) it lowers the held-out violation-fraction error at δ = 50 ms from
0.07 to 0.03 and the median-excess MAE from 24.9 to 21.6 ms, using only the isolated profile.  The second is composition across
links: a fixed-point bottleneck-structure predictor over every node's egress and ingress, each arbitrating by its own key (per queue
pair at the sending HCA, per source node at the receiving HCA, per process when two receiver processes share a GPU), predicts nine
replicated two-bottleneck conditions with MAE 0.009 of the wire where equal-weight path max-min has 0.079 — the keys are inputs the
predictor cannot discover (the per-process key took a dedicated four-node experiment).  Kingman's G/G/1 formula explains why the
sender-FIFO tail grows faster than the median with load but over-predicts the wait ratio twofold; the explicit FIFO in C is the predictor.

## 12. Discussion, limitations, related work

Limitations: one run per condition (three requests per chunk x length cell); non-exclusive nodes for most serving runs (the exclusive
replication agrees within the repeat spread); one model and one workload family; a software pacer as the isolated execution; a
within-tenant admission coin-flip (±100 ms for short requests arriving during a long chunk) in the noise floor; the prompt's 27-token
unique suffix acts as a trailing chunk; no RoCE.  Offline search with the validated model (Phase III H1): once the competitor's burst
allowance is bounded (≤ 100 ms here) the default chunk meets δ = 50 ms, so no adaptive chunk controller is justified — the cheap knob
is the burst allowance of an existing tenant-level mediator.  Related work: see
related_work/POSITIONING.md, PHASE2_MECHANISMS.md, PHASE3_ABSTRACTIONS.md.
