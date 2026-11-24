# NetKV — NetKV: Network-Aware Decode Instance Selection for Disaggregated LLM Inference
- **Citation:** Mubarak Adetunji Ojewale (Cloud Competency Centre, National College of Ireland). arXiv:2606.03910v1, 2026-06-02 (cs.PF); preprint. Disambiguation in sources.md.
- **Links:** https://arxiv.org/abs/2606.03910 ; https://arxiv.org/html/2606.03910v1 ; https://arxiv.org/pdf/2606.03910v1
- **Verification status:** Unmarked statements come from the evidence ledger (full text read 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the arXiv HTML v1 (Abstract, Secs. III-A, III-D, V-A to V-C, VI-A, VI-B, VI-I, VI-J, VII-C, VII-D); the ledger quotes from those sections were re-checked today. Sec. I and Table II are ledger-only.

## Problem it solves
In disaggregated inference the KV cache crosses the datacenter network before decoding starts, so transfer time is part of TTFT. Schedulers pick the decode instance from compute load and prefix-cache locality and ignore topology and congestion (Abstract). Example (Sec. I): for a 128K-context Llama-3-70B request with TP=4 about 10 GB crosses each GPU pair, and "On a 25 Gbps RDMA link, that per-pair transfer takes about 3.2 s".

## Main abstraction
A network cost oracle from the cluster operator to the scheduler (tier map, tier bandwidth, tier latency, congestion per tier), and a per-candidate cost "d* = argmin T_transfer + T_queue + T_decode" (Sec. IV-A) in which "transfer, queuing, and the first decode step" are additive.

## Mechanism
- Transfer-time model (Sec. III-D): "T_transfer(p,d,s) = s / B_eff(p,d) + L_τ" with "B_eff = B_τ (1 − c_τ) / (1 + n_inflight)"; the factor 1/(1 + n_inflight) is "the steady-state share assumed by max-min fairness among the scheduler's in-flight flows plus the new one".
- Four locality tiers (Sec. III-A): Tier 0 is the same node, "over NVLink or PCIe at 100–600 GB/s"; Tier 3 is cross-pod (5–12 Gbps).
- Algorithm 1 (Sec. V-A): a greedy O(|D|) scan that scores each feasible decode instance and increments a self-contention counter n_inflight, capped at 16 and decremented on the engine's transfer-complete callback (Sec. V-C) (re-read 2026-11-24).
- KV size (Sec. III-B): 320 KB/token for Llama-3-70B. "no changes to the transport, inference engine, or hardware" (Abstract).

## Evaluation
- What it optimizes: placement (decode-instance selection) for TTFT and SLO attainment. It does not manage the transport.
- Simulation only (Sec. VI-A): "We do not have access to a physical GPU cluster for this work"; a discrete-event flow-level simulator with "per-link max-min fair sharing" and ECMP (Sec. VI-B) (re-read 2026-11-24).
- Simulated cluster (Sec. VI-A, re-read 2026-11-24): 64 H100-class GPUs in a fat-tree; B_0 = 450 GB/s (NVLink), B_1 = 100 Gbps, B_2 = 50 Gbps, B_3 = 25 Gbps; Llama-3-70B at TP=4.
- Workloads and baselines (re-read 2026-11-24): Mooncake production traces in chatbot, RAG and long-context profiles (TTFT SLO 2/5/10 s); round-robin, load-aware, cache-aware and tuned cache+load-aware (CLA*) schedulers.
- Headline numbers: mean TTFT up to −21.2% against round-robin and −17.6% against CLA*, SLO attainment up to +20.1 percentage points, TBT overhead below 0.5 ms (Abstract). RAG profile at 100% load (Table II): mean TTFT 1969 ms (RR) to 1598 ms, mean transfer time 993 ms to 620 ms, P99 TTFT 12.3 s to 9.3 s. A packet-level cross-check at 64 and 128 GPUs reports 7.0–7.4% where the flow-level model reports 11.0–13.6% (Sec. VI-I, Table V) (re-read 2026-11-24).
- Per-tenant isolation of the transfer path is not evaluated and is left open by the author (Sec. VII-D): "multi-tenant operation on shared infrastructure raises a price-of-anarchy question that we leave open... with global fairness delegated to the operator's QoS layer."

## Relation to our work
NetKV states as an assumption what our RQ3 measured. On our PCIe copy path the 1/(1+n) share holds for n competing processes (victim share 1/(k+1), 9.0x at k=8, throughput conserved). It fails in three ways: streams inside one process do not change shares (0.49 whatever the stream count); inside one transfer-engine process a bulk transfer blocks a small one for its whole duration (304 ms against 2.98 ms) instead of sharing; and NCCL transports slowed 10–13x in the median with a single competitor. Fair sharing among KV flows is therefore a property of the particular transport, not something a scheduler can assume. RQ1: NetKV's Tier 0 lumps PCIe with NVLink at 100–600 GB/s; our PCIe Gen4 x16 plus UPI path gave 22.65 GB/s per direction. The paper's own first limitation, that the simulator "does not capture NIC-level effects (driver queueing, completion-queue contention) or kernel-bypass overheads" (Sec. VII-C), is the gap our endpoint measurements address, on one node only.

## What it already solves — do NOT claim as novel
- Treating KV transfer time as a first-order, additive TTFT term and steering it by placement.
- An explicit max-min, 1/(1+n) sharing model for concurrent KV flows, as a hypothesis.
- A scheduler-side count of in-flight transfers used to avoid self-contention.

## What remains unanswered (relative to our question)
- Any hardware measurement: "all numbers come from a flow-level simulator" (Sec. VII-C).
- Whether real transports share max-min fairly at the endpoint; our single-node data says not always.
- Per-tenant guarantees: congestion is a per-tier scalar and fairness is delegated to an unspecified QoS layer.

## Relevant sections and figures
Sec. I; Sec. III-A; Sec. III-D Eqs. (3)–(4); Sec. IV-A Eq. (5); Algorithm 1 (Sec. V-A); Sec. V-C; Secs. VI-A, VI-B; Table II; Table V; Secs. VII-C, VII-D.

## Claims that still require verification
- UNVERIFIED (carried from the ledger, not from the paper): that PCIe Gen4 x16 offers roughly 25–32 GB/s per direction; our own measurement on one path is 22.65 GB/s.
- The simulator and its traces were not obtained; none of its numbers were reproduced.
- Single-author preprint, no venue.
