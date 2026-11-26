# Phase III: the resource-level abstractions we test, and what prior work already provides

Written 2026-11-25/26 for the Phase III question (can token-latency isolation be predicted from resource-level guarantees?).
Companion of [PHASE2_MECHANISMS.md](PHASE2_MECHANISMS.md) (mechanisms) and [POSITIONING.md](POSITIONING.md).  Entries marked
**[read earlier]** have per-paper notes in [papers/](papers/); entries marked **[standard result; not re-read in this project]** are
textbook material cited from memory and must be checked against the original before a camera-ready citation.  Nothing below is
claimed as our contribution.

## 1. Communication-service abstractions

| Abstraction | Source | What it guarantees | What our experiments add or test |
|---|---|---|---|
| **Average bandwidth** (Model A): X = S / r | processor-sharing / max-min fairness (Jaffe 1981; Bertsekas–Gallager) [standard] | completion from size and average share; no burst term | Phase II: equal average is insufficient against a lane-multiplying bursty neighbour; Phase III B2/B3 quantify the window length at which it fails and show it predicts zero excess where 35–50 % of transfers pay the full per-QP loss. |
| **Latency-rate (LR) server**: service curve β(t) = r·[t − θ]⁺ | Stiliadis & Varma, "Latency-rate servers: a general model for analysis of traffic scheduling algorithms", IEEE/ACM ToN 6(5):611–624, 1998 (UCSC-CRL-95-38; INFOCOM 1996) [bibliographic record and abstract verified 2026-11-26; full text not re-read: the latency θ is the worst-case delay of the first packet of a session's busy period; WFQ, VirtualClock, SCFQ, WRR, DRR are LR servers; tight end-to-end delay and buffer bounds for token-bucket traffic through a network of LR servers] | for a backlogged session, cumulative service ≥ r(t − θ); delay of a σ-burst-constrained flow ≤ σ/r + θ; PGPS/WFQ/SCFQ/VirtualClock are LR servers with known θ | Model B: we measure the empirical θ (maximum service lag) of a per-QP max-min HCA against a neighbour with on/off windows: θ grows linearly with the window length until it equals the victim's transfer time (the per-transfer loss saturates), so a *single* θ does not exist unless the neighbour's burst allowance is bounded. |
| **Network calculus**: arrival curves α, service curves β, delay bound = max horizontal deviation h(α, β) | Cruz 1991 (calculus for network delay); Le Boudec & Thiran, *Network Calculus*, 2001; Chang 2000 [standard; not re-read] | deterministic worst-case delay/backlog bounds; concatenation of service curves for tandem systems (pay bursts only once) | Phase III D: a token-bucket-constrained neighbour (ρ, σ) and a per-QP max-min server give the victim a rate-latency service curve with θ = σ·(1/r_on − 1/C)…; Phase F tests whether the per-link service curves compose along the path (shared sender + shared receiver). |
| **GPS / WFQ / WF²Q** | Parekh & Gallager 1993/94; Demers, Keshav & Shenker 1989; Bennett & Zhang 1996 [standard] | per-flow weighted fair share with bounded lag vs fluid GPS (one maximum packet per flow) | the HCA's per-QP round robin behaves as GPS among *queue pairs* (Della campaign §3.6–3.8); the tenant is not the scheduled unit, which is exactly what Justitia addresses in software. |
| **Token-bucket pacing with a burst allowance** | Justitia (NSDI 2022) [read earlier]: per-application tokens, chunked messages (5 KB–1 MB), latency-sensitive vs bandwidth-sensitive classes | tenant-level rate independent of QP count and message size; a latency target enforced by pacing bandwidth apps | Phase II: aggregate pacing of the neighbour restores the per-token bound; Phase III B2/B3: the *burst allowance* of that pacing is the fairness parameter — it must be smaller than roughly half the protected tenant's fair-share transfer time (256 MB: ≤ 25 ms windows harmless, ≥ 100 ms at the plateau). |
| **Priority classes / fabric QoS (IB SL/VL, DSCP)** | InfiniBand Architecture Spec (VL arbitration) [standard]; TENT [read earlier]; Nuska [read earlier] | per-class share or priority | Della campaign: a class protects against other classes only; scarce; per class not per tenant. |

## 2. Application-level isolation and composition

| Abstraction | Source | Relation |
|---|---|---|
| δ-token fairness, T^MT ≤ T^ISO + δ, isolated execution with 1/N of each resource | FairInference [read earlier] | the contract we keep; FairInference's T^ISO is simulated for one GPU; ours is measured for partitioned GPUs + a shared link. |
| δ-fairness composition (sequential: sum; parallel: max) | Delta Fair Sharing / FairDB [read earlier] | an additive communication term would be an application of this rule; Phase II showed the communication term is *not* independent of the prefill schedule (4x with chunk size), so the terms do not compose additively — Model C is the dependency-aware alternative. |
| Dominant Resource Fairness and multi-resource allocation | Ghodsi et al., NSDI 2011 [standard; not re-read] | allocation of multiple resource types; not latency isolation; no dependency structure. |
| End-to-end latency SLOs across stages (e.g. PriorityMeister, Cake, Retro) | Zhu et al. 2014; Shue et al. 2012 (Pisces); Mace et al. 2015 [standard; not re-read; identification to be verified] | multi-stage tail-latency enforcement with per-stage rate limits and priorities; the composition across stages is by priority/budget split, not by a dependency model of overlapped stages. |
| Deadline-aware flow scheduling | D3, PDQ, pFabric [read earlier] | flow-level; Phase II found request-level transfer ordering adds nothing once tenant shares hold. |

## 3. Compute–communication structure in LLM serving

| Topic | Source | Relation |
|---|---|---|
| Chunked prefill, stall-free batching | Sarathi / Sarathi-Serve (Agrawal et al., OSDI 2024) [standard; not re-read] | chunking for decode-latency, not for communication overlap; the admission rule (in-progress chunked request holds the budget) is what Phase II measured as the dominant within-tenant stall. |
| Layer-wise / chunk-wise KV transfer overlapping prefill | Splitwise, DistServe, SGLang layer-wise PRs, KVDirect, P/D-Serve [read earlier] | overlap exists as an optimisation; our question is how the overlap changes the *exposure to interference* and whether a model of it predicts token delay. |
| Stage-aware communication scheduling for disaggregated serving | Nuska [read earlier] | treats compute as a profiled constant and schedules flows; no isolation reference; our Model C treats compute as a profiled per-chunk term and predicts, rather than schedules. |
| Transfer-engine slicing and classes | TENT [read earlier] | engine-level; untested on this stack (no TENT code in the pinned wheel). |
| Adaptive chunk sizing | **Exists, in several forms** (web search 2026-11-26; abstracts read, full texts not): deadline-aware adaptive chunking that admits the largest prefill chunk whose iteration meets the earliest decode deadline (arXiv 2609.07883); slack-based dynamic chunking per QoS class (Niyama, arXiv 2503.22562); decode-SLO-driven chunk adjustment for long contexts (Medha, arXiv 2409.17264); RL-chosen chunk sizes from load (DRLServe, FAIA 2025); TensorRT-LLM's dynamic chunk sizing from GPU utilisation (NVIDIA blog); offline-profiled smallest chunk meeting a TTFT target per MIG slice (C2CServe, arXiv 2605.19481); and a negative result that an elastic controller never beat simply lowering the chunk size (arXiv 2608.23658). | **An adaptive chunk-size controller is not novel.** All of these choose the chunk from decode deadlines or GPU load; none from the communication state or an isolation reference.  Phase III H therefore asks only whether communication-driven selection has headroom at all; the first H1 grid says the cheaper knob is the mediator's burst allowance, not the chunk size (PHASE3_REPORT §6). |
| Multi-tenant isolation of KV-transfer traffic | No paper found that targets multi-tenant bandwidth isolation of KV transfers (search 2026-11-26).  Nearest: CloudMatrix-Infer moves KV transfers to a separate RDMA plane and balances source ranks (single-tenant, arXiv 2506.12708); OasisKV argues for bandwidth-aware bounding of KV prefetch traffic (arXiv 2608.08097); NVIDIA Dynamo's topology-aware transfer constrains decode routing to a zone/rack (placement); "Beyond the Buzz" (arXiv 2506.05508) argues provisioned bandwidth suffices for KV transfer; SmartGen (arXiv 2607.28150) finds RDMA bandwidth a bottleneck and prunes KV. | The measurement question of this project (tenant-relative token isolation across the transfer path, and which traffic patterns break it) appears open; the placement and plane-separation remedies are complementary to per-tenant mediation. |

## 4. What Phase III may claim, and what it may not

* Not ours: δ-fairness, the composition rule, rate+latency service contracts, LR-server bounds, network calculus, tenant-aware RDMA
  pacing, deadline/slack-aware transfer scheduling, prefill chunking and overlap, fabric QoS.
* Potentially ours (only with the evidence of Phases B–E): (i) the measured translation from a communication service curve (rate + burst
  allowance of the competing traffic) to a per-token isolation outcome in a real P/D deployment, including the empirical boundary
  (burst length relative to the tenant's largest transfer at its fair share); (ii) the finding that the translation needs the prefill
  chunk structure (Model C vs A/B) — or the finding that it does not, if B suffices on held-out data; (iii) the explanatory
  decomposition of a token's excess into admission, sender queue and service terms with measured traces.

## 5. Decreasing prefill chunk schedules and layer-wise KV transfer (checked 2026-11-26 for the H follow-up, PHASE3_REPORT §12.4)

The geometric schedule measured in plan `shape` (chunks halving to a 1024- or 512-token tail: uniform-1024 isolation at uniform-2048
compute) is a *schedule shape*; the question is whether the shape or its rationale is new.
* **Sarathi-Serve's dynamic chunking** varies the chunk size over a request's lifetime with chunk sizes spaced *evenly* (linearly) between a
  low and a high value, aligned to multiples of 32 — a ramp chosen for decode TBT, not a halving sequence chosen so that each chunk's
  KV transfer fits under the next chunk's compute ([cookbook summary](https://hassan11196.github.io/llm-systems-cookbook/notebooks/01_inference/09_sarathi_chunked_prefill.html),
  [Sarathi-Serve](https://hungchun0201.github.io/agentic-ai-survey/papers/sarathi-serve/); check the original paper's configuration).
* **Niyama** picks the chunk size each iteration from the deadline slack of the decodes in the batch (larger chunk when slack allows)
  ([arXiv 2503.22562](https://arxiv.org/pdf/2503.22562)); **Kairos** shrinks the chunk size as decode nodes fill ([arXiv 2607.02043](https://arxiv.org/pdf/2607.02043v1));
  a fairness-aware chunked-prefill scheduler caps the chunk to meet tail-latency SLOs ([arXiv 2606.09061](https://arxiv.org/pdf/2606.09061)).
  All choose the chunk for decode-side latency or deadlines; none for the exposed KV transfer under a network neighbour.
* **Layer-wise KV transfer** is the strongest competing mechanism for the same exposed term: start each layer's transfer as soon as the
  layer's attention output is produced inside a chunk ([fabric-lib, arXiv 2510.27656](https://arxiv.org/pdf/2510.27656); chunk-level vs
  request-level transfer in [DistServe-style disaggregation work, arXiv 2401.11181](https://arxiv.org/pdf/2401.11181)).  It hides most
  of the *last* chunk's KV as well (only the last layers' KV remain exposed) and would make the chunk schedule nearly irrelevant to
  isolation; the Mooncake 0.3.14 path in SGLang 0.5.23 used here transfers per chunk after the chunk's forward, so it was not tested.
  Dynamo documents non-blocking KV transfer that overlaps *other* requests' forwards ([NVIDIA Dynamo](https://docs.nvidia.com/dynamo/latest/knowledge-base/concepts/system-architecture/disaggregated-serving)),
  which does not shorten the transferring request's own first token.
**Position:** the decreasing-chunk shape is not new (Sarathi's linear ramp exists); the pipeline-drain rationale for *isolation* — size the
chunks so every chunk's KV at the tenant's *contended* rate fits under the next chunk's compute, which gives a halving sequence — and the
measured zero-cost gain over uniform chunks are the contribution; layer-wise transfer is the obvious stronger alternative and must be
named as such in any write-up.
