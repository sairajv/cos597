# Phase III report — predictive end-to-end performance isolation (Della, 2026-11-25 22:30 →)

**Question.** Can token-latency isolation in P/D-disaggregated serving be predicted and enforced from existing resource-level
guarantees (average bandwidth; bandwidth plus bounded service lag), or does the inference execution structure have to enter the
translation from communication guarantees to token guarantees?  Contract: FairInference's `T^MT_k <= T^ISO_k + delta` with the
measured isolated fair-share execution of Phase II as `T^ISO`.

**Status.** In progress.  Plan and hypotheses: [PHASE3_PLAN.md](PHASE3_PLAN.md); job status: [../EXPERIMENT_STATUS.md](../EXPERIMENT_STATUS.md) §E;
raw data `results/della_p3/`; code `benchmarks/xnode/xnode_tenants.py` (burst protocol), `run_xnode_sweep.py` (b14*),
`slurm/p3_*.sbatch`, `analysis/p3_burst.py`, `analysis/p3_models.py`.  Frozen campaigns untouched.  Conventions as before:
hypothesis · configuration · baseline · measured · evidence · alternatives · limitations; "measured" and "proposed explanation" kept apart.

---

## 1. B1 — the burst generator, repaired and validated (job 18398452, della-l08g4 → della-l09g1, non-exclusive)

**Defect (Phase II).** Sender and receiver of the synthetic neighbour chose on/off windows from their own clocks and the receiver
stopped at a wall-clock deadline; at 20 ms windows the two sides diverged and the flow deadlocked; 1 GB messages were not interrupted
by a window boundary, so "50 ms bursts" were 88–97 % busy (PHASE2_REPORT §5, ANOMALIES).

**Repair.** Sender-driven windows; the sender never starts a message whose running time estimate ends after the window; it publishes
the total message count through the rendezvous TCP store and sends terminal messages; the receiver posts receives until that count,
with no clock agreement.  One message outstanding by default (`depth` adds bounded pipelining, below); message size ≈ 1/8 of a
window's bytes (4–64 MB).  Every message and every realized window is recorded (`*_B.csv`, `*_B_bursts.csv`, `realized` in the meta);
`burst_gbps` paces inside a window so amplitude and duration can be varied independently.

**Measured (block b14v, neighbour alone, 4 QPs; and every b14/b14x neighbour row).**

| scheduled window (on = off) | realized on, mean / max (ms) | realized off, mean / min (ms) | busy fraction | in-burst rate (GB/s) | average (GB/s) | NIC 5 ms samples > C/2: inside on / inside off windows |
|---|---|---|---|---|---|---|
| 5 ms, 4 MB messages | 4.5 / 5.7 | 5.5 / 4.3 | 0.45 | **5.6** | 2.5 | (5 ms sampler cannot resolve) |
| 10 ms, 8 MB | 9.6 / 10.8 | 10.4 / 9.2 | 0.48 | **7.6** | 3.7 | 0.47 / 0.00 |
| 25 ms, 32 MB | 23.7 / 26.2 | 26.3 / 23.8 | 0.47 | 10.7 | 5.1 | 0.96 / 0.00 |
| 100 ms, 64 MB | 95.7 / 99.4 | 103.7 / 100.6 | 0.49 | 10.8 | 5.2 | 0.88 / 0.00 |
| 250 … 1000 ms, 64 MB (with victim) | 238–975 / 243–990 | 259–1015 / 257–1011 | 0.49–0.53 | 10.7–11.0 | 5.2–5.8 | 0.93–0.97 / 0.07–0.09 |

Windows are realized to within 5 % of the schedule at every duration, duty cycles within 0.05 of 0.5, no deadlock down to 5 ms, and
the NIC counters show the link above C/2 only inside the scheduled windows.  **One limitation found:** with one outstanding message
the per-message NCCL launch/synchronisation cost caps the in-burst rate of small messages (4 MB: 5.6 GB/s; 8 MB: 7.6; 32 MB and
above: 10.7, i.e. line rate for 4 QPs).  The 5 and 10 ms points of b14 are therefore short *and* low-amplitude (average load 2.5–3.7
GB/s instead of ~6); block b14d repeats them with `depth = 4` (four messages outstanding, CUDA-event completion) — job 18399786.
Realized loads are reported with every burst condition and no condition is called "equal average" unless its average is.

**Depth 4 (block b14d, job 18399786, della-l08g4 → della-l08g6, C = 12.2 GB/s).** With four messages outstanding the generator reaches
line rate inside every window: in-burst 11.4 / 11.7 / 11.9 / 11.8 / 11.7 GB/s and average 5.4 / 5.7 / 5.7 / 5.6 / 5.7 GB/s for 5 / 10 /
25 / 50 / 100 ms windows (duty 0.48–0.49, realized on-window means 4.8 / 9.7 / 23.9 / 47.7 / 96.1 ms, NIC samples above C/2 in 94–99 %
of the on-window samples at ≥ 10 ms).  The generator is therefore validated from 5 ms to 1 s at 50 % duty and line-rate amplitude.

## 2. B2 — burst-duration isolation boundary in the harness (blocks b14, b14x, job 18398452; C = 12.24 GB/s GPUDirect, `NET/IB/0/GDRDMA`)

*(analysis/p3_burst.py; tables processed_results/p3_b14_runs.csv, p3_b14_transfers.csv; figures fig_p3_b14_boundary.png, fig_p3_b14_validation.png)*

**Setting.** Victim A: 256 MB (default), 64 MB or 1 GB GPUDirect transfers at random arrivals (period 0.25 s ± 0.15, 43 clean arrivals;
1 GB: period 0.5 ± 0.2, 29), GPU 0 → GPU 0; neighbour B on GPU 1 of both nodes, same HCA, on/off windows at 50 % duty and line-rate
amplitude unless stated.  References in-block: alone 26.9 ms (256 MB), paced to C/2 **43.4 ms** (p99 44.1); 64 MB 10.7 ms; 1 GB 175.1 ms.
Excess = completion − paced-C/2 median.  Controls: 4-QP continuous (100 %): **+57 ms** (1/5 of the wire); 4-QP smooth paced to C/2: +0.4
(p99 +1.3).

| neighbour window (ms on = off) | avg GB/s | 256 MB victim: excess median / p95 / p99 / max (ms) | transfers > ref + 10 / 25 / 50 ms | max deficit vs C/2 (ms) |
|---|---|---|---|---|
| 5 (4 MB msgs, 6.3 GB/s in-burst) | 2.7 | −13.7 / −13.0 / −12.0 / **−11.5** | 0 / 0 / 0 | −12 |
| 10 (8 MB, 7.8 GB/s) | 3.6 | −11.8 / −9.0 / −6.8 / −6.0 | 0 / 0 / 0 | −6 |
| 25 (32 MB, 10.4 GB/s) | 4.6 | −10.7 / −3.6 / −3.2 / **−3.1** | 0 / 0 / 0 | −3.5 |
| 50 | 4.9 | −5.2 / **+13.0** / +16.6 / +19.0 | 0.21 / 0 / 0 | +18.5 |
| 100 | 5.0 | −3.2 / **+42.4** / +44.4 / +44.6 | 0.42 / 0.33 / 0 | +44 |
| 250 | 5.2 | −15.8 / +43.1 / +43.7 / +44.0 | 0.49 / 0.49 / 0 | +44 |
| 500 | 5.5 | −15.5 / +43.6 / +43.9 / +43.9 | 0.51 / 0.51 / 0 | +44 |
| 1000 | 5.8 | −14.8 / +43.2 / +43.8 / +43.8 | 0.49 / 0.49 / 0 | +43 |
| continuous 4 QPs (control) | 11.4 | +57.3 / +58.6 / +60.0 / +60.1 | 1 / 1 / 1 | +60 |
| smooth C/2, 4 QPs (control) | 6.1 | +0.4 / +1.1 / +1.3 / +1.4 | 0 / 0 / 0 | +0.9 |

**Result (256 MB, 4 QPs).** Windows up to 25 ms — shorter than ~60 % of the victim's fair-share transfer time (43 ms) — leave *every*
transfer at or below its measured fair-share time (p99 excess ≤ −3 ms): the per-QP share averages out within one transfer, and the
victim borrows the idle half.  At 50 ms the worst transfers pay +19 ms (those that spend their whole 43 ms inside a window); at 100 ms
the damage reaches its plateau value for a third of the transfers; from 250 ms on, exactly the fraction of transfers that start
inside a window (≈ the 50 % duty) pays the full plateau, **+44 ms** = the transfer at 2.9 GB/s (the in-burst per-QP share, slightly
above the 1/5 of a saturating neighbour because the bursting neighbour runs at 10.7 rather than 11.4 GB/s), and the median is
*better* than the fair share (−15 ms) because the other half of the transfers see an idle link.  The violation fraction at any
δ ≤ 40 ms is therefore a step from 0 to ~0.5 between 25 and 250 ms, and 0 for δ ≥ 50 ms at every duration — the plateau is bounded
by the per-transfer loss, not by the burst length.

**Short windows at line-rate amplitude (b14d, depth 4; same victims and references, C = 12.2 GB/s, paced-half 43.5 / 10.6 ms).**

| neighbour window | 256 MB victim, 4 QPs: excess p95 / max (ms) | 256 MB, 8 QPs | 64 MB victim, 4 QPs |
|---|---|---|---|
| 5 ms (avg 5.4–5.6 GB/s) | −6.6 / **−6.2** | −6.0 / −5.6 | −0.9 / −0.7 |
| 10 ms (5.7) | −5.6 / −5.2 | | +3.3 / +6.7 |
| 25 ms (5.7–5.8) | +0.6 / **+0.9** | +0.4 / +0.5 | **+11.7 / +13.6** (plateau) |
| 50 ms (5.6) | **+22.3** / +22.5 | | |
| 100 ms (5.7) | +49.1 / +56.0 (plateau; in-burst 11.7 GB/s leaves the victim 2.6 GB/s) | | |

The depth-1 conclusion stands at full amplitude: a 4- or 8-QP neighbour at 50 % duty and line rate is harmless to a 256 MB
transfer (43 ms at C/2) for windows up to 25 ms, costs about half the plateau at 50 ms and the plateau from 100 ms; a 64 MB transfer
(10.6 ms) is harmless at 5 ms, pays +7 ms (max) at 10 ms and the plateau at 25 ms.  **Rule of thumb (empirical, this fabric):
windows shorter than ~half the protected transfer's fair-share time cost nothing measurable; windows longer than the transfer
cost the full per-QP loss for the fraction of transfers that start inside a window.**

**QP count, transfer size, amplitude (b14x).**

| victim | neighbour | window 25 ms | 100 ms | 250 ms | 1000 ms |
|---|---|---|---|---|---|
| 256 MB | **1 QP** | p95 −8.6, max −5.6 | +2.7, max +4.1 | −0.7, max +0.1 | −0.7, max −0.6 |
| 256 MB | **8 QPs** | p95 −1.1, max +0.8 | **+59**, max +66 | **+84** (plateau = 1/9 of the wire: 127 ms) | +84 |
| **64 MB** (10.7 ms) | 4 QPs | p95 **+7.0**, max +8.2 | +12.9, max +37 | +11.5, max +12.7 (plateau +12 = 23 ms) | +12.4 |
| **1 GB** (175 ms) | 4 QPs | p95 **−30**, max −27.5 | **−9.8**, max −7.9 | **+90**, max +90 (half the transfer inside a window) | **+182** (plateau: 357 ms, 1/5) |
| 256 MB | 4 QPs, 250 on / 125 off at 0.75 C (50 % avg) | | | p95 +49, max +76 | |
| 256 MB | 4 QPs, 250 on / 750 off at line rate (25 % avg) | | | p95 +45, max +115 | |
| 256 MB | 4 QPs, 100 on / 50 off at 0.75 C (50 % avg) | | +43 (same plateau) | | |

*Reading.* (i) A lane-equal neighbour is harmless at every duration (Phase II, now down to 25 ms windows).  (ii) The window length
that starts to hurt scales with the victim's transfer time: 64 MB (11 ms at C/2) pays from 25 ms windows, 256 MB (43 ms) from 50 ms,
1 GB (175 ms) only from 250 ms — and a 1 GB transfer is *helped* by 25–100 ms bursts (−30 … −8 ms p95: the idle half is worth more than
the busy half costs).  (iii) The plateau is the per-QP share for the part of the transfer inside a window: 1/(w + k) of the wire, so
8 QPs cost +84 where 4 cost +44.  (iv) Lowering the amplitude to 0.75 C at the same average does not help (p95 +49 vs +43): the victim
is below its entitlement for as long as the window lasts whatever the neighbour's exact rate, and shorter off-windows leave fewer
transfers an idle link; lowering the duty to 25 % at full amplitude leaves the plateau and lowers the fraction that pays (0.2 vs 0.5).
Burst *duration relative to the victim's transfer* is the variable, not the average load and not the amplitude.

**Trace-driven model check (per victim transfer, 2 022 transfers, 36 conditions incl. b14d).** Time-varying per-QP max-min — tenant at
C·w/(w+k) while the neighbour's realized window is on, C while off, integrated over the transfer from its actual start (w = 1.3
from the serving calibration) — predicts completion with MAE **5.4 ms**, median error +0.5, p95 +21.5 (worst: 8-QP long bursts, where
the victim gets somewhat more than its lane share).  Average bandwidth (Model A: rate = max(C − avg, lane share)) has MAE 15.8 ms and
p95 error 70 ms: it predicts zero excess for every 50 % neighbour and misses the whole plateau.  (`p3_b14_summary.md`.)

**Evidence.** 40 runs, 43 (29) clean arrivals each; per-message and per-burst neighbour records; 5 ms NIC samples on both nodes;
`NET/IB/0/GDRDMA` in every run; references in the same job.  **Alternatives.** The plateau's 2.9 GB/s (vs 2.5 saturating) could be
the victim's lane weight or the bursting neighbour's lower in-burst rate; both are in the model through w and the realized amplitude.
**Limitations.** One run per point (43 transfers); non-exclusive nodes (one other user's job per node, recorded); 5 and 10 ms points
at reduced amplitude (b14d repeats them at line rate); three generator windows over-ran once each (64 MB victim runs at 25/100 ms,
amplitude run at 250 ms: max realized window 35 / 144 / 407 ms, means on schedule; the pacing re-check has been fixed for later runs).
**Next.** The same durations in real serving (plan `burst`, §3) and the serving-level boundary per δ.

## 3. B3 — burst duration in real serving (plan `burst`, job 18398455, della-l09g3 → della-l09g4, non-exclusive; C = 11.32 GB/s)

*(analysis/p2_fairness.py with DNF_P2_DIR=.../p3_burst DNF_P2_BASE=B_half; tables processed_results/p3_burst_*; one other user's job per node)*

**Configuration.** Standard trace (Poisson 1 req/s, 512 / 2 k / 8 k prompts, 48 output tokens, 86 requests), chunked prefill 8192,
in-job baseline B_half (KV sender paced to C/2 = 5.66 GB/s, achieved 5.7–6.2) and its repeat H; neighbour: one 4-QP NCCL flow on GPU 1
with the repaired generator, windows 10 … 1000 ms on = off, line-rate amplitude, message size per window as in §1; smooth control (4 QPs
paced to C/2).  Realized neighbour average: 3.3 (10 ms), 4.0 (25), 4.4 (50), 4.4 (100), 4.9 (250), 5.0 (500), 5.1 (1000) GB/s; smooth 5.7.
Windows realized within 5 % (b14 §1).  Noise floor (H vs B): 0 % of tokens beyond δ = 25 ms, p99 +14.6 ms, max +17.

| 4-QP neighbour, 50 % duty | tokens > 25 / 50 / 100 / 250 ms | requests with ≥ 1 token > 50 / 100 ms | first-token Δ median / p95 / max (ms) | 8 k: Δ median / p90, tokens > 50 | 512: Δ p90 / max |
|---|---|---|---|---|---|
| windows **10 ms** | **0 / 0 / 0 / 0 %** | 0 / 0 | −15.7 / +2.4 / +8.4 | −65 / +0.2, 0 % | +1.5 / +8 |
| **25 ms** | **0 / 0 / 0 / 0** | 0 / 0 | −9.3 / +7.5 / +15.7 | −45 / +2.3, 0 | +7 / +16 |
| **50 ms** | 0.9 / **0** / 0 / 0 | 0 / 0 | −9 / +9 / +27 | −34 / +2.8, 0 | +9 / +27 |
| **100 ms** | 4.3 / **0.6** / **0** / 0 | 1.2 / 0 | −8.5 / +14 / +48 | −28 / +0.8, 0 | +13 / +26 |
| **250 ms** | 25 / **12** [CI 6–20] / **0** / 0 | 15 / 0 | +0.5 / +63 / +74 | +0.6 / +57, 21 % | +24 / +74 |
| **500 ms** | 40 / **29** / **19** / 1.7 | 31 / 21 | +9 / +190 / +679 | +13 / +174, 45 % | +189 / +679 |
| **1000 ms** | 47 / **35** [27–44] / **30** / 1.7 | 40 / 33 | +10 / +197 / +679 | +10 / +187, 46 % | +196 / +679 |
| smooth C/2 (control) | 0 / 0 / 0 / 0 | 0 / 0 | −3 / +4 / +19 | −1.5 / +1.8, 0 | +4 / +19 |

**Result (empirical boundary for this workload, one run per point).** Against a lane-multiplying neighbour at 50 % average load:
* δ = **25 ms**: windows ≤ 50 ms are inside the noise floor (≤ 0.9 %), 100 ms is not (4.3 %).
* δ = **50 ms**: windows ≤ 100 ms (0.6 %, one request); 250 ms costs 12 % of tokens, 500 ms 29 %, 1 s 35 %.
* δ = **100 ms**: windows ≤ **250 ms** (0 %); 500 ms costs 19 %, 1 s 30 %.
* δ = **250 ms**: every window up to 1 s stays ≤ 1.7 % — the 1.7 % are two 512-token requests that lost the admission race
  (Δ +679 ms, the floor's structure, PHASE2_REPORT §3), not a network effect.
The boundary moves with the tenant's largest transfer: the 8 k request (1.15 GB, 211 ms at C/2) is untouched by windows up to 100 ms
(its p90 Δ ≤ +3 ms; median −28 … −65 ms, because the idle half of the cycle lets it borrow), pays +57 at p90 under 250 ms windows and
+174–187 under 500 ms and 1 s windows (it is then entirely inside one window at 1/5 of the wire, the §2 plateau: 1.15 GB at ~2.8
GB/s = +200 ms); the 512-token requests follow the 8 k through the sender FIFO (p90 +189–196 under long windows).

**Comparison with Phase II (fairshare2, same pattern class, old generator).** 250 ms windows there cost 39 % of tokens > 50 ms and
p90 +139–154; here 12 % and p90 +57–63.  The old generator realized 309 ms on / ~190 ms off at 60 % busy with 1 GB messages (its
rows), the new one 238 / 259 ms at 49 %; the per-transfer model (§2) predicts a maximum excess of (window) × (1 − r_on/r_ISO), i.e.
+158 ms for 309 ms windows and +120 ms for 238 ms windows against an 8 k transfer that spans the whole window — the difference in
the realized pattern accounts for the direction and most of the size of the difference; the rest is one run per point on different
pairs (C 10.7 vs 11.3 GB/s).  The 1 s windows agree between the two generators (43 vs 35 % > 50 ms).  **This is why the realized
pattern must be reported with every bursty condition.**

**Evidence.** 10 × 86 requests, per-token pairing with the in-job baseline, sender log per transfer (achieved KV rate per request:
8 k median 4.8–5.9 GB/s under 250 ms–1 s windows, 7.3–9.7 under 10–100 ms), neighbour rows (average and busy fraction per condition),
NIC 5 ms samples on both nodes (prefill node total 1.9–5.6 GB/s matching tenant + neighbour), foreign traffic ≤ 0.05 GB/s.
**Limitations.** One run per window; non-exclusive nodes (one other job per node); realized neighbour average rises with window length
(3.3 → 5.1 GB/s), so the short-window conditions carry less load as well as shorter windows (harness b14d addresses the amplitude;
the serving boundary at ≤ 100 ms is in any case 0 % at δ ≥ 50 with the 8 k request's p90 ≤ +3 ms).

## 4. A — controlled replication (plan `replicate`; job 18398453, della-l08g1 → della-l08g2, non-exclusive, C = 12.06 GB/s; exclusive twin 18398454 on della-l09g3 → della-l09g4, C = 12.24 GB/s, running)

*(analysis: scripts/p3_analyse.sh serving p3_replicate "" B_half "_c2k" B_half_c2k; tables p3_replicate_* and p3_replicate_c2k_*)*

**Design.** The eight decisive Phase II conditions on ONE node pair in one job, each stack with its own measured C/2 baseline and a
repeat: chunk 8192 — B_half, A_full, C (1 QP), D (4 QPs), E (8 QPs), M2 (4 QPs paced to C/2), 4-QP bursts 250 ms and 1 s (repaired
generator, depth 1), H (repeat); chunk 2048 — B_half_c2k, D_c2k, 250 ms bursts, H_c2k.  Recorded per job: topology, calibrated C and
transport line, chrony offsets (≤ 17 µs), co-located jobs (non-exclusive: 2 other single-GPU jobs on l08g2, 1 on l08g1; foreign
traffic ≤ 0.08 GB/s), NIC counters per condition.

**Non-exclusive pair (18398453): token-violation fractions (%) against the in-stack baseline, and the 8 k request's first-token excess.**

| condition | δ = 25 | 50 | 100 | 250 | 500 | 8 k Δ median / p90 (ms) | KV rate 8 k (GB/s) | Phase II (δ = 50 / 250; 8 k Δ) |
|---|---|---|---|---|---|---|---|---|
| H repeat of B (floor) | **0** | 0 | 0 | 0 | 0 | +0.8 / +7.5 | 6.3 | 3.5 / 0.8; −0.1 |
| A alone, full capacity | 0 | 0 | 0 | 0 | 0 | −92 / 0 | 11.8 | 1.2 / 0.8; −98 |
| C 1-QP neighbour | **0** | 0 | 0 | 0 | 0 | −4 / +3 | 6.4 | 1.2 / 0.8; −18 |
| **D 4-QP neighbour** | 88.9 | **86.9** | 64.8 | **38.0** | 0.8 | **+248 / +261** | 2.7 | 86–88 / 18–25; +213…+236 |
| **E 8-QP neighbour** | 95.4 | **90.6** | 89.0 | **74.8** | 67.0 | **+557 / +586** | 1.6 | 91.6 / 73.9 / 65.1; +525 |
| M2 4-QP paced to C/2 | 2.1 | **0** | 0 | 0 | 0 | +3 / +12 | 6.0 | 0 / 0; −14 |
| 4-QP bursts 250 ms (realized 4.95 GB/s avg) | 22.0 | **13.3** | **0** | 0 | 0 | −1 / +47 | 7.3 | 39 / 1.6 (old generator, 309/190 ms); plan burst §3: 12 / 0 |
| 4-QP bursts 1 s (5.1 GB/s avg) | 38.0 | **27.3** | 20.4 | 0.2 | 0 | −1 / +183 | 8.7 | 43 / 13.9; §3: 35 / 1.7 |
| **chunk 2048**: D_c2k vs B_half_c2k | 89.4 | 72.8 | **0.3** | 0 | 0 | **+51 / +74** | 2.7 | 64 / 0; +49 / +71 |
| chunk 2048: 250 ms bursts vs B_half_c2k | 31.8 | 7.2 | 0.3 | 0 | 0 | +0.1 / +50 | 5.3 | — |
| chunk 2048: H_c2k vs B_half_c2k (floor) | 0.2 | 0.1 | 0 | 0 | 0 | +2 / +6 | 6.9 | 0 / 0 |

**Result.** Every Phase II finding survives on one pair with its own baselines: the 1-QP and the paced 4-QP neighbour sit on the noise
floor (0 % at δ ≥ 50 ms); the 4-QP neighbour costs the 8 k request +248 ms at the median (KV at 2.7 GB/s, as before) and 87 % of all
tokens exceed δ = 50 ms; the 8-QP neighbour +557 ms and 91 %; chunk 2048 cuts the same neighbour's cost to +51 ms (a factor 4.9, Phase II
4.8) and the > 100 ms fraction to 0.3 %.  The only quantitative difference is at δ = 250 ms for the 4-QP neighbour (38 % here vs 18–25 %),
which comes from the short requests queued behind the long transfer (512: Δ median +240, 2 k: p90 +313) and the Poisson gaps of this
trace realisation: same mechanism, one more request-pair in the tail.  The repaired 250 ms and 1 s bursts agree with plan `burst` (§3)
on a different pair (13 vs 12 % and 27 vs 35 % at δ = 50) and both are below Phase II's old-generator values, as the realized-pattern
analysis of §3 predicts.  The noise floor on this pair is 0 % at δ ≥ 25 ms (no admission-race request in this realisation).

**Exclusive pair (18398454, della-l09g3 → della-l09g4, `--exclusive`: no other job on either node, foreign traffic 0.00–0.01 GB/s,
C = 12.24 GB/s, chrony offsets ≤ 10 µs).** The first exclusive two-node allocation of the project (every Phase II job and the first
replication shared its nodes).  Same plan, same trace:

| condition | δ = 25 | 50 | 100 | 250 | 500 | 8 k Δ median / p90 (ms) | KV rate 8 k (GB/s) | neighbour (GB/s) | non-exclusive pair (δ = 50 / 250; 8 k Δ) |
|---|---|---|---|---|---|---|---|---|---|
| H repeat of B | 0 | 0 | 0 | 0 | 0 | +0.3 / +6.2 | 6.3 | — | 0 / 0; +0.8 |
| A full capacity | 0 | 0 | 0 | 0 | 0 | −89 / +3 | 11.95 | — | 0 / 0; −92 |
| C 1 QP | 0 | 0 | 0 | 0 | 0 | −2 / +9 | 6.4 | 11.9 | 0 / 0; −4 |
| **D 4 QPs** | 88.3 | **85.9** | 62.6 | **26.8** | 0.8 | **+239 / +255** | 2.8 | 11.9 | 86.9 / 38.0; +248 |
| **E 8 QPs** | 95.4 | **90.4** | 88.9 | **73.1** | 64.7 | **+530 / +563** | 1.7 | 11.9 | 90.6 / 74.8; +557 |
| M2 4 QPs paced C/2 | 2.2 | **0** | 0 | 0 | 0 | +9 / +18 | 6.0 | 6.2 | 0 / 0; +3 |
| 4 QPs bursts 250 ms (5.7 GB/s avg) | 28.5 | **16.2** | **0** | 0 | 0 | +7 / +79 | 5.8 | 5.7 | 13.3 / 0; −1 |
| 4 QPs bursts 1 s (5.7 GB/s avg) | 33.9 | **25.6** | 17.4 | **0** | 0 | +2 / +158 | 7.1 | 5.7 | 27.3 / 0.2; −1 |
| chunk 2048: D vs B_c2k | 90.6 | 66.1 | **0.3** | 0 | 0 | **+48 / +72** | 2.8 | — | 72.8 / 0; +51 |
| chunk 2048: 250 ms bursts | 29.5 | 5.9 | 0.1 | 0 | 0 | +6 / +49 | 5.4 | — | 7.2 / 0; +0.1 |
| chunk 2048: H_c2k vs B_c2k | 0.2 | 0.1 | 0 | 0 | 0 | +3 / +14 | 7.0 | — | 0.2 / 0 |

**Result (Phase A closed).** On exclusive nodes every decisive Phase II number is reproduced within the within-job repeat spread:
the saturating neighbour now reaches 11.9 GB/s (10.6 on shared nodes) and the 4-QP cost of the 8 k request is +239 ms (+248 shared,
+222…+236 Phase II), the 8-QP cost +530 (+557, +525), chunk 2048 +48 (+51, +49), the 1-QP and paced neighbours 0 % at δ ≥ 50 ms, the
floor 0 % at δ ≥ 25 ms.  The 4-QP condition's δ = 250 ms fraction is 26.8 % (Phase II 18–25 %; the shared pair's 38 % was the high
outlier).  The repaired 250 ms and 1 s bursts give 16 % and 26 % of tokens beyond 50 ms (shared pair 13 / 27 %, plan `burst` 12 / 35 %),
i.e. the three runs of each new-generator burst condition agree within ±5 points; Phase II's 39 / 43 % with the old generator stand as
a different (longer-on, 60 %-busy) pattern.  **Non-exclusive nodes did not distort any Phase II conclusion**; they lowered the
calibrated C by 5–15 % and the saturating neighbour's rate by ~10 %, which the per-job calibration absorbed.

## 5. D/E — Models A, B, C: calibration on Phase II, validation on the Phase III serving sweeps

*(analysis/p3_models.py; tables processed_results/p3_models_h3_{requests,conditions}.csv, summary p3_models_h3_summary.md,
profiles p3_models_h3_profile.json; figure fig_p3_models_violation.png.  Held-out: plan `burst`, both replication pairs, the three
chunk plans; the arrival-rate and admission plans will be added when their jobs finish.)*

**What is predicted.** Per request, the first-token excess Δ over the measured isolated execution; per condition, the fraction of
requests with Δ > δ (later tokens follow the first, so this is the token-violation rate), the median and p90 of Δ, and a one-sided
bound (the phase-maximum).  **Common service law:** per-QP max-min on the shared HCA with a lane weight w = 1.3 for the KV engine's
single QP, fitted once on the saturating 4- and 8-QP calibration conditions (grid 1.0–1.6; the measured 2.7 GB/s against four lanes
is 1.3/5.3 of the wire, not 1/5).  **Models:** A — the neighbour's average demand, whole KV exposed after the forward, FIFO sender;
B — A plus the neighbour's temporal pattern (on/off windows, amplitude) at a random phase; C — B plus the prefill chunk structure
(each chunk's KV available when its compute ends, from a per-chunk compute profile fitted on the isolated long-prompt runs of the
same chunk size: forward(n_new, n_ctx) = a + b·n_new + c·n_new·n_ctx + d·n_ctx with b ≈ 0.06–0.084 ms/token, c ≈ 6–7e-6 ms/token²,
d ≈ 2.8–3.3e-3 ms per context token — the d term is the cost of reading the context, which makes a 27-token trailing chunk take 37 ms at
8 k and 113 ms at 32 k and is what hides the last transfer; fits over 33–285 chunks per size, rmse 7–13 ms), with FCFS admission simulated
from the trace's arrival times.  **Modes:** prospective (nothing from the predicted run; the neighbour's envelope from its
configuration or, `prosR`, from its own realized rows) and explanatory (the run's measured admission times, the isolated run's
per-chunk compute, the measured sender occupancy, and the neighbour's realized busy intervals on the wall clock).

**Held-out accuracy (33 conditions with a neighbour, one run each: the serving burst sweep, the second and the exclusive pair,
and the chunk families 512 / 1024 / 4096 with both the Poisson trace and the long-prompt sequence; chunk 8192 and 2048 appear in both
calibration and held-out plans, on different pairs).**  Tables p3_models_h3_conditions.csv.  (With the six arrival-rate conditions
added — p3_models_h4 — the means over 39 conditions are C 9.0 / 4.4 / 5.3 points, A 25 / 27 / 14, B 22 / 25 / 14: the rate family is
where C degrades, see below.)

| metric (mean over conditions) | A | B | **C** | C explanatory |
|---|---|---|---|---|
| abs. error of the token-violation fraction at δ = 50 ms (points) | 21.9 | 19.2 | **5.7** | 8.8 |
| at δ = 100 ms | 22.9 | 20.9 | **2.4** | 2.6 |
| at δ = 250 ms | 12.6 | 12.5 | **3.9** | 3.2 |
| median |error| of the 8 k requests' first-token excess (ms) | 59 | 60 | **26** | 32 |
| median bias of the 8 k requests (ms) | −6 | −3 | −8 | +3 |

Per family: the ten burst windows on two pairs — B and C predict 0 % for ≤ 100 ms (measured 0–0.6 %), 19–21 % at 250 ms (measured
12–16 %), 31–38 % at 500 ms–1 s (measured 26–35 %), A predicts 0 everywhere; the saturating 4- and 8-QP neighbours on two more pairs —
88 / 92 % predicted vs 80–81 / 87–90 % measured, 8 k median +206…+209 vs +239…+248 (all three models, w = 1.3 slightly generous on
exclusive nodes where the neighbour reaches 11.9 GB/s); **the chunk families, where A and B fail entirely**: predicted 91 % at δ = 50 ms
for every chunk size, measured 63 / 60 / 7 / 0 % for 4096 / 2048 / 1024 / 512, while C gives 86 / 66 / 0 / 0 % and, for the 8 k requests,
+109 / +52 / +14 / +1 ms against measured +122 / +54 / +6 / +4 (the long-prompt sequence: C 100 % at 4096 and 8192, 50 % at 2048, 0 at 1024
and 512; measured 100 / 100 / 42 / 17 / 0).  C's one systematic miss is chunk 4096 on the Poisson trace (86 vs 63 % at δ = 50): it
predicts the 8 k request right (+109 vs +122) but puts too many short requests behind it in the sender FIFO (the coin-flip below).

**Where all three prospective models are biased.**  Their median Δ is too negative for every bursty or neighbour-free condition
(e.g. A_full: −100 predicted vs −22 measured; 250 ms windows: −31 vs 0), while the explanatory mode is not (−19 and −3).  The cause is in
the admission structure of the isolated reference, not in the service law: a 512-token request that arrives during an 8 k request's
8192-token chunk is admitted when that chunk ends and co-batched with the remainder; its first token then completes at ≈ the end of
the 8 k request's KV transfer whether its own KV waited in the sender FIFO (kv_stage ≈ 129 ms, the "forward" 80 ms) or the prefill event
loop processed its batch result only after that transfer ended ("forward" 220 ms, kv_stage 15 ms) — the two groups have the same
first-token time in the baseline (0.90–0.94 s after the 8 k request's arrival, 13 cases in `p3_replicate/B_half`).  In the multi-tenant
run the same request lands in either group independently, so its measured Δ is −105 or 0 at random: a within-tenant scheduler
coin-flip of ±100 ms that no deterministic model reproduces per request, and that pulls the measured median of the short requests
towards 0 while the model (which always queues them) predicts −105.  The violation fractions at δ ≥ 50 ms are insensitive to it
(the coin-flip makes short requests *faster*, never late); the 8 k requests are free of it (median error of C on the 8 k bucket:
−13 ms for the continuous neighbours, −30 … +20 for bursts).

**Where Model C fails: near serving capacity.**  On the arrival-rate family (h4) C predicts 97–99 % of requests beyond δ = 50 ms at
2–3 req/s with chunk 8192 where 71 / 45 % were measured, and 66–67 % at chunk 2048 where 41 / 15 % were measured (0.5 req/s: 79 vs 74 %
and 67 vs 64 %, fine).  The stage decomposition (§9) shows the mechanism: the KV transfers are slowed exactly as the model says (+238 ms
for 8 k), but near capacity the decode server's own first-token latency is 300–500 ms and load-dependent, and a KV that arrives later
waits less there (410 vs 272 ms median at 3 req/s).  The downstream stage's slack absorbs the communication delay for the median
request; only the tails (requests that queue at both stages) stay, and those C also under-predicts (p90 of the 8 k excess +685 measured,
+226 predicted, because its sender FIFO sees the same arrivals but not the decode-side coupling).  Extending the recurrence with a
decode-admission queue is the obvious next term; it needs the decode server's batch schedule, which was not instrumented.

**Reading (final for this campaign).**  Outcome A is excluded: average bandwidth cannot
predict the isolation outcome of any bursty neighbour, and it is these that the measured boundary is about.  Outcome B holds for the
*communication stage in isolation* — the harness (§2) and the single-transfer structure (8192-token chunks, where the KV is one
exposed transfer) are predicted by the rate-latency picture with a random phase within ~5 points — but the same model fails as soon
as the prefill is chunked, because the exposed part of the KV is then a scheduling outcome, not a byte count.  Model C, the
dependency-aware recurrence with the per-chunk compute profile and the FIFO sender, is the simplest model that predicts both, and it
does so prospectively (no quantity from the predicted run) within 2–6 points of violation rate on held-out windows, pairs and chunk
sizes at the loads where the first token's critical path runs through the transfer (≤ 1 req/s here; 0.5 req/s included); it
over-predicts by up to 27 points of violation rate near serving capacity, where the decode stage's own queueing absorbs the
communication delay (§9) — a regime in which communication isolation is not the binding term.  The bound (phase-maximum) covers 67–69 % of requests at +5 ms for B and C: it is a bound on the *service* term, and the
admission coin-flip and the ±14 ms noise floor are outside it — it is a statistical, not a deterministic, statement.

## 6. C — prefill chunk size x context length (plan `chunk`; jobs 18399938 [8192+4096, della-l09g3 → l09g5], 18399939 [2048+1024], 18399940 [512]; C = 12.1–12.2 GB/s)

*(analysis/p3_chunk.py → p3_chunk_long.csv / _summary.md, fig_p3_4_chunk.png, fig_p3_6_timeline.png; per-token fairness per stack
with scripts/p3_analyse.sh; status: all five stacks complete)*

**Design.** Per chunk size one stack; the open-loop long-prompt sequence (2 k / 8 k / 16 k / 32 k prompts + 27-token unique prefix,
three each, 7 s apart, 32 output tokens) alone unpaced (compute profile), alone with the KV sender at C/2 (isolated reference) and
under the 4-QP neighbour; and the standard Poisson trace at C/2 and under 4 QPs.  Instrumentation per request: prefill forward entry
and finish (prefill node), every KV chunk transfer's wall-clock start/end (sender log), decode forward entry (destination side) and
the client's token times; chrony offsets ≤ 10 µs on both nodes.  Exposed communication = prefill finished → decode entry; hidden =
transfer time before prefill finished.

**Measured, long-prompt sequence (medians of 3; C/2 reference unless stated).**

| chunk | prompt | forward alone (ms) | exposed KV at C/2 (ms) | hidden / total comm | **Δ first token under 4 QPs vs own C/2 (ms)** | tokens > 50 / 100 / 250 ms (sequence) |
|---|---|---|---|---|---|---|
| 8192 | 2 k | 151 | 49 | 0 / 46 | **+63** | |
| 8192 | 8 k | 742 | 168 | 37 / 201 | **+251** | 100 / 75 / 29 % (all lengths) |
| 8192 | 16 k | 1 927 | 143 | 263 / 402 | **+249** | |
| 8192 | 32 k | 5 805 | 91 | 716 / 804 | **+252** | |
| 4096 | 2 k | 151 | 49 | 0 / 46 | +65 | |
| 4096 | 8 k | 757 | 64 | 133 / 193 | **+121** | 100 / 75 / 0 % |
| 4096 | 16 k | 2 017 | 38 | 351 / 385 | **+123** | |
| 4096 | 32 k | 6 123 | 3 | 771 / 771 | **+110** | |
| 2048 | 2 k | 158 | 27 | 18 / 43 | +68 | |
| 2048 | 8 k | 789 | 9 | 167 / 173 | **+56** | (pending per-token table) |
| 2048 | 16 k | 2 086 | 3 | 346 / 346 | **+48** | |
| 2048 | 32 k | 6 277 | 3 | 692 / 692 | **+2** | |
| 1024 | 2 k (1 clean) | 187 | 3 | 46 / 46 | +57 | |
| 1024 | 8 k | 895 | 2.5 | 147 / 147 | **+25** | 36 / 17 / 0 % (one stalled request excluded, ANOMALIES) |
| 1024 | 16 k | 2 394 | 2.3 | 310 / 310 | **−7** | |
| 1024 | 32 k | 7 279 | 2.5 | 642 / 642 | **−8** | |
| 512 | 2 k (1 clean) | 198 | 2.2 | 27 / 27 | +7 | |
| 512 | 8 k | 1 006 | 2.4 | 108 / 108 | **−9** | 1 / 0 / 0 % |
| 512 | 16 k | 2 837 | 2.4 | 216 / 216 | **−10** | |
| 512 | 32 k | 9 008 | 5.5 | 433 / 433 | **−4** | |

**Standard Poisson trace under 4 QPs vs the own C/2 baseline of each stack (tokens > 25 / 50 / 100 / 250 ms), and the compute cost:**

| chunk | tokens > 25 / 50 / 100 / 250 ms | 8 k Δ median (ms) | 8 k forward alone (ms) | 32 k forward alone (ms) |
|---|---|---|---|---|
| 8192 | 88.5 / **86.0** / 62.9 / 28.2 % | +251 | 742 | 5 805 |
| 4096 | 86.3 / **78.5** / 48.6 / 0.3 % | +121 | 757 (+2 %) | 6 123 (+5 %) |
| 2048 | 89.5 / **71.6** / 1.4 / 0 % | +48…+56 | 789 (+6 %) | 6 277 (+8 %) |
| 1024 | 60.5 / **6.6** / 0 / 0 % | +25 | 895 (+21 %) | 7 279 (+25 %) |
| 512 | 17.4 / **0** / 0 / 0 % | −9 | 1 006 (+36 %) | 9 008 (+55 %) |

**Reading.** (i) *The exposed communication is the last chunk's KV, not the prompt's.*  With 8192-token chunks the 4-QP neighbour
costs **+250 ms for 8 k, 16 k and 32 k prompts alike** — the 1.15 GB of the last chunk at 2.7 GB/s instead of 6 GB/s — although the
16 k and 32 k prompts move 2–4x more KV: every chunk but the last is transferred while the next chunk computes (the hidden share
rises from 18 % at 8 k to 89 % at 32 k).  With 4096-token chunks the cost halves (+110…+123), with 2048 it is +48…+56 for 8 k / 16 k.
(ii) *What hides the last chunk is whatever compute follows it.*  The 27-token remainder chunk (the prompt's unique prefix) runs after
the last full chunk and takes 37 ms at 8 k, 62 ms at 16 k and 113 ms of context at 32 k (reading the context dominates a tiny chunk);
at chunk 2048 the last 302 MB transfer takes 112 ms at the neighbour's rate, so at 32 k it is entirely hidden (**+2 ms**) while at 8 k
75 ms remain exposed (+56).  The sensitivity to network interference therefore *decreases* with context length for a given chunk
size, and the quantity that governs it is (last-chunk bytes / available rate) − (trailing compute).  (iii) *The compute cost is modest down to 2048 and steep below*: forward time +2 / +6 % (8 k) and +5 / +8 % (32 k) for 4096 / 2048,
but +21 / +25 % at 1024 and +36 / +55 % at 512 — the knee of the isolation–efficiency trade-off on this GPU is between 2048 and 1024;
at 1024 the 4-QP neighbour costs an 8 k request +25 ms and 16–32 k requests nothing, at 512 nothing at any length (complete overlap:
transfers of 75 MB at 2.7 GB/s take 28 ms, shorter than any chunk's compute).  The 2 k prompt is a single chunk at 2048 and above and
pays the full +63…+68 regardless — chunking cannot protect a request shorter than the chunk; at 1024 it still pays +57 (two chunks,
the last one exposed).  (iv) The
per-token violation fractions of the Poisson trace follow the 8 k request (its tokens are 1/3 of all tokens and the short requests
queued behind it inherit its delay): against this saturating 4-QP neighbour δ = 250 ms is met from chunk 4096, δ = 100 ms from 2048,
δ = 50 ms only at 512 (1024: 6.6 %), and δ = 25 ms by none (the 512 stack still has 17 % — the short requests' admission effects).  **Evidence.** 12 requests x 3 conditions x 3 chunk sizes with per-chunk wall-clock transfer windows (fig_p3_6_timeline.png);
86-request traces per stack; Mooncake log `Using RDMA transport` per stack; one job per chunk-size pair, two of them on exclusive-
quality allocations (no other jobs on l09g3/l09g5 during 18399938).  **Limitations.** Three requests per cell; one 4-QP neighbour;
the 27-token remainder is an artefact of the trace's unique prefix — real prompts end wherever they end, so the trailing-compute
window is a property of the workload, which the model must take from the request's length, not assume.

## 7. G — the same experiment on a same-node NVLink pair (job 18400888, della-l08g1 GPU 0 → GPU 1, NV4, copy engines; C = 93.8 GB/s)

*(benchmarks/contention/run_p3_nvlink.py with tenants.py's new `burst` and `pace_gbps`; analysis/p3_nvlink.py → p3_nvlink_runs.csv,
fig_p3_10_nvlink.png; one other user's single-GPU job on the node; 43 transfers per run)*

**Design.** The lane multiplier on this substrate is *k processes* (k CUDA contexts share the copy path equally, Adroit/Della RQ3), so
the competitor is four processes bursting in step (windows 5 ms – 1 s at 50 % duty, line-rate amplitude: 86–93 GB/s inside the
windows, 40–49 GB/s average) or continuous.  Two victims: **2 GB** (22.9 ms alone, **45.1 ms** at C/2 — the same timescale as 256 MB
on HDR100) and **256 MB** (2.9 / 5.0 ms — the same bytes as on HDR100).  References in-block (alone; paced to C/2 with 64 MB chunks,
+0.01 ms p95 repeatability).

| competitor | 2 GB victim: excess p95 / max (ms) | fraction > ref + 5 ms | 256 MB victim: excess p95 / max (ms) |
|---|---|---|---|
| 1 process continuous (fair share) | +0.6 / +0.7 | 0 | +1.0 / +1.0 |
| 4 processes continuous (1/5) | **+69.2 / +69.3** | 1.00 | +10.3 / +10.4 |
| 4 proc., 5 ms windows | −10.3 / −10.2 | 0 | +0.8 / +1.1 |
| 4 proc., 10 ms | −6.2 / −5.6 | 0 | |
| 4 proc., 25 ms | **−2.1 / −2.1** | 0 | **+8.7 / +9.2** (plateau) |
| 4 proc., 50 ms | **+7.2 / +9.5** | 0.09 | |
| 4 proc., 100 ms | +40.4 / +43.3 | 0.42 | +9.8 / +10.5 |
| 4 proc., 250 ms | +67.7 / +69.1 | 0.49 | |
| 4 proc., 1 s | +69.1 / +69.3 | 0.47 | +10.1 / +10.3 |
| 1 process, 100 ms / 1 s windows | +0.4 / +0.7 ; +0.5 / +0.6 | 0 | |

**Result.** The HDR100 boundary reproduces on NVLink point for point once time is measured in units of the victim's fair-share
transfer: for the 45 ms transfer, windows ≤ 25 ms cost nothing (p99 excess < 0), 50 ms costs ≤ +9.5 ms, 100 ms about 60 % of the
plateau, ≥ 250 ms the full per-context loss (+69 = 1/5 of the pair) for the half of transfers that start inside a window; a lane-equal
competitor costs nothing at any window.  The *equal-bytes* comparison shows why bytes are the wrong unit: the same 256 MB that
tolerates 25 ms windows on InfiniBand is already at its plateau at 25 ms on NVLink, because here it is a 5 ms transfer — the threshold
scales with the transfer's duration on the fabric (5 ms windows are still harmless for it).  The time-varying per-context max-min
model predicts per-transfer completion with MAE 1.1 ms over the 17 competitor runs (average bandwidth: 10.7 ms, p95 error up to +75 ms on the 250 ms and 1 s windows).  **Limitations.** One run per
point; copy-engine transfers (NCCL-kernel transports interfere far beyond the share on the same node, Della campaign §4, and were not
re-run); host-staged InfiniBand not repeated (two host-staged flows do not contend, Della §3.5); no RoCE on Della.

## 8. H1 — offline configuration search with Model C (analysis/p3_optimize.py; p3_optimize_grid.csv, p3_optimize_summary.md)

**Setting.** Standard trace (Poisson 1 req/s, 512 / 2 k / 8 k), competing 4-QP tenant at 50 % average load with a burst allowance of
0 (smooth) … 1 s, prefill chunk 512 … 8192 with the five measured per-chunk compute profiles (§5), equal entitlements; target: ≤ 1 % of
requests beyond δ.  Cost = mean prefill forward time per request from the profile (308 / 315 / 326 / 363 / 405 ms for 8192 / 4096 / 2048
/ 1024 / 512, i.e. +2 / +6 / +18 / +31 %).  Everything here is a prediction of the model validated in §5; nothing was run.

| δ | competing burst allowance the operator can rely on | cheapest chunk size meeting the target | compute cost vs 8192 |
|---|---|---|---|
| 50 ms | ≤ 100 ms (e.g. a token bucket with ≤ 100 ms of burst at the entitlement) | **8192** | 0 |
| 50 ms | up to 250 ms … 1 s | 1024 | **+18 %** |
| 100 ms | ≤ 250 ms | 8192 | 0 |
| 100 ms | 500 ms … 1 s | 2048 | +6 % |
| 250 ms | any tested (≤ 1 s) | 8192 | 0 |

**Reading.** The headroom that a model-driven selector could exploit over the best *fixed* configuration is the difference between the
two rows of each δ: +18 % prefill compute at δ = 50 ms and +6 % at δ = 100 ms, and it exists only if the competing traffic's burst
allowance is *unknown* — once the mediator that pacing already requires (Phase II) enforces a burst allowance (≤ 100 ms here, i.e.
less than half of the protected tenant's largest transfer at its entitlement, §2–3), the default chunk size satisfies the target and a
selector has nothing to choose.  The cheaper knob is therefore the burst allowance of an existing tenant-level mediator, not an
adaptive chunk size; the chunk size matters when the operator cannot bound the competitor (no mediator), and there a fixed 1024 or
2048 buys the isolation at a fixed, modest compute price.  Adaptive chunk sizing itself already exists for other objectives
(related_work/PHASE3_ABSTRACTIONS.md §3).  **Decision (H2): no adaptive controller is built** — the predicted headroom over a
static rate-and-burst configuration is zero at a known allowance and ≤ 18 % compute at an unknown one, within the model's own
error for the 1024 / 2048 boundary cases (§5: chunk 4096 over-predicted by 23 points at δ = 50).

## 9. C2 — arrival rate (plan `rate`, job 18399941, della-l07g5 → della-l08g4, non-exclusive; C = 12.2 GB/s)

*(standard mix 512 / 2 k / 8 k, Poisson at 0.5 / 2.0 / 3.0 req/s for 90 s (43 / 171 / 260 requests), chunk 8192 and 2048, each rate with its
own C/2 baseline; 1.0 req/s from plans `replicate`.  Serving capacity: mean prefill forward per request 0.31 s (profile), so 3 req/s is
≈ 93 % prefill utilisation — the baseline's own admission wait is 130–670 ms there.)*

| chunk | rate (req/s) | tokens > 50 / 100 / 250 ms under 4 QPs | 8 k Δ median / p90 (ms) | 512 Δ median / p90 | admission wait, baseline (512 / 8 k, ms) |
|---|---|---|---|---|---|
| 8192 | 0.5 | 78.8 / 46.4 / **46.2** | +273 / +303 | +25 / +317 | 11 / 14 |
| 8192 | 1.0 (§4) | 86–87 / 63–65 / 27–38 | +239…+248 / +255…+261 | +240 / +280 | 92 / 14 |
| 8192 | 2.0 | 81.2 / 74.0 / **56.2** | +263 / **+685** | +274 / **+716** | 274 / 24 |
| 8192 | 3.0 | 69.2 / 62.2 / 30.4 | +6 / **+680** | +38 / +674 | 360 / 141 |
| 2048 | 0.5 | 68.4 / **0** / 0 | +65 / +70 | +28 / +73 | 6 / 14 |
| 2048 | 1.0 (§4) | 66–73 / 0.3–1.4 / 0 | +48…+56 / +72…+74 | +28 / +71 | 174 / 15 (Phase II) |
| 2048 | 2.0 | 73.9 / **3.5** / 0 | +34 / +133 | +33 / +123 | 333 / 30 |
| 2048 | 3.0 | 75.9 / **1.4** / 0 | +1 / +44 | +1 / +63 | 667 / 265 |

**Reading.** (i) The chunk-size effect is independent of load: at every rate chunk 2048 removes the δ = 100 ms violations that 8192
leaves (0–3.5 % vs 46–74 %), and δ = 250 ms is never violated at 2048.  (ii) At 8192 the tail *grows* with load: p90 excess +300 at
0.5 req/s, +685 at 2–3 req/s, and the δ = 250 ms fraction peaks at 2 req/s (56 %) — the sender FIFO: each 8 k transfer takes 440 ms
instead of 190 at the neighbour's share, so at 2 req/s the sender is ~60 % utilised in the contended run against ~30 % isolated and
transfers queue behind each other (the admission waits are identical in both runs: 274 vs 274 ms for 512 at 2 req/s).  (iii) Near
capacity (3 req/s) the medians collapse towards zero (+1…+6 ms) while the tails stay, and the stage decomposition shows *where* the
network term goes: the 8 k request's KV stage is still +238 ms longer under the neighbour (384 vs 146 ms), the admission waits and
forwards are identical in both executions (133 vs 141, 929 vs 929 ms), but the **decode-side time from KV arrival to the first streamed
token** is 410 ms at the median in the isolated run and 272 ms in the contended one (p25 18 vs 146; at 2 req/s 16 vs 25, at 0.5 req/s 5
vs 4 ms).  Near capacity the decode server's first-token latency is itself hundreds of milliseconds and load-dependent, so a KV that
arrives later simply waits less there: slack in the downstream stage absorbs the upstream delay.  The isolation metric therefore becomes
insensitive to communication at high load for the median request, while the tails (requests that hit both queues) remain.
**Model relevance:** this is a cross-stage term that Model C does not carry (it ends at decode admission); h4 shows exactly that — see §5.
**Limitations.** One run per cell; non-exclusive pair (two other jobs on l07g5); the 3 req/s baseline is itself a 93 %-loaded server
(its tails are admission tails).

## 10. C4 — admission between chunks (plan `admit`, job 18404266, della-l09g3 → della-l09g4, exclusive-quality; C = 12.2 GB/s)

*(SGLang 0.5.23's `--schedule-policy shortest-prefill-first` on the prefill server: caps the in-progress chunked request's next chunk to
reserve budget for shorter waiting requests (`shortest_prefill_chunk_limit`); FCFS otherwise.  Conditions per chunk size 8192 / 2048:
the 25-request controlled sequence (Phase II plan `sched`), the standard trace alone / at C/2 / under 4 QPs / repeat.  A prior attempt
passed the flag to both servers and the decode server rejected it (ANOMALIES).)*

**Controlled sequence: short request's first-token excess over the same request alone (ms); Phase II FCFS values in brackets.**

| scenario | SPF, chunk 8192 | SPF, chunk 2048 | FCFS 8192 (Phase II) | FCFS 2048 (Phase II) |
|---|---|---|---|---|
| s2S: 0.10 s into a long prefill | +658 (wait 610) | **+567** (wait 71, forward 344) | +659…+683 | +678 |
| s3S: 0.60 s into it | +161 (wait 114) | +184 (wait 161) | +176…+177 | +202 |
| s7S: 0.30 s into it (M follows) | +584 (wait 419) | +525 (wait 28, forward 397) | +559…+580 | — |
| s10S: 0.40 s into it | +360 (wait 313) | +376 (wait 131, forward 297) | +379…+381 | +381 |
| s9S: behind two long requests | +518 (wait 471) | +537 (wait 118, forward 393) | +528…+537 | — |

**Standard trace (tokens > 50 / 100 / 250 ms vs the SPF stack's own C/2 baseline):** SPF-8192 under 4 QPs 87.3 / 62.6 / 43.9 % (FCFS: 86 /
63 / 27–38), 8 k Δ +248; SPF-2048 68.3 / 0.5 / 0 % (FCFS: 72 / 1.4 / 0), 8 k Δ +56; floors 0 / 0.1 %.  Uncontended, SPF-2048 admits the
512-token requests of the Poisson trace after 13 ms instead of 93 (FCFS-8192) or 174–181 ms (FCFS-2048, Phase II) and their isolated
first token is 324 ms instead of 396–410.

**Reading.** Admission between chunks exists in SGLang and works as advertised for the *queue*: with 2048-token chunks the short request
is admitted at the next chunk boundary (wait 71 ms instead of 600) — but it is then co-batched with the long request's remaining chunks
and its own forward spans several of their iterations (344–397 ms), so its first token moves by only 110 ms (+567 instead of +678).  At
8192 there is no chunk boundary to admit at (the single 8192-token chunk fills the budget) and nothing changes.  The network-induced
violations are untouched by the policy (SPF-2048 = FCFS-2048 within 4 points at every δ): admission and communication are separate
terms, as Phase II concluded, and the policy acts on the former only.  The within-tenant stall that remains (+375…+567 for a short
request arriving early in a long prefill) is the co-batched forward, i.e. a *prefill batching* term that neither chunk size nor
admission order removes without preempting the long request's chunks — out of scope here (FairBatching/SLOWEAVE-style time budgets).
**Limitations.** One run per condition; the policy is marked experimental upstream; sequence of 25 requests once per stack.

## 11. F — multiple shared bottlenecks on three nodes (block b15, job 18400721, N0 = della-l09g3 → N2 = della-l09g7, N1 = della-l07g7; non-exclusive, one other job per node; C = 12.23 GB/s)

*(analysis/p3_bottleneck.py → p3_b15_runs.csv, fig_p3_9_bottlenecks.png.  Victim A: 256 MB N0 GPU 0 → N2 (43 clean arrivals); B2 shares
A's sending HCA (N0 GPU 1 → N2); B1 shares only N2's ingress (N1 → N2).  References: A alone 21.9 ms, paced to 1/2 43.5, to 1/3 65.1,
to 1/4 86.7 ms.  Two entitlement models: path-level max-min with equal weights per flow (A, B1, B2 each entitled to 1/3 of a link all
three share), and per-link composition — the receiver's ingress shared per *source node*, then, inside the source node's allotment,
the sending HCA's per-QP max-min over the flows' demands.)*

| condition | A's share of C (median; p95 for bursts) | path max-min | per-link composition (w = 1 / 1.3) | neighbours (GB/s) |
|---|---|---|---|---|
| shared sender only (B2, 1 QP) | **0.50** | 0.50 | 0.50 / 0.57 | 11.4 |
| shared receiver only (B1, 1 QP) | **0.51** | 0.50 | 0.50 | 11.4 |
| **both** (B1 + B2, 1 QP each) | **0.25** | 0.33 | **0.25** / 0.28 | 6.2 + 5.3 |
| both, B2 (sender side) with 4 QPs | **0.11** | 0.33 | **0.10** / 0.12 | 6.2 + 5.3 |
| both, B1 (receiver side) with 4 QPs | **0.25** | 0.33 | 0.25 / 0.28 | 6.2 + 5.3 |
| shared sender, B2 paced to 1/3 (entitlement 2:1) | **0.67** | 0.67 | 0.67 | 4.1 |
| shared receiver, B1 paced to 1/3 | **0.67** | 0.67 | 0.67 | 4.1 |
| both, B1 and B2 each paced to 1/4 | **0.51** | 0.50 | 0.50 | 3.1 + 3.1 |
| both, only B2 paced to 1/2 (sender-side pacing alone) | **0.26** | 0.33 | 0.25 / 0.28 | 6.2 + 5.3 |
| shared receiver, B1 250 ms bursts (depth 4) | 0.99 / **0.51** | — | 0.50 inside a window | 5.6 |
| shared sender, B2 250 ms bursts | 0.99 / **0.50** | — | 0.50 inside a window | 5.6 |
| shared sender, B2 4 QPs 250 ms bursts | 0.98 / **0.22** | — | 0.25 inside a window | 5.6 |
| both, B1 bursting 250 ms, B2 continuous | 0.50 / **0.25** | — | 0.50 (B1 off) / 0.25 (on) | 3.1 + 8.4 |

**Result.** (i) **Per-resource fairness does not compose into path-level fairness.**  A tenant that shares its sending HCA with one
neighbour and the receiver's ingress with another gets 1/4 of the wire, not the 1/3 that an equal-weight path-level allocation would
give; each link hands the tenant its local share of what the previous link delivered (the receiver arbitrates per source *node*, so N0's
aggregate — A plus B2 — competes with N1 as one unit, and inside it A and B2 share per queue pair).  The per-link composition model
predicts every row within 0.01–0.03 of the measured share, including the compound lane multiplication (B2 with 4 QPs: 1/2 × 1/5 = 0.10
predicted, 0.11 measured) and the fact that lanes at the *receiver* side do nothing (B1 with 4 QPs: 0.25 unchanged).  (ii) **Max-min
with demands holds on each link**: a neighbour paced below its share leaves the remainder to A on either link (0.67 with a 1/3
neighbour), and two 1/4-paced neighbours leave A 0.51 as both models predict.  (iii) **Sender-side pacing alone is not sufficient when
the receiver is also shared**: pacing B2 to its two-node entitlement (1/2) leaves A at 0.26, because N0's aggregate (A + B2 = C) still
meets N1 at the ingress; B2 would have to be paced to its *path* share (1/4).  (iv) **Burstiness on either side obeys the same window
law**: inside a 250 ms window A has exactly the share of the continuous case at that link (0.50 / 0.50 / 0.22), outside it the whole
wire; the service-curve composition therefore holds window by window.  **Evidence.** 17 runs, 43 clean arrivals each (one run 35:
first arrivals late behind the 4-QP sender), neighbour rows, 5 ms NIC samples on all three nodes (N0 egress and N2 ingress totals
match the sum of flows), `NET/IB/0/GDRDMA` everywhere, LIDs recorded.  **Limitations.** One run per condition; three nodes only (two
converging sources); whether the per-source arbitration sits in the switch's egress port or N2's HCA cannot be told from the hosts
(Phase II); non-exclusive nodes (foreign traffic ≤ 0.1 GB/s on the three HCAs); no real-serving replication of the two-bottleneck case.

## 12. H2 tests — the two candidate mechanisms (results/della_p3h; hypotheses and predictions recorded 2026-11-26 05:10, before the data)

Requested after the campaign closed: test whether either candidate algorithm beats the strong static baselines.

### 12.1 Model-chosen burst allowance for a tenant-level mediator (plan `tenants`, job 18408232)

**Setting.** Two real tenants on the same sender NIC: A = the standard trace on its own stack (1-QP KV engine); B = a second Qwen3-8B
stack (GPU 1 of both nodes) with an 8-QP KV engine (`MC_NUM_QP_PER_EP=8`, a lane multiplier) serving 16 k-token prompts at 0.4 req/s
(2.3 GB of KV per request; its prefill GPU ~76 % busy).  B's aggregate KV sender is the mediator: rate C/2 with a token-bucket burst
allowance b ∈ {32, 100, 200, 300, 600, 1500} MB; controls: B unpaced, B alone, A alone at C/2 (reference) and unpaced, repeat.
**Baselines the mechanism must beat:** unpaced (default SGLang/Mooncake), the conventional pacer (C/2 with the Phase II default 32 MB
burst), the best fixed allowance from the sweep (oracle).  **Metrics:** A's token-violation fractions; B's first-token excess over B
alone (B's cost of being mediated), B's throughput; wire utilisation.
**Prospective predictions (analysis/p3_allowance.py, p3_allowance_pred_keff{2.3,4.0}.md, committed before the run):** B's bursts
cost A at most the overlap of a 2.3 GB transfer at B's lane share with A's 190 ms transfer; unpaced B puts 2.3 % (k_eff 2.3) to 5.2 %
(k_eff 4) of A's requests beyond δ = 50 ms and 3–7 % beyond 25 ms, nothing beyond 100 ms — a real KV tenant is a weak aggressor on
a 12 GB/s link because its prefill GPU cannot generate more than ~1 GB/s of KV.  **Model-chosen allowance: 300 MB at δ = 50 ms
(predicted 0 %), 200 MB at δ = 25 ms**; the rule of thumb from §2 gives 170–310 MB.  Allowances ≥ 600 MB are predicted to be
equivalent to unpaced (a 2.3 GB transfer drains at most ~500 MB of bucket).  B's cost: +150 ms per request at 300 MB, +195 ms at 32 MB,
+65…+113 ms unpaced-equivalent (its transfer at its lane share instead of line rate: A is on the wire).  **What would support the
candidate:** A at the floor for b ≤ 300 MB and above it for b ≥ 600 MB, with B's cost decreasing in b — i.e. a measurable allowance
window that the model locates, and a B cost saving of ~45 ms per request over the 32 MB default.  **What would refute it:** no
violations at any allowance (the mediator is unnecessary for real tenants at this link speed) or violations that do not follow b.

**Result (job 18410048, della-l08g4 → della-l09g6, non-exclusive; C = 11.15 GB/s on this pair; `p3_tenants_summary.md`, `p3_tenants_B_summary.md`,
fig_p3_11_tenants).  The first attempt (18408232) failed at launch — both routers bound Prometheus port 29000; fixed in `pd_launch_xnode.sh`.**
* **B's traffic is what the model assumed, and the bucket does what it says.**  B (16 k prompts, 0.4 req/s offered, 8-QP engine) is
  prefill-bound: its prefill GPU is at ρ ≈ 1 (first token 6.3 s median, 12.3 s p90, growing through the run), so it completes 0.5 req/s
  and sends one 1.21 GB KV transfer per prefill chunk, 1.2 GB/s on average — on the wire ~10 % of the time.  From B's KV log the pacer
  binds exactly as a token bucket should: per-transfer effective rate 5.7 / 6.1 / 6.7 / 7.4 GB/s at b = 32 / 100 / 200 / 300 MB (paced waits
  on 85 / 73 / 57 / 38 % of the 32 MB chunks) and 9.6 GB/s = unpaced at 600 and 1500 MB (a 1.21 GB transfer drains less than 600 MB; §12.1
  predicted "≥ 600 MB equivalent to unpaced").  B's KV stage against B alone: +92 / +79 / +61 / +43 / 0 / 0 ms — the mediator's cost to B,
  decreasing in b as predicted (predicted +195 … +150 ms for a 2.3 GB transfer; the real engine sends per chunk, so half).
* **B's cost never reaches B's first token.**  B's first-token excess over B alone is +3 … +14 ms (median) at every allowance, while its KV
  stage grows by up to +92 ms: B has ~1.0 s of decode-side time per request in isolation (decode-side admission for 16 k-token requests; it shrinks to 0.93 s at b = 32 MB, exactly the KV growth),
  and the §9 / §12.4 decode-slack rule absorbs the KV growth entirely.  A mediator on this tenant is free for the tenant.
* **A's isolation does not follow the allowance.**  A's tokens beyond T^ISO + 50 ms: unpaced 0.9 %, b = 32 / 100 / 200 / 300 / 600 / 1500 MB
  → 0.0 / 1.2 / 0.0 / 2.1 / 3.5 / 2.1 %; beyond 100 ms ≤ 1.2 % everywhere, beyond 250 ms ≤ 0.8 %.  A's 8 k requests are *faster* than their
  C/2 reference by ~100 ms in every condition (median KV rate 11.3–11.9 GB/s: the wire is free when A sends); the violations are in the
  512 / 2 k requests (p90 +6 … +22 ms, max +30 … +70 ms) — the admission coin-flip of §5 plus the occasional overlap with one of B's
  transfers.  The repeat-noise floor of a token-violation fraction in this setting is ±1.5 points (A_iso vs H_iso at δ = 25: 0.0 %; the
  per-condition spread here), so no allowance is distinguishable from unpaced, and the model-chosen 300 MB (predicted 0 %) measures 2.1 %.
  The prospective prediction for unpaced (2.3–5.2 % of requests beyond 50 ms) brackets the measured 0.9–3.5 % band but the ordering
  in b is not there.
* **Verdict on candidate 1.**  The mediator and its model-chosen allowance are *correct* (the bucket behaves as modelled; B's cost follows
  the model) but **unnecessary** at this link speed and tenant mix: a real KV tenant whose prefill GPU limits it to ~1 GB/s cannot hurt a
  neighbour on a 12 GB/s link beyond the noise floor, with or without a mediator.  This is the "refute" outcome written down in §12.1 before
  the run ("no violations at any allowance: the mediator is unnecessary for real tenants at this link speed").  Where the mediator would
  matter is a faster KV producer (several prefill GPUs behind one NIC, or a lane multiplier on a tenant that *is* on the wire most of the
  time): the harness blocks b20 / b20b are that case.
* **Anomaly:** A_full (A alone unpaced, the control, not the reference) has a 6 s stall at t = 21–28 s from a foreign inbound stream on
  the prefill node (NIC receive counter 2.1–2.6 GB/s where A receives nothing); recorded in `results/della_p3h/processed_results/ANOMALIES.md`
  and excluded.

### 12.2 Path-share-aware pacing (harness blocks b17 [three nodes, two repetitions, job 18407957] and b18 [four nodes, 18407958]; serving plan `path`, job 18407960)

**Setting.** A: N0 → N2; B2 shares A's sending HCA; B1 shares N2's ingress.  Entitlement model under test: equal-weight path max-min (each
of three flows 1/3 of the receiver link).  **Mechanism:** pace every competing flow to its path-level share (here B1 → C/3 and B2 → C/3),
instead of to its per-link two-tenant share (B2 → C/2, which §11 showed leaves A at 1/4).  **Predictions (per-link composition, §11):**
unpaced 1/4; B2 → 1/2 only: 1/4; B2 → 1/3 only: **1/6** (worse: the sender node still saturates its egress and gets half the ingress);
B1 → 1/3 only: 1/3; both → 1/3: **1/3**, also with a 4-QP B2 (pacing neutralises the lanes); static three-way partition: 1/3.
Four nodes: three sources into N2 → A at 1/6 unpaced, 1/4 with all three paced to 1/4; a B2 from A's node to *another* destination
costs A its egress half only.  **Serving (plan `path`):** the same with the real KV path (prefill N0 → decode N2), reference = A alone
paced to C/3; conditions: each neighbour alone, both, sender-side pacing (B2 → C/2), path-share pacing (both → C/3), with a 4-QP B2.
Expected: unpaced both → the 8 k request's 1.15 GB at C/4 instead of C/3 (+96 ms); sender-side pacing no better; path-share pacing at
the floor.  **What would support the candidate:** path-share pacing restores A's 1/3 where sender-side pacing does not, in the harness
(repeated) and in serving.  **Caveat on novelty:** pacing flows to a path-level max-min allocation is the classic rate-allocation
problem (Bertsekas–Gallager; and D3/PDQ compute path rates); the contribution would be the demonstration that per-link tenant
entitlements do not compose and that the KV path needs path-level entitlements, not the allocation algorithm.

**Result, serving (plan `path`, job 18407960, prefill della-l08g5 → decode della-l09g5, B1 from della-l08g6; C = 12.24 GB/s; reference
A alone paced to C/3 = 4.08 GB/s; `p3_path_summary.md`).**  Tokens beyond T^ISO + δ (requests with ≥ 1 violating token in brackets):

| condition | δ = 25 | δ = 50 | δ = 100 | δ = 250 | 8 k first-token excess, median | A's KV rate (GB/s) |
|---|---|---|---|---|---|---|
| B1 alone (receiver) / B2 alone (sender) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | −181 / −177 ms | 11.8 |
| both unpaced | 69 % [79] | **55 % [61]** | 5 % [12] | 0 | **+84 ms** | 3.25 |
| sender-side pacing, B2 → C/2 | 70 % [78] | **54 % [59]** | 7 % [12] | 0 | +81 ms | 3.27 |
| **path-share pacing, B1 and B2 → C/3** | **0 % [0]** | 0 | 0 | 0 | **−6 ms** | 4.33 |
| both unpaced, 4-QP B2 | 95 % [99] | 91 % [95] | 89 % [91] | 74 % [76] | **+543 ms** | 1.46 |
| **path-share pacing with the 4-QP B2** | 32 % [38] | **0 % [0]** | 0 | 0 | +23 ms | 3.90 |

The serving stack reproduces the harness point for point: unpaced, A's 1.15 GB goes at C/4 instead of C/3 (+84 ms predicted +96; KV
rate 3.25 = 0.27 C); sender-side pacing of B2 to its two-tenant entitlement changes nothing (+81 ms, 54 %); path-share pacing puts
A at its reference (0 % beyond 25 ms, 8 k −6 ms); the 4-QP B2 takes A to 0.12 C (+543 ms, 74 % of tokens beyond 250 ms) and path-share
pacing neutralises it (0 % beyond 50 ms; a residual 32 % beyond 25 ms, +23 ms at 8 k, from the paced 4-QP flow's 32 MB chunks at
line rate inside its share — the §2 window law at the chunk scale).  Each neighbour alone leaves A at 1/2 > 1/3 (negative excess).

**Result, three nodes with two repetitions (b17, job 18407957, N0 = della-l08g5, N1 = della-l08g6, N2 = della-l09g5; C = 12.24 GB/s;
`p3_b17_summary.md`, `p3_b17_runs.csv`, fig_p3_12_xnode_b17).**  The repetitions agree to ±0.005 of C (standard deviation of the
per-run median share 0.000–0.005 over nine contended conditions), so the shares below are stable numbers.  A's share of C
(references: paced 1/3 = 0.337, paced 1/4 = 0.253):

| condition | A's share | per-link, w = 1.3 | per-link, w = 1 | path max-min |
|---|---|---|---|---|
| unpaced B1 (N1 → N2), B2 (N0 → N2) | **0.254** | 0.283 | 0.250 | 0.333 |
| sender-side pacing only, B2 → C/2 | 0.254 | 0.283 | 0.250 | 0.333 |
| B2 → C/3 only | 0.257 | 0.283 | 0.250 | 0.333 |
| B1 → C/3 only | 0.334 | 0.377 | 0.333 | 0.333 |
| **path-share pacing: B1 → C/3 and B2 → C/3** | **0.348** | 0.377 | 0.333 | 0.333 |
| 4-QP B2 unpaced | 0.112 | 0.123 | 0.100 | 0.333 |
| 4-QP B2 → C/2 only | 0.117 | 0.123 | 0.100 | 0.333 |
| **path-share pacing with the 4-QP B2** | **0.318** | 0.333 | 0.333 | 0.333 |
| static partition: A, B1, B2 all → C/3 | 0.325 | 0.377 | 0.333 | 0.333 |

* **Sender-only pacing does not restore A's path share, path-share pacing does.**  B2 paced to its two-tenant entitlement (C/2) or even to
  C/3 leaves A at 1/4 — the pacer never binds, because B2's share under contention (0.22 C inside N0's half of the ingress) is already
  below its pace; pacing is a cap on the average, not a change of the arbitration.  Pacing *both* neighbours to the path share C/3 puts A at
  0.348 (B1 alone paced: 0.334 — the sender-side flow B2 cannot hurt A at the ingress once N0's half is not needed), and it neutralises
  the lane multiplier: a 4-QP B2 takes A to 0.112 unpaced and 0.117 when paced to C/2, but 0.318 under path-share pacing (the §2 result
  in a path: a paced tenant is lane-blind).  The static three-way partition gives 0.325, the same as path-share pacing but with A capped.
* **Per-link composition predicts every point; equal-weight path max-min does not.**  Over the nine contended conditions, per-link
  composition with the Phase II lane weight w = 1.3 has MAE 0.026 (max 0.052, bias −0.026); **with w = 1 it has MAE 0.009 (max 0.018)**;
  path max-min MAE 0.079 (max 0.222: it cannot see the lanes).  The harness lane weight is 1 (NCCL 1 QP against NCCL k QPs); w = 1.3 was
  fitted on the serving stack (Mooncake 1 QP against NCCL 4 QPs) and belongs there.  The general predictor `predict_graph` gives the
  same numbers as the closed form on all of b17 and b15.
* **Window law inside a node's allotment.**  B1 paced to C/3 and B2 bursting 64 MB at line rate in 250 ms windows: A's median share 0.64
  (two thirds of the wire when B2 is silent) and p95 0.33 — inside a window A falls to its per-QP share of N0's two thirds (0.333 at
  w = 1), exactly the §2 law applied to the node's allotment rather than to the wire.
* **Consequence for the candidate.**  Path-share pacing is sufficient to meet A's path entitlement and strictly dominates sender-only
  pacing (same B throughput, A at its entitlement); but it is the classic rate allocation (compute the per-flow max-min share along the
  path and pace to it), and the §11 statement — per-resource shares *multiply* along the path, each resource arbitrating by its own key —
  is what makes the computation correct.  The receiver-driven credit controller (b19) tests whether computing the same shares online buys
  anything over the static version when a neighbour is intermittent.

**Result, four nodes (b18, job 18407958, N0 = della-l08g5, N1 = della-l08g6 [both leaf tor-l08], N2 = della-l09g5 receiver, N3 = della-l09g6
[both tor-l09]; C = 12.24 GB/s; one run per condition; `p3_b18_summary.md`, fig_p3_12_xnode_b18).**  References: A alone 21.9 ms,
paced 1/3 65.0 ms, paced 1/4 86.6 ms.
* *Two sources from other nodes* (B1 from N1, B3 from N3, one flow each): A at **0.34** of C (predicted 1/3 by both models); B1 and B3
  equal at 5.71 GB/s.  The per-source rule of §11 holds for three single-flow sources.
* *Egress shared with a flow to another destination* (B2 N0 → N3): A at 0.51 (per-QP egress with w = 1.3 predicts 0.57, equal 0.50);
  adding B1 into N2 from N1: A at 0.46 (predicted 0.50) — a flow that does not enter A's receiver costs A only the egress share, as predicted.
* *Three sources into N2 with N0 carrying two flows* (A + B2 from N0, B1 from N1, B3 from N3): A at **0.27** — per-link composition
  predicts 0.19 (N0 one third of the ingress, A 0.565 of it), equal-weight path max-min 0.25.  The neighbours' shares while A is idle are
  the informative part: **B1 0.50, B2 0.24, B3 0.26** — not the 1/3 each of the per-source rule.  B2 and B3 both land on N2's *GPU 2*
  (different source nodes), B1 alone on GPU 1: the split is exactly one half per *destination GPU* (or per receiving process), halved again
  inside GPU 2.  b15 could not separate the two readings (its three flows had distinct destination GPUs, and only N0 carried two flows:
  per-source and per-destination agree there).  During A's transfers the per-destination reading gives A one third (its own GPU);
  the measured 0.27 is below that (transfer ramp-up over 77 ms, or a residual per-QP effect; one run).
* *Path-share pacing* (B1, B2, B3 each paced to C/4): A at **0.37**, above its 1/4 entitlement (paced-1/4 reference ratio 0.68) and above
  both predictions (0.25 / 0.28): three paced flows at 3.06 GB/s each leave C/4 of the wire, and the 32 MB pacing chunks leave gaps that an
  intermittent victim fills.  The mechanism meets the entitlement here, but so would any pacing that leaves ≥ C/4 free; the
  interesting failure (B2 → C/2 alone) is in the three-node block b17 (two repetitions, below).
**Follow-up (b18b, job 18410724, four nodes, two repetitions, same nodes; `p3_b18b_summary.md`).**  The three discriminators between
"per source node" and "per destination GPU" at the receiver, with the per-source NIC transmit counters (5 ms samples) split into A's
transfer intervals and the gaps between them:
* B1 (N1) and B3 (N3) both into GPU 1, no B2: **A 0.50**, B1 and B3 0.25 each while A transfers (0.47 each between transfers).
  Per-source predicts 1/3 for all three; per-destination-GPU predicts exactly this.
* B2 moved onto GPU 1 with B1, B3 alone on GPU 2: the mirror image of A_3in — B3 (now alone on its GPU) 0.50 between A's transfers and
  0.41 during them, B1 and B2 0.25 / 0.19 and 0.27 / 0.14; A 0.27.  Swapping which source shares a GPU swaps the shares: the
  destination GPU, not the leaf switch or the node, is the key.
* B1 into A's own GPU 0: A 0.48, B1 0.47 (both readings predict 1/2; not discriminating).
* A_3in repeated: identical to b18 (A 0.27–0.28; B1 0.41, N0 0.41, N3 0.19 during A's transfers; 0.50 / 0.27 / 0.25 between them).
**Reading.**  Neither key alone fits all blocks: per source node fits b15 / b17 (flows into distinct GPUs; two flows from N0 share one
half, 0.254 measured) and fails the same-GPU runs (predicts 1/3 where 1/2 is measured); per destination GPU fits those and fails
b17 (predicts 1/3 for A and B1 where 1/4 and 1/2 are measured).  A rule with both keys acting at once is not well defined (the two
hierarchies conflict) and its natural fixed points do not fit.  What fits every run is **mechanical, and specific to the harness:** the
receiver arbitrates **per source node**, and two *receiver processes* on one GPU are **time-sliced** by the GPU (compute mode Default;
harness block b10 of Phase I showed two processes on one GPU each capped at ~C/2), so at any instant only one flow per shared GPU is
receiving.  Averaging the per-source allocation over which process is active (`predict_timeslice` in `p3_bottleneck.py`): A_3in
during A's transfers A 0.29–0.31 (w = 1 / 1.3), B1 0.42, B2 0.11–0.13, B3 0.17 vs measured 0.27, 0.41, 0.14, 0.19; between A's
transfers B1 0.50, B2 0.25, B3 0.25 exactly; B1 + B3 into GPU 1: A 0.50, Bs 0.25; b17 unchanged (no shared GPU).  MAE over the
contended b18b runs 0.023 (max 0.036) against 0.086 for per-source alone.  The one miss is path-share pacing with three paced
neighbours (predicted 0.50, measured 0.37): a paced flow that is descheduled half the time must send at twice its pace while active,
which the predictor's demand model does not represent.
**Consequence.**  The b18 "per destination GPU" effect is a property of the *receiving software* (two NCCL receiver processes
time-sliced on one GPU), not of the network: in the serving path one decode process per GPU receives from every prefill node, so
the serving receiver is the per-source case.  It is nevertheless the right kind of lesson for the composition statement: every
resource on the path arbitrates by its own key (per queue pair at the sending HCA, per source node at the receiving HCA, per
process on a shared receiving GPU), none of them by tenant, and the end-to-end share is their composition.  The general predictor
takes the keys as inputs; it does not discover them — that needed the b18b discriminators.

### 12.3 The token-bucket allowance in the harness (block b20, job 18409617, della-l08g6 → della-l09g5, C = 12.24 GB/s; block b20b, job 18410215, pending)

**Setting.** Victim A: 256 MB random arrivals on one QP, reference A alone paced to C/2 (43.4 ms per transfer).  Neighbour B: 1 GiB batches
on a 4-QP lane, unpaced or paced to C/2 by a token bucket that persists across transfers (`burst_bytes`, refilled at the pace rate) with
allowance b ∈ {32, 128, 256, 512, 1024, 2048} MB; lane-equal control: the same batches on 1 QP.  Analysis `analysis/p3_allow_harness.py`
(`p3_b20_summary.md`, fig_p3_13).
**Result.** The sweep is bistable, and the token-bucket arithmetic says why.  b20's batch period was set to GiB/(C/2) = 175 ms, which is
B's *entire* pace: B is backlogged from the first batch on, never idle, so the bucket never refills.  Allowances up to 512 MB drain once
during the first batch (which goes at line rate, 95 ms) and B then runs at exactly C/2 for the rest of the run (every later batch 175 ms);
A's 43 transfers are at the reference (median excess −0.9…+0.2 ms, maximum +0.9 ms, 0 % beyond +10 ms) — the paced neighbour is
invisible, as in Phase II.  Allowances of 1024 and 2048 MB hold more than a batch's net drain (1 GiB × (1 − (C/2)/r_on) ≈ 515 MB at
r_on = C·4/5.3), so B bursts *every* batch at line rate (88–92 ms per batch) and the result is indistinguishable from unpaced:
A's median excess +19 ms, p95 +54 ms, 40 % of transfers beyond +25 ms and 23 % beyond +50 ms (unpaced: +19 / +58 / 40 % / 23 %).
The lane-equal 1-QP control is at the reference (excess ≤ +0.4 ms) with B at the same 6.2 GB/s — the lane multiplier, not the bytes,
is the aggressor, as in §2.  The knee is where the bucket model puts it (between 512 and 1024 MB ≈ 515 MB), so the mechanism is
implemented as specified; but the allowance *boundary* that the §2 window law predicts for this victim (b ≤ 64 MB harmless, ≥ 362 MB the
full per-lane loss) was not exercised because B never burst at the intermediate allowances.  **Lesson recorded:** a burst allowance only
matters for an *intermittent* tenant (offered load below its pace); a tenant at or above its pace is simply paced, and the allowance
then only decides whether it bursts never or always.  Block b20b (job 18410215, same pair) repeats the sweep with B at half its pace (1 GiB every 350 ms, 25 % of the wire), allowances
32 / 64 / 128 / 256 / 512 / 1024 MB (`p3_b20b_summary.md`, fig_p3_13_allowance_harness_b20b).  **Now the bucket cycles and the window law
appears in the allowance:**

| allowance | window (b/(r_on − C/2)) | A excess p95 / max (ms) | A transfers > ref + 10 / 25 / 50 ms | B batch completion (ms) |
|---|---|---|---|---|
| 32 MB | 10 ms | +0.5 / +10.6 | 2 % / 0 / 0 | 177 |
| 64 MB | 21 ms | +6.0 / +14.2 | 2 % / 0 / 0 | 172 |
| 128 MB | 41 ms | +14.6 / +24.2 | 14 % / 0 / 0 | 161 |
| 256 MB | 82 ms | +35.8 / +46.3 | 26 % / 19 % / 0 | 140 |
| 512 MB | 164 ms | +53.5 / +58.1 | 33 % / 26 % / 14 % | 110 |
| 1024 MB | 328 ms | +53.6 / +57.1 | 33 % / 26 % / 14 % | 108 |
| unpaced | — | +58.8 / +66.5 | 33 % / 28 % / 14 % | 110 |
| 1-QP control, unpaced | — | +0.3 / +2.5 | 0 / 0 / 0 | 110 |

A's reference transfer is 44 ms (256 MB at C/2).  Windows up to half of it (32 and 64 MB → 10 and 21 ms) are harmless (p95 within
+6 ms, nothing beyond +25 ms); a window about equal to the transfer (128 MB → 41 ms) costs the overlapping third of A's transfers up to
+24 ms; windows longer than the transfer (≥ 256 MB) cost the full per-lane loss (+54 … +66 ms for the transfers inside a window: 256 MB at
A's lane share 1/5 of C instead of 1/2, predicted +63 at w = 1, +43 at w = 1.3), and above ~360 MB (the whole batch at line rate) the
result is unpaced.  B's cost moves the other way, 177 → 110 ms per batch.  **The allowance is therefore a real knob with the predicted
boundary (half of the victim's fair-share transfer), and the model picks it without a sweep:** for this victim 64 MB; for the 1.15 GB
serving transfer (190 ms at C/2) ~95 ms of window → 170–310 MB, the §12.1 choice.  Whether the knob is *worth* having depends on the
tenant: §12.1's real KV tenant never needed it, this batch-sending tenant (4 lanes, 25 % of the wire, 1 GiB bursts) does.

### 12.4 Classical ideas applied to the data (analysis-only unless stated; results/della_p3h/processed_results)

Seven ideas from older systems and other fields were evaluated against the existing data before any new GPU job, in the order of
their information gain.  Scripts: `p3_theory.py` (Kingman, critical path), `p3_shape.py` (tail-shaped chunking), `p3_allowance.py`
(model-chosen allowance), `p3_models.py` (C+slack), `p3_allow_harness.py`.

1. **Critical path / slack stealing (PERT, Liu–Layland slack) → the decode-slack rule.**  Per request, the first token is late only if the
   KV stage's growth under the neighbour exceeds the decode-side slack the request had in isolation (decode entry → first token).  The
   rule "violates δ iff communication-bound and KV growth > δ" reproduces the measured violation fractions of plan `rate` at every
   rate and both chunk sizes: δ = 50 ms rule 0.74 / 0.67 / 0.71 / 0.44 / 0.44 / 0.15 vs measured 0.74 / 0.64 / 0.71 / 0.41 / 0.45 / 0.15
   (0.5 / 2 / 3 req/s × 8192 / 2048); δ = 100 ms 0.46 / 0.00 / 0.65 / 0.01 / 0.42 / 0.00 vs 0.46 / 0.00 / 0.65 / 0.11 / 0.43 / 0.06.
   The communication-bound fraction falls from 95 % at 0.5 req/s to 45 % (8192) and 22 % (2048) at 3 req/s: near capacity half to
   three quarters of the requests are decode-bound and no transfer protection can help them (§9's absorption, now a per-request rule).
   The non-communication-bound requests have median excess −0.5…+0.5 ms and 0–3 % violations at δ = 50.
2. **The same rule inside Model C ("C+slack", `S_prosR`).**  A predicted excess smaller than the request's isolated decode-side slack is
   absorbed (set to min(d, 0)).  Full held-out rerun (`p3_models_h5`, 24 phases, calibration = Phase II, held-out = Phase III burst /
   replicate / replicate_excl / chunk × 3 / rate): C_prosR median-error MAE 24.9 ms, δ = 50 / 100 / 250 violation-fraction errors
   0.07 / 0.03 / 0.04; **S_prosR 21.6 ms and 0.03 / 0.02 / 0.05** — the slack term removes the over-prediction of violations at
   δ = 50 (the 2048-chunk and near-capacity families) without changing the 8192 predictions.  A and B are unchanged at 68 ms / 0.19.
   This is a one-line addition to the dependency-aware model that uses only the isolated profile (prospective-legal).
3. **Kingman / G/G/1 for the KV-sender FIFO** (`p3_theory.md` (a)).  With the sender's service time doubled by the 4-QP neighbour
   (E[S] 80–90 → 190–210 ms), ρ rises from 0.04–0.27 to 0.10–0.60; Kingman's ρ/(1−ρ)·E[S] scaling predicts the mean sender wait to
   grow 6–9× while it grows 2.9–4.3×.  The formula captures the direction (tail grows faster than the median: p90 excess 300 → 680 ms
   while the median falls to +6 ms at 3 req/s) but overpredicts by 2×: the arrivals at the sender are not independent of the service
   (prefill FCFS already smooths them, c_a² < 1) and decode admission caps the queue.  Useful as a qualitative explanation of §8, not as
   a predictor; Model C's explicit FIFO is the predictor.
4. **Tail-shaped chunking (pipeline drain / Johnson's rule: schedule the small job last)** (`p3_shape_pred.md`, GPU plan `shape`, job
   18409637 pending).  Offline with Model C: against the saturating 4-QP neighbour, uniform 8192 / 4096 / 2048 / 1024 / 512 give an 8 k
   median excess of +208 / +104 / +53 / +22 / +1 ms at a mean prefill forward of 308 / 350 / 380 / 410 / 453 ms per request (the
   per-chunk overhead).  A two-chunk tail schedule [7195, 1024] does *not* help (+208: the first chunk's 1 GB of KV at the lane share
   outlasts the 1024-token compute, so the exposed transfer moves to the previous chunk) — the last-chunk law holds only when each
   chunk's KV fits under the next chunk's compute.  Geometric schedules do: **geo-8192-tail1024-r0.5 ([4109, 2055, 1027, 1024, 4])
   predicts +24 ms at 8 k, 0 % beyond 50 ms, at 382 ms forward — uniform-1024's isolation at uniform-2048's cost**; tail-4096-1024
   ([4096, 3099, 1024]) +26 ms at 360 ms.  Under 250 ms bursts both are at 0 % beyond 50 ms.  The serving plan `shape` measures
   uniform 8192 / 2048 / 1024, tail-4096-1024, geo-8192-1024 (r 0.5 and 0.35) and tail-8192-1024 against each schedule's own C/2
   reference (implemented as a per-batch `chunked_prefill_size` injector in `dnf_kv_sched.patch_scheduler`, controlled by the ctl file).
   **Measured (job 18409637, della-l08g[1-2], C = 12.2 GB/s; the job ran the schedule list of the commit it was submitted from, i.e.
   without the geometric schedules — those run in job 18414232):** the injector applied the schedules (KV log: 8 k request under
   tail-4096-1024 sent as [4096, 3093, 1024] chunks; 2 k as [1045, 1024]).  Against each schedule's own C/2 reference, 4-QP neighbour,
   8 k / 2 k / 512 median first-token excess and tokens beyond 50 ms, with the 8 k prefill forward time (compute cost):

   | schedule | 8 k | 2 k | 512 | tokens > 50 ms | 8 k forward |
   |---|---|---|---|---|---|
   | uniform 8192 | +295 | +82 | +284 | 89 % | 712 ms |
   | uniform 2048 | +74 | +66 | +35 | 71 % | 758 |
   | uniform 1024 | **+39** | +36 | +22 | **2 %** | **864** |
   | tail 4096 → 1024 | +66 | +35 | +23 | 54 % | 747 |
   | tail 8192 → 1024 | +257 | +37 | +220 | 74 % | 736 |
   | tail 8192 → 512 | +256 | +62 | +233 | 87 % | 739 |

   The two-chunk tails do not help (as predicted: the first chunk's 1 GB of KV at the lane share outlasts the tail's compute, so the
   exposed transfer is the first chunk's); tail-4096-1024 lands between uniform 2048 and 1024 at uniform-2048's cost (8 k +66 vs the
   model's +26: the 3093-token middle chunk's 435 MB is not fully hidden under the 1024-token tail's compute at 7 k context — the
   per-chunk profile underestimates that chunk's exposure).  **Geometric schedules (job 18414232, della-l08g[2,4], with an in-job uniform-2048
   control; `p3_shape_measured.md`, fig_p3_14):** the injector produced [4110, 2050, 1025, 1024, 10] for 8 k prompts and [1037, 1024, 10]
   for 2 k (geo-8192-1024), [4110, 2052, 1026, 513, 512, 6] (geo-8192-512).  Against the 4-QP neighbour, **geo-8192-1024: 0.7 % of tokens
   beyond 50 ms (8 k median excess +2 ms, p90 +20; 2 k +33; 512 +19), geo-8192-512: 0.0 % beyond 50 and 1.0 % beyond 25 ms** (8 k −2, 2 k
   +6, 512 +8); the in-job uniform 2048 control 85 % beyond 50 ms (+66 at 8 k).  Under 250 ms bursts geo-8192-1024 has 0.7 % beyond 50 ms
   (uniform 2048: 20 %, uniform 8192: 23 %).  **Compute cost, measured as the trace's mean prefill forward per request in the isolated run
   (the 8 k request's own forward is inflated by co-batched short requests and is not the cost):** uniform 8192 343 ms, uniform 2048 373,
   **geo-8192-1024 373**, geo-8192-512 387, uniform 1024 402 (+0 / +9 / +9 / +13 / +17 %).  So the geometric schedule delivers the
   isolation of uniform 1024 / 512 (0.7 / 0 % vs 2 % / —) at uniform 2048's *pooled mean* compute, as the offline model predicted (predicted 8 k
   +24 ms, 0 % beyond 50 ms, 382 vs 380 ms; measured +2 ms, 0.7 %, 373 vs 373).  The reason is the one the model encodes: each chunk's
   KV (at the lane share) fits under the next, half-size chunk's compute, so the only exposed transfer is the tail's.  **Erratum (Phase IV,
   2026-11-26):** the pooled mean hides a per-class cost.  The per-request forward time is a batch time (a 512-token request co-batched with
   another request's 2048 chunk is charged that chunk), so the pooled means (373 vs 373 ms here; 368 vs 354 in Phase IV's references) are
   not a clean compute comparison.  Per prompt class, isolated, geometric costs **+100 ms on 8 k prompts (862 vs 762 ms, +13 %) and +30 ms
   on 2 k (183 vs 152)** in both Phase III and Phase IV — the 4110-token first chunk and the high-context tail chunks are dearer than four
   2048 chunks — while uniform 1024 costs 867 / 168.  The isolation result stands; the "same cost" claim does not: geometric buys its
   isolation at the long prompts' expense (PHASE4_REPORT §4).  This is a static,
   model-selected configuration — the one H1 result that moves the isolation-cost frontier — not an adaptive mechanism.  **Novelty (checked,
   PHASE3_ABSTRACTIONS §5):** decreasing chunk schedules exist — Sarathi-Serve's dynamic chunking ramps the chunk size linearly for decode
   latency; Niyama / Kairos pick it from deadline slack or decode load — so the shape is not new; the isolation rationale (size each chunk
   so its KV at the *contended* rate fits under the next chunk's compute → a halving sequence) and the measured zero-cost gain are.
   Layer-wise KV transfer (fabric-lib; concurrent disaggregation work) attacks the same exposed term more directly and would make the
   schedule nearly irrelevant; Mooncake 0.3.14 in SGLang 0.5.23 transfers per chunk, so it was not tested and must be named as the
   stronger alternative.
5. **Jitter buffer / GCRA: choose the allowance from the model** (`p3_allowance_pred_keff*.md`, GPU plan `tenants`, job 18410048
   pending; 18408232 failed at launch, §12.1 note).  Prospective prediction with B = 16 k prompts at 0.4 req/s on 8 QPs: unpaced B puts
   2–5 % of A's requests beyond 50 ms; the largest allowance keeping A at ≤ 1 % is 300 MB at δ = 50 ms and 200 MB at δ = 25 ms; above
   600 MB equivalent to unpaced.  §12.3's harness lesson applies: B offers 0.4 × 2.3 GB = 0.9 GB/s against a 6.1 GB/s pace, so it *is*
   intermittent and the bucket cycles.
6. **Receiver-driven credits (Homa / NDP / pHost) for the two-bottleneck case** (block b19): a 100 ms controller on the receiver computes
   the weighted max-min path share of each active flow from the senders' demand files and writes each sender's pace; compared with static
   path-share pacing (b17) and with a bursty B1 whose silence should let B2 reclaim the ingress.  **Job 18409829 did not test it:** the
   senders' demand-file write used a variable defined later in the function; the `NameError` was swallowed, so the controller saw only
   the victim, wrote an empty allocation, and every "credit" run was in fact static pacing at the initial C/3 (A 0.34–0.35 = static; with
   the bursty B1, B2 stayed at 4.1 GB/s in both arms).  Those runs are kept as `xnode_b19_nocontroller` (a second replication of static
   path-share pacing: A 0.35 / 0.35, 4-QP B2 0.32 / 0.33); the fixed block ran as job 18414727 (`p3_b19_summary.md`).
   **Result with the controller working (receiver-link max-min, 100 ms loop, two repetitions):** with two continuous neighbours it
   computes the same C/3 for both as the static configuration and A is the same (0.34 / 0.35 vs 0.34 / 0.35; 4-QP B2 0.31 vs 0.32).
   With B1 bursting 250 ms on / 250 ms off and B2 under the controller, the controller only knew the flows that registered (B2; the
   unpaced bursty B1 wrote no demand file), so it held B2 at C/2 throughout: **receiver utilisation 8.7 → 9.9 GB/s and B2 4.1 → 5.75
   GB/s (+40 %), B1 3.6 → 3.1 GB/s, A unchanged** (median share 0.50 vs 0.53, p95 0.25 in both arms — A's worst case is the per-source
   split of N0's half during B1's bursts, which no receiver-link allocation changes).  Work conservation, yes; a better guarantee, no.
   To protect A *and* reclaim B1's off windows the allocator must (i) know that B1 exists (presence registration) and (ii) allocate with the
   composition rule — B2 = N0's share − A's path entitlement = C/6 during B1's bursts, C/2 when B1 is off — which is block b19b (job
   18415651; comparison: static B2 → 1/3 [A p95 0.25, B2 4.1] and static B2 → 1/6 [predicted A p95 0.33, B2 2.0]; the composed controller
   is predicted to keep B2 ≈ 4.1 while moving A's p95 toward 0.33, limited by the 100 ms detection lag against 250 ms bursts).
   **b19b result (job 18415651, two repetitions; `p3_b19b_summary.md`):** with two *continuous* neighbours the composed controller
   allocates B1 = C/2, B2 = C/6 and A gets 0.34 / 0.35 (p95 0.32) — the same A as static path-share pacing with a different split among
   the neighbours (6.15 / 2.07 GB/s instead of 4.1 / 4.1).  With the bursty B1: static B2 → 1/3 leaves A's p95 at 0.25 (B2 4.1, B1 3.6,
   ingress 8.7 GB/s); **static B2 → 1/6 protects A (p95 0.32, its 1/3 entitlement) at B2's cost (2.08) and B1's gain (4.5), ingress 7.5**;
   the **composed controller at a 100 ms loop protects nothing and loses work: A's p95 0.25, B2 3.6–4.0, ingress 8.55** — it saw B1 active
   in only 55 of ~230 ticks (B1 is on half the time), so it cut B2 half a burst late and the cut then overlapped B1's off window.  The
   loop is too slow for the boundary's timescale (the victim's 44 ms transfer; 250 ms bursts): a feedback controller must act within a
   fraction of the protected transfer, which is the regime of per-RTT transport credits (Homa, NDP), not a 100 ms software loop.  Block
   b19c (job pending) runs the same controller at 10 and 25 ms loops, with the sender re-reading its pace at the same period, to find
   the period at which it matches static 1/6 protection while keeping B2 above static 1/6's 2.08 GB/s (prediction: 10 ms yes, 25 ms partial).
   **b19c result (job 18416429, two repetitions; `p3_b19c_summary.md`):**

   | B2's pacing (B1 bursting 250 ms on / off) | A share p95 | A completion p95 / max (ms) | B1 (GB/s) | B2 (GB/s) | receiver ingress (GB/s) |
   |---|---|---|---|---|---|
   | static 1/3 (path share) | 0.25 | 88 / 90 | 3.7 | 4.1 | 8.7 |
   | static 1/6 (protective) | **0.32** | **69 / 70** | 4.5 | 2.1 | 7.5 |
   | composed controller, 100 ms loop (b19b) | 0.25 | 87 / 88 | 3.7 | 3.6–4.0 | 8.5 |
   | composed controller, 25 ms loop | 0.28–0.32 | 68–77 / 77–82 | 4.6–4.8 | 3.4–3.7 | **9.0–9.1** |
   | composed controller, 10 ms loop | 0.30–0.32 | 69–74 / 81–88 | 4.4–4.5 | 3.1 | 8.5 |

   (A's reference: 65 ms at its 1/3 entitlement.)  **A fast enough loop does what no static pace can:** at 10–25 ms (a tenth of the burst,
   below A's 44 ms transfer) the controller holds A's p95 at its entitlement like the protective static pace (0.30–0.32 vs 0.32) while
   giving B2 1.5–1.8× that pace's throughput (3.1–3.7 vs 2.1 GB/s) and the highest receiver utilisation of all arms (9.1 GB/s at 25 ms);
   the 100 ms loop does neither.  The guarantee is statistical, not worst-case: A's maximum completion (77–88 ms) is still above static
   1/6's 70 — the controller sees B1's bursts in only 23 % of its ticks (the 0.85 C ingress threshold is conservative) and reacts after
   the burst has started, so transfers that begin in the first few milliseconds of a burst still meet B2 at C/2.  **Reading:** the
   adaptive cross-resource allocator has headroom in exactly one situation — an *intermittent* neighbour on a path with two shared
   resources, where a static pace must choose between protecting the victim (1/6) and using the neighbour's idle windows (1/3) — and
   only if it acts within a fraction of the protected transfer time, which is the timescale of transport credits (Homa, NDP), not of a
   control plane; its gain is utilisation (+13–20 % at the receiver, +50–75 % for the paced neighbour over the protective static pace),
   not isolation, and it needs the composition rule of §11 built in (the receiver-link version of b19 protects nothing).  Emulated here
   (file-based credits, hard-coded topology, one flow per neighbour); not built into the serving path.
7. **Bottleneck-structure graph (Ros-Giralt et al.) as a general predictor** for 3–4 nodes: per-link composition is already the
   two-level special case in `p3_bottleneck.py` (ingress per source node, then per-QP max-min inside the node's allotment); the
   graph form adds nothing for one receiver but is the right statement for b18's three sources — to be written as the general
   procedure once b17 / b18 are in.

## 9. Limitations (running list)

1. Non-exclusive nodes for most jobs (one or two other users' single-GPU jobs per node; foreign traffic recorded per run; one request
   lost to a foreign inbound stream, ANOMALIES); the replication and the admission plan ran on exclusive or exclusive-quality nodes and
   agree with the non-exclusive runs within the repeat spread.
2. One repetition per harness point; serving conditions one run each with an in-job baseline and its repeat.
3. The 5 / 10 ms harness points of b14 have reduced in-burst amplitude (one outstanding message); b14d repeated them with depth 4 at
   line rate (same conclusion).  The serving burst sweep (§3) used depth 1, so its 10–50 ms conditions carry 3.3–4.4 GB/s average.
