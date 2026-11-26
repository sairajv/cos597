# Phase III research memo (working draft — filled as jobs complete; evidence in PHASE3_REPORT.md)

Question: can end-to-end token-latency isolation in P/D-disaggregated serving be predicted and enforced from existing
resource-level guarantees, or does it need a cross-resource abstraction?  Contract kept: `T^MT_k <= T^ISO_k + δ`, T^ISO measured.
Status 2026-11-26 01:20 EST: Phase A closed (non-exclusive and exclusive pairs reproduce Phase II), B done, D/E first round done; C, F, G, H pending jobs.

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
4. **Does the GPU–communication dependency improve predictions?** Yes, where chunking is in play: Model C (per-chunk compute profile,
   each chunk's KV released when its compute ends, one FIFO sender, FCFS admission) predicts held-out violation fractions within
   3.6 / 1.7 / 2.9 points at δ = 50 / 100 / 250 and the chunk-2048 condition (53 % vs 60 %) that A and B miss.  Pending: chunk sizes
   512–4096, prompts 16–32 k, rates 0.5–3 req/s (jobs queued).
5. **Accuracy on unseen workloads?** First round (held-out burst windows 10 ms–1 s, a second node pair, chunk 2048): above.  Per-request
   medians of all prospective models are biased low by a within-tenant admission coin-flip (±100 ms for short requests arriving during a
   long forward; §5), which the explanatory mode (measured admission, realized neighbour intervals) removes (median error −3 … −19 ms).
   The phase-maximum bound covers ~68 % of requests at +5 ms: a statistical statement about the service term, not a deterministic bound.
6. **Chunk size: computation, overlap, isolation?** Replicated: 2048 vs 8192 cuts the 4-QP first-token cost 4.9x (+248 → +51 ms) at +11 %
   forward time for 8 k prompts; the admission stall is unchanged.  Pending: the 512–8192 x 2–32 k sweep, admission-between-chunks
   (`shortest-prefill-first`), arrival rates.
7. **Do independent resource guarantees compose across bottlenecks?** Pending (block b15, three nodes, queued).  Phase II: a tenant
   sharing both its sender's HCA (per QP) and the receiver's ingress (per source node) got 1/4, i.e. the per-link shares multiplied.
8. **Generalisation across substrates and regimes?** Pending (NVLink block queued; host-staged IB does not contend, Della campaign).
9. **Is conventional tenant-level pacing sufficient?** Yes for the between-tenant term, provided its burst allowance is bounded as in
   Q1 (≤ ~half the protected tenant's fair-share transfer time at the δ of interest); the within-tenant admission term is the prefill
   scheduler's (Phase II) and no network mechanism touches it.
10. **Does an adaptive cross-resource mechanism beat strong fixed policies?** First H1 grid (Model C, 8192/2048 profiles): a fixed
    chunk 8192 with the mediator's burst allowance held ≤ 100 ms meets δ = 50 ms at 1 %; without a burst allowance a fixed policy robust
    to 1 s windows needs chunk 1024 (+22 % prefill compute); the model-selected configuration gains nothing over the best fixed one at a
    known allowance.  The cheaper knob is the burst allowance of an existing mediator, not an adaptive chunk size (and adaptive chunking
    already exists for other objectives, related_work/PHASE3_ABSTRACTIONS.md §3).  No adaptive controller is justified so far.
11. **Do we need a new abstraction?** Not a new *mechanism*; the translation needs the execution structure: rate + burst allowance
    (an existing contract) predicts the communication stage, and the dependency model (chunks, FIFO sender, admission) is what turns it
    into a token guarantee.  Outcome B for the stage, C for the translation (provisional).
12. **Strongest defensible contribution vs FairInference, Justitia, Nuska, TENT?** The measured translation from a communication
    service contract to FairInference's token contract in a real P/D deployment: the burst-duration boundary relative to the tenant's
    largest fair-share transfer, the demonstration that average bandwidth cannot and bounded service lag alone cannot (once prefill is
    chunked) predict it, and a small dependency-aware model that does, validated prospectively on held-out windows and chunk sizes;
    plus the within-tenant admission effects that no communication mechanism reaches.

**Recommendation (provisional, to be confirmed by C/F/G):** **B — compositional isolation paper**: existing resource abstractions
(tenant pacing with a bounded burst allowance; per-QP max-min as the service law) translate into token-level guarantees through the
dependency-aware predictive model; no new scheduler.  Fall back to **A** if the chunk / rate / bottleneck families show Model C no
better than B outside the one chunk-size coupling.
