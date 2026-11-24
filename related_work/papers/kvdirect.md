# KVDirect — KVDirect: Distributed Disaggregated LLM Inference
- **Citation:** Shiyang Chen, Rain Jiang, Dezhi Yu, Jinlai Xu, Mengyuan Chao, Fanlong Meng, Chenyu Jiang, Wei Xu, Hang Liu (ByteDance / Rutgers University). arXiv:2501.14743v1 (HTML dated 13 Dec 2024); preprint.
- **Links:** https://arxiv.org/abs/2501.14743 ; https://arxiv.org/html/2501.14743 ; https://arxiv.org/pdf/2501.14743 ; code https://github.com/TensorDirect/KVDirect (listed in sources.md, not fetched)
- **Verification status:** Unmarked statements come from the evidence ledger (full text read 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the arXiv HTML v1 (Abstract, Secs. 4.1–4.3, 5.1–5.3, 6, 7); the ledger quotes from Secs. 4.3 and 5 were re-checked today. Secs. 1 and 3 are ledger-only.

## Problem it solves
Message-passing libraries (NCCL, UCX, MSCCL++) make KV transfer synchronization-bound, so earlier disaggregated systems stay inside one node on NVLink (Sec. 1). For one 4 KB block (Sec. 3, Fig. 3) "the actual KV cache transfer time... accounts for only 13.2% of the total transfer duration"; the rest is RPC and GPU gather/scatter. For a 70B model and a 16K-token prompt (640 MB per GPU, 2048 disjoint blocks), prefill "would only take 0.9 seconds, while transferring it costs 2.7 seconds".

## Main abstraction
Tensor-centric communication with three operations, Connect(), Transfer(), Complete(): the prefill worker publishes tensor metadata once (Address, Dims, Shape, Stride); the decode worker computes remote addresses itself and pulls blocks with one-sided RDMA reads (Sec. 4.1) (re-read 2026-11-24).

## Mechanism
(Secs. 4.1–4.3; re-read 2026-11-24 unless noted)
- Each GPU is paired with the NIC on its own PCIe switch and its KV memory is registered for RDMA (Sec. 4.2).
- A transaction queue holds read and completion transactions; adjacent blocks are coalesced into larger reads; reads are posted "without block to maximize bandwidth", and "transactions from different requests might be issued out-of-order". Only Complete() is synchronous, with an acknowledgement.
- Pull-mode by default: the decode worker reads all layers "in a single shot" once it has memory, shortening KV lifetime on the decode side (Figs. 10–11).
- Layer-wise pipelining is rejected (Sec. 4.3): "KVDirect does not opt for pipelined communication for three reasons": complexity, per-layer waiting for decode-side allocation, and "the transfer time is negligible compared with the other time-consuming processes".

## Evaluation
- What it optimizes: transfer speed (bandwidth utilization) and GPU-memory holding time, to make cross-node placement possible; the metric is per-request latency.
- Hardware and software (Sec. 5.1): up to 4 machines x 8 H100-80G, one 400 Gbps RDMA NIC per GPU; vLLM v0.5.3 (re-read 2026-11-24).
- Model and workloads (Sec. 5.1): Mistral-Large-Instruct-2407 (123B, GQA, 352 KB of KV per token, random weights); arXiv summarization (mean prompt 40,642 tokens) and ShareGPT (20,471); Poisson arrivals (re-read 2026-11-24).
- Baselines: vLLM with its QPS halved (Sec. 5.2.1); UCX with multiple connections for the transfer microbenchmark (Sec. 5.3).
- Headline numbers: per-request latency −55% and −24% (1P1D, Fig. 13); transfer is "1.1% and 0.5% of the total latency" for arXiv and ShareGPT (Fig. 14); 22.23 GB/s against UCX 4.05 GB/s with 4 connections (Fig. 15); pull-mode 25.5% faster than push-mode (Fig. 16) (re-read 2026-11-24).
- Per-tenant isolation of the transfer path is not evaluated. Searched today's full text for "tenant", "isolat", "fairness", "contention", "interfer", "congest": the only hits are compute "resource contention" among requests (Secs. 5.2.1, 5.2.2). All transfer numbers come from one serving job on dedicated NICs.

## Relation to our work
KVDirect shows what a well-engineered, uncontended cross-node transfer looks like; we ask what a co-tenant does to it. RQ1: our PCIe path delivers 22.65 GB/s uncontended, the same order as its 22.23 GB/s (different mechanism, one node). RQ3: in Fig. 15 more UCX connections buy one job more throughput; in our copy-path experiment each extra competing process took an equal share from the victim (1/(k+1), 9.0x at k=8). Connection or context count is therefore a share lever, which matters once connections belong to different tenants. RQ5: KVDirect drops layerwise transfer because optimized bulk is cheap; our bulk-versus-layerwise comparison shows the choice also changes which co-running requests are delayed. RQ10: our real SGLang run used NIXL/UCX, the library family KVDirect criticizes, and UCX chose a host-staged TCP path on our node.

## What it already solves — do NOT claim as novel
- One-sided RDMA reads driven by tensor metadata; pull-mode transfer; block coalescing.
- The diagnosis that naive KV transfer is synchronization-bound, and that transfer can exceed prefill time.
- Cross-node P/D with per-GPU NICs.
- The design position that pipelined (layerwise) transfer is unnecessary when bulk transfer is fast.

## What remains unanswered (relative to our question)
- Reads are posted without blocking, so concurrent requests share a NIC with no arbitration, chunking or priority; the per-request share and tail are not reported.
- "Negligible" (1.1%, 0.5%) is a mean share under one job; nothing on a neighbour saturating the same NIC.
- No tenant notion, no SLO or isolation-relative metric.

## Relevant sections and figures
Sec. 3 (Figs. 3–4); Sec. 4.1 (Figs. 5, 7); Sec. 4.2 (Fig. 8); Sec. 4.3 (Figs. 10–11); Sec. 5.1; Sec. 5.2 (Figs. 13–14); Sec. 5.3 (Figs. 15–16).

## Claims that still require verification
- UNVERIFIED: the released code was not fetched; nothing here is checked against it.
- Statements about other systems ("Splitwise... only supports intra-node communication", "DistServe also cannot support inter-node communication", Sec. 5.2.1) are KVDirect's claims; DistServe's own Sec. 5 says it uses NCCL across nodes.
- No venue is listed.
