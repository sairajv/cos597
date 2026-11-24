# Delta Fair Sharing — Delta Fair Sharing: Performance Isolation for Multi-Tenant Storage Systems (FairDB)
- **Citation:** Tyler Griggs*, Soujanya Ponnapalli*, Dev Bali, Wenjie Ma, James DeLoye, Audrey Cheng, Jaewan Hong, Natacha Crooks, Scott Shenker, Ion Stoica, Matei Zaharia (*equal contribution; UC Berkeley). arXiv:2601.20030v1 [cs.DB], submitted 27 Jan 2026 (only version). No venue is stated on the arXiv abstract page or in the HTML. This is the paper FairInference cites as "Griggs et al. (2026a)" and "(2026b)" (two bibliography entries, both pointing to arXiv 2601.20030).
- **Links:** https://arxiv.org/abs/2601.20030 ; https://arxiv.org/html/2601.20030 ; FairInference reference list: https://arxiv.org/html/2609.18112v1
- **Verification status:** Full text read 2026-11-24 (arXiv v1 HTML, Sections 1-10 including all tables; converted to text with a stdlib HTML parser). Figures are images and were not inspected, so every number below comes from the text or tables, not from reading a plot. The reference list was skimmed, not checked. The FairDB source code was not looked for.

## Problem it solves
Fair sharing (share guarantee + Pareto efficiency) assumes that a resource can be handed back to its owner almost instantly. Storage resources violate this: reclaiming a write buffer requires flushing dirty pages, and reclaiming a read cache requires re-reading evicted pages from disk. The paper calls these "resources with high preemption delays" (Sec. 2.3). A well-behaved client that ramps up to its fair share therefore waits for someone else's I/O. Table 1 gives the motivating numbers for the p99 latency of well-behaved clients with one high-demand client: OS page cache 3.28 ms -> 45.82 ms (14x), PostgreSQL 5.3 ms -> 323 ms (61x), RocksDB ~1 ms -> 977 ms (977x), and RocksDB *with fair sharing* ~1 ms -> 246 ms (246x).

The paper explicitly contrasts this with networking, which it treats as the easy case: "link bandwidth can be reassigned within a few microseconds once the current packet is transmitted" (Sec. 2.2; the same statement appears in Sec. 1).

## Main abstraction
Two properties, both defined "under worst-case demand conditions" (Sec. 3):

- **delta-fairness (exact quote):** "When a client demands resource shares at time t, it must receive these shares, up to its fair share by time t+delta, i.e., within a maximum delay (delta) even under the worst-case demand."
- **delta-Pareto-efficiency (exact quote):** "The resource share of one client cannot be increased without either decreasing the share of another client or causing another client to violate the maximum delay (delta) under the worst-case demand."

The isolated / fair-share baseline is the delta = 0 end of the spectrum: "When delta is set to zero, clients must receive their fair shares immediately, and Delta Fair Sharing reduces to an isolated system that assigns each client its fair share of resources (static quotas). If delta is unbounded (delta = infinity), Delta Fair Sharing includes traditional fair sharing." (Sec. 3). The fair share itself is the classical one: "Each of n clients receives at least 1/n-th of the shared resource" (Sec. 2.2); weighted shares are allowed by "interpreting f_i as the weight-proportional fair share" (Sec. 5.1.1).

Points that matter for us:
- The property is stated on the **delay to acquire a resource share**, not directly on request latency. The latency claim ("bound well-behaved clients' tail-latency spikes to delta time units", Abstract) follows because the only extra wait is the acquisition delay.
- A "well-behaved" client is one that "remain[s] within [its] provisioned demand" (Sec. 2.1).
- The worst case is parameterised by a **ramp-up threshold k**, "the maximum number of clients that may simultaneously reclaim their fair share" (Sec. 4). The guarantee holds only "as long as the assumed worst-case demand conditions are met" (Sec. 1). k is taken from traces: "only about 8-10% of the active clients have simultaneous demand bursts" (Sec. 4).
- delta may be per client: footnote 2 says the single global delta "can trivially extend to per-client delays".

**Composition (exact quotes, Sec. 3):** "If R resources are acquired sequentially, the client must receive its fair share of each resource within R x delta time units, and for resources acquired in parallel, its fair share of each resource can be reclaimed independently within delta time units." And for stacked systems, "each enforcing its own deltas (i.e., satisfying delta-fairness under the same worst-case demand conditions)", the end-to-end spike is bounded by delta_total = sum_s delta_s for sequential access and max_s delta_s for parallel access.

## Mechanism
**Reservations.** If reclaiming a resource takes longer than delta, "the algorithm must withhold some amount of the resource from distribution to other clients, even when they are unused, which we term resource reservations" (Sec. 4). Algorithm 1 (ComputeReservations): maxReclaimed[c] = R_min x delta; rho[c] = max(F[c] - maxReclaimed[c], 0), where R_min is the minimum refill rate under the assumed worst case. Worked example (Sec. 4): f_i = 100 MB, delta = 200 ms, R_min = 50 MB/s gives rho_i = 90 MB.

**Write buffer (Sec. 5.1).** With k clients ramping up together, "each client effectively receives at most R_write/k bandwidth"; the minimal reservation solves ceil((f - rho_buffer)/B) x B / (R_write/k) <= delta (Eq. 1), B being the flush segment size. Enforcement uses two pools: a shared *reserved pool* of size sum of the per-client reservations, from which only clients below their fair share may draw, and a *global pool* for everything else; freed segments refill the reserved pool first; queued writes drain in increasing U_i/f_i order (Sec. 5.1.2).

**Read cache (Sec. 5.2).** Eviction is instant, refill is slow. rho_cache solves (f - rho_cache) x AMP / (R_read/k) <= delta (Eq. 2), AMP being read amplification. Enforcement: the LRU eviction walk "skips candidate victim pages whose owner is at or below its threshold" (Sec. 5.2.2).

**What is NOT reserved.** "Other physical resources, such as CPU and read/write I/O bandwidth (with negligible preemption delays), can be quickly reassigned, so conventional fair sharing suffices." (Sec. 5). The evaluation repeats it: "Because I/O bandwidth has a negligible preemption delay (< 1 ms), we adopt a simple token-based fair I/O sharing algorithm." (Sec. 7, RocksDB Configuration). FairDB also sets aside about 30% of I/O bandwidth for compactions and makes write stalls per-tenant (Sec. 6).

**Implementation.** FairDB extends RocksDB: a client ID is propagated through the request path "to ensure that background tasks (compaction and flushes) are also accounted to the correct client"; a token-based fair I/O scheduler "inspired by Gimbal" (Sec. 6).

## Evaluation
- **Hardware (Sec. 7, Experimental Setup):** macrobenchmarks on a GCP n2-standard-96 VM (96 vCPUs, 384 GB RAM) with 16 x 375 GB NVMe local SSDs (6,240 MB/s read, 3,120 MB/s write); microbenchmarks on a smaller GCP VM with 980 MB/s write and 1280 MB/s read. Average of 3 runs, each 2-10 minutes.
- **Baselines:** RocksDB with instantaneous fair sharing on each resource (delta = infinity) and RocksDB with static per-client quotas (delta = 0). All systems share I/O bandwidth fairly.
- **Workloads:** YCSB, with inter-arrival times and read/write mixes derived from Twitter and Snowflake traces; clients are open-loop.
- **Macrobenchmark (Sec. 7.1, Fig. 6, Table 3):** 64 clients, two high-demand clients (a writer that fills the whole write buffer every 30 s; a reader issuing high-rate random reads for 30 s every 2 minutes), delta_buffer = 350 ms, delta_cache = 250 ms, k = 6. P99 latency of well-behaved clients improves "from 4x by up to 9.3x" over fair sharing; throughput is "only 4% below" fair sharing and "up to 30% higher" than static quotas. Table 3 overall throughput: 6.2 GB/s (delta = 0), 8.3 GB/s (delta = inf), 8.0 GB/s (delta-fair).
- **Write-buffer microbenchmark (Sec. 7.2.1, Fig. 7):** 16 clients, 2 GB buffer, fair share 128 MB, k = 2. Fair sharing delays a ramp-up client by 596 ms (theoretical 673 ms); with delta_buffer = 350 ms the P99 delay is 332 ms using a 128 MB reservation (6% of the buffer); delta = 0 reserves 256 MB (12.5%).
- **Read-cache microbenchmark (Sec. 7.2.2, Fig. 8):** 32 readers, 10 GB cache, fair share 320 MB. Fair sharing: about 1 s to refill (977 ms in Table 4). With delta_cache = 250 ms the text reports 241 ms (Table 4 reports 236 ms) with a 240 MB reservation; overall throughput +29% and high-demand throughput +48% versus static quotas.
- **Composition (Sec. 7.3, Fig. 9; Sec. 7.4.1, Table 5):** read-modify-write (sequential) p99 = 565 ms = 221 ms (read) + 344 ms (write) under delta_cache = 250 ms, delta_buffer = 350 ms, versus a 1639 ms spike under fair sharing; parallel read+write p99 = 338 ms (the 236 ms cache delay is hidden behind the buffer delay). Table 5 sweeps nine (delta_buffer, delta_cache) pairs; every measured P99 is below the sum, e.g. 500 + 250 = 750 ms bound, 741 +/- 3 ms measured.
- **Sensitivity (Sec. 7.4, Tables 4 and 6):** relaxing delta_cache from 0 to inf raises throughput from 3.10 to 3.92 GB/s while the added P99 delay goes from <1 ms to 977 ms. At delta = 750 ms, raising k from 1 to 6 raises the per-client reservation from 25% to 87.5% and lowers throughput from 3.82 to 3.10 GB/s; P99 stays between 726 and 741 ms.

## Relation to our work
This is the parent definition of the property our project asks about. FairInference states the lineage directly: "our work is inspired by prior work on fairly sharing memory resources in storage systems with Delta Fair Sharing and FairDB ... It defines performance isolation relative to an isolated system and introduces a (delta) bound on the end-to-end tail latency spike of clients despite worst-case demand conditions" (FairInference Sec. 1), and "We adopt this idea and propose delta-token-fairness for LLM inference by incorporating token-level latency metrics (TTFT/TBT/TTLT) for streaming responses" (FairInference Sec. 8). FairInference's stated reason for not reusing it unchanged is granularity: Delta Fair Sharing "although it bounds latency spikes under high-demand workloads, also operates at the request level" (FairInference Sec. 2.3). FairInference's KV-cache reservation rho_i = max(f_i - R_i^cache, 0) (its Algorithm 3; ledger row 3) has the same form as Algorithm 1 here. Five of the authors are shared (Ponnapalli, Bali, Crooks, Shenker, Zaharia).

**What "composition of delta-fair systems" means.** It is the rule quoted above: if every stage a request passes through is individually delta-fair under the same worst-case demand model, the end-to-end extra delay is at most the sum of the deltas for stages used one after another, and the maximum for stages used in parallel. In this paper it is both stated (Sec. 3) and measured, but only for two resources inside one RocksDB process (Sec. 7.3, Table 5). FairInference then asserts the same rule across systems (LLM engine + FairDB as a tool call) and says "In future work, we intend to evaluate the composition property of delta fair systems" (FairInference Sec. 3; ledger row 5).

Consequences for our question, in my assessment:
1. In a P/D deployment the KV transfer is a stage used *sequentially* between prefill and the first decode step. Under the composition rule the end-to-end bound would be delta_prefill-side + delta_comm + delta_decode-side, **provided** the transfer stage is itself delta-fair. No current transfer engine claims that property, so the rule's precondition is unmet; the rule does not say anything about a non-delta-fair stage in the chain.
2. The paper places bandwidth-like resources in the "negligible preemption delay" class where ordinary fair sharing is enough (Sec. 2.2, Sec. 5, Sec. 7). Our Adroit measurements test exactly that premise on a GPU transfer path: across CUDA contexts the copy engines did behave like a fair-shared link (one competitor = 2x, k competitors = 1/(k+1)), but inside one transfer-engine process a bulk 8 GB transfer blocked a 64 MB transfer for its whole duration (102x), i.e. the "packet" was the whole transfer. Chunking to 64 MB restored 1.1-1.4x. So the premise is not automatically true for KV transfer; it becomes true only once transfers are sliced. That is a statement about the premise, not a contradiction of the paper, which never discusses GPU interconnects.
3. If a transfer path were treated the Delta Fair Sharing way, the R/k model in Eq. 1-2 is the same 1/(k+1) share we measured (RQ3), and NetKV's assumed B/(1+n) share. But a link has no obvious equivalent of a *reservation*: capacity cannot be stored. The paper's mechanism does not transfer directly; only its definition and its composition rule do.

## What it already solves — do NOT claim as novel
- Defining isolation **relative to an isolated fair-share execution** with a configurable delay bound delta, with delta = 0 meaning static quotas and delta = infinity meaning classical fair sharing.
- The **additive (sequential) / max (parallel) composition rule** for delta-fair resources and stacked delta-fair systems, including a measurement of it for two resources (Table 5).
- Reservation sizing from a minimum refill rate and a concurrency assumption k (rho = max(f - R_min x delta, 0)); the isolation-versus-utilization trade-off as delta and k vary (Tables 4, 6).
- Per-client accounting of background work, per-tenant stalls, token-based fair I/O sharing as the supporting substrate.
- The observation that fair sharing alone gives large tail-latency spikes for resources that are slow to reclaim.

## What remains unanswered (relative to our question)
- Nothing in the paper concerns GPUs, LLM inference, network or interconnect transfers as a contended resource. I searched the body (Secs. 1-10) for "GPU", "LLM", "inference", "network", "bandwidth", "RDMA", "NIC", "interconnect": "bandwidth" refers to disk read/write I/O bandwidth, except the one "link bandwidth" packet example; "network(ing)" appears only as the example domain where classical fair sharing works (Secs. 1, 2.2) and in the fair-queueing related work (Sec. 8); "inference" appears once, in Sec. 8, as an apparent typo for "interference"; "GPU", "LLM", "RDMA", "NIC", "interconnect" do not appear.
- Whether a communication stage with a shared, non-storable capacity can be made delta-fair, and with what mechanism (the paper's mechanism is reservation of storable capacity).
- Composition is measured inside one process on one machine, with both stages built by the same authors; composition **across systems or across machines** is stated, not measured.
- The guarantee depends on k being respected. The paper does not say what happens when more than k clients ramp up simultaneously. I searched the body for "exceed", "more than k", "violat": the hits are the motivation (SLO violations), the delta-Pareto-efficiency definition, and the two reservation-sizing sentences ("does not exceed this bound"); none discusses demand beyond k. The closest statement is that with k = n "we may need static quotas" (Sec. 4).
- Whether "negligible preemption delay" holds for a bandwidth resource whose unit of work is hundreds of megabytes; the paper's example is a network packet.

## Relevant sections and figures
- Sec. 1 and Table 1: motivation and interference magnitudes.
- Sec. 2.2-2.3: share guarantee, Pareto efficiency, and the negligible-versus-high preemption delay distinction (the packet example).
- Sec. 3: both definitions, the delta = 0 / delta = infinity endpoints, composition rule and formula, reclamation timelines.
- Sec. 4 and Algorithm 1: reservation computation; ramp-up threshold k.
- Sec. 5.1 (Eq. 1) and 5.2 (Eq. 2): per-resource reservation sizing; Sec. 5 statement that I/O bandwidth needs only fair sharing.
- Sec. 7.1 (Fig. 6, Table 3), Sec. 7.2 (Figs. 7-8), Sec. 7.3 (Fig. 9), Sec. 7.4 (Tables 4-6).
- Sec. 8: positioning against SFQ/GPS/DRFQ ("they all fairly schedule resources that exhibit negligible preemption delays").

## Claims that still require verification
- UNVERIFIED: publication venue. None is given on the fetched pages.
- UNVERIFIED: the plotted values in Figs. 6-9 (only the numbers stated in text and tables were read). The text (241 ms) and Table 4 (236 ms) give slightly different values for the delta_cache = 250 ms case; I did not resolve which is the plotted one.
- UNVERIFIED: that FairInference's two citations "Griggs et al. (2026a)" and "(2026b)" are intended to be the same paper; both list arXiv 2601.20030, so I treat them as one.
- UNVERIFIED: whether FairDB is open source and whether a FairRAG composition experiment exists anywhere; FairInference describes FairRAG only as discussed/under evaluation.
- Our own inference, not a claim of the paper: that the transfer stage in P/D is "sequential" in the sense of the composition rule. Layer-wise or pipelined transfer overlaps with prefill and may behave more like the parallel case; this needs an experiment, not a citation.
