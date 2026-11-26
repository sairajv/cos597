# Positioning: what exists, what must not be claimed, what is open

Written 2026-11-24 from the per-paper notes in [papers/](papers/) and the evidence ledger
([evidence_ledger.csv](evidence_ledger.csv)). Statements here are summaries; the notes carry the section and
figure references and mark what is UNVERIFIED. Check a note before citing anything from this page.

## 1. Sources at a glance

| Source | Solves | Unit that gets a share or priority | Baseline of its guarantee | Covers the KV-transfer path? | Note |
|---|---|---|---|---|---|
| **FairInference** (arXiv 2609.18112) | per-token latency isolation for multi-tenant LLM serving | client (tenant) | isolated fair-share execution, estimated by a simulator | no: single GPU; compute, batching, KV-cache only | [fairinference.md](papers/fairinference.md) |
| **Delta Fair Sharing / FairDB** (arXiv 2601.20030) | delta-fairness and delta-Pareto-efficiency for slow-to-reclaim resources; composition rule | client | fair share (delta = 0 is static quotas) | no: storage system resources | [delta_fair_sharing.md](papers/delta_fair_sharing.md) |
| **VTC** (OSDI 2024) | max-min fairness over weighted token service | client | none (service-difference bound, not latency) | no | [vtc.md](papers/vtc.md) |
| **FairBatching** (arXiv 2510.14392) | SLO-slack-driven batch formation | request | absolute TTFT/TPOT SLO | no: colocated by design | [fairbatching.md](papers/fairbatching.md) |
| **KAIROS** (arXiv 2604.16682) | power-efficient agentic serving with a per-agent throughput SLO | agent | absolute throughput SLO | no | [kairos.md](papers/kairos.md) — identification is a judgment call |
| **Amazon Bedrock tiers and quotas** (vendor documentation) | priority tiers, per-account token and request quotas, reserved capacity | AWS account; request tier | none documented | not documented | [amazon_bedrock_workload_management.md](papers/amazon_bedrock_workload_management.md) — no item of this exact name was found |
| **Splitwise** (ISCA 2024) | phase splitting; cluster provisioning | — | — | measures transfer overhead, uncontended | [splitwise.md](papers/splitwise.md) |
| **DistServe** (OSDI 2024) | goodput-optimal placement of disaggregated phases | — | per-request SLO attainment | transfer cost as a placement input | [distserve.md](papers/distserve.md) |
| **KVDirect** (arXiv 2501.14743) | fast KV transfer over RDMA | — | — | transfer speed | [kvdirect.md](papers/kvdirect.md) |
| **P/D-Serve** (arXiv 2408.08147) | large-scale P/D serving; block-free transfer | — | — | transfer time, observes variability under conflicts | [pd_serve.md](papers/pd_serve.md) |
| **NetKV** (arXiv 2606.03910) | network-aware decode-instance selection | — | — | placement by path bandwidth | [netkv.md](papers/netkv.md) |
| **Justitia** (NSDI 2022) | software multi-tenancy for kernel-bypass (RDMA) networks | application or flow | absolute tail-latency target plus minimum rate | RDMA NICs in general, not LLM/KV | [justitia.md](papers/justitia.md) |
| **TENT** (arXiv 2604.00368; Mooncake; merged into SGLang 2026-11-13) | declarative, sliced, multi-rail data movement for LLM serving | request priority class / intent; optional deadline | class-versus-"solo" at the engine level | yes: it *is* a KV transfer engine | [tent.md](papers/tent.md) |
| **D3** (SIGCOMM 2011) | deadline-driven rate allocation in datacenter networks | flow | flow deadline | generic transport | [d3.md](papers/d3.md) — chosen reading of "D3" |
| **PDQ** (SIGCOMM 2012) | preemptive flow scheduling (earliest deadline / shortest job) | flow | flow completion time, deadlines | generic transport | [pdq.md](papers/pdq.md) |
| **pFabric** (SIGCOMM 2013) | priority by remaining flow size | flow | flow completion time | generic transport | [pfabric.md](papers/pfabric.md) |
| **Nuska** (arXiv 2603.17456v2, full text read 2026-11-24) | stage-aware scheduling of KV-reuse, collective and prefill-to-decode flows to maximise TTFT SLO attainment (Defer-and-Promote, reverse multi-level queue, MLU/RLI/RED) | flow, request, batch; no tenant | absolute TTFT SLO (3x low-load TTFT); gains measured against "w/o contention" | yes: P2D transfer is its explicit-deadline stage; multi-server testbed and simulation | [nuska_stage_aware_scheduling.md](papers/nuska_stage_aware_scheduling.md) |
| **SGLang KV transfer** (docs, code, PRs) | the transfer path of a production P/D stack | request; foreground/background class with TENT | none | yes | [sglang_kv_transfer.md](papers/sglang_kv_transfer.md) |

**Closest prior work on scheduling the transfer path:** Nuska, "Stage-Aware Communication Scheduling for
Disaggregated LLM Serving" (arXiv 2603.17456v2, [note](papers/nuska_stage_aware_scheduling.md); **full text read
2026-11-24**). It shows on an 8-server testbed that KV-reuse, collective and prefill-to-decode flows contend on
shared links (TTFT +50 %, all-to-all completion 1.8x) and schedules them with a least-laxity-first approximation:
flow deadlines derived from the request's TTFT SLO, promotion at layer granularity through a reverse multi-level
queue, urgency measured as the minimal link utilisation needed to meet the deadline, robust inter-request ordering
and overload pruning; enforced by intercepting NCCL/Mooncake work requests in a host daemon and by DSCP switch
priorities. Its objective is aggregate attainment of an *absolute* SLO (3x the unloaded TTFT); it has **no tenant,
no isolated or fair-share baseline, no per-token bound, and no composition with a GPU-side scheduler**, and it
deliberately defers slack-rich transfers and prunes requests under overload, which a tenant-relative guarantee would
forbid. Deadline- and slack-aware KV transfer scheduling is therefore taken (Nuska; TENT's EDF admission and slack
promotion), and so is stage awareness; what is not taken is the isolation objective and its measurement.

## 2. What already exists — do not claim as novel

1. **Isolation defined relative to an isolated fair-share execution, with a delay bound delta.** Delta Fair
   Sharing (for resources) and FairInference (for tokens).
2. **Composition of delta-fair stages.** Delta Fair Sharing states it (sequential: the bounds add; parallel: the
   maximum) and measures it for two resources. FairInference asserts that delta-fair systems compose and leaves
   the evaluation to future work. "Add a communication term to delta" is an application of this rule, not a new
   idea.
3. **Tenant- or application-aware mediation of RDMA traffic in software at the sender**, with tokens, pacing,
   a minimum guaranteed rate and a latency target; sharing that is independent of queue-pair count and message
   size. Justitia.
4. **Chunking large transfers to remove head-of-line blocking, and the chunk-size trade-off between isolation and
   throughput.** Justitia (kilobyte chunks, with a sweep); TENT (64 KB slices). Our megabyte-scale sweep on a GPU
   copy path reproduces a known trade-off on a different path.
5. **Priority classes for KV movement** (high/medium/low; foreground/background), separate queue-pair pools per
   class, cross-process coordination, anti-starvation promotion. TENT; merged into SGLang as an opt-in engine.
6. **Deadline-tagged transfers, earliest-deadline-first admission, slack-based promotion, feasibility prediction
   and dropping infeasible transfers.** TENT documentation (opt-in). Flow-level deadline and size-based
   scheduling in general: D3, PDQ, pFabric.
6b. **Slack-aware (least-laxity-first) and stage-aware scheduling of KV-transfer flows for TTFT SLO attainment in
   disaggregated serving, with deadline propagation from the request SLO to per-layer flows, layer-granular
   promotion, robust inter-request ordering, overload pruning and a multi-server evaluation.** Nuska (full text).
   Together with TENT's deadline tags, EDF admission and slack promotion, this closes "deadline-aware or slack-aware
   KV scheduling" as a contribution: Phase E may use these policies only as diagnostic baselines.
7. **Measuring a latency-sensitive transfer against a solo run under a co-located bulk flow**, and a benchmark
   metric for throughput loss relative to an isolated per-class run. TENT.
8. **The observation that a busy NIC inflates KV transfer time in a real SGLang deployment**, and that a NIC
   splits bandwidth equally among contending queue pairs (a Mooncake RFC reports per-flow rates halving as the
   number of queue pairs doubles on one bonded port). Our "1/(k+1) per context" law has a known counterpart for
   queue pairs; Phase B2 of the plan should expect to confirm it rather than discover it.
9. **Fast KV transfer, layer-wise overlap, placement by transfer cost.** Splitwise, DistServe, KVDirect,
   P/D-Serve, NetKV. Layerwise transfer has been proposed in several SGLang pull requests, none merged.
10. **Token-count fairness and its limits for latency.** VTC; FairInference's critique of it.
11. **Priority tiers and per-account token quotas in a commercial multi-tenant LLM service.** Amazon Bedrock.

## 3. What appears to be open

Stated conservatively; each item needs the cross-node evidence of [../RESEARCH_PLAN.md](../RESEARCH_PLAN.md).

1. **Whether token-latency fairness in FairInference's sense holds across a disaggregated deployment.** No source
   measures a well-behaved tenant's per-token latency against an isolated fair-share baseline while other tenants
   load the transfer path. TENT's contention experiments are class against class at the engine level; its
   end-to-end experiment uses identical clients. Nuska's testbed has one trace per serving instance and measures
   aggregate SLO attainment against an uncontended run. FairInference is single-GPU.
2. **What a tenant's fair share of a transfer path is, and what is arbitrated instead.** The units that hardware
   and software actually arbitrate among (CUDA context, engine queue position, GPU time slice, queue pair,
   priority class) are not tenants. TENT's classes do not separate two tenants in the same class: SGLang tags
   every prefill-to-decode write as foreground and passes no tenant identity; TENT's tenant-keyed contract
   exists in code but is not enforced (as of the commit read).
3. **Composition of a GPU-side delta-fair scheduler with a transfer scheduler.** Nothing connects transfer
   priorities or deadlines to per-token, isolation-relative deadlines, or divides a delta budget between compute
   and communication. Deadlines proposed for TENT and used by Nuska are derived from absolute TTFT SLOs; Nuska
   treats compute as a profiled constant and schedules communication around it.
3b. **Whether SLO-maximising transfer schedulers are compatible with isolation.** Nuska defers slack-rich transfers
   and prunes requests under overload to raise aggregate attainment; a tenant with loose SLOs or heavy demand is
   slowed by design. Whether such a policy, or TENT's priority classes, bounds a well-behaved tenant's delay
   relative to its fair share is unmeasured (Phase E must report this, not assume it).
4. **Whether the assumptions behind the guarantee carry over.** FairInference relies on pooled execution being
   no slower than isolated execution (batching headroom). A transfer path conserved throughput under sharing in
   our runs, so sharing gives no headroom; the feasibility conditions for a communication term may be stricter.
   Delta Fair Sharing's guarantee is parameterised by how many clients reclaim simultaneously; the analogue for
   transfers is unstudied.
5. **Coupling between communication and GPU execution.** Our measurements (incoming transfers slow a
   memory-bound kernel by 6 % on PCIe; kernel-based transports interfere through GPU time slicing) suggest delays
   are not purely additive. No source read quantifies this for decode.
6. **Which path a "configured" transfer really takes, and what that does to isolation.** Our SGLang run fell
   back to host-staged TCP while a faster transport was enabled. Fallback and staged paths add shared stages
   (copy engines, host memory) that the transfer engine's own QoS does not govern.

The possible contribution is therefore **not** chunking, pacing, priorities or deadline-aware transfer, and
**not** the idea of composing delay bounds. It is to establish whether and where tenant-relative, end-to-end
token-latency isolation breaks in disaggregated inference, to define the fair-share baseline and delay term for
the communication stage, and — only if violations are real — to enforce it by tenant-aware mediation that
composes with a GPU-side delta-fair scheduler.

## 4. How the Adroit results relate (and what they do not add)

| Adroit finding | Closest prior result | Relation |
|---|---|---|
| One competing CUDA context = 2.0x; k processes = 1/(k+1) | equal per-queue-pair split on a NIC (Mooncake RFC); Justitia's unmediated sharing | same law on a different arbitration unit; single node |
| Small copy blocked 102x behind a bulk copy in one process | Justitia's head-of-line blocking at the RNIC; TENT's motivation for slicing | same phenomenon inside a GPU context; synthetic engine |
| 64 MB chunks restore latency at ~1 % cost | Justitia's chunk sweep; TENT's 64 KB slices | known trade-off; the knee depends on the path |
| NCCL transports 10–13x under one competitor, reverse direction equally bad | none found | new observation; mechanism unverified; single repeat |
| Layerwise transfer spreads interference over more victims | Splitwise (overlap helps the sender); SGLang layerwise PRs | adds the cross-tenant view; synthetic prefill |
| Decode-like kernel +6 % under incoming transfers | none found | small on PCIe; open on fast paths |
| SGLang TTFT +11…+336 ms under competing transfers | SGLang PR #47025 (busy NIC inflates KV transfer time; TTFT reported only when idle) | end-to-end TTFT under contention, but on a host-staged fallback path with a synthetic competitor |
| All of the above against an uncontended baseline | FairInference / Delta Fair Sharing use a fair-share baseline | **no fairness violation established** |

## 5. Items that still require verification before citing

Collected from the notes (each note has the full list):

* Nuska (arXiv 2603.17456v2) was read in full on 2026-11-24: it has no tenant-relative guarantee (see the note's
  "Explicit answers" table), so §3 stands. Its figure-only values and whether its testbed network is RoCE remain
  UNVERIFIED.
* Whether "KAIROS" (arXiv 2604.16682) is the paper FairInference intends; its description there matches neither
  version of that paper.
* Whether an AWS item named "Amazon Bedrock workload management" exists; four searches found none. All
  statements about Bedrock scheduling internals are vendor wording without mechanism.
* TENT: plotted latency values (figures not readable as text); two inconsistent statements of one P99 result;
  whether the tenant-keyed QoS contract is enforced anywhere; how the queue-pair pools were configured in the
  22.8 → 0.84 ms measurement.
* Whether "D3" in the project brief means the SIGCOMM 2011 transport (the reading used here).
* Publication venues of FairInference, Delta Fair Sharing, KAIROS and TENT (none stated on the pages read).
* Numbers quoted from pull-request bodies and RFCs are their authors' measurements, not reproduced.
* SGLang changes daily: file and line references are for release 0.5.23 and for `main` at the commits named in
  the notes.

## 6. Phase II update (2026-11-25): what the measurements say about each mechanism

Ledger rows: [evidence_ledger_phase2.csv](evidence_ledger_phase2.csv); mechanism matrix: [PHASE2_MECHANISMS.md](PHASE2_MECHANISMS.md);
evidence: [../reports/PHASE2_REPORT.md](../reports/PHASE2_REPORT.md).

* **Isolated baseline (FairInference's missing communication term).** A measured isolated fair-share execution for a tenant with
  dedicated GPUs and a C/2 share of the link is constructible (software pacing of the KV sender, ≤ 4 % rate error, no measurable
  overhead, repeat-to-repeat floor p99 +14 ms) and differs from the additive estimate by 39 ms per 8 k request. Against it the
  only neighbours that violate are lane multipliers. This extends the contract to partitioned GPUs + shared link; it does not
  reproduce FairInference's single-GPU theorem.
* **Justitia-style aggregate mediation is sufficient between tenants** here: pacing the neighbour's aggregate to its entitlement
  (or a fabric service level) removes all violations. The one caveat Justitia's design parameters already contain — the token
  bucket's burst allowance — is where equal-average fairness fails: a lane-multiplying neighbour bursting for 250 ms at the same
  average takes the victim to 1/5 of the wire for those bursts. "Tenant-aware RDMA mediation" remains not novel; the measured
  statement of its sufficiency for a per-token bound in a real P/D deployment is new.
* **Deadline/slack-aware ordering (Nuska, D3/PDQ/pFabric class) adds nothing to isolation** in this setting: it redistributes
  delay among the tenant's requests, cannot create bandwidth, and the within-tenant stall it would address is 4 % of the problem
  (the rest is prefill admission). Nuska's objective (SLO attainment) is different and untouched by this.
* **Transfer chunking (TENT, Justitia) is the wrong lever for the dominant stall**; the *prefill* chunk size is the lever that
  changes the tenant's network exposure (4x), which is a GPU–communication coupling that neither the networking papers nor
  FairInference model.
* **FairBatching-style admission** is the mechanism the dominant within-tenant term calls for (admission between chunks), which
  none of the communication mechanisms can provide.
* **TENT** remains untested (no code in the pinned wheel).

## 7. Phase III update (2026-11-26): what the predictive experiments add to the positioning

* **Rate + bounded service lag (LR-server / network-calculus contracts) suffice for the communication stage alone** (harness: 5 ms MAE
  per transfer; NVLink 1 ms) and for serving when the KV is one exposed transfer; they do not predict token outcomes once the prefill is
  chunked (PHASE3_REPORT §5–6).  The translation to FairInference's token contract needs the prefill chunk structure (Model C), which no
  networking abstraction and neither FairInference nor Delta Fair Sharing's composition rule represents.
* **The burst allowance of a tenant-level mediator is a fairness parameter with a measurable scale**: windows shorter than ~half the
  protected tenant's fair-share transfer time are harmless, longer than the transfer cost the full per-lane loss (§2–3, §7).  Justitia's
  token-bucket design has the parameter; its value relative to the protected transfer is what this project measures.
* **Adaptive prefill chunking is prior art (six systems, PHASE3_ABSTRACTIONS §3)** and the offline search shows no headroom for an
  isolation-driven variant once the burst allowance is bounded (§8).  No mechanism contribution is claimed.
* **Near serving capacity the decode stage absorbs the communication delay** (§9): communication isolation is binding at low and
  moderate load; multi-stage slack coupling is a limitation shared with every per-stage budget scheme.
* What remains unclaimed by prior work and is supported by evidence: the measured burst-duration boundary relative to the tenant's
  largest fair-share transfer, on two fabrics; the last-chunk law of exposure (independent of context length); the dependency-aware
  prospective predictor validated on held-out windows, pairs, chunk sizes and prompt lengths; and the negative results (average
  bandwidth, rate+lag for chunked prefill, request-level transfer ordering, adaptive chunking headroom, admission-between-chunks).
