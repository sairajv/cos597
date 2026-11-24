# pFabric — pFabric: Minimal Near-Optimal Datacenter Transport
- **Citation:** Mohammad Alizadeh, Shuang Yang, Milad Sharif, Sachin Katti, Nick McKeown, Balaji Prabhakar, Scott Shenker. SIGCOMM 2013. No arXiv id in sources.md.
- **Links:** https://conferences.sigcomm.org/sigcomm/2013/papers/sigcomm/p435.pdf
- **Verification status:** Unmarked statements come from the evidence ledger (conference PDF read in full 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the same PDF (Secs. 4, 4.1, 4.2, 4.4, 5.1, 5.2, 5.4.2, 6 introduction, 7). The Sec. 1 quotes and the Sec. 5.4.1 and Sec. 6 numbers are ledger-only.

## Problem it solves
In TCP-based fabrics short flows "often get queued up behind bursts of packets from large flows of co-existing workloads (such as backup, replication, data mining, etc)"; their completion times "can be as high as tens of milliseconds while in theory these flows could complete in 10-20 microseconds" (Sec. 1).

## Main abstraction
One priority number per packet, set by the end host, and the principle that "datacenter transport should decouple flow scheduling from rate control" (Sec. 4).

## Mechanism
- Scheduling discipline: remaining-size priority, an approximation of shortest-remaining-processing-time. The priority is "the remaining flow size when the packet is transmitted"; for deadline traffic it is the deadline itself, giving an EDF variant (Sec. 4).
- Switch (Sec. 4.1): "Priority scheduling", send the highest-priority buffered packet, and "Priority dropping", drop the lowest-priority packet when the buffer is full; buffers are "very small", about 36 KB per port, less than two bandwidth-delay products (re-read 2026-11-24).
- Rate control (Sec. 4.2): "all flows start at line-rate and throttle their sending rate only if they see high and persistent loss".
- Assumptions (re-read 2026-11-24): flow size or deadline "is available at the transport layer" (Sec. 4); switches are changed to keep and search per-packet priorities, and a prototype "is beyond the scope of this paper" (Sec. 4.4); the design "is targeted to private datacenters thus malicious behavior is out of scope" (Sec. 7).
- Incremental deployment (Sec. 6): with the 2/4/8 priority queues of commodity switches, 8 queues approach pFabric but small-flow 99th-percentile FCT rises at high load.

## Evaluation
- Objective: flow completion time (mean, and 99th percentile for short flows) and, for deadline traffic, the fraction of deadlines met. Not tenant-relative isolation.
- Method (Sec. 5.1): packet-level ns2 simulation; leaf-spine fabric with 144 hosts, 10 Gbps host links and 40 Gbps uplinks; web-search and data-mining workloads (re-read 2026-11-24).
- Baselines (Sec. 5.2): TCP-DropTail, DCTCP, PDQ and an Ideal centralized scheduler (re-read 2026-11-24).
- Headline numbers (Sec. 5.4.1, Figs. 7–9): small flows (0, 100 KB] "within ~1.3–13.4% of the ideal average FCT and within ~3.3–29% of the ideal 99th percentile FCT"; against PDQ the small-flow average FCT is ~30–50% lower (web search) and ~45–55% lower (data mining); against DCTCP 2.5–4x lower in the mean; large flows are roughly equal to TCP and "~30% worse than Ideal at 80% load".
- Deadlines (Sec. 5.4.2, Fig. 10, 60% load): pFabric-EDF meets 98.9% of deadlines at a mean deadline of 100 µs on web search; size-priority pFabric 98.4% (re-read 2026-11-24).

## Relation to our work
pFabric names the canonical shared-path interference, small urgent transfers stuck behind bulk ones, for switch queues. Our Adroit experiments looked for the same effect on a GPU copy path. RQ2: across separate processes there is no head-of-line blocking; one competitor gives 2.00x whatever its transfer size. Inside one transfer-engine process there is: an 8 GB copy blocked a 64 MB copy for 304 ms against 2.98 ms alone (102x), even on a second CUDA stream. RQ3/RQ4: the copy path has no priority field. CUDA stream priority, the nearest hardware knob, had no effect, and shares followed contexts (1/(k+1) with k competing processes). Priority had to be created in software at chunk boundaries (64 MB chunks: 1.1–1.4x of the uncontended time at about 1% throughput cost). This is the incremental-deployment situation of Sec. 6 taken to the extreme: no hardware priority classes at all.

## What it already solves — do NOT claim as novel
- Prioritizing short or urgent transfers over bulk ones at every contention point, and size- or deadline-based priority.
- Decoupling scheduling from rate control.
- The observation that a few priority classes with good thresholds capture much of the benefit and are brittle.

## What remains unanswered (relative to our question)
- Priority is a function of flow size or deadline, not of the tenant. A tenant with small KV caches always wins, and nothing bounds the delay of a large-context tenant relative to its fair share.
- Gaming is acknowledged and left open (Sec. 7): "a malicious user may game the system by splitting up her large flows to gain an advantage"; "In public environments, further mechanisms may be needed to prevent abuse."
- The contention point is a switch port buffer. GPU copy engines and RNIC work queues are not packet queues that can be reordered or dropped from.
- Simulation only.

## Relevant sections and figures
Sec. 1; Secs. 4, 4.1, 4.2, 4.4; Sec. 5.1 (Fig. 3); Sec. 5.4.1 (Figs. 7–9); Sec. 5.4.2 (Fig. 10); Sec. 6 (Figs. 16–17); Sec. 7.

## Claims that still require verification
- No switch or end-host implementation exists in the paper (Sec. 4.4); feasibility is argued, not shown.
- UNVERIFIED: whether later hardware or software realizations of pFabric-style priorities exist for RDMA or GPU transports; not searched.
