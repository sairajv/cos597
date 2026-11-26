# Phase III plan — predictive end-to-end performance isolation (Della, from 2026-11-25 22:30 EST)

Central question: **can we predict and enforce end-to-end token-latency isolation from existing resource-level guarantees
(bandwidth, bounded service lag), or does disaggregated inference need a cross-resource abstraction?**  The contract stays
FairInference's `T^MT_{i,k} <= T^ISO_{i,k} + delta`, with T^ISO the *measured* isolated fair-share execution of Phase II.

Each experiment: hypothesis · baseline · controls · expected result · what would weaken it · status. Status and job IDs:
[../EXPERIMENT_STATUS.md](../EXPERIMENT_STATUS.md) §E. Evidence as it arrives: [PHASE3_REPORT.md](PHASE3_REPORT.md).
Frozen: `results/adroit`, `results/della`, `results/della_p2`. New: `results/della_p3`, branch `phase3`.

## Priority order (and why)

1. **A. Controlled replication** of the eight decisive Phase II conditions on one node pair (exclusive if obtainable) — the
   theory of Phases D/E is built on these numbers; they came from non-exclusive nodes with 1–2 foreign jobs per node.
2. **B1. Burst generator repair** — the old generator deadlocked at 20 ms windows and let 1 GB messages turn "50 ms bursts"
   into 95 % busy; nothing in Phase B can be read without a verified pattern.
3. **B2/B3. Burst-duration sweep** (harness, then serving) — Phase II has two points (smooth: 0 %, 250 ms / 1 s: 36–43 % > 50 ms);
   the transition is the quantity a mediator's burst allowance must be set to.
4. **C. Prefill chunk size x context x arrival rate** — the one coupling Phase II found that no resource-level abstraction
   models (4x change of exposure); Model C needs it.
5. **D/E. Models A/B/C, held-out validation** — the intellectual objective; needs A–C.
6. **F. Multiple bottlenecks**, **G. substrates**, **H. offline optimisation / adaptive controller** — conditional on D/E.

## A. Replication (plan `replicate`, slurm/p3_serving.sbatch)

* **Hypothesis.** The Phase II ordering survives on one pair: 1-QP neighbour at the floor; 4 / 8 QPs 85–92 % > 50 ms; aggregate pacing
  of the 4-QP neighbour 0 %; 250 ms / 1 s bursts at equal average 35–45 % > 50 ms; chunk 2048 cuts the 4-QP first-token cost ~4x.
* **Baseline.** In-job B_half (KV sender paced to C/2, calibrated on the KV GPU) per prefill chunk size; H repeat = noise floor;
  A_full as the common absolute reference.
* **Controls.** Same pair, same trace, same stack per block; NIC counters, foreign jobs, chrony offsets, Mooncake transport log recorded.
* **Weakened if** the 4-QP cost or the burst cost differs by more than the Phase II spread (D vs D2: 2 points at 50 ms, 7 at 250 ms).
* Exclusive twin (`_excl`) kept pending while the queue allows; the non-exclusive run is the fallback, with the limitation recorded.

## B1. Burst generator (benchmarks/xnode/xnode_tenants.py)

* **Defect.** Sender and receiver chose windows from their own clocks; receiver stop at `stop_at` raced the sender's last message.
* **Repair.** Sender-driven windows; receiver posts receives until the sender publishes the message count through the rendezvous
  store and sends a terminal message; the sender never starts a message its running estimate says would end after the window;
  one message outstanding; message size ~1/8 of a window's bytes (4–64 MB); per-message and per-burst records; `burst_gbps`
  paces inside a window (amplitude independent of duration).
* **Validation (block b14v).** Neighbour alone at 5 / 10 / 25 / 100 ms and 250 ms at 0.75 C: realized on-duration within 25 % of
  scheduled, busy fraction within 0.1 of the duty cycle, NIC samples > C/2 in > 90 % of on-window samples and < 10 % of off-window
  samples (`analysis/p3_burst.py`, `gen_ok`).

## B2. Harness sweep (blocks b14, b14x)

* **Hypothesis.** Victim excess over its measured C/2 time is ~0 for windows much shorter than the victim's transfer (the per-QP
  share averages out inside one transfer) and saturates at the unpaced per-QP loss (1/(1+k) of the wire for the whole transfer)
  once a window covers a whole transfer; the transition is at window ≈ transfer time at C/2 (46 ms for 256 MB).
* **Expected boundary.** 256 MB victim, 4 QPs: p95 excess < 10 ms for ≤ 10 ms windows, ≈ +57 ms (the b12 value) from 100 ms on.
  64 MB: transition near 10 ms; 1 GB: near 200 ms.  1 QP: no excess at any duration (lane-equal, Phase II).  8 QPs: higher plateau.
* **Model test (trace-driven).** Time-varying per-QP max-min integrated over the realized burst windows should predict each
  transfer within a few ms; average bandwidth (Model A) predicts zero excess for every 50 % neighbour and must fail for long bursts.
* **Weakened if** short windows cost more than the model (per-message or QP-switching effects), or if 1-QP bursts cost anything.

## B3. Serving sweep (plan `burst`)

* 4-QP neighbour, 50 % average, windows 10 / 25 / 50 / 100 / 250 / 500 / 1000 ms; controls smooth C/2 and B/H.  Per token
  Δ and V(δ) for δ ∈ {25, 50, 100, 250, 500, 1000} against B_half, by prompt length; request-level CIs.
* **Expected.** 512-token (78 MB) requests are hurt from ~10 ms windows, 8 k (1.15 GB, 200 ms at C/2) from ~100 ms; the
  token-violation rate at δ = 50 rises from the floor to the 250 ms value (~40 %) between 25 and 250 ms.
* **Output.** Figures: violation rate vs burst duration; heat map duration x δ; largest tested burst allowance per δ target (empirical).

## C1. Chunk size x context (plan `chunk`, stacks 8192+4096, 2048+1024, 512)

* **Hypothesis.** Exposed communication per request ≈ KV of the *last* chunk at the available rate (+ the queue of earlier chunks
  not yet drained): exposure falls with chunk size until the per-chunk transfer time exceeds the next chunk's compute time, after
  which transfers queue and exposure stops falling; compute efficiency falls below ~1024 tokens per chunk.
* **Design.** Open-loop sequence 2 k / 8 k / 16 k / 32 k (3 each, 7 s apart): alone unpaced (compute profile), at C/2 (isolated),
  under a 4-QP neighbour; plus the standard Poisson trace at C/2 and under 4 QPs (admission effects).  Per-chunk timestamps from
  the KV log (`send_chunk`, `enq`, `start`, `sub`, `end`) and the decode-side `transfer_duration` / `entry_time`; chrony offsets recorded.
* **Expected.** Forward time per 8 k request 711 ms (8192) → 795 (2048) → higher at 512; exposed KV stage 67 → 2.4 ms → ~0; under 4 QPs
  the excess falls from +234 ms to a floor set by the last chunk; 32 k prompts expose the queueing regime.
* **Weakened if** exposure does not track the last-chunk size, or if small chunks cost more than ~15 % throughput for < 2x isolation gain.

## C2. Arrival rate (plan `rate`)

* Standard mix at 0.5 / 2.0 / 3.0 req/s (1.0 in `replicate`), baseline and 4-QP neighbour per rate, chunks 8192 and 2048.  Serving
  capacity is calibrated from the measured forward times (mean prefill per request ≈ 0.30 s → ~3.3 req/s).  **Hypothesis.** Near
  capacity the admission term dominates and the network term is partly hidden behind queueing; the optimal chunk size shifts.

## D. Models (analysis/p3_models.py)

* **A (average bandwidth).** X = S / r_avail, r_avail = max(C/N, C − neighbour average).  Strongest version: per-request KV bytes,
  per-chunk pipelining as in the isolated run (only the exposed part counts), r from the realized neighbour average.
* **B (rate-latency).** X ≤ S/r + τ with τ calibrated from the measured maximum service deficit per neighbour pattern (burst length,
  QP count): τ(burst) = min(burst, S/r) · (1 − r_on/r) where r_on = C/(1+k).  Fit on harness; validate on serving.
* **C (dependency-aware).** Recurrence over prefill chunks F_j = max(G_j, F_{j−1}) + X_j with G_j from the isolated compute profile
  (chunk size, context), X_j from a time-varying service (B or the realized windows), decode admission after F_last;
  plus admission wait from the trace (prospective: predicted from the isolated run's schedule; explanatory: measured).
* **Two modes.** Trace-driven explanatory (measured G_j, realized windows) vs prospective (isolated profile, configured neighbour).

## E. Validation

Calibrate on Phase II `main` / `fairshare` / `fairshare2` / `chunk` (8192, 2048; 250 ms, 1 s; 1 req/s) and the replication; hold
out: burst durations 10–100 ms and 500 ms (B3), chunk sizes 512 / 1024 / 4096 (C1), prompts 16 k / 32 k (C1), rates 0.5 / 2 / 3 (C2),
the exclusive pair if it runs.  Metrics: median / p95 absolute error of first-token excess, predicted vs measured violation rate at
δ ∈ {50, 100, 250}, one-sided coverage of the bound, conservativeness (predicted − measured when covering).

## F. Multiple bottlenecks (3 nodes, block b15, after D/E)

Shared sender only / receiver only / both / independent senders / two tenants on one sender / unequal QPs / unequal entitlements
(pacing weights) / smooth vs bursty; path-level weighted max-min as the entitlement model; service-curve composition vs measured.

## G. Substrates

NVLink same-node pair with k processes as lane multipliers and bursty patterns at normalised sizes (`tenants.py` needs a burst
pattern); host-staged IB (`NCCL_NET_GDR_LEVEL=LOC`) burst sweep.  No RoCE on Della (recorded, not assumed).

## H. Offline optimisation

From the measured profiles and the best model: feasible (chunk, rate entitlement, burst allowance) sets per δ, their throughput;
best fixed vs model-selected configuration; adaptive controller only if the headroom exceeds the model's own error.
