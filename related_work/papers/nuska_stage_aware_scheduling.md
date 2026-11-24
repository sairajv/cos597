# Nuska — Stage-Aware Communication Scheduling for Disaggregated LLM Serving
- **Citation:** Yijun Sun, Xudong Liao, Songrun Xie, Hao Chen, Han Tian, Wenxue Li, Yiming Zhang, Kai Chen. arXiv:2603.17456v2 [cs.NI] (v1 18 Mar 2026, v2 19 Sep 2026), 18 pages. No venue on the arXiv record. A Mooncake RFC cites it under the name "Multi-stage Flow Scheduling for LLM Serving (MFS)", presumably an earlier title.
- **Links:** https://arxiv.org/abs/2603.17456
- **Verification status:** **ABSTRACT ONLY.** Title, authors, dates and abstract were read from the arXiv API on 2026-11-24. **The full text has not been read.** Everything below the abstract paraphrase is our expectation, not a verified statement. This paper was not in the project's original reading list; it surfaced through the TENT note and is the closest prior work found so far. **Read it in full before designing or claiming anything in Phase E of the research plan.**

## Problem it solves
(From the abstract.) Disaggregated LLM serving creates multi-stage communication workflows — "reusable KV-block retrieval, collective communication, and P2D transfer" — whose flows "overlap within and across requests on shared bottleneck links, making TTFT highly susceptible to network contention". Existing work schedules flows "in a stage-agnostic manner, leading to uncoordinated contention that constitutes a primary cause of SLO violations".

## Main abstraction
(From the abstract.) Multi-stage flow scheduling for a request's communication stages, with the objective "to maximize TTFT SLO attainment".

## Mechanism
(From the abstract.) Nuska "approximates the Least-Laxity-First (LLF) scheduling policy without requiring precise knowledge of a request's remaining slack", through a "Defer-and-Promote principle implemented through a Reverse Multi-Level Queue (RMLQ) structure": task precedence is promoted "as effective laxity diminishes", which prioritises flows with less laxity "while preventing requests with loose SLOs from prematurely consuming network bandwidth". Implemented "as a pluggable module integrated into vLLM".

## Evaluation
(From the abstract.) "an 8-server, 32-GPU testbed as well as … large-scale simulations"; improves "TTFT SLO attainment by 1.2x–2.4x" over "state-of-the-art baselines". UNVERIFIED: hardware and interconnect, baselines, workloads, whether tenants or only requests are distinguished.

## Relation to our work
Direct overlap with the *problem statement* (network contention on the prefill-to-decode path harms first-token latency in disaggregated serving) and with the *least-slack-first* option of Phase E. It measures on a real multi-server testbed, which we have not done. Our Adroit results are single-node; none of them is comparable with this paper's evaluation.

## What it already solves — do NOT claim as novel
(As far as the abstract states.)
- That flows of the prefill-to-decode transfer contend on shared links across requests and that this contention causes TTFT SLO violations.
- Slack-/laxity-aware scheduling of KV-transfer flows for TTFT SLO attainment in a disaggregated LLM serving system, without exact slack knowledge.
- Coordinating the transfer stage with other communication stages of the same request.

## What remains unanswered (relative to our question)
All UNVERIFIED until the paper is read; these are the questions to answer when reading it.
- Is the objective absolute SLO attainment only, or is there any tenant-relative or isolation-relative guarantee (a fair-share baseline, a bound independent of other tenants' demand)?
- Is there a notion of tenant, or only of request? What happens when one tenant submits many requests with tight SLOs?
- Does it compose with a GPU-side scheduler such as FairInference's, and is a delay budget divided between compute and communication?
- Which layer does it control (end-host transfer engine, NIC queues, switch priorities), and does it address arbitration units such as queue pairs or CUDA contexts?
- Does it consider coupling between communication and GPU execution?

## Relevant sections and figures
Not read.

## Claims that still require verification
- Everything except the bibliographic record and the quoted abstract.
- That "MFS" in the Mooncake RFC and this paper are the same work (inferred from the arXiv identifier cited there).
