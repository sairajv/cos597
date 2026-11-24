# Nuska — Stage-Aware Communication Scheduling for Disaggregated LLM Serving
- **Citation:** Yijun Sun, Xudong Liao, Songrun Xie, Hao Chen, Han Tian, Wenxue Li, Yiming Zhang, Kai Chen (iSING Lab HKUST; SJTU; USTC). arXiv:2603.17456v2 [cs.NI] (v1 18 Mar 2026, v2 19 Sep 2026), 18 pages. No venue on the arXiv record. A Mooncake RFC (#2519) cites it as "Multi-stage Flow Scheduling for LLM Serving (MFS)", presumably an earlier title.
- **Links:** https://arxiv.org/abs/2603.17456 ; PDF https://arxiv.org/pdf/2603.17456v2
- **Verification status:** **Full text of v2 read on 2026-11-24** (PDF text extracted with pypdf; all 18 pages including Appendices A and B). Figures are plots and were not readable as text: every number below comes from the body text or a table, and figure-only values are marked UNVERIFIED. The earlier version of this note (abstract only) is superseded; its open questions are answered in "Explicit answers" below.

## Problem it solves
Generating the first token in a disaggregated, parallelised deployment involves three communication stages per layer (Sec. 2.2, Fig. 3): (1) remote retrieval of reusable KV blocks, (2) collective communication of model parallelism (all-to-all for EP, SP exchanges), (3) prefill-to-decode (P2D) transfer. Flows of these stages overlap "within and across requests on shared bottleneck links" and contend. Two forms (Sec. 2.2, Fig. 4): *intra-request* contention (layerwise KV flows of one request compete with its own collectives on other layers) and *inter-request* contention (flows of different requests or prefill units compete on switch links; popular KV blocks make one "victim unit" a hot sender). Motivation measurement (Sec. 2.2, Fig. 5): 16-GPU prefill cluster at 50 Gbps/GPU, two Mixtral 8x7B instances (TP = 1, EP = 8), QwenB-agent trace, 1 req/s per GPU: TTFT "prolonged by nearly 50 %" and all-to-all collective completion time "nearly doubles (1.8x)" under contention versus a run without contention.

Existing stage-agnostic policies (fair sharing, SJF, EDF, coflow schedulers) "over-prioritize slack-rich flows while starving the critical transfers required to unlock downstream computation" (Sec. 2.3).

## Main abstraction
- **Multi-stage Flow (MsFlow)** (Sec. 3.1): per layer, the three temporally dependent stages of one request; all MsFlows of a request share one TTFT deadline.
- **Objective** (Sec. 3.1): "meet end-to-end TTFT deadline (SLO attainment) rather than optimizing individual flow latencies", by (i) minimising non-overlapped communication latency of stages 1–2 and (ii) **minimising earliness** of stage 3 ("completing too early yields no gain for meeting deadline but exacerbates potential network contention").
- **Key observation** (Sec. 3.2): request deadlines "progressively materialize into flow-level deadlines as the prefill pipeline advances": implicit for stages 1–2, explicit for stage 3.
- **Principle: Defer-and-Promote** (Sec. 3.2): "defer non-urgent transfer until the latest safe moment, promoting priority only as necessary"; an approximation of Least-Laxity-First without precise laxity.
- **Reverse Multi-Level Queue (RMLQ)** (Sec. 4.2, Fig. 8): K priority queues; flows start low and are only promoted (monotone), never demoted.

## Mechanism
- **Explicit-deadline (P2D) flows** (Sec. 4.3): urgency metric *Minimal Link Utilization* MLU_i(t) = Size_rem(t) / (Time_rem(t) · B · (1 − ρ)), "the minimal share of the residual link capacity required to satisfy the deadline"; MLU > 1 is infeasible. Promotion thresholds are geometric, approximated as Q_i = E^(−i) · U with E = 4, U = 0.5 set empirically. Promotion only at **layer boundaries** (message-level priority atomicity, to avoid packet reordering across switch queues); "L > K, e.g. L = 64 and K = 8/16". Monotone promotion.
- **Implicit-deadline flows** (Sec. 4.4.1): *Relative Layer Index* RLI = L_target − L_curr; smallest RLI first (collective of the current layer, RLI = 0, beats any KV-reuse prefetch; nearer reuse layer beats farther). Theorem 1 (Appendix A): under an ideal computation model, fluid flows and a single link, smallest-RLI-first minimises the prefill makespan (exchange argument over stall intervals).
- **Inter-request tie-breaking** (Sec. 4.4.2, Appendix B, Algorithm 1): *Robust Effective Deadline* RED = f · D^T_min + (1 − f) · D^Lo_min after splitting a batch into tight and loose sub-batches at the largest deadline gap (against the "Piggyback effect"); a worst-case feasibility check that accumulates computation (profiled, deterministic) and communication (bottleneck-port load / bandwidth) delays and **prunes** the requests that load the bottleneck port most until the batch is feasible (against the "Black Hole effect"); pruned requests go to a "Scavenger" queue served only when the network is idle (soft enforcement). Triggered on batch arrival/departure, not per layer.
- **Arbitration** (Sec. 4.5): highest priority reserved for the most urgent last-stage flows; below that, early-stage flows precede last-stage flows; stage-2 collectives enter the high queue directly; stage-1 flows start by RLI and are promoted at layer boundaries.
- **Implementation** (Sec. 5): about 10,000 lines; a local daemon per node plus a central coordinator; the daemon intercepts "low-level network primitives (e.g., RDMA Verbs)" and redirects the work requests of the library proxy threads (NCCL, Mooncake) through three primitives *submit / permit / completion*; strict priority in host software queues, plus **DSCP tags mapped to switch hardware priority queues** for KV traffic across racks ("hybrid priority enforcement"). Integrated with vLLM.

## Evaluation
- **Testbed** (Sec. 6.1): 8 servers x 4 RTX 3090, two ConnectX-5 100 Gbps NICs per server, NVIDIA SN2700 Ethernet switches (a single ToR), PCIe Gen3 inside a server, CUDA 12.8, PyTorch 2.8.0, NCCL 2.28, Ubuntu 22.04; 16-GPU prefill cluster; decode output limited to one token "since it does not affect TTFT". Mixtral 8x7B (FP16, TP = 1, EP = 8), vLLM with 8192 batched tokens, 1 req/s per GPU; Qwen production traces QwenA-Conv (2k tokens, 50 % reuse) and QwenB-agent (1k tokens, 65 % reuse), Poisson arrivals; first 512 requests warm-up, next 1024 evaluated.
- **Testbed results** (Sec. 6.2, Fig. 9, text): mean TTFT −20.7 % (1.26x) on QwenA-Conv and −32.3 % (1.48x) on QwenB-agent against the vLLM baseline; all-to-all CCT −31.9 % and −43.1 %.
- **Simulation** (Sec. 6.1, 6.3): Vidur + flowsim, 256 servers, 8 GPUs with NVSwitch and 8 NICs per server, 1:1 fat tree at 200 Gbps, A100 latency profiles; MoE models (Mixtral 8x22B, Grok-2, DBRX, Qwen3-Coder) on 32-GPU instances and Llama-3-8B with SP = 4 on 16 GPUs with the Mooncake dataset. **SLO definition: "3x the TTFT measured under low-load conditions"** (Sec. 6.1). Baselines: Fair Sharing (max-min per flow), SJF, EDF (fair sharing for implicit-deadline flows), Karuna. Results: 1.4–1.8x higher SLO attainment at high load (up to 2.4x on DBRX, conversation); 1.4–2.0x (agent); 1.17–1.46x higher sustainable request rate than Karuna; CCT of expert-parallel all-to-all −52 % on DBRX (Fig. 13a); non-negative earliness −42 % versus FS/SJF/EDF (Fig. 13b). Figure values beyond these text statements: UNVERIFIED.
- **Discussion** (Sec. 7): TP is intra-node and not covered; multi-model ("hybrid") deployments and scale-up fabrics (NVLink, UB) are named as applicable but **not evaluated**; "the holistic orchestration of such multi-model contention landscapes remains an under-explored design space".

## Explicit answers to the questions this project asked of Nuska (read 2026-11-24)

| Question | Answer from the full text |
|---|---|
| Tenant-relative isolated performance? | **No.** The words tenant, client and isolation do not appear as concepts; the only units are flows, requests, batches and prefill units. The objective is aggregate TTFT SLO attainment with an absolute SLO (3x low-load TTFT). No baseline of the form "what this request/tenant would get alone or on its fair share". |
| Per-tenant bandwidth entitlement? | **No.** "Fair Sharing enforces max-min fairness among concurrent flows" is one of the *baselines Nuska beats*; the design explicitly departs from equal sharing (Figs. 6–7, Table 2). Nothing guarantees any flow, request or originator a share. |
| Per-token delta-fairness? | **No.** Only TTFT; decode is out of scope ("we limit the decode output length to one token"). No per-token deadlines after the first token, no notion of a delay bound independent of other requests' demand. |
| Cross-resource isolation guarantee? | **No.** Computation is treated as deterministic input (profiled) and communication is scheduled around it; there is no composition with a GPU-side fairness or SLO scheduler and no split of a latency budget between compute and communication. The feasibility check adds profiled compute and bottleneck-port communication delays, which is a worst-case *estimate*, not a guarantee. |
| Stage-aware communication scheduling? | **Yes — this is the contribution.** Three stages per layer, intra- and inter-request contention, RLI for implicit deadlines, MLU for explicit deadlines, RED and pruning across requests. |
| Deadline and slack propagation? | **Yes.** The TTFT deadline is propagated to flow-level deadlines (explicit for P2D, implicit through RLI for earlier stages); MLU is a slack measure; promotion thresholds map continuous urgency to K discrete queues. Deadlines are **absolute SLO deadlines**, not relative to an isolated execution. |
| Transfer scheduling granularity? | **Yes, with a stated position.** Scheduling decisions and promotions happen at *layer* (message) granularity, never per packet, to keep priority atomic per message and avoid reordering; inter-request decisions on batch arrival/departure only. The unit of enforcement is the work request intercepted at the verbs level plus DSCP per message. It assumes layerwise P2D transfers (stage 3 "emits a set of flows" at each layer ℓ). |

Further observations relevant to this project:
- Nuska **deliberately delays** a request's P2D transfer when the request has slack ("minimizing earliness"), and **prunes** requests under overload. A tenant with loose SLOs therefore receives *less* than it would alone, by design; a tenant that submits many tight-SLO requests raises its own priority. Both are the opposite of a tenant-relative isolation guarantee: the policy is utilitarian over SLO attainment, not protective of a well-behaved tenant.
- The paper's contention is on **switch links** of a multi-server Ethernet cluster (RoCE assumed from ConnectX-5 + SN2700; the text says "Ethernet switches" and DSCP) and at the hot sender's NIC. Endpoint arbitration units (queue pairs, copy engines, CUDA contexts, GPU time slices), which are what our single-node results concern, are not discussed; interception at the verbs level is a sender-side software queue, like Justitia's, but with priority rather than pacing.
- The baseline against which gains are measured is a run "w/o contention" (Fig. 5) or vLLM default; no slowdown is reported relative to a fair share of the link.
- Nuska's SLO is 3x the unloaded TTFT, i.e. the kind of absolute envelope FairInference criticises (FairBatching, Kairos); in FairInference's terms it is an SLO scheduler, not an isolation scheduler.

## Relation to our work
Nuska is the closest prior work on *scheduling* the prefill-to-decode path and it occupies the least-slack-first / deadline-propagation corner of Phase E of the research plan. What it does not do is exactly the project's question: whether a well-behaved tenant's per-token latency stays within a bound of its isolated fair-share latency when other tenants load the path, what that fair share is when hardware arbitrates among queue pairs and contexts, and how a communication delay term composes with a GPU-side delta-fair scheduler. Its evaluation also has no adversarial or heterogeneous tenant: all requests come from one trace through one serving instance per model.

## What it already solves — do NOT claim as novel
- Multi-stage (KV reuse / collective / P2D) contention as a cause of TTFT SLO violations, with testbed evidence (TTFT +50 %, CCT 1.8x under contention).
- Propagating a request-level TTFT deadline to flow-level priorities; least-laxity-first approximated by a reverse multi-level queue with monotone, layer-granular promotion; the MLU urgency metric and geometric promotion thresholds.
- Deferring P2D transfers to just-in-time completion ("minimize earliness") so that earlier stages get bandwidth.
- Robust inter-request ordering (RED) and overload pruning with a scavenger class.
- Enforcement by intercepting NCCL/Mooncake work requests in a host daemon plus DSCP-to-switch-queue mapping; integration with vLLM.
- The baselines and their failure modes: fair sharing, SJF, EDF, Karuna on this workload.

## What remains unanswered (relative to our question)
- Any tenant- or isolation-relative guarantee; any per-token (post-first-token) bound.
- Behaviour when tenants differ in demand or SLO tightness: whether a loose-SLO tenant is starved relative to its fair share by design.
- Composition with a GPU-side delta-fair scheduler and a split delay budget.
- Endpoint arbitration units (queue pairs, copy engines, contexts) and GPU-side coupling of communication with decode.
- Bulk (per prefill chunk, as SGLang does) rather than layerwise P2D transfers: Nuska's promotion granularity presumes per-layer messages.

## Relevant sections and figures
Abstract; Sec. 1; Sec. 2.2 (Figs. 3–5); Sec. 2.3; Sec. 3.1–3.2 (Figs. 6–7, Tables 1–2); Sec. 4.2–4.5 (Fig. 8, MLU definition, RLI, RED); Sec. 5; Sec. 6.1 (testbed, simulator, SLO definition); Sec. 6.2 (Fig. 9); Sec. 6.3 (Figs. 10–14); Sec. 7; Appendix A (Theorem 1); Appendix B (Algorithm 1).

## Claims that still require verification
- Figure-only values (Figs. 5, 9–14): CDF shapes, exact attainment curves. The text's summary numbers are quoted above.
- Whether the testbed network is RoCE (inferred from ConnectX-5, "Ethernet switches" and DSCP; not stated as RoCE in the text) and whether PFC/ECN were enabled.
- Whether the P2D stage in the testbed used layerwise transfers in vLLM (the design assumes it; the implementation section does not say how vLLM's connector was modified).
- That "MFS" in Mooncake RFC #2519 is this paper (inferred from the arXiv identifier cited there).
- Code availability: no repository link in the paper.
