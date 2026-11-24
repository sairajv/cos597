# KAIROS — KAIROS: Stateful, Context-Aware Power-Efficient Agentic Inference Serving
- **Citation:** Yichao Yuan (UIUC), Mosharaf Chowdhury (University of Michigan), Nishil Talati (UIUC). arXiv:2604.16682 [cs.DC]; v1 17 Apr 2026, v2 10 Nov 2026. No venue on the arXiv page (v2 thanks "the anonymous reviewers" and carries an Artifact Appendix).
- **Links:** https://arxiv.org/abs/2604.16682 ; https://arxiv.org/html/2604.16682 (v2) ; https://arxiv.org/html/2604.16682v1 ; FairInference reference list: https://arxiv.org/html/2609.18112v1
- **Verification status:** Full text of v2 read 2026-11-24 (arXiv HTML: Secs. 1-11, Appendix A.1 and A.3-A.5, Appendix B; Appendix A.2 router pseudo-code and Appendix C artifact instructions skimmed). v1 HTML fetched; only its Appendix B ("Discussion") was read, because FairInference (submitted 16 Sep 2026) can only have cited v1. Figures are images and were not inspected.
  - **Identification is a judgment call.** "KAIROS" is an ambiguous name. I chose this paper because FairInference's reference list resolves the name unambiguously: "Yuan et al. (2026) Y. Yuan, M. Chowdhury, and N. Talati. KAIROS: stateful, context-aware power-efficient agentic inference serving. External Links: 2604.16682", cited in FairInference Secs. 1, 2.3, 8, 9. FairBatching (arXiv:2510.14392v1) does not cite any Kairos (searched its full text for "kairos": no occurrence).
  - **Mismatch a future reader should know about.** FairInference describes KAIROS as an "SLO-centric LLM inference scheduler" that, with FairBatching, defines "SLO-centric fairness in terms of absolute worst-case latency bounds on TTFT and TBT for all requests" (Sec. 1) and that gets "one-step closer with latency estimation and SLO/deadline based scheduling" (Sec. 8). The paper at arXiv 2604.16682 (both versions) is a **power-management** system that uses a per-agent **throughput** SLO and argues *against* TTFT/TBT as the target. Either FairInference's characterisation is loose or its bibliography entry points at a different Kairos than its authors meant; I cannot tell which from the texts.
  - **Other candidates considered, and why they were not chosen:**
    - "Kairos: Low-latency Multi-Agent Serving with Shared LLMs and Excessive Loads in the Public Cloud" (Chen, Shi, Chen, Guo; arXiv:2508.06948, Aug 2025): workflow-aware priority scheduler and memory-aware dispatcher for multi-agent applications on a shared LLM. Closest in spirit to "latency-oriented scheduling"; not chosen because neither FairInference nor FairBatching cites it. Abstract only.
    - "KAIROS: Building Cost-Efficient Machine Learning Inference Systems with Heterogeneous Cloud Resources" (Li, Samsi, Gadepally, Tiwari; arXiv:2210.05889; the task brief gives HPDC 2023): maximises query throughput under a QoS target and cost budget with heterogeneous instances; pre-LLM, no token latency, no tenants. Abstract only.
    - "Kairos: A Scalable Serving System for Physical AI" (Dai, Ananthanarayanan, Cox, Foukas et al.; arXiv:2605.11381, May 2026): multi-robot serving of physical-AI models; not LLM token serving. Abstract only.
    - "Kairos: Preemptive Data Center Scheduling Without Runtime Estimates" (SoCC 2018, from the task brief): cluster job scheduling; not fetched.
    - Other arXiv papers titled Kairos (LLM-agent security enforcement 2610.18457, time-series forecasting 2510.02084, a world-action model 2606.16533, news recommendation 2607.26832) are unrelated; titles only.

## Problem it solves
Power is the binding constraint for inference capacity, and existing GPU frequency-scaling (DVFS) work targets single-turn serving. Agentic serving is stateful: each agent's context (KV cache) persists and grows across tool-interleaved turns. The paper's characterisation (Sec. 3; one H100, vLLM, Qwen3-Coder-30B, SWE-bench Verified, 0.08 agent jobs/s) finds: about 17 agents in parallel on average; 1 to 2518 turns per agent, mean 37 (Sec. 3.2); lowering GPU frequency from 1680 MHz to 900 MHz cuts energy and power by about 30% with little performance impact, but below 900 MHz the trend reverses (Sec. 3.3, Fig. 4) because slower execution lets resident context exceed GPU memory, causing a "thrashing regime" of eviction and recomputation (Sec. 3.4, Fig. 5).

## Main abstraction
- **Agent context usage as the control signal.** U_k = sum over ongoing agents of their context length (Eq. 6), compared with the instance's token capacity U_max.
- **A throughput-based, per-agent SLO.** Throughput(a) = (sum of decode tokens) / (sum of request latencies) (Eq. 3); an agent meets the SLO if Throughput(a) >= tau tokens/s; SLO attainment is the fraction of completed agents that do (Eq. 4). The paper argues: "While prior work uses latency-based SLOs such as TTFT, TBT, or TTLT ..., we argue that per-agent throughput is a more user-centric metric", and "TTLT is less actionable for online control because it depends on an isolated request-specific latency that is not available in online serving at runtime" (Sec. 4).
- Objective: "Minimize the power consumption ... while maintaining SLO-Attainment(T) comparable to a non power-optimized baseline" (Sec. 4).

## Mechanism
- **Agent ID tracker (Sec. 6.1):** a wrapper launches each agent, assigns an ID and encodes it in the API key so the router can group requests by agent without modifying agent code.
- **Per-instance controller (Sec. 6.2, Algorithm 1):**
  - Context-aware frequency: f_k = f^(L) (maximum) if U_k >= alpha x U_max, otherwise level floor(U_k / (alpha x U_max) x (L-1)) + 1 (Eqs. 8-9), alpha = 0.75.
  - SLO-aware boosting: if the minimum per-agent throughput over ongoing and pending agents falls below tau, set the maximum frequency (Eqs. 11-12).
  - Thrashing avoidance by admission control: keep U_k <= beta x U_max (beta = 0.95); admit pending agents in arrival order while U_k < gamma x U_max (gamma = 0.9) (Sec. 6.2.4).
- **Multi-instance router (Sec. 6.3):** consolidate new agents onto low-index instances while some instance is below 50% context usage (so other GPUs idle at about 50 W), otherwise send to the least-loaded instance; allow reassignment after 8 turns if the current instance has at least 2x the context usage of the least-loaded one.

The managed resources are GPU core frequency (power), GPU memory occupied by KV context, and placement across serving instances. There is no notion of a tenant: the unit is the agent, and agents are admitted FIFO.

## Evaluation
- **Hardware / software (Sec. 7):** NVIDIA H100 NVL server (400 W TDP per GPU, 80 GB), Intel Xeon Platinum 8592+, 2 TB DRAM; vLLM v0.14.0; Qwen3-Coder-30B (FP8), also Ministral-3-14B; one GPU per instance; Zeus for frequency/power control. Workloads: SWE-bench Verified, DABStep, Terminal-Bench 2.0 with mini-swe-agent, Terminus-2 and Claude Code harnesses; recorded traces replayed for 3 hours.
- "We do not use prefill-decode (PD) disaggregated inference, since context pressure and context-driven serving behavior remain fundamental regardless of disaggregation" (Sec. 7; Appendix B.1 leaves PD-disaggregated settings "to future work, where additional coordination overheads may arise").
- **Baselines:** no frequency control; fixed 810 MHz; (multi-instance) round-robin routing.
- **Headline numbers:** average power -27% (up to 39.8%) on a single instance while meeting a P5-throughput SLO of 20 tokens/s (Sec. 8.1, Fig. 7). SLO sweep: power savings fall from 32.9% to 6.3% as the target rises from 20 to 45 tokens/s (Fig. 8). Without thrashing avoidance at 0.05 jobs/s, P5 throughput collapses to 2.3 tokens/s (Fig. 10). Table 1: 367.9 -> 240.9 W (Qwen3-Coder-30B) and 370.8 -> 263.8 W (Ministral-3-14B) at 0.06 jobs/s. Table 2 (Claude Code): 36.72% / 24.27% / 9.02% reduction at 0.001 / 0.002 / 0.005 jobs/s. Multi-instance (four instances, 0.16 jobs/s): 1279.5 W -> 784.8 W (round-robin) -> 686.5 W (context-aware), "a total power reduction of 46.3%" (Sec. 8.3, Fig. 12). Overhead about 3% (Table 4). Timeout rate 0.12% (1/861) without an SLO and 0% with a 25 tokens/s SLO at 0.08 jobs/s (Table 5).
- Thrashing cost (Appendix A.4, Fig. 15): recomputation and LMCache offloading reduce agent completion throughput by 44.2% and 42.1%; average LLM time increases 3x.

## Relation to our work
Low direct relevance; it is in our notes because FairInference names it as one of two "SLO-centric" schedulers whose guarantees are absolute rather than relative to isolation. Having read it, I would use it only for these points:

1. It is an example of an **absolute, system-wide SLO target** (every agent's throughput >= tau). FairInference's criticism of absolute SLO targets (FairInference Secs. 2.3, 8) applies in form, although the SLO here is a throughput, not a TTFT/TBT bound.
2. It contains an explicit rejection of an isolation-relative metric on practical grounds: TTLT "depends on an isolated request-specific latency that is not available in online serving at runtime" (Sec. 4; v1 Appendix B.2 words it as "TTLT is defined relative to isolated execution and requires knowledge of request-specific latency that is not observable at runtime"; both cite JITServe, NSDI 26). That is a counter-position to the FairInference premise that T^ISO can be simulated online, and worth citing as such.
3. It treats KV-cache memory pressure, not the communication path, as the coupling between requests, and it sidesteps P/D disaggregation.
4. v1 Appendix B.2 has the paper's only fairness statement: "A per-agent SLO ensures fairness across agents, preventing the system from prioritizing a subset of agents at the expense of others, which is particularly important in multi-tenant, stateful workloads". The sentence is not in v2 (searched the v2 body for "fair" and "tenant": the only hit is "For a fair evaluation" in Sec. 7; "tenant" does not occur). Neither version contains the word "deadline".

It does not overlap with our contribution and does not threaten it.

## What it already solves — do NOT claim as novel
- Using aggregate KV/context occupancy as a control signal for admission (keeping an instance out of a thrashing regime) and for GPU frequency.
- A per-agent throughput SLO with a P5 (slowest 5%) attainment metric as an alternative to TTFT/TBT for agentic workloads.
- Context-aware routing/consolidation of long-lived agents across serving instances.
- The observation that slowing execution (for any reason) lengthens KV residency and can tip a stateful serving instance into eviction/recomputation; the paper shows it for DVFS.

## What remains unanswered (relative to our question)
- No tenant-relative isolation, no isolated baseline, no per-token latency bound. Agents are admitted in arrival order (Sec. 6.2.4); a tenant submitting many agents is not distinguished from many tenants submitting one each.
- No communication resource. I searched the v2 body for "transfer", "network", "disaggreg", "RDMA", "NIC": "transfer" appears once ("starvation of GPU compute resources due to CPU-GPU data transfers" under LMCache offloading, Appendix A.4); "disaggreg" appears only where the paper says it does not use P/D disaggregation and in related work; "network" appears only in reference titles and the artifact appendix; "RDMA" and "NIC" do not appear.
- One point of contact with our topic that the paper does not explore: by its own argument, anything that slows a request extends context residency. A slow or contended KV transfer in a P/D deployment would be such a slowdown. This is our extrapolation, not a claim of the paper.

## Relevant sections and figures
- Sec. 3.2-3.4 and Figs. 2-5: context growth, frequency scaling, thrashing.
- Sec. 4, Eqs. 1-5: throughput SLO and the argument against TTFT/TBT/TTLT.
- Sec. 6.2, Eqs. 6-13, Algorithm 1 (Appendix A.1): controller. Sec. 6.3, Algorithms 2-3 (Appendix A.2): router.
- Sec. 7 (setup; no PD disaggregation) and Appendix B.1.
- Sec. 8.1-8.6, Figs. 7-13, Tables 1-5.
- Sec. 9 ("The choice of throughput-based SLO"); v1 Appendix B.2 ("Choice of SLO").

## Claims that still require verification
- UNVERIFIED: that this is the paper the FairInference authors intended. The citation resolves to it, but their description (TTFT/TBT worst-case bounds, deadline-based scheduling, "latency estimation") matches neither v1 nor v2 of it. Asking the FairInference authors, or checking a later FairInference version, would settle it.
- UNVERIFIED: any difference between v1 and v2 beyond Appendix B (v1 has 10 sections and a three-part Appendix B; v2 has 11 sections, a Discussion section and an Artifact Appendix). I did not diff the bodies.
- UNVERIFIED: plotted values in Figs. 2-16; the numbers above are from text and tables.
- UNVERIFIED: publication venue.
- The one-line descriptions of the other Kairos candidates are from arXiv abstracts (2508.06948, 2605.11381, 2210.05889) or from the task brief (SoCC 2018, and the HPDC 2023 venue), not from full texts.
