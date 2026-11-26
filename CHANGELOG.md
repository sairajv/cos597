# Changelog

Newest first. Record every change of substance: new experiments, changed code, corrected claims.

## 2026-11-26 — Phase IV: the frozen geometric chunk schedule against independent inference jobs (results/della_p4)

* Four Qwen3-8B stacks per node pair (tenant A + three independent competitors, decodes on the second node), `slurm/p4_multi.sbatch`; explicit
  arrival lists in `tenant_trace_client.py` (natural = Poisson conditioned on count; aligned = A's 8 k arrivals); plan and Model C predictions
  frozen before any output (`reports/PHASE4_PLAN.md`, `analysis/p4_predict.py`).  Three repetitions (18448243–5).  **Result:** real sharing
  (A's overlapped transfers at half rate) but no consequential contention — 0.00–0.19 % of tokens beyond the C/4 reference + 50 ms for every
  schedule; uniform 2048 is 100 ms faster than geometric on 8 k prompts (compute), contention costs it 13–25 ms; throughput identical.
* **Erratum to Phase III:** the geometric schedule's "same compute as uniform 2048" was a pooled-mean artefact; per class it costs +100 ms (+13 %)
  on 8 k prompts (PHASE3_REPORT §12.4, memo item 10 amended).
* Layer-wise KV transfer: not in any SGLang release (open roadmap item; PRs #19931 / #23515 / #28529 closed unmerged); PR #28529's fork branch
  installed in `venvs/sglang-lp` (sglang dev @ 2c88fb2, torch 2.11, flashinfer 0.6.12); smoke test 18449960: engages (post-forward transfer
  1156 → 0.84 MB), outputs identical, composes with chunked prefill; crossed comparison 18450553 done (`p4_lp_cross.sbatch`): LP removes the chunk-2048 contention seen against the unpaced control (2 k TTFT
  +40 → +1 ms) but costs +120–370 ms at the 8 k p95; conclusion unchanged.  **results/della_p4 frozen** (2497 files); check_repo step 6f.

## 2026-11-26 — Phase III H follow-up (branch `phase3`, results in `results/della_p3h/`, unfrozen; report §12)

* 05:00– **Two candidate mechanisms and seven classical ideas queued** after the campaign closed (user request).  New results directory
  `results/della_p3h/` (`.jobs_submitted.txt`).  Code: token bucket across transfers (`burst_bytes`) and file-driven dynamic pacing
  (`pace_file`, `credit_controller.py`) in `xnode_tenants.py`; blocks b17 (3 nodes, path-share pacing, 2 reps), b18 / b18b (4 nodes),
  b19 (receiver credits), b20 / b20b (allowance sweep) in `run_xnode_sweep.py`; serving plans `tenants` (second Qwen3-8B stack, helpers
  `launch_stack_b` / `run_cond2`), `path` (3 nodes), `shape` (per-batch `chunked_prefill_size` injector `patch_scheduler` in
  `dnf_kv_sched.py`); analyses `p3_allowance.py`, `p3_shape.py`, `p3_tenants.py`, `p3_theory.py`, `p3_allow_harness.py`,
  `p3_bottleneck.py` (general bottleneck-graph predictor `predict_graph`, `DNF_P3_BLOCK`), `p3_models.py` model S (C + decode slack).
* **Fixes:** second router crashed on the shared Prometheus port 29000 (`pd_launch_xnode.sh`: port = LB port + 21000; tenants job
  18408232 failed, resubmitted 18410048).  b20's neighbour load equalled its pace (bucket never refilled, bistable sweep; knee at the
  predicted 515 MB); b20b repeats at half the pace (18410215).
* **b19c (18416429):** composed controller at 10 / 25 ms loops: A's p95 0.30–0.32 (static 1/6: 0.32; static 1/3: 0.25), B2 3.1–3.7 GB/s (static
  1/6: 2.1), receiver 8.5–9.1 GB/s — adaptivity pays for utilisation at sub-transfer timescales, not for isolation; max completion still
  above the protective static arm.  Also: shape job 18414232 overwrote 18409637's u2048 / H_half files (first job's kept in
  `p3_shape/first_job_18409637/`); `results/della_p3/.jobs_submitted.txt` committed back to its frozen content; check_repo step 6e;
  **results/della_p3h frozen** (FROZEN, SHA256SUMS, 3595 files); `scripts/check_repo.sh` (DNF_PYTHON = analysis venv): CHECK PASSED (steps 1–7 incl. 6e).
* **Results (final H round):** geometric chunk schedules (18414232): geo-8192-1024 0.7 % of tokens > 50 ms at uniform-2048's compute (mean
  prefill forward 373 = 373 ms; uniform 1024: 2 % at 402), geo-8192-512 0 % > 50 / 1 % > 25 at 387 — as the offline model predicted;
  `analysis/p3_shape_measured.py`, fig_p3_14.  b19 (18414727, after the NameError fix): receiver-link credits = static with continuous
  neighbours; with a bursty B1 the controller (blind to the unregistered B1) raised B2 to C/2: utilisation 8.7 → 9.9 GB/s, B2 +40 %, A's
  p95 unchanged at 1/4.  b19b submitted (18415651): composed controller (per source node, A's path entitlement protected), registered
  bursty flow, static 1/6 comparison.
* **Results (continued):** tenants (18410048): the bucket binds as modelled (B's transfers 5.7 → 9.6 GB/s over the allowance), B's KV cost
  +92 → 0 ms is absorbed by its ~1 s decode slack, A's violations 0–3.5 % at δ = 50 at every allowance including unpaced — mediator
  unnecessary for a prefill-bound tenant.  Serving `path` (18407960): unpaced 55 % > 50 ms (+84 ms at 8 k), sender-side pacing 54 %,
  path-share pacing 0 % > 25 ms; 4-QP B2 +543 ms → 0 % > 50 under path-share pacing.  b18b (18410724): the three-source split is the
  GPU time-slicing two receiver processes (predict_timeslice, MAE 0.023).  b20b (18410215): allowance ≤ 64 MB harmless, ≥ 256 MB full
  per-lane loss, ≥ 512 MB = unpaced; B 177 → 110 ms.  shape (18409637): two-chunk tails do not help, tail-4096-1024 +66 ms at uniform-2048
  cost, uniform 1024 +39 / 2 % at +21 % compute; geometric schedules resubmitted (18414232, DNF_P3_SCHEDS).
* **Results so far:** b17 (18407957): sender-only pacing leaves A at 1/4, path-share pacing restores 1/3 (0.348; with a 4-QP B2 0.318 vs
  0.112 unpaced); per-link composition predicts all nine conditions with MAE 0.009 (w = 1) / 0.026 (w = 1.3), path max-min 0.079.
  b18 (18407958): two single-flow sources per-source (0.34 vs 1/3); three sources split 1/2 : 1/4 : 1/4 = per destination GPU, not per
  source node (b18b discriminators queued, 18410724).  Model S held-out MAE 21.6 ms (C 24.9), δ = 50 violation error 0.03 (C 0.07).
  Kingman over-predicts the sender wait ratio 2×; the decode-slack rule reproduces the near-capacity violation fractions.

## 2026-11-25 — Phase III (branch `phase3`, results in `results/della_p3/`)

* 22:30–23:10 **Phase III started** (plan: `reports/PHASE3_PLAN.md`; status: EXPERIMENT_STATUS §E). Burst generator repaired in
  `benchmarks/xnode/xnode_tenants.py`: the sender alone decides on/off windows, never starts a message its running estimate says
  would end after the window, publishes the message count through the rendezvous TCP store and sends terminal messages, so the
  receiver needs no clock agreement (the 20 ms deadlock of Phase II is gone); per-message and per-burst records (`*_B_bursts.csv`,
  `realized` in the meta file); `burst_gbps` paces inside a window; `depth` bounded pipelining (CUDA events) after block b14v showed
  one outstanding 4 MB message caps the in-burst rate at ~5.6 GB/s. Harness blocks b14v (validation), b14 (5 ms–1 s sweep, 4 QPs,
  256 MB victim), b14x (1/8 QPs, 64 MB / 1 GB victims, amplitude vs duration), b14d (depth 4 at 5–100 ms). `slurm/p3_xnode.sbatch`,
  `slurm/p3_serving.sbatch` (plans `replicate`, `burst`, `chunk`, `rate`; chrony offsets recorded per node). `analysis/p3_burst.py`.
  Prompt buckets in `analysis/p2_common.py` generalised to 512–32768 (Phase II re-analysis unchanged, checked). Submitted: 18398452
  (b14v+b14+b14x), 18398453 (replicate, non-exclusive), 18398454 (replicate, `--exclusive`, suffix `_excl`), 18398455 (burst).

* 23:10–00:40 (26 Nov) **Phase III results, first round.** Harness b14/b14x/b14d (18398452, 18399786): burst-duration boundary —
  a 4-QP neighbour's windows ≤ 25 ms leave a 256 MB victim (43 ms at C/2) at or below its fair-share time at line-rate amplitude
  (depth 4), 50 ms costs ≤ +22 ms, ≥ 100–250 ms the per-QP plateau (+44; 8 QPs +84) for the half of transfers inside a window; 1 QP
  harmless at every duration; threshold scales with the victim transfer (64 MB: 25 ms; 1 GB: 250 ms); amplitude at equal average
  does not matter.  Serving burst sweep (18398455): tokens > 50 ms 0 / 0 / 0 / 0.6 / 12 / 29 / 35 % for 10 … 1000 ms windows; > 100 ms
  0 up to 250 ms.  Replication on one pair (18398453, non-exclusive): every Phase II finding reproduces (4 QPs 87 % > 50 ms, 8 k +248
  ms; 8 QPs 91 %; chunk 2048 → +51 ms).  Exclusive twin 18398454 started at 23:02 (first exclusive two-node allocation of the project).
  Models (analysis/p3_models.py, lane weight w = 1.3): on held-out windows and the second pair Model C predicts violation fractions
  within 3.6 / 1.7 / 2.9 points at δ = 50 / 100 / 250 (A: 10 / 8 / 4; B: 5 / 5 / 3); the prospective medians are biased by a within-tenant
  admission coin-flip for short requests (PHASE3_REPORT §5).  New: analysis/p3_burst.py, p3_figures.py, p3_bottleneck.py,
  p3_optimize.py (H1 grid), scripts/p3_analyse.sh; harness block b15 (three-node bottlenecks, job 18400721), NVLink burst block
  (benchmarks/contention/run_p3_nvlink.py, tenants.py `burst` pattern and `pace_gbps`, job 18400888); serving plans chunk (18399938–40),
  rate (18399941), admit (`--schedule-policy shortest-prefill-first`, 18400204).  Integrator bug found and fixed in p3_models
  (float residue at a cycle boundary stalled the service loop; verified against fine-step integration).

* 00:40–03:10 (26 Nov) **Phase III, second round.** Exclusive replication (18398454, first exclusive two-node allocation) reproduces Phase II
  (PHASE3_REPORT §4; Phase A closed).  Chunk sweep 512–8192 x 2–32 k (18399938–40, `analysis/p3_chunk.py`): exposed communication = last
  chunk at the available rate minus trailing compute (8192: +250 ms at every length; 2048: +50, +2 at 32 k; 1024/512: ≈ 0; compute +2 / +6 /
  +18–25 / +31–55 %), timelines fig_p3_6; one stalled request recorded in `processed_results/ANOMALIES.md` (foreign inbound stream).
  NVLink block (18400888, `run_p3_nvlink.py`, tenants.py `burst`/`pace_gbps`): the boundary reproduces in units of the transfer time.
  Arrival rates (18399941): chunk 2048 holds δ = 100 ms at every rate; near capacity the decode stage's slack absorbs the KV delay
  (decode-side 410 vs 272 ms).  Admission policy (18404266; 18400204 failed — decode rejects `shortest-prefill-first`): admits between
  chunks but co-batches, −110 ms at 2048, nothing at 8192, network term unchanged.  Models (p3_models h3/h4): 39 held-out conditions,
  C 9.0 / 4.4 / 5.3 points (5.7 / 2.4 / 3.9 without the near-capacity family), A/B 22–27 points; compute profile gained a context-read
  term; integrator cycle-skipping + float fix.  H1 (`p3_optimize.py`): burst allowance ≤ 100 ms + chunk 8192 meets δ = 50; no adaptive
  controller (H2 not built).  Related work: adaptive chunking exists (6 systems), LR-server citation verified.  Report §4–§10, memo
  Q1–Q12 provisional (recommendation B), paper draft §10–12, figures fig_p3_1–7, 10.  Pending: three-node block b15 (18400721).

## 2026-11-25 — Phase II (branch `phase2`, results in `results/della_p2/`)

* 21:00–21:25 **fairshare2 (18391211)** closes the campaign: a 4-QP neighbour at the same ~5.5 GB/s average costs nothing when smooth
  and 36–43 % of tokens > 50 ms with 250 ms / 1 s bursts or 4 GB batches (memo Q4; report §5.2). Memo complete (Q1–Q10,
  classification A/B boundary + D coupling, recommendation: characterisation paper, no hierarchical communication scheduler).
  `results/della_p2/` frozen (FROZEN, SHA256SUMS; check_repo step 6c).
* 20:26–21:00 **chunk (18386531) and incast (18392997)**: chunked prefill 2048 hides three quarters of the 8 k KV behind compute (4-QP
  neighbour +49 instead of +234 ms per request) but leaves the admission stall; three-node incast shows per-QP arbitration is a
  property of the shared sending HCA (a 1/4/8-QP sender from another node gets a per-sender half). Two incast attempts failed in the
  harness (three-node meta-file name; rendezvous port counter) — fixed, failed outputs kept under `xnode_b13/failed_18392764/`.
  Report §6.1, §8; memo Q5, Q7; related-work ledger rows and POSITIONING §6; `scripts/check_repo.sh` step 6c; README pointer.
* 18:40–20:20 **Phase II jobs ran** (non-exclusive twins after the exclusive allocations did not start in 5 h; co-tenant jobs and foreign
  NIC traffic recorded per run): b11/b12 (18385526), validate (18385527), main (18385528), b11b (18386532), mech (18386529),
  fairshare (18386528), sched (18386530). Results in PHASE2_REPORT §2–§7 and PHASE2_MEMO Q1–Q6: analytical baseline 39 ms too
  optimistic for 8 k requests; against the measured baseline only lane-multiplying neighbours violate (4 QPs: 86–88 % > 50 ms);
  aggregate pacing of the neighbour or a fabric class removes them entirely; equal-average burstiness harms only with more lanes
  and long bursts; request-level transfer scheduling adds nothing beyond tenant fairness; short-request stalls are prefill
  admission. Fixes on the way: KV log parsing (unquoted JSON), NIC sampler flushing, calibration on the KV GPU, 50 ms burst
  generator (256 MB messages), self-requeue guard against co-locating own jobs. Submitted: chunk (18386531), incast (18386533),
  fairshare2 (18391211).
* 14:30 **RQ5 re-analysis of the frozen uncontended 8B runs** (`analysis/p2_rq5_timeline.py`): the stall of short requests
  arriving during an 8 k request is 76 % prefill-scheduling wait (bootstrap queue polled between iterations; the 8192-token
  chunk runs alone, ~0.72 s), 20 % longer forward (co-batched with the long request's remainder), 4 % KV-sender FIFO (+26 ms
  median). The prefill server's `request_finished_ts` lags the real KV completion by up to one forward pass (polling), which
  produced the first campaign's "FIFO in the KV sender, 0.7 s" reading (DELLA_REPORT §5.4; corrected in PHASE2_REPORT §1).
* 13:40–14:00 **New instrumentation and job plans.** `serving/sglang/dnf_patch/` (sitecustomize + `dnf_kv_sched.py`): logs
  every KV transfer's enqueue / start / sub-batch / end, paces all of a process's transfers with an aggregate leaky bucket
  (measured fair-share baseline at C/2), and can order active requests' sub-batches by fifo / rr / srtf / edf / slack; a JSON
  control file switches conditions without relaunch. `slurm/p2_serving.sbatch` plans validate / main / mech / fairshare /
  sched / chunk (in-job wire calibration, 5 ms NIC sampling, KV logs per condition). Harness: 5 ms NIC sampler, blocks b11
  (equal-average burst patterns), b12 (aggregate pacing of a multi-QP neighbour), b13 (three-node incast, `src_node` /
  `dst_node` roles), `slurm/p2_incast.sbatch`. Analysis: `p2_fairness.py`, `p2_xnode_servicelag.py`. Submitted 18367810
  (b11+b12), 18368794 (validate), 18368795 (main).
* Related work: `related_work/PHASE2_MECHANISMS.md` — what Justitia / Nuska / TENT / FairInference / Delta Fair Sharing /
  NetKV / FairBatching already provide for each mechanism under test.

## 2026-11-25 — Della, night runs

* 12:41–12:48 **sweep block b10 (18364699, four GPUs, one process per GPU)** — the clean three-tenant test: one lane each 1/3 exact (2.99x); 4-lane third tenant 1/6 (5.71x vs 6x); two tenants in one SL class 1/4 exact (3.93x); a 4-lane class-mate inside the class **1/10 (8.87x vs 10x)** while the other class keeps its half; equal lane budget 1/3 exact; SL 2 is **not** a class of its own (arbitrated with SL 0: 2.3 vs 8.1 GB/s), so "a class per tenant" stops at two classes here; the b9 layout (two processes on one GPU) reproduced as control: 1/2 instead of 1/3. Phase E and the Della two-node campaign complete; `DELLA_REPORT.md` §3.8, §8 Q1/Q2/Q5–Q7; results frozen (`results/della/FROZEN`, `SHA256SUMS`).
* 12:45 **block b10 submitted (18364699, `--gres=gpu:4`)**: b9 repeated with the third tenant on GPU 2 (one process per GPU), plus the three-tenant 1-QP reference and the same-GPU pair as the direct time-slicing test. `b_xnode.sbatch` logs `nvidia-smi topo -m` per node.
* 12:29–12:35 **sweep block b9 (18358312) — confounded**: the two continuous tenants shared GPU 1 (two GPUs per node were requested) and were time-sliced, each capped at ~5.8 GB/s whatever its QP count or SL; every three-tenant result is compressed towards the 1/3 share (1.96–2.77x instead of the predicted 3–10x). The predicted ordering holds: equal lane budget 1.96x ≈ one class per tenant 2.03x < two tenants in one class 2.07x < no classes vs 4-QP third 2.69x < 4-QP class-mate inside the class 2.77x — a class-mate multiplying lanes undoes the class protection from within. **Reinterpretation**: the §3.2/§3.5 "multi-communicator collapse" is GPU time-slicing of k flow processes on one GPU, not a proxy-thread effect. `DELLA_REPORT.md` §3.8, §3.2, §7.10, §8 Q7.
* 12:17–12:28 **serving-side TENT backend (18355672, `MC_USE_TENT=1`) — negative result**: the pinned `mooncake-transfer-engine` 0.3.14 wheel parses the variable but contains no TENT code (0 `tent` symbols in any `.so`; engine start-up log identical to the classic engine), so the run is a third repetition of the untreated 8B engine: 1-QP neighbour +86 ms per 8 k request, 4-QP neighbour +332 ms, 42 % > 250 ms — within 3 ms of §5.4 on a different node pair (l08g5 -> l09g7, across racks). TENT stays "not tested". `DELLA_REPORT.md` §6.3, §6 table, §8 Q5/Q6.
* 10:50 **block b9 submitted (18358312)**: the discriminating test of §8 Q7 — two tenants inside one service-level class against a 4-QP third (equal lanes; within-class lane multiplication; equal lane budget for all; one class per tenant).
* 10:28–10:38 **serving-side service level (18355671, `MC_IB_SL=1`)**: the 4-QP neighbour now costs exactly what a 1-QP neighbour costs (+93 ms per 8 k request, 14 % > 50 ms, 1.2 % > 250 ms vs 71 % / 44 % without it); uncontended unchanged. Fabric SL/VL classes are a complete per-class remedy here. `DELLA_REPORT.md` §6.2.
* 10:16–10:27 **serving-side QP parity (18355670, `MC_NUM_QP_PER_EP=4`)**: against the 4-QP neighbour the 8 k cost falls from +332 to +172 ms and 250 ms violations from 44 % to 3.5 %, but the share is not fully restored (KV path at 4.3 GB/s, not 6.1); against a 1-QP neighbour the 4-QP engine takes more than its share (+37 instead of +89 ms). `DELLA_REPORT.md` §6, §6.1.
* 10:09–10:16 **sweep block b8 (18355669)**: a victim on IB service level 1 keeps a per-class half of the link against a 4-QP neighbour on SL 0 (2.11x instead of 4.59x; 1.99x against a 1-QP neighbour, so no priority, a separate class); traffic class 106 inert; QP parity exact at k = 8, 2-vs-8 QPs gives 4.44x (5x predicted). `DELLA_REPORT.md` §3.7.
* 09:30–09:45 **repetition of b2 and b7 (18355193)**: per-QP results identical to the first run (2.88x / 4.60x / 7.59x; parity 1.99x), b7 within 0.06x; the multi-communicator collapse varies between runs (4 communicators: 6.5 vs 10.4 GB/s). `DELLA_REPORT.md` §3.2, §3.6 notes.
* 09:35 **Phase E jobs submitted**: sweep b8 (service level / traffic class separation, QP parity at k = 8; 18355669), serving-side mechanisms on the 8B stack against a 4-QP neighbour — Mooncake 4 QPs per endpoint (18355670), Mooncake on IB service level 1 (18355671), Mooncake TENT runtime (18355672); repetition of b2 and b7 (18355193). Mooncake 0.3.14 knobs found in `engine.so` (`MC_NUM_QP_PER_EP`, `MC_SLICE_SIZE`, `MC_IB_SL`, `MC_IB_TC`, `MC_USE_TENT`); docs: classic engine has no fairness scheduler, TENT has 3 priority tiers and optional deadlines through its own API. `record_job_env` records HCA LIDs.
* 09:08–09:24 **8B neighbour diagnostic (18349950)** and `pd_fairness.py` paired per-request table (`pd_fair*_paired.csv`): the short-prompt first-token distribution is bimodal even uncontended (a 78 MB KV send waits up to 0.7 s behind a 1.15 GB send of the same tenant), so §5.2's 512-token "+86 ms / ~9x comm stage" compared mixture medians and is **corrected**; paired differences match per-QP max-min sharing of the largest transfer for every neighbour (saturating +89 vs +95 predicted; 3 GB/s paced +30 vs +32; 4-QP +332 vs +375). A 4-QP neighbour pushes 71 % of first tokens > 50 ms and 44 % > 250 ms late. `DELLA_REPORT.md` §5.4, §5.2, §5.3.
* 07:50–07:59 **sweep block b7 (18349948)**: mixed transports follow a per-QP max-min model (host-staged neighbour -> GPUDirect victim 1.78x; GPUDirect neighbour -> host-staged victim 1.04x, 2.04x once the neighbour has 4 QPs); QP parity restores exact fair share (1.99x), 4 MB message bounds on a 4-QP neighbour only 4.60x -> 3.93x. `DELLA_REPORT.md` §3.6.
* 07:48 **follow-ups submitted**: sweep block b7 (`run_xnode_sweep.py`; mixed transports, 4-QP neighbour, QP-parity and bounded-message remedies; job 18349948) and an 8B fairness diagnostic (`d_fairness.sbatch` now takes `DNF_PD_CONDS`; conditions `nicpaced3`, `nicsmall`, `nicqp4`; job 18349950). Motivation: §3.5 (transport decides whether a tenant is in the contention) and the open 8B-vs-0.5B question of §5.3.
* 07:29–07:42 **sweep piece 4 (18334217)**: b6 direction — reverse-direction competitor free (1.05x), bidirectional 1.53x, same direction 1.99x; the previously hung reverse run completes with the rendezvous fix. b1h/b4h host-staged — a host-staged victim is not slowed by a host-staged competitor (1.00x; both keep ~5 GB/s, 10.5 GB/s total on a 12.2 GB/s wire): the staging pipeline is per process and not shared; four host-staged communicators collapse to 2.3 GB/s. Cross-node Phase B complete (64 runs). `DELLA_REPORT.md` §3.4–3.5, `xnode_summary.csv`.
* 07:11–07:29 **0.5B fairness rerun, NIXL, unique prompts (18326439)**: all conditions uncached; the UCX transfer stage grows by 3–4 ms (up to 2.4x for 8 k prompts) under a saturating GPUDirect flow, continuous or bursty, less under host-staged or four-communicator neighbours; no token more than a few ms late (0 % violations at delta >= 25 ms). Co-tenant B within 3 points of the Mooncake run. Phase D complete for two nodes. `DELLA_REPORT.md` §5.3, tables `pd_fair_nixl_v2_*`.
* 05:46–06:03 **0.5B fairness rerun, Mooncake, unique prompts (18326438)**: every condition uncached (3.8 GB of KV per window); `alone` and `alone2` agree to 1 ms; one or four saturating NCCL flows, host-staged or GPUDirect, continuous or bursty, change A's first token by <= 2 ms and its exposed KV tail by <= 2 ms — 0 % violations at delta >= 25 ms; co-tenant B gives 29 % violations at 250 ms (round 1: 21 %) through prefill queueing. Contrast with the 8B run (+80–90 ms) recorded as the open question of Phase D. `DELLA_REPORT.md` §5.3, tables `pd_fair_v2_*`.
* 00:33–00:51 **8B fairness (18326437)**: unique prompts confirmed uncached in every condition; a 12 GB/s neighbour costs the
  tenant 80–90 ms per request regardless of KV size, so a 78 MB KV set is slowed ~9x in its communication stage (beyond the
  2x share) and a 1.15 GB set ~2.3x; a host-staged neighbour at 45 % of the link does nearly the same; co-tenant prefills
  dominate per-token violations. `DELLA_REPORT.md` §5.2.
* 00:18–00:32 sweep piece 3 (18320545): b4 bursty competitors and b5 chunk sizes all within fair share; the first
  reverse-direction run hung (rank 0 hosts the TCP rendezvous, so a "ba" flow must rendezvous at node B; fixed in
  `xnode_tenants.py`; `run_xnode_sweep.py` now survives a hung run); remainder resubmitted as 18334217.

## 2026-11-24 — Della phase started (branch `della`; login node della9)

**Environment and access** (details: `configs/sites/della.env`, `slurm/README.md`)
* Slurm: account `mpmilano`; QOS gpu-test/gpu-short/gpu-medium/gpu-long; public A100-80GB nodes `della-l0[1-5]g*`
  (4 GPUs, Icelake, feature `gpu80`), A100-40GB `della-i14g*` (2 GPUs). An explicit `--partition=gpu` is rejected by
  the cluster; the gres request routes the job. PLI/AI-Lab partitions not used.
* Storage: no personal scratch; group fileset `/scratch/gpfs/MPMILANO` (1 TiB, 4.3 GiB used), writable. Venvs,
  caches, models and job output under `/scratch/gpfs/MPMILANO/sv4318/`.
* Environments built on the login node: `dnf-analysis` (numpy/pandas/matplotlib, as Adroit), `dnf-bench`
  (torch 2.8.0+cu128, NCCL 2.27.3, as Adroit), `sglang` (sglang 0.5.23 — still the latest release —, torch 2.14.1+cu130,
  sglang-router 0.3.2, nixl 1.5.2, mooncake-transfer-engine 0.3.14, ninja; Python 3.12 from anaconda3/2024.6).
  Models: Qwen2.5-0.5B-Instruct (revision as on Adroit) and Qwen3-8B (144 KiB of KV per token, fp16).
* `scripts/check_repo.sh` on Della: CHECK PASSED (64 Python / 21 shell files, 239 configs, 24 tables and 12 figures
  byte-identical, 1,390 result files, 0 broken links).
* Login-node facts: one ConnectX-6 `mlx5_0` (HDR100, InfiniBand), UCX 1.21 with cuda/gdrcopy/mlx5 support, gdrcopy
  kernel module package installed; `ib_write_bw`/perftest and `pyverbs` absent; `ucx_perftest` and `nsys` present.
* The clone was HTTPS (push failed); switched the remote to SSH with the registered key. Branch `della` is pushed.

**Added**
* `slurm/`: `common.sh` (site env, node list, per-step manifest `results/della/processed_results/slurm_manifest.csv`),
  `a_validate.sbatch` (Phase A on two nodes), `a6_samenode.sbatch` (same-node reproduction), `b_xnode.sbatch`
  (cross-node sweep), `d_sglang_check.sbatch` (two-node SGLang transport check), `d_fairness.sbatch` (per-token
  fairness conditions).
* `benchmarks/xnode/`: `nccl_xnode_check.py` (cross-node NCCL transport line and bandwidth), `xnode_tenants.py`
  (two-node multi-tenant harness: one NCCL communicator per flow, k flows per tenant, arrivals/continuous/burst,
  chunking, software pacing for a *measured* fair-share baseline, NIC counters), `run_xnode_sweep.py` (blocks b1–b6).
* `benchmarks/rdma/ucx_perf.sh`: host- and GPU-memory RDMA bandwidth/latency between nodes with `ucx_perftest`.
* `serving/sglang/pd_launch_xnode.sh` (prefill and decode on different nodes; mooncake / mooncake_tcp / nixl;
  `--enable-request-time-stats-logging` for the per-request prefill / KV-transfer / decode split),
  `serving/sglang/tenant_trace_client.py` (deterministic multi-tenant request traces with per-token timestamps and
  the server rid for joining).
* `analysis/xnode_analysis.py` (three-baseline comparison: uncontended, measured paced fair share, model N×alone),
  `analysis/pd_fairness.py` (FairInference-style per-token violation rates for several delta), `analysis/della_phase_a.py`.
* Related work: Nuska (arXiv 2603.17456v2) read in full; note rewritten; POSITIONING, ledger (+4 rows, −1 abstract-only
  row), sources, README, RESEARCH_PLAN, AGENTS updated. Conclusion: deadline-/slack-aware and stage-aware KV transfer
  scheduling is taken; the isolation objective, its measurement and composition are not.

**Phase A results (jobs 18306577, 18312279, 18307356)** — see `reports/DELLA_REPORT.md` §1–2: A100-SXM4 NV4 pair 94 GB/s;
HDR100 NIC on the other socket; host RDMA 11.6 GB/s; NCCL host-staged by default (5.5 GB/s), 10.7 GB/s with GDR
forced; SGLang two-node P/D works over RDMA with Mooncake (GPU memory registered) and NIXL (sender host-staged);
uncached 96 MB KV transfer 9.1 GB/s. Fixes after the first GPU runs: `ucx_perf.sh` `set -u` bug, cross-node NCCL
transport regex, `ucx_perftest` tag tests for GPU memory, unique prompts in the trace client (prefix-cache artefact),
prefill-side compute/transfer split in `pd_fairness.py`.

**Phase B/D adjustments (user guidance, evening)**: host-staged transport blocks `b1h`/`b4h` with their own references;
paced fair-share references for every block; 50 ms bursts added; in-job calibration of both transports; NIC counters
and a path record around every SGLang condition; cross-block reference resolution in `xnode_analysis.py`.

**Jobs submitted** (see `slurm_manifest.csv` and `EXPERIMENT_STATUS.md` for outcomes): 18306577 Phase A validation;
18307355 same-node A6 and 18307356 SGLang two-node check, both chained after it.

**22:34** A6 remainder (18326333) complete: SHM and IB-loopback NCCL transports 7.5x / 6.0x with one competitor, four tenants
27x on P2P (fair share 5x); §4 table.

**Results 21:45–22:25** (`DELLA_REPORT.md` §3.2–3.3, §4, §5): b2 — k queue pairs per connection give the competitor
k/(k+1) of the link (victim 2.9x/4.6x/7.6x, a 1.5–3.8x tenant-relative violation; k communicators do not); b3 — small
transfers stay <= 2x, competitor message size irrelevant; A6 — same-node laws reproduce on NVLink (copy engines fair,
processes 1/(k+1) vs streams 1/2, NCCL P2P 4–6x median / 11x p99); Phase D round 1 — a 12.2 GB/s NCCL competitor leaves
the 0.5B KV path unharmed, a heavy co-tenant causes 21 % delta=250 ms violations through prefill queueing. Defects found
and fixed: prefix cache across conditions (per-run nonce in the trace client), prefill/decode join by `bootstrap_room`
and selectable baseline in `pd_fairness.py`, NIC-delta awk fields, `run_phase2.py` survives a hung run, `a6_samenode`
re-runnable, `fig_phase2`/`drift_check` skip aborted or cross-node runs. Submitted: 18326333 (A6 remainder), 18326437
(8B fairness), 18326438/18326439 (0.5B fairness reruns with `nic1h`, `nicburst`).

**Phase B block b1 (job 18320004, 21:01)**: cross-node GPUDirect, one continuous competitor: victim 1.90–1.99x uncontended =
measured paced fair share (ratio 0.995–1.02) for 64 MB–1 GB; `DELLA_REPORT.md` §3.1. Negative for the hypothesis.

**Queue resubmission (20:50 EST).** The four remaining jobs (18307355 A6, 18311970 cross-node sweep, 18312056 and
18314268 fairness Mooncake/NIXL) had fallen to `gpu-short` behind ~1,200 higher-priority jobs with no start estimate.
Cancelled and resubmitted as sub-hour `gpu-test` jobs (18320004/18320006 sweep pieces b1–b3 and b4–b6+host-staged,
18320005 fairness Mooncake, 18320007 fairness NIXL, 18320009 A6) plus full-length `gpu-short` fallbacks
(18320010–18320013). `common.sh` gained `cancel_twins` (whichever twin starts first cancels the other); the sweep's
calibration file is now per job. See `slurm/README.md`, "Queue strategy". **Correction 20:55:** `--export` splits on
commas, so 18320004 received only `b1`; 18320006 cancelled, blocks b2–b3 resubmitted as 18320450, b4–b6/b1h/b4h as 18320451
(`+`-separated lists, translated in the script). **Correction 21:00:** the Mooncake fairness job 18320005 and the sweep
job 18320004 were both given GPUs on della-l09g6, so the sweep's 12 GB/s inbound stream shared the NIC with the decode
node during the fairness warm-up and `alone` condition. 18320005 cancelled; its partial output kept as
`raw_results/pd_fair_contaminated_18320005/` (negative record). All two-node jobs resubmitted with `--exclusive` so no
other job (ours or another user's) shares a node's NIC: fairness Mooncake 18320542 / NIXL 18320543 (fallbacks 18320546 / 18320547),
sweep pieces 18320544 (b2–b3) / 18320545 (b4–b6, b1h, b4h), fallback 18320548. `record_job_env` now lists other jobs on the
allocated nodes (NIC co-tenants) for every job.

## 2026-11-24 — Repository organised for handoff (no new GPU experiments)

**Added**
* Repository layout: `benchmarks/`, `serving/sglang/`, `analysis/`, `scripts/`, `configs/`, `experiments/adroit/`,
  `results/adroit/`, `figures/adroit/`, `environment/`, `related_work/`, `reports/`.
* Documents: `README.md`, `AGENTS.md`, `RESEARCH_PLAN.md`, `EXPERIMENT_STATUS.md`, `reports/ADROIT_REPORT.md`,
  `reports/LIMITATIONS.md`, `reports/ARTIFACT_MANIFEST.md`, directory guides.
* `experiments/adroit/as_run/`: the scripts exactly as they ran, with checksums, and `derive_reorganized.py`, the
  asserted list of edits that produces the organised code from them.
* Site configuration: `benchmarks/common/paths.py`, `scripts/dnf_env.sh`, `configs/sites/*.env`
  (`DNF_SITE`, `DNF_RESULTS_DIR`, `DNF_PYTHON`, `DNF_SGLANG_PYTHON`, `DNF_HF_HOME`, `RQ10_MODEL`, `DNF_IB_HCA`).
* Frozen-baseline guard: drivers and analysis refuse to write into a results directory containing `FROZEN`.
* `scripts/check_repo.sh`, `check_configs.py`, `compare_outputs.py`: repository self-test.
* `scripts/discover_topology.sh`: the discovery commands used on Adroit as one script, plus cross-node additions.
* `analysis/fair_share_reframe.py` and `reports/derived/adroit_fair_share_reframe.csv`: slowdowns restated
  against `N x T_alone` (post hoc, derived).
* Related work: per-paper notes for 18 sources (17 read in full or as documentation on 2026-11-24, one —
  Nuska, arXiv 2603.17456 — abstract only); new entries for Delta Fair Sharing, VTC, TENT, KAIROS, Amazon Bedrock
  service tiers and Nuska; ledger extended from 68 to 101 claims (original rows unchanged);
  `related_work/POSITIONING.md`.
* `environment/adroit/pip_freeze_sglang_full_2026-11-24.txt` (the earlier freeze missed NIXL and Mooncake).

**Changed relative to the as-run scripts** (complete list: `experiments/adroit/as_run/derive_reorganized.py`)
* Hardcoded Adroit paths, interpreters, model path and RDMA device replaced by the variables above.
* Old `scripts/` split by topic; `raw_results/`, `processed_results/`, `logs/` now live under `results/<site>/`,
  `plots/` under `figures/<site>/`.
* `kill_bg.sh` patterns follow the new file locations.
* `analysis/make_all.sh`: configurable paths, non-zero exit on failure, `fill_ledger.py` opt-in.
* `rq10_client.py` reports a clear error when no tokenizer directory is configured.
* Docstrings of the NCCL scripts corrected: the InfiniBand loopback runs used GPUDirect RDMA, not host staging.
* Header comment of `rq10_ipc.sh` corrected (it described a different script).

**Verification** (`scripts/check_repo.sh`, run on the Adroit login node)
* 62 Python and 20 shell files pass syntax checks.
* The organised sweep drivers generate all 239 saved run configurations identically.
* The organised analysis regenerates all 24 tables and 12 PNG figures byte-identically from the raw data.
* 1,390 result files match the original directory by SHA-256.
* **Not verified:** execution of the organised benchmark and SGLang drivers on GPUs (no allocation available).

**Corrected claims** (details: `reports/ADROIT_REPORT.md` §7)
* A 2x slowdown with one competing context is the fair share for two tenants, not a violation.
* GPUDirect RDMA was in use on the NCCL InfiniBand loopback runs.
* The SGLang run used a host-staged TCP fallback, not `cuda_ipc`.

**Redacted** GPU serial numbers and hardware addresses in two environment files (`reports/ARTIFACT_MANIFEST.md` §4).

## 2026-10-31 — Adroit campaign (tag `adroit-baseline-v1`)

* Hardware discovery on `adroit-h11g1`; RQ1 baseline; nvbandwidth cross-check.
* Main sweep of 202 runs (RQ2–RQ7, falsification A), two interleaved repeats of RQ2–RQ4.
* 13 extra copy-engine runs; shared transfer-engine experiment (RQ4b); 24 NCCL runs on three transports.
* SGLang 1 prefill + 1 decode: one failed attempt, main run (two conditions contaminated), ablation, page-size
  ablation, transport check, failed attempt to force `cuda_ipc`.
* Analysis, 12 figures, memo (`reports/adroit_original/SUMMARY.md`), evidence matrix, 68-claim related-work ledger.
* Runbook: `experiments/adroit/README.md`.
