# P/D-Serve — P/D-Serve: Serving Disaggregated Large Language Model at Scale
- **Citation:** Yibo Jin, Tao Wang, Huimin Lin, et al. (30 authors, Huawei Technologies). arXiv:2408.08147v1, 2024-08-15 (only version); preprint, no venue listed.
- **Links:** https://arxiv.org/abs/2408.08147 ; https://arxiv.org/html/2408.08147v1 ; https://arxiv.org/pdf/2408.08147v1
- **Verification status:** Unmarked statements come from the evidence ledger (full text read 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the arXiv HTML v1 (Abstract, Secs. 1, 2.2.3, 3.1, 3.2, 3.6, 3.7, 4.1, 4.2); the ledger quotes from those sections were re-checked today. Secs. 2.1 and 6.1 are ledger-only.

## Problem it solves
Serving disaggregated LLMs "over tens of thousands of xPU devices" exposes three problems (Abstract): prompts differ by scenario, so a mixed pool mismatches prefill and decoding capacity; the scheduler's view of prefill load is inaccurate and causes timeouts; and "Block-fixed device-to-device (D2D) KVCache transfer over cluster-level RDMA... fails to achieve desired D2D utilization".

## Main abstraction
Fine-grained P/D groups per scenario, each mapped to a set of RoCE addresses; on-demand request forwarding with gateway retries; block-free (contiguous) D2D KV transfer restored by "RecvScatter" at the receiver.

## Mechanism
- P/D organization (Sec. 3.2): a group "works for specific scenario... is isolated to others"; the isolation is of instances and their scaling, not of the network path (re-read 2026-11-24). P/D ratios are adjusted per group (Sec. 3.3).
- On-demand forwarding (Sec. 3.5): a busy prefill rejects and the gateway retries elsewhere (re-read 2026-11-24).
- Block-free transfer (Sec. 3.6, Fig. 10): the sender keeps KV in "a contiguous buffer"; either per-layer or whole-model transfer can be triggered, a trade-off between "block-free transfer for entire KVCache (all layers) with transparency to services" and "per layer triggers with less transfer time but revision required on models".
- Concurrency (Sec. 3.6): "several concurrent transmissions share the D2D bandwidth, whose average completion time is actually less than the transfer one after another."
- Infrastructure (Sec. 3.7): NPUs "directly connected to top-of-rack (ToR) switches with RoCE v2 enabled". Each KV transfer "incurs multiple sub-transfers between a pair of P/D instances": "The conflict should be avoided among those sub-transfers, which requires the infrastructure to fully utilize the path diversity between ToR and spine switches. Note that a conflict may lead to hundreds of milliseconds." (re-read 2026-11-24)

## Evaluation
- What it optimizes: end-to-end throughput, TTFT SLO attainment (success rate), and D2D transfer time.
- Platform (Sec. 4.1): Ascend NPUs, MindSpore, Pangu models; a mirror environment (hundreds of NPUs) and the production cluster (tens of thousands). "All the results are normalized to a standard range 0∼1" (re-read 2026-11-24).
- Baseline (Sec. 4.1): "the first commercial version for disaggregated LLMs" (re-read 2026-11-24).
- Headline numbers (Abstract): +60% E2E throughput, +42% TTFT SLO, −46% D2D transfer time; 6.7x throughput against aggregated serving.
- Transfer (Sec. 4.2, Fig. 14(c)–(d)): "The average transfer time decreases 46%, compared with discrete block transfer"; "with conflicts during multi-hop transfer, the transfer time varies dramatically".
- Motivation (Sec. 2.2.3): "when conflicts occur along with multiple hops, the transfer time varies dramatically, even leading to hundreds of milliseconds. Such variance is unacceptable."
- Per-tenant isolation of the transfer path is not evaluated. Searched today's full text for "tenant", "isolat", "fairness", "contention", "interfer", "congest", "conflict": "isolated" refers to P/D instance groups (Sec. 3.2) and "conflict" to multi-hop path conflicts (Secs. 2.2.3, 3.7, 4.2); "tenant" does not occur.

## Relation to our work
Among the papers in this set, this is the only production report that KV transfer time is variable enough to matter; it attributes the variance to path conflicts in a multi-hop fabric. Our experiments are the endpoint-only complement: one node, no fabric. RQ2/RQ9 give the tail on our PCIe path: one competing process adds 2.6/12/47 ms at 64 MB/256 MB/1 GB; four competitors at 1 GB exceeded 100 ms in 100% of trials and 250 ms in none. On our path, delays of hundreds of milliseconds needed several competitors and GB-scale transfers. RQ3 qualifies the concurrency argument: concurrent transfers from k competing processes leave the victim a 1/(k+1) share, which is good for the average and says nothing about the one latency-critical transfer. RQ4 runs against block-free bulk transfer: inside one process an 8 GB bulk copy blocked a 64 MB copy for 304 ms (2.98 ms alone); chunking the bulk copy to 64 MB restored 1.1–1.4x at about 1% throughput cost. RQ1 puts a number (22.65 GB/s on one path) on the Sec. 6.1 remark that "PCIe is a substitute but with extra overhead".

## What it already solves — do NOT claim as novel
- Production evidence that KV transfer time varies strongly, up to hundreds of milliseconds, on shared paths.
- Contiguous bulk transfer instead of per-block transfer, and the per-layer versus whole-model trade-off.
- Letting concurrent transfers share bandwidth.
- Scenario-level grouping of P/D instances and gateway-side admission.

## What remains unanswered (relative to our question)
- Who causes a conflict: another scenario's transfers, or the request's own sub-transfers. The paper does not separate them.
- Magnitudes: every plot is normalized; no distribution, bound or percentile of transfer time is given.
- No endpoint (NIC or device) contention analysis; the remedy offered is path diversity.
- No metric relative to a group's isolated or fair-share performance.

## Relevant sections and figures
Sec. 2.1 (KV size); Sec. 2.2.3 (Fig. 4); Sec. 3.2; Sec. 3.6 (Fig. 10); Sec. 3.7 (Fig. 11); Sec. 4.2 (Fig. 14); Sec. 6.1.

## Claims that still require verification
- UNVERIFIED: absolute transfer times and bandwidths; the paper reports only normalized values and "about hundreds of Gb per second" for D2D bandwidth (Sec. 3.7).
- UNVERIFIED: whether P/D groups of different scenarios share ToR uplinks in the deployment; this decides whether the reported conflicts are cross-scenario interference.
- No venue is listed; the system is closed, so nothing can be reproduced.
