# Limitations and unresolved questions

This document states what the Adroit campaign does **not** show. It is the companion of
[ADROIT_REPORT.md](ADROIT_REPORT.md) and should be read before citing any number from it.

## 1. Scope of the hardware

1. **Two GPUs, one machine, two sockets.** All experiments used two NVIDIA A100 80GB PCIe GPUs on different CPU
   sockets of a single node (`adroit-h11g1`, bus IDs 61:00.0 and CA:00.0). Record:
   [environment/adroit/TOPOLOGY.md](../environment/adroit/TOPOLOGY.md).
2. **No direct NVLink.** The allocated pair has no NVLink connection. `nvidia-smi topo -m` reports `SYS`; data
   moves over PCIe Gen4 x16, the CPU root complexes and the UPI inter-socket link at 22.65 GB/s. Each GPU's
   NVLink bridge leads to a different GPU that belonged to another user. Nothing here describes NVLink or
   NVSwitch behaviour.
3. **Shared node.** The other two A100s of the node were in use by another job and share the PCIe root
   complexes and the UPI link. Their traffic could not be observed. Baselines moved at most 0.21 % during the
   campaign, which bounds but does not eliminate this influence.
4. **One evening, one node, one driver version.** Driver 610.57.04. Copy-engine arbitration is driver behaviour
   and may differ across driver versions, under CUDA MPS, or with MIG.

## 2. Local CUDA communication is not cross-node RDMA

5. **Different mechanism.** `cudaMemcpyPeerAsync` moves data by DMA between two GPUs under one driver in one
   operating system. Cross-node transfers go through a NIC, a wire and usually a switch, are arbitrated by the
   NIC's queue-pair scheduler and the fabric's flow control, and involve registration, pinning and possibly
   host staging. No result from the copy-engine experiments (F1–F6, F8, F9) may be presented as RDMA behaviour.
6. **CUDA contexts and streams are not RDMA queue pairs.** The "share versus concurrency" experiment varies CUDA
   streams and processes. That a context receives 1/(k+1) of the path says nothing about how a NIC divides
   bandwidth among queue pairs. Justitia reports that, without mediation, more queue pairs obtain more
   bandwidth; we did not test this.
7. **InfiniBand loopback is not a network.** The NCCL "ib" runs used real queue pairs with GPUDirect RDMA on a
   ConnectX-6, but both ends were the same port of the same NIC on the same node. No switch, no cable, no
   second NIC, no fabric congestion control, and both directions and all tenants shared one port and one PCIe
   link (GPU1 reaches the NIC across the inter-socket link). In addition the result is dominated by GPU-side
   effects (reverse-direction traffic is as harmful as same-direction), so NIC arbitration cannot be read from
   it.
8. **No RoCE, no PFC/ECN, no fabric counters, no incast.** None could be exercised.

## 3. The SGLang experiment

9. **Host-staged fallback, not GPUDirect.** The real prefill/decode run used NIXL with UCX. UCX's protocol
   report shows that every KV write used "software emulation" over `tcp/ib0`: GPU → host memory → TCP over the
   IP-over-InfiniBand interface in kernel loopback → host memory → GPU. `cuda_ipc` was enabled and never
   selected; forcing it failed. The run therefore measures a fallback path on one node, not cross-node
   GPUDirect RDMA and not the peer-to-peer path of the microbenchmarks
   ([rq10_ucx_check.txt](../results/adroit/processed_results/rq10_ucx_check.txt)).
10. **The cause of the large TTFT increase is unresolved.** TTFT rose by 11–97 ms with one competing transfer
    process and 104–336 ms with four, which is 3.5 to 93 times what equal sharing of the path would add for
    the request's KV bytes. Ablations exclude idle CUDA contexts, CPU load, reverse-direction traffic and
    per-token transfer descriptors. The actual mechanism was not identified; no profiler trace was taken.
11. **Synthetic competitor, tiny model, one repeat.** The competing traffic was the benchmark's raw transfer
    tenant, not another tenant's inference requests. The model was Qwen2.5-0.5B (12 KiB of KV per token, about
    one tenth of Llama-3-8B). Six requests per prompt length, one run per condition (the one-competitor
    condition was run twice and the two runs differ by up to 1.8x).
12. **Single-tenant transfer engine.** Only one tenant's requests passed through SGLang's transfer engine, so
    the run says nothing about head-of-line blocking inside a real engine.

## 4. Results that need repetition or a mechanism

13. **NCCL results.** One repeat, 29 trials per condition. The explanation (GPU time-slicing of kernels that
    wait on their peer) is inferred from the reverse-direction result and was not confirmed with a profiler.
    The four-tenant condition is dominated by arrivals issued late and gives no usable median on two
    transports.
14. **Shared transfer-engine blocking** was shown with a synthetic engine that issues raw copies from one
    process. Whether Mooncake, NIXL or other engines exhibit it depends on their queueing, which was not tested.
15. **Compute–communication coupling** used one kernel per class, 119 launches, one repeat. The decode-like
    kernel is a proxy, not a decode step of a real model.
16. **Bulk versus layerwise** used a synthetic prefill made of GEMM stages. No serving system with merged
    layerwise transfer was available.
17. **Extra runs** (4 GB and 16 MB foregrounds, push/pull, stream priority) and the shared-engine experiment
    have one repeat. The main sweep (RQ2–RQ4) has two.
18. **Sub-millisecond transfers** behave differently (16 MB: 1.7x median, 2.4x p99 under one competitor) and
    were not studied further.

## 5. What "interference" means here, and what it does not

19. **Slowdown versus an uncontended transfer is not a FairInference violation.** FairInference bounds a
    tenant's token latency relative to an *isolated fair-share execution*, in which the tenant already has only
    its fair share of each resource. With N tenants sharing a transfer path, a transfer in that baseline would
    take roughly N times its uncontended duration. The 2x measured with one competing context is therefore the
    fair share. Only the cases in which a tenant receives *less* than its fair share (a competitor with several
    processes, a shared engine without chunking, kernel-based transports) point toward unfairness, and even
    those were compared with an arithmetic stand-in (`N x T_alone`), not with a measured fair-share run
    ([derived/adroit_fair_share_reframe.csv](derived/adroit_fair_share_reframe.csv)).
20. **The fair-share baseline for the path is our assumption.** FairInference does not include the transfer
    path among its resources. Treating the path as a resource with a 1/N share is a modelling choice of this
    project that still has to be justified and implemented. FairInference estimates its isolated
    latency with a simulator and a fitted latency model rather than measuring it; no such model exists for
    transfers. Its guarantee also assumes that pooled decode is never slower than isolated decode
    (batching headroom); a transfer path conserved throughput under sharing in our runs, so the analogous
    assumption may not hold for communication.
21. **No end-to-end FairInference violation has been established.** No experiment ran FairInference, constructed
    its isolated baseline, or measured per-token deadlines `T_k^ISO + delta` in a disaggregated deployment.
    "Communication budget exceedance" in the report compares a delay with a hypothetical delta and nothing more.
22. **Relevance of the delta values.** FairInference evaluates delta of 0, 1 and 5 seconds. Most delays measured
    here are tens to hundreds of milliseconds. Whether they matter depends on how delta would be apportioned to
    communication, which is undecided.

## 6. Contaminated and failed runs (kept in the repository)

| Run | Problem | Why it is excluded from the primary analysis |
|---|---|---|
| SGLang `comp4`, `nocomp2` (first complete run) | background processes of the previous condition were still sending | the conditions are not what their names say: five competing contexts instead of four, and five instead of none. They remain in `rq10_summary.csv` under labels beginning "CONTAMINATED" and are replaced by the clean `abl_comp4b` and `abl_nocomp2` |
| SGLang attempt 1 | prefill server crashed (missing `ninja`) | no successful request |
| SGLang forced `cuda_ipc` | NIXL endpoint creation failed | no successful request |
| NCCL four-tenant conditions | 27–28 of 29 arrivals issued late | reported with the late count; medians on P2P/SHM not comparable |

Details: [ANOMALIES.md](../results/adroit/processed_results/ANOMALIES.md), ADROIT_REPORT.md §5.

## 7. Limits of this repository

23. **The organised code was not re-executed on GPUs.** The scripts under `benchmarks/` and `serving/` differ
    from the ones that ran only by path and site handling, verified without a GPU (syntax, identical run
    configurations, identical analysis outputs). The first GPU run on a new machine is also the first execution
    of those edits. The exact as-run scripts are in `experiments/adroit/as_run/`.
24. **Single-node harness.** `tenants.py` uses CUDA peer-to-peer copies and `nccl_tenants.py` spawns both ranks
    of a communicator on one node with a node-local rendezvous file. Neither runs across nodes as written.
    Cross-node experiments need new launch code (see [../RESEARCH_PLAN.md](../RESEARCH_PLAN.md)).
25. **`scripts/discover_topology.sh` is a transcription.** Its commands were run by hand on Adroit; as one script
    it has only been executed on a login node without GPUs.
26. **Della is unknown** (written before the Della campaign; superseded by §9 and [DELLA_REPORT.md](DELLA_REPORT.md) §7). Nothing in this repository was verified against Della's hardware, scheduler or
    policies. The cluster's public documentation could not be retrieved when the plan was written (the site
    refused automated requests), so the plan assumes nothing about GPU models, interconnect or NVLink there.
27. **Related work.** Entries added on 24 Nov 2026 were researched in one pass; anything marked UNVERIFIED in
    [related_work/](../related_work/) must be checked before it is cited.

## 8. Open questions, in order of importance

1. Does a competing tenant's KV traffic delay a victim's transfer beyond its fair share on a real cross-node
   RDMA path, and by how much? Is the NIC's unit of arbitration the queue pair?
2. What causes the TTFT increase in the SGLang run, and does it persist on a GPUDirect path?
3. Do real transfer engines (Mooncake, NIXL, TENT) exhibit head-of-line blocking between tenants?
4. What is the right isolated fair-share baseline for a transfer path, and can a full FairInference violation
   be constructed in a disaggregated deployment?
5. How large is compute–communication coupling when the path is 10–20x faster than PCIe?
6. Under which conditions is a delta guarantee that includes communication feasible at all?

## 9. Della (added 25 Nov 2026)

The Della campaign (24–25 Nov 2026, branch `della`, results frozen in `results/della/`) answers open questions 1–4 and 6
above as far as two exclusive A100 nodes on one HDR100 InfiniBand link allow; its own limitations are listed in
[DELLA_REPORT.md](DELLA_REPORT.md) §7 and are not repeated here. In one paragraph each:

1. *Fair share across RDMA, and the unit of arbitration.* A saturating neighbour with one queue pair costs a victim exactly
   its fair share (1.90–1.99x of the uncontended time, within 2 % of the paced half-link baseline); the HCA arbitrates per
   queue pair with max-min semantics, so k queue pairs take k shares (victim at 1/(k+1), reproduced to 0.02x, and with three
   tenants to 5–11 %). Service levels arbitrate before queue pairs; the fabric exposed two usable classes among SL 0–2.
2. *The SGLang TTFT increase.* On the GPUDirect KV path (Mooncake, Qwen3-8B) a network neighbour costs a tenant the
   bandwidth share of its *largest* KV transfer, inherited by every smaller request queued behind it in the sender's FIFO
   (+86–93 ms per 8 k-token request for a 1-QP neighbour, +332 for a 4-QP one); for Qwen2.5-0.5B the pipeline hides it
   (0 % violations at delta >= 25 ms). The compute co-tenant, through prefill queueing, remains the largest source of
   violations.
3. *Real transfer engines.* Mooncake and NIXL both show the per-QP cost; the within-tenant head-of-line wait (a 78 MB send
   behind a 1.15 GB one, up to 0.7 s) exists uncontended. TENT could not be tested: the pinned wheel has no TENT code.
4. *Baseline and violations.* T^ISO = T^alone + (N-1) x transfer_alone with paired per-request differences is the baseline
   used; per-token violations were constructed for the 8B tenant (14 % of first tokens > 50 ms against one lane, 71 % and
   44 % > 250 ms against four).
6. *Feasibility of a delta guarantee including communication.* Feasible against lane-equal neighbours and against other
   service-level classes; not against lane multiplication inside a class or against a compute co-tenant, with the knobs
   available to a tenant today.

Remaining, in order: fan-in (incast) of several senders into one node (>= 3 exclusive nodes); RoCE fabrics (ECN/PFC) in
place of InfiniBand; the SL-to-VL map and arbitration weights (operator-side); a KV engine with per-request deadlines or
chunk interleaving to remove the within-tenant wait; repetition of the one-shot blocks.

## 10. Phase II (added 25 Nov 2026)

The Phase II campaign (`results/della_p2/`, branch `phase2`) replaces the analytical fair-share baseline of §9 item 4 with a measured
one and answers open questions 4 and 6 with it; its own limitations (software pacer as the isolated execution, non-exclusive nodes
with measured foreign traffic, scheduling-race noise floor, one workload and model, two-sender incast only) are listed in
[PHASE2_REPORT.md](PHASE2_REPORT.md) §9 and are not repeated here. Two corrections to the Della report follow from it: the within-tenant
head-of-line wait of §9 item 2/3 is prefill admission (76 %) rather than KV-sender FIFO (4 %), and the "50 ms on / 50 ms off"
neighbours of the first campaign were 88–97 % busy.
