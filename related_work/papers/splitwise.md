# Splitwise — Splitwise: Efficient Generative LLM Inference Using Phase Splitting
- **Citation:** Pratyush Patel, Esha Choukse, Chaojie Zhang, Aashaka Shah, Íñigo Goiri, Saeed Maleki, Ricardo Bianchini. arXiv:2311.18677v2 (revised 2024-05-20). Venue ISCA 2024 per sources.md, which notes the arXiv page itself does not show it.
- **Links:** https://arxiv.org/abs/2311.18677 ; https://arxiv.org/html/2311.18677v2 ; https://arxiv.org/pdf/2311.18677v2
- **Verification status:** Unmarked statements come from the evidence ledger (full text read 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the arXiv HTML v2 (Abstract, Secs. II-F, III, IV, IV-A to IV-C, V-A, V-B, VI-A, VI-B, VII); the ledger quotes from those sections were re-checked today.

## Problem it solves
Prompt computation is compute-intensive and token generation is memory-intensive, with different latency, throughput and power behaviour; running both on the same machines wastes expensive GPUs. Splitwise splits the two phases onto separate machines so that clusters can be provisioned per phase.

## Main abstraction
Three machine pools (prompt, token, mixed) under two-level scheduling, with the KV-cache transfer between a prompt machine and a token machine as the price of splitting: "This transfer delay is the main overhead associated with Splitwise" (Sec. IV-C).

## Mechanism
- Scheduling (Secs. IV-A, IV-B; re-read 2026-11-24): cluster level is Join-the-Shortest-Queue by pending tokens and assigns the prompt and token machine together "since we can then overlap KV-cache transfers with prompt computation"; machine level is FCFS.
- KV transfer (Sec. IV-C, Fig. 11): a serialized transfer "starts only after the prompt phase has finished" and "directly impacts the maximum TBT". Optimization: "At the end of each layer, we trigger an asynchronous transfer of the KV-cache for that layer while the prompt computation continues to the next layer." Caveat: per-layer synchronization can "incur performance interference and increase the TTFT, especially for smaller prompts". Policy: serialized for small prompts (fewer than 512 tokens on H100), layer-wise for larger ones (Sec. VI-A).
- Implementation (Sec. V-A): vLLM plus MSCCL++ "zero-copy one-sided put" over InfiniBand; KV blocks are shipped block by block, coalesced when contiguous.

## Evaluation
- What it optimizes: cluster throughput, cost and power under latency SLOs; transfer overlap is an enabler.
- Hardware (Sec. V-A): two DGX-A100 and two DGX-H100 Azure VMs on InfiniBand, 200 vs 400 Gbps (Sec. VI-A).
- Models and workloads (Sec. III): Llama2-70B and BLOOM-176B; Azure production coding and conversation traces of 2023-11-11 (re-read 2026-11-24).
- Cluster-scale results come from an event-driven simulator (Sec. V-B); SLOs are slowdowns "compared to a request running on DGX-A100 under no contention" (Table VI). Baselines: all-A100 and all-H100 clusters with mixed continuous batching (re-read 2026-11-24).
- Transfer numbers (Sec. VI-A, Fig. 14): overhead "minimal (<7%)" of prompt computation; per-layer transfer leaves "a constant non-overlapped transfer time of around 8ms for the A100 and around 5ms for the H100 setup".
- End-to-end (Fig. 15, coding trace, two machines, no batching): serialized transfer up to 3% of E2E, Splitwise 0.8%; second-token latency +16.5% against +64% serialized.
- Cluster headline (Abstract): up to 1.4x higher throughput at 20% lower cost, or 2.35x more throughput at the same power and cost.
- Per-tenant isolation of the transfer path is not evaluated. Searched today's full text for "tenant", "isolat", "interfer", "contention", "fair": the hits are sender-side compute/transfer interference (Sec. IV-C), the "no contention" SLO reference (Table VI) and two reference titles. The transfer measurements use one request at a time.

## Relation to our work
RQ5 reproduces the bulk-versus-layerwise comparison on our PCIe path and adds a competing tenant. In the three configurations tested, layerwise shortened the sender's completion by 5%/7%/42% and slowed its compute by at most 0.4%, in line with the paper's statement that interference overheads are small (Sec. IV-C). Under contention the picture changes: victim p99 slowdown was 1.50/1.13/2.02x with layerwise against 2.04/2.06/2.07x with bulk, but layerwise hit 12/5/47% of victim requests against 5/15/31%. Layerwise hides the sender's exposed transfer and spreads interference over more victims. RQ6 measured the compute-versus-transfer interference Sec. IV-C mentions: GEMM +0.3–0.8%, a decode-like memory-bound kernel +6.0% under incoming traffic. RQ2 concerns the second token, where Fig. 15 places the cost: one competing process doubled transfer time (+2.6/12/47 ms at 64 MB/256 MB/1 GB). All of this is single-node PCIe, not InfiniBand between machines.

## What it already solves — do NOT claim as novel
- P/D (prompt/token) splitting and its provisioning benefits.
- Layer-wise KV transfer overlapped with prefill, and switching between serialized and layer-wise by prompt size.
- The observation that the transfer cost lands on the second token and is small when uncontended.
- Coalescing contiguous KV blocks into fewer transfers.

## What remains unanswered (relative to our question)
- Transfer time when another tenant's transfers share the link; only the uncontended cost is measured, with no tail distribution.
- How the InfiniBand link is shared among concurrent requests; scheduling is FCFS/JSQ with no per-tenant accounting.
- Whether layer-wise transfer helps or hurts other tenants (our RQ5 suggests it redistributes interference).

## Relevant sections and figures
Sec. II-F; Secs. IV-A to IV-C (Fig. 11); Secs. V-A, V-B (Table VI); Sec. VI-A (Figs. 14–15); Sec. VII.

## Claims that still require verification
- Venue (ISCA 2024) is not shown on the fetched arXiv page.
- "an interconnect with 10x lower bandwidth would likely still be beneficial" (Sec. VII) is the authors' expectation; the paper does not test it.
- UNVERIFIED: whether the released vLLM patch supports inter-node transfer; KVDirect (Sec. 5.2.1) says it "only supports intra-node communication". Not checked against the code.
