# Phase IV report — the frozen geometric chunk schedule against independent inference jobs (Della, 2026-11-26)

Plan and frozen parameters: [PHASE4_PLAN.md](PHASE4_PLAN.md) (committed with the model's predictions before any output was read).
Results: `results/della_p4/` (jobs 18448243 rep 1, 18448244 rep 2, 18448245 rep 3; `.jobs_submitted.txt`).  Analysis: `analysis/p4_predict.py`
(prospective), `analysis/p4_multi.py` (→ `processed_results/p4_multi_conditions.csv`, `p4_multi_summary.md`, `figures/della_p4/fig_p4_1_lateness_vs_overlap.png`).

## 1. Setup as run

Two `gpu80` nodes per repetition (4 × A100 80 GB, HDR100 `mlx5_0`; rep 1 della-l09g[1,3], C = 12.24 GB/s GPUDirect).  Sender node: tenant A's
prefill on GPU 0, three independent competitor stacks (own Qwen3-8B, own router, default Mooncake engine settings, uniform 8192 chunks,
unpaced) on GPUs 1–3; receiver node: the four decode servers on GPUs 0–3.  Every KV flow is N0 → N1 through `mlx5_0` (`PD_IB_DEVICE=mlx5_0`
in each stack's `path_record_s<k>.txt`; GPUDirect transports `NET/IB/0/GDRDMA` in the in-job calibration).  GPUs 2–3 are on the other socket
from the NIC on both nodes (`topo.txt`), i.e. competitors B2 and B3 send through the inter-socket link.  Tenants are independent and
equal-weight: A's entitlement is C/2 against one competitor and C/4 against three, and the isolated reference paces A's sender to that share
with the other stacks up and idle.  A: Poisson 1 req/s, 512 / 2 k / 8 k cycling, seed 41 (unused before), 89 requests in 90 s.  Competitors: 44
8 k-prompt requests each in 90 s; *natural* = a Poisson process conditioned on 44 arrivals (uniform order statistics, seeds 101–103),
*aligned* = A's 29 8 k arrivals plus every second 2 k arrival (identical for the three competitors; a labelled stress test with the same
contents, count and mean load).  Schedules on A's stack (the Phase III injector): uniform 2048 (same-compute anchor), uniform 1024
(isolation comparator), geometric 8192 → 1024 (the frozen rule).  Per schedule and repetition: `ref_half`, `ref_quarter`, `nat1`, `nat3`, `ali3`;
rep 1 also repeats `ref_quarter` for the first schedule (noise floor).  Schedule order rotated across the three repetitions.
Per-request instrumentation: client per-token timestamps; server time stats; per-stack KV logs with per-chunk transfer submit/done wall times
on the sender node (one clock for all four stacks, so overlap needs no cross-node correction); NIC counters and 5 ms samples on both nodes.

## 2. Layer-wise KV transfer: not available in this stack (checked before the primary experiment's data)

The pinned stack (SGLang 0.5.23, Mooncake transfer engine 0.3.14, NIXL 1.5.2) sends a request's KV **per completed prefill chunk**: the prefill
scheduler calls `send_kv_chunk(req, last_chunk, end_idx)` after each chunk's forward (`sglang/srt/disaggregation/prefill.py`, call sites at
lines 1073 / 1125 / 1195 / 1444 / 1499), and both connectors then transfer *all layers* of that chunk's pages in one batch
(`mooncake/conn.py` `send_kvcache` → `batch_transfer_sync` over `for layer_id in range(layers_current_pp_stage)`; `nixl/conn.py` likewise).
There is no server flag or environment variable for per-layer streaming (the only "layer" options are pipeline-parallel layer sharding and
NVTX layer markers), and the model forward exposes no per-layer completion hook to the disaggregation layer.  Genuine layer-wise transfer
(a layer's KV leaving the GPU while later layers are still computing) would need (a) a per-layer event in the attention/KV-write path,
(b) per-layer transfer issue with the decode side accepting partially written pages, and (c) decode readiness tracking per layer — an
engine port, not a configuration.  Subdividing a completed chunk's transfer (which the DNF sender could do) does not exercise the mechanism
and was therefore not run.  **Blocker recorded; the layer-wise comparison remains open** (§6).  The Phase III related-work note names it as the
stronger alternative for the same exposed term (PHASE3_ABSTRACTIONS §5: fabric-lib's layer-wise RDMA transfer; DistServe-style chunk-level vs
request-level transfer).

## 3. How much contention did independent inference jobs create?

Three repetitions (jobs 18448243–18448245; rep 1 della-l09g[1,3], rep 2 della-l09g[4-5], rep 3 della-l08g6 + della-l09g4; C = 12.24 GB/s), 89 A
requests and 44 per competitor per condition, no failed requests anywhere (`A_n_fail` = 0, competitors 0), drain included in every window.
`analysis/p4_multi.py` → `p4_multi_conditions.csv`, `p4_multi_summary.md`, `p4_multi_requests_overlap.csv`.

* **Offered load and occupancy.**  Each competitor completes its 44 8 k prefills in ~0.75 s each (prefill GPU ~37 % busy) and emits one 1.15 GB
  transfer per request at 9.5–11.8 GB/s; the three together are on the wire **17–18 % of the time** (measured union of their transfer records;
  the model said 15 %), one competitor 5 %.  Competitor stacks saw 870–940 ms TTFT at 16 tokens/s each (B2 / B3 in the natural runs 1.3–1.4 s
  because their arrival seeds bunch requests; in the aligned runs all three ~930 ms).
* **Overlap with A's transfers.**  Fraction of A's KV transfer time during which a competitor transfer was active: **nat1 0.05–0.08, nat3
  0.27–0.31, ali3 0.43–0.63**; fraction of A's transfer starts inside a competitor transfer: 0.03–0.05 / 0.16–0.17 / 0.26–0.33 (model: 0.05 /
  0.15–0.18 / 0.14–0.29).  The aligned stress test did what it was designed to do: 24 % of A's 8 k transfers were overlapped for more than half
  their duration, against 2 % in the natural three-competitor case and none with one competitor.
* **What the overlap did to the wire.**  A's 8 k transfers ran at 11.8 GB/s with no overlap, 10.5 GB/s on average when overlapped, and 6.4–6.9
  GB/s when overlapped for more than half their duration (per-request table in `p4_multi_summary.md`) — real sharing, in the per-lane
  proportions Phase III measured.  A's KV stage for 8 k requests: uniform 2048 28 ms (nat1, nat3) → 45 ms (ali3); geometric 2 → 6 ms;
  uniform 1024 15 → 36 ms.
* **What it did to users.**  Nothing measurable at the token contract: **A's tokens beyond its paired isolated reference + 50 ms: 0.00–0.19 % in
  every one of the 27 contended runs** (noise floor from the repeated reference: 0.00 %; at +25 ms likewise ≤ 0.2 %).  The reference is A alone
  paced to its entitlement (C/2 or C/4), and A in the shared runs is *faster* than that reference almost always: uniform 2048's 8 k requests come
  in 42–55 ms *early* in the three-competitor runs, geometric's +1 to +2 ms, uniform 1024's −1 to −12 ms.  Even the 24 % of aligned 8 k
  transfers that spent more than half their time sharing the wire got ≥ C/2 on average.  With three equal competitors A's entitlement is a
  quarter of the wire, and three independent prefill-bound jobs never came close to taking three quarters of it.
* **Validation of the timestamp basis.**  Overlap uses the sender node's KV logs only (one clock, no cross-node offset); chrony offsets on both
  nodes were < 0.1 ms in all three jobs (`job_*_env.txt`); the model's predicted overlap fractions (0.05 / 0.15–0.18 / 0.14–0.29) bracket the
  measured natural ones and underestimate the aligned one (its FCFS prefill model times the competitors' sends ~100 ms early).

**Answer to question 1: no.**  Independent inference traffic from three prefill-bound 8 k-prompt tenants, even deliberately aligned to A's
long requests, created measurable sharing (A's transfer rate halved during the overlapped transfers) but **no consequential contention**:
no token-contract violations for any schedule, and a user-visible cost on A's long requests of at most a few tens of milliseconds (§4).  This
is the Phase III two-tenant result (§12.1 there) confirmed with three times the fan-in and forced alignment; the compute-bound KV production
rate of a real prefill GPU (~0.56 GB/s per worker here) is the boundary that keeps a 12 GB/s link uncontended, and this experiment quantifies
it rather than assumes it.

## 4. Did the frozen schedule improve absolute user performance as well as isolation?

The isolation (token-contract) comparison is a three-way tie at zero.  The user-visible comparison is absolute TTFT per prompt class (pooled
p50 / p95 mix the classes and are reported in `p4_multi_summary.md` but mislead: the pooled median sits at the 2 k / 8 k boundary).  Means over
the three repetitions, min–max in brackets (ms):

| competitors | schedule | TTFT 512 p50 | TTFT 2 k p50 | **TTFT 8 k p50** | **TTFT 8 k p95** | 8 k excess vs paced ref | tokens > 50 ms | A tokens/s |
|---|---|---|---|---|---|---|---|---|
| one, natural | uniform 2048 | 74 [73–76] | 197 [197–198] | **825 [823–827]** | **945 [942–947]** | −10 | 0.00 % | 48.2 |
| | uniform 1024 | 80 [78–83] | 203 [201–205] | 932 [928–933] | 1118 [1113–1121] | 0 | 0.01 % | 48.2 |
| | geometric | 80 [78–82] | 203 [201–205] | 925 [923–926] | 1113 [1107–1120] | +1 | 0.02 % | 48.2 |
| three, natural | uniform 2048 | 75 [74–76] | 200 [199–202] | **828 [824–834]** | **951 [946–957]** | −55 | 0.00 % | 48.3 |
| | uniform 1024 | 92 [82–112] | 207 [206–209] | 932 [929–935] | 1120 [1116–1123] | −12 | 0.00 % | 48.2 |
| | geometric | 85 [82–87] | 207 [203–209] | 924 [922–925] | 1112 [1109–1113] | +1 | 0.00 % | 48.2 |
| three, aligned | uniform 2048 | 77 [76–80] | 199 [198–200] | **838 [827–846]** | **970 [948–993]** | −42 | 0.00 % | 48.3 |
| | uniform 1024 | 91 [84–103] | 205 [202–206] | 934 [932–936] | 1126 [1123–1129] | −1 | 0.06 % | 48.2 |
| | geometric | 86 [79–99] | 206 [203–211] | 925 [922–928] | 1113 [1111–1115] | +2 | 0.00 % | 48.2 |

Model C's prospective prediction (PHASE4_PLAN §5, w = 1) beside the observation: 8 k excess −20 / 0 / −0 (nat1 u2048 / u1024 / geo) vs −10 / 0 / +1
measured; −70 / −20 / −23 (nat3) vs −55 / −12 / +1; 0 / −13 / 0 (ali3) vs −42 / −1 / +2; violations 0 % everywhere, measured 0 %.  The model
got the ordering and the null right; its absolute 8 k TTFT (219–232 ms pooled p50) is not comparable to the per-class numbers above.

* **Isolation.**  Identical: the schedule cannot improve on zero.  Where the Phase III bulk neighbour made uniform 2048 miss the contract on
  85 % of tokens and geometric on 0.7 %, three real jobs — even aligned — leave every schedule at 0.0–0.2 %.
* **Absolute latency.**  Uniform 2048 is the fastest schedule for long prompts under every competitor set: **8 k TTFT p50 825–838 ms vs 924–934
  for geometric and uniform 1024, p95 945–970 vs 1112–1126**; the 97–100 ms gap is prefill compute (8 k forward 762 vs 862 / 867 ms, §2 of the
  Phase III erratum: the 4110-token first chunk and the high-context tail chunks cost more than four 2048 chunks).  Contention adds 13 ms to
  uniform 2048's 8 k p50 (825 → 838) and 25 ms to its p95 (945 → 970) from one natural competitor to three aligned ones — the exposed last
  chunk's share of a busy wire — and nothing measurable to geometric's (925 → 925, 1113 → 1113): the schedule does remove the network term,
  but the network term is a quarter of its compute premium.  For 2 k prompts the three schedules are within 10 ms (uniform 2048 again fastest);
  for 512-token prompts within 15 ms, geometric and uniform 1024 slightly slower (co-batching with the long requests' smaller chunks).
* **Throughput.**  48.2–48.3 completed tokens/s for every schedule and competitor set (the arrival process sets it; no stalls, no drain
  artefacts); competitor throughput 16 tokens/s each regardless of A's schedule.
* **Run-to-run spread.**  Per-class TTFT p50 repeatable to ±2–5 ms across repetitions for 2 k and 8 k prompts (the 512 class ±10 ms, co-batching);
  the token-violation fractions' request-clustered 95 % intervals are [0, 0.2 %] throughout.

**Answer to question 2: no.**  Under independent inference traffic the frozen geometric schedule neither improved isolation (there was nothing
to improve) nor absolute user performance; it cost long-prompt users ~100 ms of TTFT (+12 %) for a network term worth 13–25 ms at most, while
short and medium prompts were unchanged within 10 ms and throughput was identical.  Uniform 2048 — the same-chunk-count anchor — is the better
configuration in this regime.  The schedule's value (Phase III) is confined to neighbours that saturate the link with several lanes; a model
that predicts the overlap, as Model C did here, is what should decide when to switch.

## 5. Layer-wise transfer

The pinned 0.5.23 stack has no layer-wise path (§2).  Layer-pipelined transfer exists only in closed, unmerged pull requests; the most complete,
[#28529](https://github.com/sgl-project/sglang/pull/28529) (clarkliucs, closed 9 Oct 2026, base before 0.5.21), was installed from its fork
branch (commit 2c88fb2, "Disable prefill CUDA graph for layer pipeline") into a separate venv (`venvs/sglang-lp`: sglang 0.0.0.dev50+g2c88fb2a7,
torch 2.11.0, flashinfer 0.6.12, sglang-kernel 0.4.4, Mooncake 0.3.14, same router) — a different software stack from the primary experiment,
which the comparison keeps in mind by using its own same-engine controls.

**Smoke test (job 18449960; `p4_lp_smoke.md`):** four stacks, A alone, 12 × 8 k + 6 × 2 k greedy requests each, LP off / on × chunked prefill
8192 / 2048.  (i) **LP engages**: the prefill server disables its CUDA graph for the per-layer hook and exports `kv_transfer_layer_group_chunks_total`
= 426 after 17 requests (0 with LP off); with chunked prefill 2048 the layer-group latency histogram is populated as well, so LP composes with
chunked prefill.  (ii) **The mechanism is genuine**: the per-request server time stats show the post-forward transfer of an 8 k request at
1155.9 MB / 13.7 GB/s without LP and **0.84 MB with LP** — the layer groups left the GPU during the forward and only the trailing finalizer
remained — which is the trace the brief asked for.  (iii) **Outputs are unchanged**: greedy generations for four prompt lengths are byte-identical
LP on vs off at both chunk sizes.  (iv) Cost: the eager prefill (no CUDA graph) and the hook make the 8 k forward 818 vs 814 ms (c8192) and
840 ms with chunked 2048; alone, LP shortened 2 k TTFT 204 → 169 ms and 8 k 837 → 831 (c8192) but lengthened 8 k 822 → 870 (c2048).

**Crossed comparison (job 18450553): A on the fork venv with chunked 2048 / 8192 × LP off / on, each alone, with
three natural and three aligned competitors (the same competitor stacks and traces as §3), lateness against the same-variant alone run and
absolute TTFT per class; `analysis/p4_lp_cross.py` → `p4_lp_cross.md`.**  Results in §5a.

### 5a. Crossed comparison (job 18450553, one run; `p4_lp_cross.md`, `p4_lp_cross.csv`)

A on the fork venv (unpatched, the engine's own uniform chunking), the same three competitor stacks and traces as §3; control = the same variant
alone (unpaced).  TTFT per prompt class (ms) and A's tokens beyond the alone run's paired token:

| A's engine variant | competitors | TTFT 512 p50 | TTFT 2 k p50 | TTFT 8 k p50 | TTFT 8 k p95 | first-token excess p90 | tokens > 25 / 50 ms | 8 k post-forward transfer |
|---|---|---|---|---|---|---|---|---|
| chunked 2048, LP off | alone | 79 | 186 | 810 | 1062 | 0 | 0 / 0 % | 1156 MB |
| | three natural | 80 | 189 | 823 | 1064 | +13 | 1.8 / 0.0 % | |
| | **three aligned** | 82 | **226** | 834 | 1064 | **+46** | **20.2 / 5.5 %** | |
| chunked 2048, **LP on** | alone | 85 | 186 | 814 | **1182** | 0 | 0 / 0 % | **0.8 MB** |
| | three natural | 85 | 187 | 827 | 1183 | +2 | 0.3 / 0.3 % | |
| | three aligned | 84 | **187** | 825 | 1184 | **+9** | **3.4 / 0.0 %** | |
| chunked 8192, LP off | alone | 84 | 199 | 808 | 1079 | 0 | 0 / 0 % | 1156 MB |
| | three natural | 81 | 199 | 802 | 1075 | +5 | 1.1 / 1.1 % | |
| | three aligned | 82 | 197 | 802 | 1075 | +1 | 0.0 / 0.0 % | |
| chunked 8192, LP on | alone | 82 | 175 | 807 | **1453** | 0 | 0 / 0 % | 0.8 MB |
| | three natural | 84 | 175 | 809 | 1454 | +4 | 0.0 / 0.0 % | |
| | three aligned | 83 | 174 | 808 | 1459 | +5 | 0.0 / 0.0 % | |

* **Against the same-engine unpaced control the contention is visible where the paced reference hid it.**  Chunked 2048 with pipelining off
  under aligned competitors: the 2 k requests' TTFT rises 186 → 226 ms (+22 %), first-token excess p90 +46 ms, 20 % of tokens more than 25 ms
  late and 5.5 % more than 50 ms.  (The primary experiment's reference was A paced to C/4, 90–120 ms slower than this unpaced control for a
  2 k request; measured against *that*, the same traffic produces 0 % violations.  Both statements are true; they answer different questions —
  the FairInference contract versus what a user alone on the link would have seen.)
* **Layer pipelining removes it**: with LP on, 2 k TTFT stays at 187 ms under aligned competitors, excess p90 +9 ms, 3.4 % beyond 25 ms, 0 beyond
  50 — the post-forward transfer of an 8 k request falls from 1156 MB to 0.8 MB and there is almost nothing left on the wire to contend for.
* **But LP costs more than it saves**, at this stack: eager prefill (CUDA graph disabled) and the per-layer hook raise the 8 k TTFT p95 from
  1062 to 1182 ms at chunk 2048 (+120 ms) and from 1079 to 1453 ms at chunk 8192 (+370 ms), while p50s and throughput are unchanged; the 512
  class pays +6 ms.  Per request it trades a 13–46 ms contention term on the affected classes for a 120–370 ms tail term on the long prompts.
* **With chunk 8192 the fork engine shows no contention effect at all** (aligned: 8 k TTFT 802 vs 808 alone, 0 % beyond 25 ms) even though the
  whole 1.15 GB is sent after the forward.  The aligned competitors' sends (0.75 s after arrival) precede A's 8 k send (after its ~0.81 s
  unchunked forward) by enough that the three 1.15 GB transfers are largely over when A's starts; at chunk 2048 A's 2 k requests' transfers, not
  its 8 k ones, are the ones that land inside the competitors' sends.  This is the timing argument of Model C in a form the model did not
  predict (it was built for the patched 0.5.23 path).
* **Limitations of this arm.**  One run, one node pair (della-l08g6 → della-l09g4), a different engine build from the primary experiment (dev
  branch, torch 2.11, flashinfer 0.6.12), no paced reference (the DNF sender is not ported to the fork), and the per-request overlap could not be
  measured on A's side (the fork's post-forward `transfer_speed` statistic is undefined for chunked prefill; competitor occupancy was the same
  17–18 % as in §3 by construction of the traces).  The geometric schedule could not be crossed with LP (the chunk injector is part of the DNF
  patch); the engine's uniform 2048 stands in for the same-cost anchor.

## 6. Findings

1. **Independent inference traffic did not create consequential contention on this setup.**  Three prefill-bound Qwen3-8B tenants with 8 k
   prompts put 1.7 GB/s on a 12.2 GB/s link (on the wire 17–18 % of the time); A's transfers overlapped theirs 27–31 % of the time naturally and
   43–63 % when the arrivals were aligned, and the overlapped transfers ran at half rate — yet A's token contract against its C/4 entitlement was
   met for 99.8–100 % of tokens under every schedule, and the user-visible cost on A's long requests was 13–25 ms.  The real-traffic boundary is
   compute: a prefill GPU cannot generate KV faster than ~0.6 GB/s at this prompt mix, so four equal tenants cannot saturate the link.
2. **The frozen geometric rule did not improve absolute user performance, and isolation had nothing to improve.**  It removed the network term
   (8 k KV stage 2–6 ms vs 28–45 ms for uniform 2048) at a prefill-compute premium of ~100 ms on 8 k prompts (+12 % TTFT p50 and p95), unchanged
   2 k and 512 latency within 10–15 ms, identical throughput.  Uniform 2048 is the better configuration under independent-job traffic; the
   Phase III claim that geometric came "at the same cost" is withdrawn (erratum recorded in PHASE3_REPORT §12.4 and the memo).  The
   dependency-aware model predicted the null and the ordering before the runs.
3. **Layer-wise transfer does not change the conclusion.**  It is real but exists only as an unmerged prototype (fork of PR #28529); it composes
   with chunked prefill, moves a 1.15 GB request's post-forward transfer to under 1 MB, and under aligned competitors it removes the contention
   that the unpaced control exposes at chunk 2048 (2 k TTFT +40 ms → +1; tokens beyond 25 ms 20 % → 3 %).  It does so at a tail cost — eager
   prefill adds 120–370 ms to the 8 k p95 — larger than the 13–46 ms contention it removes, exactly as the geometric schedule's compute premium
   exceeded its network saving.  In this regime both remedies attack a term worth tens of milliseconds and pay a hundred or more for it; the
   finding that independent-job traffic is not consequential stands, now also against an unpaced control, and the remaining open item is a
   mainline implementation of layer-wise transfer that keeps the CUDA graph (one run, one engine build here: §5a's limitations).

Deliverables: comparison table (§4), lateness-vs-overlap plots (`figures/della_p4/fig_p4_1_lateness_vs_overlap.png` per run,
`fig_p4_2_request_overlap.png` per 8 k request), job IDs and configurations (`results/della_p4/.jobs_submitted.txt`, `raw_results/p4_multi_rep<k>/{traces.json,
ctl_*,path_record_s<k>.txt,topo.txt,versions.txt,commit.txt,wire.json}`), analysis paths above.
