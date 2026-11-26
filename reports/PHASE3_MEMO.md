# Phase III research memo (working draft — filled as jobs complete; evidence in PHASE3_REPORT.md)

Question: can end-to-end token-latency isolation in P/D-disaggregated serving be predicted and enforced from existing
resource-level guarantees, or does it need a cross-resource abstraction?  Contract kept: `T^MT_k <= T^ISO_k + δ`, T^ISO measured.
Status 2026-11-26 03:40 EST: all phases run (A–H1; H2 not built by decision); 13 jobs, one failed launch (resubmitted), one stalled request.

1. **Largest tested competing burst allowance per δ target?** (serving, 4-QP neighbour at 50 % average, standard trace, one run per
   window) — δ = 25 ms: 50 ms windows (≤ 0.9 % of tokens); δ = 50 ms: 100 ms windows (0.6 %); δ = 100 ms: 250 ms windows (0 %);
   δ = 250 ms: every tested window up to 1 s (≤ 1.7 %, and those are admission-race requests).  Harness law behind it: a window shorter
   than ~half the protected transfer's fair-share time costs nothing measurable (256 MB / 43 ms: ≤ 25 ms windows, p99 excess ≤ 0 even
   against 8 QPs at line rate); longer than the transfer, the per-QP loss applies to the fraction of transfers that start inside a window.
   Empirical boundary on this fabric and workload, not a worst-case guarantee.  (PHASE3_REPORT §2–3, fig_p3_1/2/3.)
2. **Can average bandwidth predict token-latency isolation?** No for any bursty lane-multiplying neighbour: Model A predicts 0 %
   violations wherever the average is ≤ the entitlement and is wrong by 10–31 points of violation rate from 250 ms windows on; it is
   right only for smooth or saturating neighbours.  (§5; held-out: 10 / 8 / 4 points mean error at δ = 50 / 100 / 250.)
3. **Does bounded service lag suffice?** For the communication stage alone, yes: with the neighbour's window and amplitude as a
   time-varying service and a random phase, the harness transfers are predicted to 5 ms MAE and the serving violation fractions
   within ~5 points when the KV is one exposed transfer (8192-token chunks).  It fails as soon as the prefill is chunked (chunk 2048:
   +209 ms predicted vs +59 measured; 90 % vs 60 % at δ = 50), because the exposed bytes are a scheduling outcome.  A single τ does
   not exist across burst lengths: τ grows with the window until it equals the transfer time.  (§2, §5.)
4. **Does the GPU–communication dependency improve predictions?** Yes, decisively where chunking is in play: over 33 held-out
   conditions (burst windows, two more pairs, chunk sizes 512–4096 with 2–32 k prompts) Model C predicts the token-violation fraction
   within 5.7 / 2.4 / 3.9 points at δ = 50 / 100 / 250 ms; A and B are off by 19–23 points at 50 and 100 ms because they predict 91 %
   for every chunk size where 63 / 60 / 7 / 0 % were measured (4096 / 2048 / 1024 / 512).  Arrival rates: see Q5 — the dependency
   model needs one more stage (decode admission) near capacity.
5. **Accuracy on unseen workloads?** Over 39 held-out conditions (burst windows, two more pairs, chunk sizes 512–4096 x 2–32 k
   prompts, arrival rates 0.5–3 req/s) Model C's mean error of the violation fraction is 9.0 / 4.4 / 5.3 points at δ = 50 / 100 / 250 ms
   (A 25 / 27 / 14, B 22 / 25 / 14); 5.7 / 2.4 / 3.9 without the rate family, 27 / 15 / 13 on it: near serving capacity (2–3 req/s, 93 %
   prefill utilisation) the decode server's own first-token latency (300–500 ms, load-dependent) absorbs the KV delay for the median
   request (decode-side time 410 ms isolated vs 272 ms contended at 3 req/s), a cross-stage term the model does not carry.  Per-request
   medians of all prospective models are biased low by a within-tenant admission coin-flip (±100 ms for short requests arriving during a
   long forward; §5), which the explanatory mode (measured admission, realized neighbour intervals) removes (median error −3 … −19 ms).
   The phase-maximum bound covers ~68 % of requests at +5 ms: a statistical statement about the service term, not a deterministic bound.
6. **Chunk size: computation, overlap, isolation?** The exposed communication is the *last chunk's* KV at the available rate minus
   the compute that follows it, not the prompt's KV: with 8192-token chunks a 4-QP neighbour costs 8 k, 16 k and 32 k prompts +250 ms
   alike; 4096 halves it (+110…+123), 2048 gives +48…+56 (and +2 at 32 k, where a 113 ms trailing chunk hides the last 302 MB), 1024
   +25 / ≈ 0, 512 ≈ 0 at every length.  Compute cost +2 / +6 / +18–25 / +31–55 % for 4096 / 2048 / 1024 / 512: the knee is between
   2048 and 1024.  Sensitivity to interference *falls* with context length for a given chunk size.  (PHASE3_REPORT §6, fig_p3_4/6.)
   Arrival rate: chunk 2048 keeps δ = 100 ms at 0–3.5 % at every rate (8192: 46–74 %); the 8192 tail grows with load through the
   sender FIFO (p90 +685 at 2–3 req/s).  Admission between chunks (SGLang `shortest-prefill-first`): admits the short request at the
   next chunk boundary (wait 71 vs 600 ms at 2048) but co-batches it with the long request's chunks, so its first token moves by only
   110 ms; nothing at 8192; network-induced violations unchanged — admission and communication are separate terms.
7. **Do independent resource guarantees compose across bottlenecks?** Not into path-level fairness.  A tenant sharing its sending HCA
   with one neighbour and the receiver's ingress with another gets 1/4 of the wire (equal-weight path max-min: 1/3); a 4-QP neighbour at
   the sender compounds to 0.11 (1/2 × 1/5), 4 QPs at the receiver change nothing (per source node there); max-min with demands holds
   on each link (a 1/3-paced neighbour leaves 2/3; two 1/4-paced ones leave 1/2); **sender-side pacing to the two-node entitlement is not
   enough when the receiver is shared** (A stays at 0.26) — the neighbour must be paced to its path share; bursts on either side obey the
   window law.  A per-link composition (ingress per source node, then per-QP max-min inside the node's allotment) predicts every
   measured share within 0.03, so service-curve composition works link by link — but the *entitlement* it composes is the product of
   local shares, not a tenant-level share of the path.  (PHASE3_REPORT §11, fig_p3_9.)  **H follow-up (§12.2):** replicated on a second
   three-node set with two repetitions (shares stable to ±0.005): per-link composition predicts nine contended conditions with MAE 0.009
   (w = 1; path max-min 0.079); **path-share pacing restores A's 1/3 (0.348) where sender-side pacing to C/2 or C/3 leaves 1/4**, and it
   neutralises a 4-QP neighbour (0.112 → 0.318).  The real KV path does the same: unpaced 55 % of tokens beyond 50 ms (+84 ms at 8 k),
   sender-side pacing 54 %, path-share pacing 0 % beyond 25 ms; a 4-QP neighbour +543 ms → 0 % beyond 50 ms under path-share pacing.
   Four nodes: a flow from A's node to another destination costs A only the egress share (0.51); two single-flow sources give 1/3; three
   sources exposed a harness artefact — two receiver processes on one GPU are time-sliced, so the receiver's keys there are per source
   node *and* per process on a shared GPU (b18b discriminators; `predict_timeslice` MAE 0.023) — which does not arise in the serving path
   (one decode process per GPU) but is the same lesson: every resource arbitrates by its own key, none by tenant.
8. **Generalisation across substrates and regimes?** The boundary reproduces on a same-node NVLink pair (94 GB/s, k processes as the
   lane multiplier) point for point in units of the victim's fair-share transfer time: ≤ 25 ms windows harmless for a 45 ms transfer,
   plateau (1/5) from 250 ms, lane-equal competitor harmless; the same 256 MB that tolerates 25 ms windows on HDR100 is at its plateau at
   25 ms on NVLink because it is a 5 ms transfer there.  Time-varying per-context max-min: MAE 1.1 ms (average bandwidth 10.7).
   (§7.)  Host-staged IB flows do not contend (Della campaign); no RoCE on Della.
9. **Is conventional tenant-level pacing sufficient?** Yes for the between-tenant term, provided (a) its burst allowance is bounded as in
   Q1 (≤ ~half the protected tenant's fair-share transfer time at the δ of interest) and (b) the rate it enforces is the tenant's *path*
   share, not its share of the first link (Q7); the within-tenant admission term is the prefill scheduler's (Phase II) and no network
   mechanism touches it.  **Measured in H (§12.1, §12.3):** with a real second Qwen3-8B tenant (16 k prompts, 8-QP engine) the token
   bucket binds exactly as modelled (B's transfers 5.7 → 9.6 GB/s as the allowance grows from 32 MB to ≥ 600 MB; B's KV cost +92 → 0 ms,
   absorbed by its ~1 s decode slack), but A's violations are 0–3.5 % at δ = 50 ms at *every* allowance including unpaced: a prefill-bound
   tenant (~1 GB/s of KV) cannot hurt a neighbour on a 12 GB/s link beyond the noise floor, so the mediator is correct but unnecessary
   there.  The harness with a batch-sending 4-lane tenant at 25 % of the wire shows the knob: allowances ≤ 64 MB (window ≤ 21 ms, half of
   the victim's 44 ms transfer) harmless, 128 MB partial, ≥ 256 MB the full per-lane loss (+54 … +66 ms), ≥ 512 MB = unpaced, while the
   tenant's own batch completion falls 177 → 110 ms — the model-chosen allowance is the boundary, no sweep needed.
10. **Does an adaptive cross-resource mechanism beat strong fixed policies?** No case for one.  H1 with the five measured profiles: a
    fixed chunk 8192 with the mediator's burst allowance ≤ 100 ms meets δ = 50 ms at 1 %; without a bounded allowance a fixed policy
    robust to 1 s windows needs chunk 1024 (+18 % prefill compute) at δ = 50 and 2048 (+6 %) at δ = 100; a model-selected configuration
    gains nothing over the best fixed one once the allowance is known.  The cheaper knob is the burst allowance of an existing
    tenant-level mediator; adaptive chunking exists for other objectives (six systems, PHASE3_ABSTRACTIONS §3).  (§8.)  **H2 built and
    tested on request (§12):** (i) the model-chosen allowance for a real tenant — correct, unnecessary at this tenant mix (Q9); (ii)
    path-share pacing — sufficient and strictly better than sender-side pacing, but it is the classic rate allocation computed with the
    right (composed) entitlement, not a new mechanism; (iii) a receiver-driven credit controller against static path-share pacing: with continuous neighbours it computes the same shares as
    the static configuration; with a 250 ms-bursting neighbour a 100 ms software loop either reclaims the off windows for the other
    neighbour without protecting A (receiver-link max-min: utilisation +13 %, A's p95 unchanged at 1/4) or, made composition-aware, cuts
    the wrong flow half a burst late (A still 1/4, B2 below static) — a static protective pace (B2 → 1/6) protects A at B2's cost; the
    boundary's timescale (the protected transfer, tens of ms) demands sub-transfer reaction: at 10–25 ms loops the composed controller
    holds A's p95 at its entitlement like the protective static pace (0.30–0.32 vs 0.32) with 1.5–1.8× that pace's throughput for B2 and
    the highest utilisation of any arm (b19c) — the one case where an adaptive cross-resource allocator has headroom (intermittent
    neighbour, two shared resources, sub-transfer reaction time, composition rule built in), gaining utilisation rather than isolation,
    and statistically rather than worst-case (A's maximum completion stays above the static protective arm's); (iv) tail-shaped prefill chunking: two-chunk tails do not help (the first chunk's KV is then the exposed one, +257 ms at
    8 k), tail-4096-1024 lands between uniform 2048 and 1024 at uniform-2048's compute cost (+66 ms), uniform 1024 costs +21 % prefill
    compute for its 2 %; **the geometric schedule (every chunk's KV hidden under the next, half-size chunk's compute) measures as
    predicted: 0.7 % of tokens beyond 50 ms (8 k +2 ms) at uniform 2048's pooled mean compute (373 vs 373 ms mean prefill forward per request;
    uniform 1024: 2 % at 402 ms), and the 512-tail variant 0 % beyond 50 / 1 % beyond 25 at 387 ms.**  *Erratum (Phase IV): per prompt class
    the geometric schedule costs +100 ms (+13 %) of prefill forward on 8 k prompts and +30 ms on 2 k; the pooled-mean equality came from
    co-batching artefacts in the per-request forward times.  Isolation gain confirmed, "same cost" withdrawn (PHASE4_REPORT §4).*  A static, model-selected
    configuration that moves the isolation–cost frontier; whether the decreasing-chunk shape itself is new needs a related-work check
    (the isolation rationale is).
11. **Do we need a new abstraction?** Not a new *mechanism*; the translation needs the execution structure: rate + burst allowance
    (an existing contract) predicts the communication stage, and the dependency model (chunks, FIFO sender, admission) is what turns it
    into a token guarantee.  Outcome B for the stage, C for the translation.  The H follow-up strengthened B: the one addition the data
    asked for is a *term* in the translation, not a mechanism — the decode-side slack of the request in isolation absorbs a smaller KV
    delay (critical-path / slack-stealing view; the rule reproduces the near-capacity violation fractions, and as a one-line addition to
    Model C it lowers the held-out violation-fraction error at δ = 50 ms from 0.07 to 0.03, MAE 24.9 → 21.6 ms).  Kingman's G/G/1
    formula explains the direction of the sender-FIFO tail growth but over-predicts the wait ratio 2× (§12.4).
12. **Strongest defensible contribution vs FairInference, Justitia, Nuska, TENT?** The measured translation from a communication
    service contract to FairInference's token contract in a real P/D deployment: the burst-duration boundary relative to the tenant's
    largest fair-share transfer, the demonstration that average bandwidth cannot and bounded service lag alone cannot (once prefill is
    chunked) predict it, and a small dependency-aware model that does, validated prospectively on held-out windows and chunk sizes;
    plus the within-tenant admission effects that no communication mechanism reaches.  After H: plus the composition result with its
    mechanism-level test — per-link shares multiply along the path, each resource arbitrating by its own key; pacing to the composed
    (path) share restores the token contract in the real deployment where pacing to the first-link share does not — and the negative
    result that a real KV tenant at this link speed does not need a mediator at all.

**Recommendation: B — compositional isolation paper.**  Existing resource-level abstractions — tenant-level pacing with a bounded
burst allowance (Justitia's token bucket), per-QP / per-source max-min as the measured service law, latency-rate service curves — can
be translated into FairInference's token-level contract, but only through an analysis that carries the inference execution structure:
(a) the burst allowance must be set relative to the protected tenant's largest fair-share transfer (< ~half of it: harmless; > it: the
full per-lane loss), measured on two fabrics; (b) the exposed communication is the last prefill chunk's KV minus the trailing compute,
so bandwidth-plus-lag predicts token outcomes only when the KV is one exposed transfer and fails by 20–30 points once the prefill is
chunked, while the dependency-aware model (per-chunk compute profile, FIFO sender, FCFS admission) predicts held-out windows, pairs,
chunk sizes and prompt lengths within 2–6 points at the loads where communication is the binding term; (c) across two shared links the
entitlement composes as the product of local shares, not as a path-level share, and sender-side pacing alone cannot restore it.  No
new mechanism is warranted: the offline search shows that a bounded burst allowance plus the default chunk size meets δ = 50 ms with no
compute cost, that adaptive chunk sizing (which exists for other objectives) has no headroom once the allowance is known, and that
admission-between-chunks and request-level transfer ordering do not touch the network term.  The negative results (average bandwidth;
bounded lag for chunked prefill; path-level max-min; adaptive chunking; near-capacity insensitivity where the decode stage absorbs the
delay) are part of the contribution.  Not **A** because the translation needs more than deployment conditions; not **C** because no
mechanism beat a static rate-and-burst configuration; not **D** because the measured boundaries and the model's held-out accuracy are
not in prior work.  **The H follow-up does not change the recommendation:** both candidate mechanisms were built and measured; the
allowance mediator is correct but unnecessary for a real tenant at this link speed, and path-share pacing is sufficient but is the
classic allocation with the composed entitlement.  Two things were added to the paper's content, not to its mechanisms: the per-request
decode-slack term in the translation (held-out violation error 0.07 → 0.03) and the replicated composition experiment with its serving
counterpart (sender-side pacing 54 % vs path-share pacing 0 %).  The geometric chunk schedule measured as predicted (uniform-1024 isolation at uniform-2048 cost): it is a static configuration the
model selects and it strengthens the H1 claim that the model's job is choosing configurations, not adapting them; the receiver-driven
credit controller achieved work conservation without a better guarantee at a 100 ms loop (b19, b19b) and, at 10–25 ms loops with the
composition rule built in, the protective static pace's isolation with 1.5–1.8× that pace's neighbour throughput (b19c) — a harness
emulation that locates the only regime where adaptivity pays (intermittent neighbour, two shared resources, sub-transfer reaction time)
and shows the gain is utilisation, not isolation.  Neither moves the recommendation from B; b19c is the honest caveat to "no adaptive
mechanism warranted": none is warranted *for isolation*; one may be for utilisation, at transport-credit timescales.
