# Phase IV plan — the frozen geometric chunk schedule against independent inference jobs (Della, 2026-11-26)

**Status of this document.** Written and committed before any Phase IV output was read (jobs 18448243–18448245 submitted at the time of
writing; code at commit 4bea9e9).  Quantitative predictions are appended from `analysis/p4_predict.py` (prospective: nothing from the
Phase IV runs) before the first result file is opened.  Changes after that point are logged at the end.

## 1. Question

Does the Phase III schedule rule — prefill chunks halving from 8192 to a 1024-token tail (`g8192`), chosen so that each chunk's KV at the
tenant's contended rate fits under the next chunk's compute — improve *user-visible* token latency (absolute TTFT, output throughput, and
the FairInference token contract) when the competing KV traffic comes from independent inference jobs rather than a synthetic bulk
neighbour?  Phase III measured the schedule only against a saturating four-QP NCCL stream (uniform 2048: 85 % of tokens > 50 ms late,
geometric: 0.7 %, both at 373 ms mean isolated prefill compute per request); a single real Qwen3-8B tenant generated ~1.2 GB/s and was on
the wire ~10 % of the time (PHASE3_REPORT §12.1).  A null result answers the question.

## 2. Frozen setup

| Item | Value |
|---|---|
| Code | commit 4bea9e9 (branch phase3); `slurm/p4_multi.sbatch`, `serving/sglang/tenant_trace_client.py` (explicit arrival lists), `serving/sglang/dnf_patch/dnf_kv_sched.py` (`patch_scheduler` chunk injector, Phase III), `analysis/p4_predict.py` |
| Engine | SGLang 0.5.23 + sglang-router 0.3.2, Mooncake transfer engine 0.3.14 over RDMA (`--disaggregation-transfer-backend mooncake --disaggregation-ib-device mlx5_0`), `--mem-fraction-static 0.7 --attention-backend triton --sampling-backend pytorch`, chunked prefill 8192 at launch, request time-stats logging; versions recorded per job in `versions.txt` |
| Model | Qwen3-8B (snapshot b968826d…), fp16; KV 144 KiB per token (8 k prompt → 1.15 GB) |
| Nodes | two `gpu80` nodes (4 × A100 80 GB, HDR100 `mlx5_0`), non-exclusive allocation of all four GPUs per node; GPUs 2–3 are on the other socket from the NIC (recorded in `topo.txt`) |
| Placement | N0 = sender: stack s0 (tenant A) prefill on GPU 0, competitor stacks s1–s3 prefill on GPUs 1–3; N1 = receiver: the four decode servers on GPUs 0–3.  Every KV flow is N0 → N1 through `mlx5_0` (same port, same direction); one router per stack on N0 |
| Instrumentation | per-stack KV log (`DNF_KV_SCHED=1`: per-chunk send records with submit/done times, per-request prefill-finished and decode-side times), per-request server time stats, per-token client timestamps, NIC counters before/after and 5 ms samples on both nodes, chrony offsets per node (cross-node timestamps validated in Phase III: offsets < 0.1 ms) |
| Wire capacity C | calibrated in-job (10 s GPUDirect stream GPU 0 → GPU 0 before the stacks start); Phase III pairs gave 11.1–12.2 GB/s |
| Tenant model | A and B1–B3 are **independent equal-weight tenants**.  A's entitlement: **C/2 against one competitor, C/4 against three**.  The isolated reference (`ref_half_S`, `ref_quarter_S`) runs A alone on its stack with its KV sender paced to that share (32 MB chunks, 32 MB burst) while the other stacks are up and idle; the same definition in every replay |
| Competitor engines | default Mooncake settings (QP count not set → engine default; recorded in `path_record_s<k>.txt`), uniform 8192 chunks, unpaced.  No elevated QP counts in the primary comparison |
| Schedules (A's ctl) | **u2048** uniform 2048 (same-compute anchor: 373 ms mean isolated prefill forward in Phase III), **u1024** uniform 1024 (stronger isolation comparator: 2 % > 50 ms at 402 ms), **g8192** geometric 8192 → 1024, ratio 0.5 (the frozen rule: 373 ms, 0.7 %).  The rule is fixed; nothing is tuned on Phase IV data |
| A's workload | Poisson 1 req/s, prompts cycling 512 / 2048 / 8192 tokens (+27 header), 48 output tokens, concurrency cap 16, 90 s, **seed 41** (never used before; Phase II/III used seed 11), unique per-request prefixes (no radix-cache reuse, `RUN_NONCE`) |
| Competitors' workload | 8192-token prompts, 32 output tokens, **44 requests each in 90 s** (0.49 req/s; a 8 k prefill is ~0.7 s, so each competitor's prefill GPU is ~35 % busy and produces ~0.56 GB/s of KV; three → 1.7 GB/s ≈ 14 % of the wire).  **Natural** arrivals: 44 uniform order statistics on (0.5, 90] s per competitor (seeds 101 / 102 / 103) = a Poisson process conditioned on its count, independent of A.  **Aligned** (labelled stress test): the 44 arrival times are A's 29 8 k-prompt arrivals plus every second one of A's 2 k arrivals, identical for the three competitors, so their 8 k prefills finish together with A's 8 k prefill and the four KV sends coincide.  Same contents, count and mean offered load in both |
| Conditions per schedule S, per repetition | `ref_half_S`, `ref_quarter_S` (A alone, paced), `nat1_S` (A + B1 natural; share C/2), `nat3_S` (A + B1–B3 natural; C/4), `ali3_S` (A + B1–B3 aligned; C/4); rep 1 adds `ref_quarter_S_rep` for the first schedule (noise floor) |
| Repetitions | three jobs, schedule order rotated: rep 1 u2048, u1024, g8192; rep 2 g8192, u2048, u1024; rep 3 u1024, g8192, u2048 |
| Pairing | by (tenant, request index, token index) against the schedule's own reference in the same job; every request of the 90 s window counts, unfinished or failed requests are reported as such and never dropped from the denominator |
| Instrumentation control | not re-run here (all eight GPUs carry stacks): the Phase III `shape` job is the bulk-neighbour control for the same three schedules (u2048 85 %, u1024 2 %, g8192 0.7 % of tokens > 50 ms under a saturating 4-QP stream) |

## 3. What is measured and how it is reported

Per condition: A's absolute TTFT p50 / p95, A's completed output tokens per second over the 90 s window plus drain, fraction of A's tokens
more than 50 ms behind the paired reference token (and 25 / 100 ms), competitors' TTFT and throughput, prefill forward time, KV transfer
duration, decode-side wait, request stalls / failures / drain time.  **Overlap**: from the KV logs, the fraction of A's KV-ready events and of
A's transfer time that coincide with an active competitor send (sub-record submit→done intervals), per condition; NIC counters confirm the
shared port.  Run-to-run spread over the three repetitions and request-clustered bootstrap intervals for the violation fractions.  The
model's prospective prediction (§5) is printed beside each observation.  Deliverables: one comparison table, a plot of token lateness
against measured overlap, job IDs / configs / analysis paths (`analysis/p4_multi.py`).

## 4. Qualitative predictions (recorded before the data)

1. **Contention from independent jobs is small.**  Three competitors at 35 % prefill utilisation put ~1.7 GB/s on a 12 GB/s link; the
   fraction of A's transfer time that overlaps a competitor send will be ~15–25 % (natural) and the overlapping transfers see A's share fall
   from C to C/(1+n) for the overlap.  Against a reference paced to C/4, A is *faster* than its reference most of the time (negative excess),
   so token-contract violations will be rare for every schedule in the natural conditions (expected ≤ 5 % of tokens beyond 50 ms, with the
   8 k requests in uniform 2048 the only candidates).
2. **The schedule's isolation advantage appears only where overlap is forced.**  In the aligned three-competitor case the 8 k sends of four
   stacks coincide: uniform 2048's exposed last chunk (288 MB) at C/4 instead of C costs ~+50–70 ms on A's 8 k requests; geometric and
   uniform 1024 hide it (+≤ 20 ms).  So the ordering u2048 > u1024 ≈ g8192 in lateness should hold in `ali3`, weakly in `nat3`, not in `nat1`.
3. **Absolute user performance.**  Against the *unpaced alone* execution, every schedule's TTFT is dominated by prefill compute, not the
   network: uniform 1024 pays ~+30 ms per 8 k request in prefill compute (402 vs 373 ms mean forward), geometric nothing versus uniform
   2048.  Hence geometric should match uniform 2048's absolute TTFT p50 and beat it at p95 only in the aligned case; uniform 1024 should be
   worse at p50 everywhere.  Throughput (tokens/s) is set by the arrival process and will not differ between schedules by more than noise.
4. **The model.**  Model C with the competitors as time-varying service predicts the per-bucket excess within ~20 ms and the violation
   fractions within ~5 points, as in Phase III; the main risk is the competitor sends' timing (prefill FCFS of the competitor stacks).
5. **Layer-wise transfer** is not available in the pinned stack (checked: SGLang 0.5.23's Mooncake and NIXL connectors both send per
   completed chunk; no layer-streaming option exists) — step 4 of the brief will be documented as a blocker, not measured.

## 5. Quantitative predictions (appended from analysis/p4_predict.py before the data)

Model C, competitors as a time-varying service (each competitor stack: FCFS prefill from its arrival list, one 1.15 GB send per request at the
forward's end, active sends share the wire; A's rate C·w/(w+n) with n active competitor sends), A's reference paced to its share, C = 12.2 GB/s.
Rows with w = 1 (both sides Mooncake engines, one lane each) are the primary prediction; w = 1.3 is the Phase II NCCL-lane weight as the alternative.
excess = first token vs the paired paced reference (ms); frac_req_gt50 = share of A's requests beyond +50 ms; ttft = absolute first token (ms);
overlap_mean = fraction of A's transfer time during which a competitor send is active; comp_busy_frac = fraction of the run with any competitor on the wire.

```
   w comps          schedule  excess_8k_med  excess_2k_med  excess_512_med  frac_req_gt50  ttft_p50_shared  ttft_p95_shared  ttft_p50_ref  ttft_p95_ref  ttft_p50_alone  overlap_mean  comp_busy_frac
1.00  nat1      uniform-2048         -19.81         -25.08           -6.51           0.00           219.10          1000.92        232.41       1017.30          217.98          0.03            0.05
1.00  nat1      uniform-1024          -0.33         -12.70           -6.51           0.00           270.14          1079.96        276.65       1090.19          270.14          0.05            0.05
1.00  nat1 geo-8192-tail1024          -0.05         -12.55           -6.51           0.00           218.31           993.61        219.09       1003.74          212.41          0.05            0.05
1.00  nat3      uniform-2048         -69.97         -75.24          -25.51           0.00           232.41          1010.95        282.57       1066.12          217.98          0.15            0.15
1.00  nat3      uniform-1024         -20.46         -38.11          -19.54           0.00           270.14          1080.62        289.68       1110.64          270.14          0.15            0.15
1.00  nat3 geo-8192-tail1024         -22.79         -37.64          -19.54           0.00           219.09           996.21        244.18       1024.01          212.41          0.18            0.15
1.00  ali3      uniform-2048           0.00         -75.24          -19.54           0.00           224.59          1015.79        282.57       1066.12          217.98          0.21            0.15
1.00  ali3      uniform-1024         -13.03         -38.11          -19.54           0.00           270.14          1079.96        289.68       1110.64          270.14          0.14            0.15
1.00  ali3 geo-8192-tail1024           0.00         -37.64          -19.54           0.00           218.31          1001.42        244.18       1024.01          212.41          0.29            0.15
1.30  nat1      uniform-2048         -19.81         -25.08           -6.51           0.00           219.10           999.65        232.41       1017.30          217.98          0.03            0.05
1.30  nat1      uniform-1024          -0.33         -12.70           -6.51           0.00           270.14          1079.96        276.65       1090.19          270.14          0.05            0.05
1.30  nat1 geo-8192-tail1024          -0.05         -12.55           -6.51           0.00           216.19           993.61        219.09       1003.74          212.41          0.05            0.05
1.30  nat3      uniform-2048         -69.97         -75.24          -27.01           0.00           226.62          1006.32        282.57       1066.12          217.98          0.15            0.15
1.30  nat3      uniform-1024         -20.46         -38.11          -19.54           0.00           270.14          1079.96        289.68       1110.64          270.14          0.15            0.15
1.30  nat3 geo-8192-tail1024         -22.79         -37.64          -19.54           0.00           218.31           995.61        244.18       1024.01          212.41          0.18            0.15
1.30  ali3      uniform-2048         -17.36         -75.24          -20.71           0.00           219.10          1008.84        282.57       1066.12          217.98          0.26            0.15
1.30  ali3      uniform-1024         -14.78         -38.11          -19.54           0.00           270.14          1079.96        289.68       1110.64          270.14          0.14            0.15
1.30  ali3 geo-8192-tail1024          -8.60         -37.64          -19.54           0.00           218.31           999.62        244.18       1024.01          212.41          0.28            0.15
```

**Reading of the numbers (before the data).**  Competitor traffic occupies the wire 5 % (one) to 15 % (three) of the time; A's transfers overlap it
for the same order of fraction.  Against a reference paced to C/4, A is faster than its reference nearly always (negative excess), so the
token contract is met by every schedule in `nat1` and `nat3`, and the schedules are indistinguishable there.  Only the aligned case forces
uniform 2048's exposed last chunk onto a busy wire, and even then the predicted penalty is modest; geometric and uniform 1024 stay at the floor.
Absolute TTFT: geometric ≈ uniform 2048 at p50 (same compute) and ≤ it at p95; uniform 1024 pays its compute at p50.  The decisive check is
therefore the *aligned* three-competitor case and the measured overlap; a null result in the natural cases is the expected outcome.

*Appended 2026-11-26 before any Phase IV output file was opened (jobs 18448243–5 running).*
