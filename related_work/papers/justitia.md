# Justitia — Justitia: Software Multi-Tenancy in Hardware Kernel-Bypass Networks
- **Citation:** Yiwen Zhang, Yue Tan, Brent Stephens, Mosharaf Chowdhury. NSDI 2022, pp. 1307–1326 (final published PDF; no arXiv id in sources.md).
- **Links:** https://www.usenix.org/conference/nsdi22/presentation/zhang-yiwen ; https://www.usenix.org/system/files/nsdi22-paper-zhang_yiwen.pdf
- **Verification status:** Unmarked statements come from the evidence ledger (PDF read in full 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the USENIX PDF (Secs. 1–2, 4, 5, 6, Appendices B.1, E, F). Ledger-only numbers: Figs. 5, 19, 29, 38. Results are labelled WITHOUT or WITH Justitia.

## Problem it solves
RDMA offloads the data path to the NIC, so the operator loses the point where sharing policy is applied. Applications on one RNIC compete for link bandwidth and execution throughput, and the RNIC appears to process ready requests greedily, so small messages wait behind large ones (Sec. 2.2).

Results WITHOUT Justitia (the motivating anomalies):
- One 1 MB bulk application against a 16 B latency application, one QP each (Fig. 3): InfiniBand median 1.3 → 2.4 µs (1.85x), 99th 1.4 → 2.9 µs (2.23x); RoCEv2 median 3.82x; the bulk application loses nothing (43.7 → 45.3 Gbps).
- 16 bulk applications: 1.3/1.4 → 178/194 µs, "139x" (Appendix B.1, Fig. 29).
- Message-size bias: a 1 GB-message application gets 1.42x (IB) the bandwidth of a 1 MB-message one (Fig. 5).
- DCQCN and PFC do not help, because contention is at the end host: 99th 3.0 → 31.3 µs (Sec. 3.3, Fig. 19).

## Main abstraction
A Split Connection: a shim between application queue pairs and the RNIC that mediates access with tokens, steered by a tail-latency target (Target99) and a minimum guaranteed rate.

Unit that receives a share (re-read 2026-11-24): "We define a flow to be a stream of RDMA messages between two RDMA QPs. Justitia can be configured to work either at the flow granularity or at the application granularity"; the default is the application (Sec. 4). Applications declare one of three types (latency-, throughput-, bandwidth-sensitive; Sec. 4.2). A tenant-level share and VMs are not in the implementation, which "focuses on container/bare-metal applications" (Sec. 5): "Justitia isolates applications/tenants by treating all flows from the same originator as one logical flow with a single type", and per-tenant token allocation is future work (Appendix F). A cooperative datacenter is assumed (Sec. 4).

## Mechanism
(re-read 2026-11-24)
- Sender-side software mediation: a user-space daemon per host (one core) plus shapers in the RDMA driver (Secs. 5, 6.2).
- Tokens and pacing: a token is worth TokenBytes and TokenOps; one is generated every τ = TokenBytes/SafeUtil and handed out round-robin by weight, giving max-min or weighted fairness (Sec. 4.3.4). Latency-sensitive applications bypass the shaper (Sec. 4.2).
- Splitting: messages larger than TokenBytes are transparently cut into TokenBytes-sized chunks via a Split QP (Secs. 4.4, 5.1); 5 KB when latency applications are present, 1 MB otherwise (Sec. 5.2, Fig. 10).
- Minimum guaranteed rate: R_min = (B+T)/(B+T+L) × MaxRate for equal weights, L fixed to 1 by default (Sec. 4.3.1).
- Latency target: a reference flow (10 B every 20 µs) estimates the 99th percentile; SafeUtil is halved, never below R_min, when the estimate exceeds Target99, otherwise increased (Pseudocode 1, Sec. 4.3.3). Receiver-side updates correct R_min under fan-in (Sec. 4.5).

## Evaluation
- Hardware (Appendix A, Table 1): ConnectX-3 Pro 56 Gbps InfiniBand and ConnectX-4 40 Gbps RoCEv2 (also 100 Gbps IB, 10 Gbps RoCEv2 with DCQCN); two machines on one switch (re-read 2026-11-24).
- Workloads: perftest-based 16 B and 1 MB streams (Sec. 3.1); DARE, Crail, FaSST, eRPC. Baselines: no Justitia, DCQCN+PFC, hardware virtual lanes.

Results WITH Justitia:
- Target99 = 2 µs: the latency application returns to 1.3/2.1 µs (median/99th) on IB while the bulk application is held to 22.4 Gbps, about half of 45.3, by R_min (Fig. 11).
- Equal shares regardless of message size (22.5 vs 22.3 Gbps) and QP count (22.3 vs 22.4 Gbps for 1 vs 16 QPs); overhead "less than 6% on InfiniBand and 2% on RoCEv2" (Fig. 13).
- Chunk-size sweep (Appendix D, Fig. 38): 1 KB 1.6/1.9 µs at 38.1 Gbps; 5 KB 2.0/2.4 µs at 41.3 Gbps; 50 KB 2.4/4.8 µs at 41.3 Gbps. WITHOUT Justitia: 10.8/14.1 µs at 47.7 Gbps.
- DARE's tail latency improves 3.4x while Crail keeps 81% of its throughput (Fig. 16).

## Relation to our work
RQ2–RQ4 and RQ7 are the GPU copy-path analog of Figs. 3, 5, 13 and 38.
- Analog of the anomalies WITHOUT Justitia: across processes on PCIe, one competitor gives 2.00x and k competing processes a 1/(k+1) share (9.0x at k=8). Shares follow CUDA contexts, not streams: the QP-count analog. Inside one process an 8 GB copy blocks a 64 MB copy for 304 ms against 2.98 ms alone (102x).
- Analog of the mechanism: chunking the bulk copy to 64 MB restores 1.1–1.4x at about 1% throughput cost (4 MB: 7–9%); across processes chunking helps only with an explicit yield. Our chunks are MB, not KB.
- Differences: no size bias across contexts; reverse-direction traffic costs only 10%; CUDA stream priority had no effect.
- None of our experiments used an RNIC across nodes.

## What it already solves — do NOT claim as novel
- Tenant/application-aware mediation of kernel-bypass traffic, in software, at the sender, in front of an opaque device.
- Splitting large messages into chunks and pacing them to remove head-of-line blocking, with the chunk-size isolation/utilization trade-off.
- Sharing that is independent of QP count and message size, with weights.
- A minimum guaranteed rate combined with a latency target.
- The finding that fabric congestion control and a few hardware priority queues do not remove endpoint contention.

## What remains unanswered (relative to our question)
- The target is an absolute microsecond latency of small messages, not token latency relative to a tenant's isolated fair share; no per-request deadline or δ budget.
- A KV transfer is both bandwidth-hungry and on the TTFT critical path; Justitia has no class for "large and urgent" and would pace it as bandwidth-sensitive.
- In LLM serving all tenants' transfers leave from one engine process, the "same originator" that Justitia treats as one flow.
- No GPU memory, PCIe copy-engine path, or coupling with a GPU-side scheduler; no end-to-end composition of compute and communication delay.

## Relevant sections and figures
Sec. 2.2; Sec. 3 (Figs. 3–6); Sec. 4 (Fig. 7, Pseudocode 1); Sec. 5 (Fig. 10); Sec. 6.1 (Figs. 11–16); Sec. 6.3 (Fig. 19); Appendices B.1, D (Fig. 38), F.

## Claims that still require verification
- UNVERIFIED: whether Mooncake TENT or NIXL implement Justitia-style token pacing; not checked.
- UNVERIFIED: behaviour on current RNICs; the newest NIC evaluated is ConnectX-4. The released code was not inspected.
