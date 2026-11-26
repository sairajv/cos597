# Phase II research memo (draft — filled as jobs complete; see PHASE2_REPORT.md for evidence)

Research question: is enforcing a tenant's fair share of communication sufficient to preserve its token-latency isolation in
P/D-disaggregated serving, or is coordination between communication and inference scheduling necessary?

1. **How inaccurate was the analytical isolation baseline?** — For the 8 k-token request it was 39 ms (≈ 4 % of the first-token
   time, 37 % of the extra isolated delay) too optimistic: at half rate the whole 1.15 GB transfer is exposed, not only the 68 ms tail
   visible at full rate. For short requests queued behind a long one it was up to 78 ms too optimistic (p90), for idle arrivals
   7 ms too pessimistic. Consequence: the first campaign's violations against a 1-QP neighbour (14 % of 8 k first tokens > 50 ms)
   disappear against the measured baseline (0 % at δ ≥ 25 ms). (PHASE2_REPORT §2; job 18385527.)
2. **Do meaningful token-latency violations remain against the measured baseline?** — Yes, but only against a neighbour that
   multiplies lanes: a 4-QP neighbour puts 86–88 % of the tenant's tokens more than 50 ms and 18–25 % more than 250 ms beyond the
   measured isolated time (first token +213–222 ms; the 1.15 GB KV at 2.7 GB/s); an 8-QP neighbour 92 % / 74 % / 65 % at 50 / 250 /
   500 ms. A saturating single-QP neighbour produces nothing above the noise floor (1.2 % at δ = 50, the same as the repeat of the
   baseline). (PHASE2_REPORT §3; job 18385528.)
3. **Does enforcing fair tenant bandwidth eliminate them?** — Yes, when the enforcement is on the *tenant's aggregate* (all its
   QPs) or on a per-class arbiter: pacing the 4- or 8-QP neighbour to C/2 in aggregate, or putting the KV engine on its own
   InfiniBand service level, brings the tenant back to 0 % of tokens beyond δ = 25 ms against the measured baseline (KV path
   6.1–6.4 GB/s ≥ C/2). Lane parity chosen by the victim does not (53 % of tokens > 50 ms remain, and it over-takes against a
   1-QP neighbour). (PHASE2_REPORT §4–4.2; jobs 18385526, 18386528, 18386529.)
4. **Is average bandwidth sufficient, or does short-term predictability matter?** — Average suffices only for lane-equal tenants:
   no burst pattern of a 1-QP neighbour at ≤ 100 % load (50 ms … 1 s on/off, 2–4 GB batches) moves a token past the measured
   bound (harness: victim within −5…+7 ms of its C/2 time; serving: 0 % at δ ≥ 50 ms). Short-term service decides as soon as the
   neighbour multiplies lanes: at the same ~5.5 GB/s average, the smooth 4-QP neighbour costs nothing, while 250 ms / 1 s bursts or
   4 GB batches put 36–43 % of tokens > 50 ms and up to 14 % > 250 ms (first-token p90 +139…+258 ms); the harness shows the same
   per transfer (p90 +57 ms, deficit L ≈ 330 MB). The service-deficit model L(s,t) = max(0, r(t−s) − B(s,t)) separates these cases
   where average bandwidth cannot, and says what the mediator must bound: the neighbour's aggregate over intervals shorter than
   the tenant's transfers (a token bucket with a small burst allowance), not its average. (PHASE2_REPORT §4, §5, §5.1, §5.2.)

5. **What causes the short-request blocking observed in SGLang?** — Prefill admission, not the KV sender: a short request arriving
   while an 8192-token chunk is in its forward pass waits for that forward (660–700 ms early in it, 130–190 ms late in it) under
   every transfer-order policy; one arriving during the long request's KV transfer is delayed 1–5 ms. The KV-sender FIFO
   contributes ≤ 50 ms uncontended (4 % of the excess in the frozen runs). The first campaign's "FIFO in the KV sender, 0.7 s"
   is corrected. Chunked prefill 2048 does not remove the stall (SGLang keeps the whole batch budget for the in-progress chunked
   request; +678 ms unchanged) but cuts the tenant's *network* exposure 4x (4-QP neighbour: +49 instead of +234 ms per 8 k
   request) because three quarters of the KV now overlaps compute — the communication term is coupled to the prefill schedule.
   (PHASE2_REPORT §1, §6, §6.1; frozen runs + jobs 18386530, 18386531.)
6. **Does request-level scheduling add value beyond tenant fairness?** — No, not for this workload. Against the 4-QP neighbour,
   least-slack ordering of the tenant's own transfers leaves 82 % of tokens > 50 ms (default 86 %) and raises the 250 ms rate
   from 22 to 34 % by shifting delay onto the long requests; tenant-level fairness alone reaches the noise floor (1.2 %);
   combining both equals fairness alone at δ ≥ 50 ms and is slightly worse at 25 ms. Uncontended, the policies move short-request
   first tokens by ≤ 50 ms either way (§6). (PHASE2_REPORT §7; job 18386530.)
7. **Do the findings generalise to multiple sender nodes?** — Yes, with a refinement that matters for where to put a mechanism:
   per-QP arbitration belongs to the shared *sending* HCA. A 1-, 4- or 8-QP neighbour sending from a third node into the victim's
   receiver leaves the victim exactly its per-sender half (ratio 1.00 to the measured C/2 time, bursts and message sizes
   irrelevant); the same 4-QP neighbour on the victim's own node takes 4/5 of the link (102 ms vs 43). Incast at the receiver is
   benign on this HDR fabric; the shared sender NIC is the place to mediate. Whether the receiver-side arbiter is the switch port
   or the receiving HCA cannot be told from the hosts. (PHASE2_REPORT §8; job 18392997, three nodes.)
8. **Simplest mechanism that solves the measured problem?** — Make the arbiter's unit the tenant instead of the queue pair: either
   a fabric service level per tenant class (zero cost, complete, but classes are scarce and protect only against other classes)
   or sender-side aggregate pacing of each tenant to its entitlement with a bounded burst allowance (Justitia's token bucket,
   here 32 MB chunks at C/N). Both bring the tenant to the noise floor at every δ ≥ 25 ms. Nothing inside the transfer engine's
   ordering is needed. The remaining within-tenant stall (prefill admission) needs a prefill-scheduler change, not a network one.
9. **What remains unsolved by Justitia, Nuska, TENT, FairInference?** — Justitia solves the between-tenant term in kind; what it
   leaves open is the choice of the burst allowance, which Phase II shows is a fairness parameter (equal average with 250 ms bursts
   and more lanes still breaks the bound). Nuska and request-level ordering do not address isolation and cannot help once the share
   is enforced. TENT is untested. FairInference has no communication term and estimates T^ISO; Phase II shows the estimate is off by
   up to 39–78 ms per request and that the exposed communication term is coupled to the prefill chunking (4x), so a composed
   per-stage budget would mis-predict. What none of them covers and this campaign measured: the end-to-end per-token bound with a
   measured isolated execution across GPU + link, and the finding that enforcing the tenant's aggregate link share suffices for it
   while the prefill scheduler, not the network, holds the largest within-tenant term. (related_work/PHASE2_MECHANISMS.md, POSITIONING §6.)
10. **Strongest defensible contribution?** — A measurement result, not a scheduler: (a) a method to measure the isolated
    fair-share execution of a tenant in a real P/D deployment (dedicated GPUs, paced KV sender) and the demonstration that the
    customary analytical baseline mis-states it by 39–78 ms per request; (b) against that baseline, a characterisation of exactly
    which communication interference violates a per-token bound (lane multiplication, and lane multiplication with long bursts at
    equal average) and which does not (anything lane-equal, at any burstiness); (c) the evidence that enforcing the tenant's
    aggregate link share — an existing mechanism — restores the bound, that request-level communication scheduling adds nothing,
    and that the exposed communication term is coupled to the prefill chunking; (d) the correction that the short-request stall in
    SGLang's P/D path is prefill admission, not transfer FIFO.

**Classification.** Outcome **A** for every lane-equal neighbour and for lane multipliers held smoothly to their entitlement;
Outcome **B** at the boundary — a lane-multiplying neighbour that respects its average but bursts, where only a bound on its
short-term service (burst allowance) restores the per-token bound; a documented Outcome-**D** coupling — the tenant's exposure to
the same interference changes 4x with the prefill chunk size, so communication and prefill budgets do not compose independently —
that the measured isolated execution absorbs and an analytical one would not; **not C** (the 2x2 shows no gain from request-level
communication scheduling); and partly **E** for the single-QP neighbour, whose violations were a baseline artefact.

**Recommendation.** Pursue the **characterisation / composition paper**: the measured isolated fair-share execution as the
reference, the precise boundary of when average fairness suffices (lanes × burstiness, with the service-deficit model as the
predictor), the finding that an existing sender-side aggregate mediator or a fabric class is sufficient and that request-level
communication scheduling is not needed, the shared-sender vs incast distinction, and the prefill-chunking coupling. Do not build a
hierarchical communication scheduler. If a systems component is wanted, the evidence points to the *prefill scheduler*
(admission between chunks, the 76 % term) composed with per-tenant link mediation with a bounded burst allowance, evaluated against
the measured baseline — a narrower and better-supported target than a broader end-to-end isolation abstraction.
