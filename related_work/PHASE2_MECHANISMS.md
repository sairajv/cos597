# Phase II: what existing work already provides for each mechanism under test

Written 2026-11-25 from the per-paper notes in [papers/](papers/) (all seven systems named in the Phase II plan were read in
full earlier: FairInference, Delta Fair Sharing, Justitia, Nuska, TENT, NetKV, FairBatching; see each note's verification
status).  Purpose: before claiming that a mechanism is needed, state who already has it.  The right-hand column is filled
from the Phase II measurements as they come in (see [../reports/PHASE2_REPORT.md](../reports/PHASE2_REPORT.md)).

| Mechanism in the Phase II plan | Already provided by | What that work does NOT provide | Phase II question |
|---|---|---|---|
| **M1 Tenant-aware (QP-count-independent) RDMA mediation** — aggregate rate per tenant across all its QPs | **Justitia** (NSDI'22): sender-side shim, tokens per application/flow with weights, equal shares regardless of QP count and message size, splitting of large messages into TokenBytes chunks; per-tenant tokens listed as future work (App. F). Fabric QoS: InfiniBand service levels / virtual lanes (per-class share, measured in the Della campaign §3.7). | A latency bound relative to an *isolated fair-share* execution; the "large and urgent" class (a KV transfer is bulk and on the critical path at once); interaction with a GPU-side scheduler; several tenants' transfers leaving one engine process. | Does giving a tenant exactly its C/N share (measured baseline, RQ1) and holding the neighbour to its share (RQ3) restore the per-token bound? |
| **M2 Deadline-/slack-aware network scheduling** | **D3**, **PDQ**, **pFabric** (flow deadlines, earliest-deadline / shortest-remaining first, remaining-size priority); **Nuska** (arXiv 2603.17456): request TTFT deadline propagated to per-layer flow priorities, least-laxity approximation, defer-and-promote, interception of NCCL/Mooncake work requests in a host daemon, DSCP mapping. | Any tenant- or isolation-relative objective (Nuska maximises absolute-SLO attainment and *delays* slack-rich requests by design); post-first-token bounds; endpoint arbitration units (QPs, GPU time slices). | Does ordering a tenant's own transfers by deadline/slack add isolation beyond tenant fairness (RQ5/RQ6)? |
| **M3 Transfer chunking / slicing** | **Justitia** (5 KB–1 MB chunks, latency/utilisation trade-off); **TENT** (64 KB slices sprayed over rails, priority tiers); **SGLang** layer-wise / chunked-prefill KV sends; Adroit/Della RQ4b (chunk knee ~64 MB on NVLink, 1 % cost). | Evidence that chunking helps when the *cause* of a short request's wait is prefill admission rather than the sender FIFO. | RQ5: measured cause of the within-tenant stall; chunk interleaving vs chunked prefill. |
| **M4 Slack-aware communication scheduling for disaggregated inference** | **Nuska** (the paper is exactly this, with testbed evidence: TTFT −21…−32 %). TENT's optional deadlines (API only, not reachable through SGLang 0.5.23). | A fair-share reference, tenants, per-token (decode) bounds, composition with FairInference-style GPU scheduling. | Whether such scheduling is *necessary* once tenant fairness holds, or sufficient without it (RQ6 2x2). |
| **M5 Isolation-relative per-token guarantee** (δ-token fairness) | **FairInference** (single GPU: compute, batching, KV-cache memory; T^ISO estimated by a simulator); **Delta Fair Sharing** (δ-fairness for slow-to-reclaim resources, composition rule R x δ sequential / max parallel; explicitly treats *network bandwidth as the easy, instantly reclaimable case*). | A communication term, a definition of the fair share of a shared path, a measured isolated baseline for a transfer stage, the headroom (D^MT ≤ D^ISO) analogue for a bandwidth resource. | RQ1/RQ2: the measured baseline and whether violations survive it. |
| **M6 Placement by network state** | **NetKV** (simulation: decode-instance choice with a max-min 1/(1+n) flow model); DistServe/Splitwise (transfer cost as placement input). | Any measurement; per-tenant isolation (delegated to an unspecified QoS layer). | Not a mechanism we test; relevant because its 1/(1+n) model is what per-QP arbitration violates when tenants differ in QP count. |
| **M7 Slack-based batch formation on the GPU** | **FairBatching** (absolute SLO slack, time-budgeted batches, prefill/decode balance). | Tenants, isolation, communication term; colocated P/D by design. | RQ5 shows the dominant within-tenant stall is prefill admission behind an 8192-token chunk — FairBatching-style time budgets would address exactly that stage, orthogonally to the network. |

## Consequence for novelty claims

* Tenant-aware RDMA mediation (M1), deadline-aware network scheduling (M2), transfer chunking (M3) and slack-aware
  communication scheduling for disaggregated inference (M4) are each **not** independently novel.
* What no listed work provides: (i) a *measured* isolated fair-share baseline for a tenant's communication stage inside a
  real P/D deployment, and the per-token comparison against it; (ii) evidence on whether M1 alone (average-bandwidth fairness)
  restores the token-latency bound, or whether short-term service predictability (bounded service lag) is what matters;
  (iii) the decomposition of a tenant's own queueing between the prefill scheduler, the KV sender and the decode admission;
  (iv) the 2x2 of tenant-level vs request-level scheduling under a common isolation reference.  Phase II's contribution, if
  any, must be one of these.
* TENT remains **untested** (the pinned Mooncake 0.3.14 wheel contains no TENT code; DELLA_REPORT §6.3).  Nothing here is
  evidence for or against TENT.
