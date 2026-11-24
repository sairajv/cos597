> **Update 2026-11-24.** The text below is the one-page answer written on 2026-10-31, before the Adroit
> experiments, and is kept unchanged. Since then:
> * [POSITIONING.md](POSITIONING.md) is the current statement of what exists, what must not be claimed, and what
>   is open; [papers/](papers/) has one note per source (17), each re-read against its source on 2026-11-24.
> * Five sources were added: Delta Fair Sharing, VTC, TENT, KAIROS, Amazon Bedrock service tiers and quotas
>   (ledger rows marked "[added 2026-11-24]").
> * Section (e) is out of date: SGLang PR #47025 (the TENT transfer engine) was merged on 2026-11-13, and the
>   layerwise-transfer PR #23515 was closed unmerged on 2026-11-17. See
>   [papers/sglang_kv_transfer.md](papers/sglang_kv_transfer.md) and [papers/tent.md](papers/tent.md).
> * Section (g) predates the finding that one competing context yields exactly the fair share; see
>   [../reports/ADROIT_REPORT.md](../reports/ADROIT_REPORT.md) §4.
> * The ledger's `our_result` and `supports_or_weakens_project` columns were filled on 2026-10-31 by
>   `analysis/fill_ledger.py`; `evidence_ledger_before_fill.csv` is the ledger as first written.

# What is already known, and what exact experimental question remains open?

Companion files: `evidence_ledger.csv` (68 claims, each tied to a located section/figure/table), `sources.md` (every URL, fetched 2026-10-31, with failures), `model_configs.json` (HF configs for RQ8).

## (a) What FairInference guarantees, and over which resources

FairInference (arXiv:2609.18112v1) defines isolated execution as one where "each client is assigned its fair share of resources, such as GPU memory capacity, bandwidth, and compute" (Sec. 3; "bandwidth" is GPU memory bandwidth, Sec. 2) and delta-token fairness as: a well-behaved client's token that takes d in isolation "must be generated within d+delta time units in multi-tenant execution" (deadline d^k = T_k^ISO + delta, Sec. 4.1). Two mechanisms enforce it: a per-token-deadline EDF scheduler over GPU compute/batching (Algorithm 2) and a reservation-protected KV cache, rho_i = max(f_i - R_i^cache, 0) (Algorithm 3). The budget is split additively over exactly these two sources: delta_0 = delta_cache + delta_prefill, delta_k = delta_decode (Sec. 5.3.1). Evaluation is one A100-80GB, Llama-3 8B, 4-8 clients, delta in {0, 1, 5} s (Sec. 7). Composition across delta-fair stages is asserted but "in future work, we intend to evaluate the composition property" (Sec. 3); "multi-GPU settings" is future work (Sec. 9). No communication path appears in the model, mechanism, or evaluation.

## (b) What P/D systems establish about KV transfer cost

Uncontended and well engineered, transfer is small: Splitwise measures <7% of prompt compute, an ~8 ms (A100) / ~5 ms (H100) residual after layer-wise overlap, and a second-token penalty of 16.5% vs 64% serialized (Figs. 14-15). DistServe sizes a 512-token OPT-66B KV at 1.13 GB (90 Gbps at 10 rps) and reports <0.1% of latency with >95% of transfers under 30 ms over NVLink (Secs. 3.3, 6.3); intra-node it uses asynchronous cudaMemcpy (Sec. 5). KVDirect shows naive transfers only 13.2% effective (2.7 s transfer vs 0.9 s prefill for a 16K-token 70B request), reaches 22.23 GB/s vs UCX's 4.05 GB/s, and rejects layerwise pipelining as unnecessary (Secs. 3, 4.3). P/D-Serve cuts transfer time 46% with block-free bulk transfer and reports that under multi-hop conflicts "the transfer time varies dramatically, even leading to hundreds of milliseconds" (Sec. 2.2.3). NetKV gives 320 KB/token for Llama-3-70B, 3.2 s for a 128K-context TP=4 shard on 25 Gbps, and assumes a max-min share B_eff = B(1-c)/(1+n_inflight) among concurrent KV flows, in simulation only (Secs. I, III-D). Splitwise/DistServe optimize placement and goodput, KVDirect/P/D-Serve transfer speed and SLO, NetKV placement for TTFT; none manages per-tenant isolation, and all measure transfer without an adversarial neighbor.

## (c) What Justitia establishes about multi-tenant kernel-bypass communication

Without Justitia (Sec. 3): one 1 MB bulk RDMA flow inflates a 16 B latency-sensitive flow's median by 1.85x (IB) / 3.82x (RoCEv2) and 99th by 2.23x / 4x while the bulk flow is unaffected (Fig. 3); 16 bulk apps give 139x worse latency (App. B.1); a 1 GB-message app takes 1.22-1.51x more bandwidth than a 1 MB one (Fig. 5); DCQCN/PFC do not help because contention is at the end-host NIC (Sec. 3.3). With Justitia (Secs. 4-6): splitting into 5 KB chunks plus pacing restores 1.3/2.1 us (median/99th) at a 2 us target while halving the bulk flow to 22.4 Gbps (Fig. 11); chunk size traces an isolation-utilization Pareto (1 KB: 1.6/1.9 us, 38.1 Gbps; 50 KB: 2.4/4.8 us, 41.3 Gbps; untreated 10.8/14.1 us, 47.7 Gbps; Fig. 38); QP-count and message-size unfairness disappear (Fig. 13). All on RNICs with microsecond flows.

## (d) What FairBatching adds

An urgency metric against an absolute SLO envelope, slack_i = (arrival_i + ttft_slo + tpot_slo * j) - now (Sec. 3.1), a time-unit batch budget (Sec. 3.2), and a three-group dynamic priority that beats FIFO and static decode-first ordering (P99 TTFT 2.29x lower, Table 4). It is intra-engine and phase-vs-phase, not tenant-vs-tenant; measures against SLOs, not isolation; and is "PD-collocated... which avoids KV-cache transfer overhead" (Sec. 6.2).

## (e) What SGLang's current transport does (main @ fc32cbff69, 2026-10-31)

Documented engines: Mooncake and NIXL (plus Ascend); code adds MORI and FAKE. Same-node 1P1D is the documented first example (decode on `--base-gpu-id 1`), Mooncake expecting an mlx5 device, NIXL defaulting to UCX. KV is sent per prefill chunk as one all-layer batched transfer; four parallel transfer queues share bandwidth by default (`SGLANG_DISAGGREGATION_QUEUE_SIZE=4`). Layerwise transfer is not in main (PR #19931 closed unmerged; #23515, #34905, #38309 open; #23515 reports -61% to -68% TTFT at 1K-4K tokens). Open PR #47025 (Mooncake TENT) measured foreground P99 transfer latency of 22.8 ms under a busy NIC, 0.84 ms with foreground/background QP pools, "not exercised end to end."

## (f) The open question, stated precisely

In a 1P1D deployment where a FairInference-style scheduler holds every GPU-side token delay of well-behaved tenant A within delta on both GPUs, let Delta_comm be the extra time A's KV transfer takes because tenant B's transfers share the prefill-to-decode path. Is Delta_comm (i) bounded independently of B's demand, (ii) additive to delta_cache + delta_prefill, and (iii) small relative to delta in {50, 100, 250, 500, 1000} ms for Llama-3 8B/70B-sized KV? No paper measures P(Delta_comm > delta) for a co-tenant transfer: Justitia measured the RNIC analog at microsecond scale, NetKV assumes a 1/(1+n) share, SGLang's PR measured 22.8 ms P99 at the engine level only.

## (g) What tonight's same-node PCIe experiments can and cannot say

Can: the isolated transfer-time baseline on a PCIe Gen4 x16 + UPI (SYS) path (RQ1); foreground slowdown and share under 1-8 background streams, a direct test of the 1/(1+n) hypothesis (RQ2-3); the cudaMemcpy analog of Justitia Fig. 38 (RQ4); bulk vs layerwise, the analog of Splitwise Fig. 14 and PR #23515 (RQ5); DistServe's unmeasured claim that async copies do not block compute (RQ6); directionality (RQ7); byte-to-token mapping (RQ8); P(Delta_comm > delta) (RQ9); a real 1P1D if NIXL/UCX runs over PCIe here (RQ10). Cannot: speak to RNIC queue-pair scheduling, DCQCN, incast or multi-hop variance (Justitia's and P/D-Serve's regimes), to the NVLink regime DistServe/KVDirect assume, to cross-node tiers (NetKV), or to whether FairInference's scheduler composes across two GPUs, since its released evaluation is single-GPU. PCIe copy-engine arbitration is a different mechanism from RNIC WQE processing, so magnitudes transfer only as hypotheses.
