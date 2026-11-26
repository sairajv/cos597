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
| **Latency-rate (LR) server**: service curve β(t) = r·[t − θ]⁺ | Stiliadis & Varma, "Latency-rate servers: a general model for analysis of traffic scheduling algorithms", IEEE/ACM ToN 1998 [standard result; not re-read] | for a backlogged session, cumulative service ≥ r(t − θ); delay of a σ-burst-constrained flow ≤ σ/r + θ; PGPS/WFQ/SCFQ/VirtualClock are LR servers with known θ | Model B: we measure the empirical θ (maximum service lag) of a per-QP max-min HCA against a neighbour with on/off windows: θ grows linearly with the window length until it equals the victim's transfer time (the per-transfer loss saturates), so a *single* θ does not exist unless the neighbour's burst allowance is bounded. |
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
| Adaptive chunk sizing | (search pending; candidates: DynaChunk-style work, vLLM/SGLang adaptive chunked prefill proposals) | Phase III H asks whether chunk size should be chosen from the communication state; existence of adaptive chunking for other objectives would make only the *isolation-driven* selection ours, if it is justified at all. |

## 4. What Phase III may claim, and what it may not

* Not ours: δ-fairness, the composition rule, rate+latency service contracts, LR-server bounds, network calculus, tenant-aware RDMA
  pacing, deadline/slack-aware transfer scheduling, prefill chunking and overlap, fabric QoS.
* Potentially ours (only with the evidence of Phases B–E): (i) the measured translation from a communication service curve (rate + burst
  allowance of the competing traffic) to a per-token isolation outcome in a real P/D deployment, including the empirical boundary
  (burst length relative to the tenant's largest transfer at its fair share); (ii) the finding that the translation needs the prefill
  chunk structure (Model C vs A/B) — or the finding that it does not, if B suffices on held-out data; (iii) the explanatory
  decomposition of a token's excess into admission, sender queue and service terms with measured traces.
