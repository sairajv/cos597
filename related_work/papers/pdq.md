# PDQ — Finishing Flows Quickly with Preemptive Scheduling
- **Citation:** Chi-Yao Hong, Matthew Caesar, P. Brighten Godfrey (UIUC). SIGCOMM 2012; technical-report version arXiv:1206.2057v2 (2012-06-12).
- **Links:** https://conferences.sigcomm.org/sigcomm/2012/paper/sigcomm/p127.pdf ; https://arxiv.org/abs/1206.2057
- **Verification status:** Unmarked statements come from the evidence ledger (conference PDF read in full 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the same PDF (Abstract, Secs. 2.2, 3, 3.1–3.3, 4, 5.1, 7). The Sec. 2.1 example and the Sec. 5.2–5.6 numbers are ledger-only; the Sec. 7 fairness numbers were re-checked today.

## Problem it solves
"fair sharing, a principle commonly adopted in current congestion control protocols, is far from optimal for satisfying latency requirements" (Sec. 1). Three flows of sizes 1, 2, 3 on one link finish at [3, 5, 6] under fair sharing (mean 4.67) and at [1, 3, 6] under shortest-job-first (mean 3.33) (Sec. 2.1, Fig. 1). D3's arrival-order allocation misses deadlines in 5 of the 6 arrival orders of the same example.

## Main abstraction
Distributed preemptive flow scheduling. A shared flow comparator defines criticality, and "flows can preempt less critical flows to achieve the highest possible sending rate" (Sec. 3.3) (re-read 2026-11-24).

## Mechanism
- Scheduling discipline (Sec. 3.3, re-read 2026-11-24): EDF first, "a flow is more critical than another one if it has smaller deadline"; ties and deadline-free flows are ordered by SJF, "the flow with smaller expected transmission time", then by flow ID. The operator can replace the comparator.
- Preemption is pausing at the sender, not priority queuing in switches: PDQ "explicitly controls the flow sending rate to regulate flow traffic and retain packets from low-priority flows at senders... PDQ only requires per-link FIFO tail-drop queues at switches" (Sec. 2.2).
- Switches write a rate (R > 0) or a pause (R = 0) into a scheduling header and keep state only for the most critical 2κ flows per link (Secs. 3.1, 3.3).
- Refinements: Early Start begins the next flow when the current one "will finish sending in K RTTs" (K = 2); Early Termination aborts flows that cannot meet their deadline.
- Assumptions: switches modified to read and write the header; senders obey; flow size, and a deadline if any, known at the sender; "the network is owned by a single entity that has full control of flow criticality" (Sec. 7) (re-read 2026-11-24).

## Evaluation
- Objective: mean flow completion time and the number of deadline-missing flows (application throughput). Not tenant-relative isolation.
- Method (Sec. 5.1, re-read 2026-11-24): the authors' own event-driven packet-level simulator in C++, plus flow-level simulation at scale; no testbed.
- Topology and workloads: 12-server single-rooted tree with 1 Gbps links, "the same as used in D3"; deadline flows uniform in [2 KB, 198 KB] with exponential deadlines, mean 20 ms.
- Baselines: D3 (re-implemented), RCP, TCP Reno, and an omniscient optimum (re-read 2026-11-24).
- Headline numbers: "compared with D3, PDQ can support >3 times more concurrent flows at 99% application throughput" (Sec. 5.2, Fig. 3); mean FCT lower "by ~30% or more compared with TCP, RCP, and D3" (Abstract). Cost to the losers (Sec. 7, Figs. 8e, 12): "85–95% of PDQ's flows have a smaller completion time than RCP, and the worst PDQ flow suffers an inflation factor of only 2.57"; flow aging cuts the worst FCT by about 48% for a 1.7% rise in the mean.

## Relation to our work
PDQ is the reference for preempting bulk transfers in favour of critical ones by holding data back in software. On a GPU copy path a started copy cannot be paused, so chunk boundaries are the only preemption points. Corresponding Adroit experiment, RQ4: inside one transfer-engine process an unchunked 8 GB copy blocked a 64 MB copy for 304 ms (2.98 ms alone, 102x); chunking the bulk copy to 64 MB restored 1.1–1.4x at about 1% throughput cost (16 MB about 2–5%, 4 MB 7–9%). Across processes chunking helped only together with an explicit software yield, which is PDQ's pause-at-sender in another form. We did not implement EDF or SJF ordering of transfers; RQ4 tested a two-class priority yield only.

## What it already solves — do NOT claim as novel
- Preemptive EDF/SJF scheduling of transfers, and preemption implemented by pausing at the sender.
- The result that size- or deadline-ordered service beats fair sharing for both mean completion time and deadlines, with a bounded penalty for large flows.

## What remains unanswered (relative to our question)
- Criticality is an absolute per-flow property. In P/D serving the preempted "long flow" is another tenant's KV transfer and its delay becomes that tenant's TTFT; PDQ has no notion of a tenant's share or isolated performance.
- Gaming is left open (Sec. 7): users may improve "the completion time of their own flows by splitting each flow into small flows", and PDQ gives "an even greater incentive, since PDQ does preemption"; "Developing a specific scheme remains as future work".
- Requires switch participation; an intra-node PCIe path or an endpoint NIC has no such element.

## Relevant sections and figures
Sec. 2.1 (Fig. 1); Sec. 2.2; Secs. 3.1–3.3; Sec. 5.1 (Fig. 2); Sec. 5.2 (Fig. 3); Sec. 7 (Figs. 8e, 12).

## Claims that still require verification
- No hardware implementation exists in the paper; all numbers are simulated.
- UNVERIFIED: whether the arXiv technical report (v2) differs from the conference text; only the conference PDF was read.
