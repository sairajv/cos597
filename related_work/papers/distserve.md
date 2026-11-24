# DistServe — DistServe: Disaggregating Prefill and Decoding for Goodput-optimized Large Language Model Serving
- **Citation:** Yinmin Zhong, Shengyu Liu, Junda Chen, Jianbo Hu, Yibo Zhu, Xuanzhe Liu, Xin Jin, Hao Zhang (Peking University, StepFun, UC San Diego). OSDI 2024; arXiv:2401.09670v3 (2024-06-06).
- **Links:** https://arxiv.org/abs/2401.09670 ; https://arxiv.org/html/2401.09670v3 ; https://arxiv.org/pdf/2401.09670v3
- **Verification status:** Unmarked statements come from the evidence ledger (full text read 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the arXiv HTML v3 (Abstract, Secs. 3.3, 4, 4.3, 5, 6.1–6.5, 7); the ledger quotes from those sections were re-checked today. Algorithms 1–2 (Secs. 4.1–4.2) are ledger-only.

## Problem it solves
Colocating prefill and decoding in one batch causes "strong prefill-decoding interferences" and couples resource allocation and parallelism for the two phases (Abstract). Systems then trade TTFT against TPOT or over-provision. DistServe puts the phases on different GPUs and searches for a deployment that maximizes per-GPU goodput.

## Main abstraction
A placement: the parallelism strategy of prefill and decoding instances, the number of each, and where they sit in the cluster (Sec. 4). Objective: per-GPU goodput, the maximum request rate served within both TTFT and TPOT SLOs at a target attainment (90% by default).

## Mechanism
- Two placement algorithms: high node-affinity (fast cross-node network) places phases "across any two nodes without constraints"; low node-affinity colocates "prefill and decoding segments of the same stage within a single node" so KV transfer goes "only via NVLINK" (Secs. 4.1–4.2).
- Online scheduling (Sec. 4.3): FCFS, shortest-queue dispatch, periodic replanning (re-read 2026-11-24).
- Transfer is pull-based: "decoding instances fetch KV cache from prefill instances as needed, using the GPU memory of prefill instances as a queuing buffer" (Sec. 4.3).
- Implementation (Sec. 5): "It utilizes NCCL for cross-node GPU communication and asynchronous CudaMemcpy for intra-node communication, which avoids blocking the GPU computation during transmission."
- No preemption: "DistServe does not implement advanced runtime policies like preemption"; FCFS "can lead to a 'convoy effect'" in the prefill stage (Sec. 4.3).

## Evaluation
- What it optimizes: placement and parallelism for goodput (SLO attainment); communication is minimized by placement, not managed at run time.
- Hardware (Sec. 6.1): 4 nodes x 8 A100-80GB SXM with NVLink; "The cross-node bandwidth is 25Gbps", hence the low node-affinity algorithm in the real runs.
- Models and workloads (Sec. 6.1, Table 1): OPT-13B/66B/175B in FP16, chosen for classic multi-head attention "to put enough pressure on the transmission overhead"; ShareGPT (chatbot), HumanEval (code completion), LongBench (summarization); Poisson arrivals (re-read 2026-11-24).
- Baselines: vLLM and DeepSpeed-MII (chunked prefill) (re-read 2026-11-24).
- Headline numbers: 7.4x more requests or 12.6x tighter SLO (Abstract); against vLLM 2.0–4.6x higher rate on ShareGPT (Sec. 6.2, Fig. 8) (re-read 2026-11-24).
- Transfer (Sec. 6.3, Fig. 10, OPT-175B, ShareGPT): "the KV Cache transmission only accounts for less than 0.1% of the total latency"; "over 95% of requests experience a delay of less than 30ms", attributed to same-stage colocation on NVLink.
- Sizing rule (Sec. 3.3): a 512-token OPT-66B request has about 1.13 GB of KV; at 10 rps that is 11.3 GB/s, "or equivalently 90Gbps bandwidth to render the overhead invisible"; intra-node NVLink peak is given as 600 GB/s.
- Per-tenant isolation of the transfer path is not evaluated. Searched today's full text for "tenant", "isolat", "fairness", "contention", "interfer": every hit concerns prefill–decoding interference or a reference title.

## Relation to our work
DistServe's intra-node primitive (asynchronous cudaMemcpy) is the one our microbenchmarks use, on a node that lacks its key assumption: our two A100s have no NVLink between them (PCIe plus UPI, 22.65 GB/s per direction, RQ1). RQ6 measured the unmeasured claim that asynchronous copies do not block compute: GEMM +0.3–0.8%, a decode-like memory-bound kernel +6.0% under incoming transfers (+8.2% bidirectional); small but not zero. RQ2/RQ9 measured what a neighbour does to a transfer: one competing process doubles transfer time; inside one process an 8 GB copy blocked a 64 MB copy for 304 ms against 2.98 ms alone. Our results are relative to an uncontended transfer on one PCIe node and say nothing about NVLink.

## What it already solves — do NOT claim as novel
- P/D disaggregation as a remedy for prefill–decode compute interference.
- Placement that keeps KV traffic on the fastest intra-node link.
- Pull-based transfer using prefill GPU memory as a buffer.
- A bandwidth sizing rule for KV transfer, and the result that transfer is negligible on uncontended NVLink.

## What remains unanswered (relative to our question)
- The 5% of requests above 30 ms are not analyzed; no tail under an adversarial neighbour.
- Sizing is an average-rate argument; no burst or per-tenant analysis.
- Convoy effects are acknowledged for prefill, not discussed for transfers; there is no transfer scheduling at all.
- No PCIe-only measurement; no notion of a tenant or of latency relative to an isolated share.

## Relevant sections and figures
Sec. 3.3; Secs. 4.1–4.2 (Algorithms 1–2); Sec. 4.3 (Fig. 6); Sec. 5; Sec. 6.1 (Table 1); Sec. 6.2 (Fig. 8); Sec. 6.3 (Fig. 10); Sec. 7.

## Claims that still require verification
- UNVERIFIED: whether DistServe's intra-node copies of different requests are issued from one process (where we saw head-of-line blocking) or from separate worker processes (where we saw 1/(k+1) sharing); Sec. 5 mentions Ray actors as GPU workers but not the process layout of the copy path.
- The "600 GB/s" NVLink peak (Sec. 3.3) is the paper's figure, not checked; Sec. 7's claim that transfer shrinks relative to prefill for long contexts is argued, not measured.
