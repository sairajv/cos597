# Research plan: from one node to real cross-node communication (Della)

Written 2026-11-24, after the Adroit campaign. Status of every item: [EXPERIMENT_STATUS.md](EXPERIMENT_STATUS.md).

## Where we stand

The Adroit campaign ([reports/ADROIT_REPORT.md](reports/ADROIT_REPORT.md)) measured GPU-to-GPU communication
inside one machine. It showed that the path is shared among CUDA contexts rather than tenants, that a shared
transfer engine can block small transfers, that kernel-based transports interfere far more than copy-engine
transfers, and that a real SGLang deployment pays a first-token penalty under concurrent transfers. It did
**not** show any of this on a network, and it did **not** establish a FairInference violation
([reports/LIMITATIONS.md](reports/LIMITATIONS.md)).

The goal of the next phase is to answer, on real cross-node hardware:

> Does a tenant's token latency in a prefill/decode-disaggregated deployment exceed its isolated fair-share
> latency by more than a small delta because of other tenants' KV transfers — and if so, through which resource
> and by how much?

## Ground rules for this phase

* **Nothing about Della is assumed.** GPU models, the number of GPUs per node, NVLink, the interconnect (it may
  be InfiniBand, Omni-Path or Ethernet), GPUDirect support, scheduler limits and storage layout must be read
  from the machine. Della's public documentation could not be retrieved when this plan was written.
* **RoCE is a future validation target** that needs its own testbed. Do not assume Della provides RoCE.
* Validate the path and the transport **before** interpreting a number (Phase A gates everything else).
* Keep the Adroit methodology so results are comparable: tenants as separate processes, scheduled arrivals,
  first and late arrivals excluded and counted, an uncontended baseline in every block, interleaved repeats,
  one CSV row per transfer, per-run configuration saved beside the data.
* Report every slowdown against **both** baselines: uncontended and fair share.
* Prioritise by information gain. A decisive negative result is as valuable as a positive one.

Each experiment below states: **Hypothesis · Hardware · Baseline · Metrics · If positive · If negative · Reuse.**

---

## Phase A — Hardware and transport validation (gates everything)

### A1. Discover the GPU and NIC topology
* **Hypothesis.** None; this is measurement. Expectation to be tested: Della has nodes with several GPUs and an
  RDMA-capable interconnect.
* **Hardware.** One allocation on each GPU node type that will be used.
* **Baseline.** The Adroit record in `environment/adroit/`.
* **Metrics.** GPU model and count, bus IDs, NUMA placement, PCIe generation and width, `nvidia-smi topo -m`
  matrix, NVLink wiring per GPU (`nvlink -R`), NIC model, port rate and link layer, which socket the NIC is on.
* **If NVLink pairs exist.** Same-node NVLink experiments (A6, B6) become possible. **If not**, they are blocked
  and the plan loses nothing essential.
* **Reuse.** `scripts/discover_topology.sh <out_dir>`; write a `TOPOLOGY.md` like Adroit's.

### A2. Verify the physical communication path between the nodes
* **Hypothesis.** Two allocated nodes communicate over the documented fabric at its nominal rate.
* **Hardware.** Two GPU nodes in one job.
* **Baseline.** Nominal port rate from `ibstat` / `/sys/class/infiniband/*/ports/*/rate`.
* **Metrics.** Link layer (InfiniBand or Ethernet), rate, active width, number of ports and NICs per node, hop
  count if obtainable (`ibtracert`), whether both nodes hang off the same switch.
* **If the path is as documented**, proceed. **If nodes differ** (rates, NIC placement), fix a node pair for all
  later experiments and record it.
* **Reuse.** Section 7 of `scripts/discover_topology.sh`.

### A3. Measure host-memory RDMA bandwidth and latency
* **Hypothesis.** Host-to-host RDMA reaches close to the port rate, with microsecond small-message latency.
* **Hardware.** Two nodes; no GPU needed.
* **Baseline.** Port rate.
* **Metrics.** Throughput vs message size (1 MB–8 GB), small-message latency distribution, both directions.
* **If close to nominal**, the fabric is sound. **If far below**, find out why before any GPU experiment.
* **Reuse.** `ib_write_bw`/`ib_send_lat` (perftest) or `ucx_perftest` if installed; same size grid as RQ1.

### A4. Establish whether GPUDirect RDMA is available and used
* **Hypothesis.** GPU memory can be sent by the NIC without host staging.
* **Hardware.** Two nodes with GPUs.
* **Baseline.** A3 (host memory) and a deliberately host-staged GPU transfer.
* **Metrics.** The transport line each library logs; GPU-to-GPU throughput vs size; CPU utilisation.
* **If available**, use it for Phases B–D and keep host staging as a comparison. **If not**, every "RDMA" result
  is host-staged and must be labelled so; the copy-engine staging then becomes part of the path under study.
* **Reuse.** `benchmarks/rdma/README.md`. On Adroit no `nvidia_peermem` module was loaded and NCCL still logged
  `GDRDMA`: module presence does not decide, the library's log does.

### A5. Verify which transport NCCL, Mooncake, NIXL and UCX actually select
* **Hypothesis.** Each library uses the fastest transport that is enabled.
* **Hardware.** Two nodes.
* **Baseline.** The transport we intend each to use.
* **Metrics.** NCCL: `NCCL_DEBUG=INFO` channel lines (`via NET/IB/.../GDRDMA`, `via P2P/...`, `via SHM/...`).
  UCX/NIXL: `UCX_PROTO_INFO=y` protocol tables. Mooncake: its transport log and metadata.
* **If as intended**, proceed. **If a fallback is selected** (as on Adroit, where NIXL used TCP software
  emulation while `cuda_ipc` was enabled), fix the configuration or record the fallback as the system under
  test. **Never assume an enabled backend is the one in use.**
* **Reuse.** `serving/sglang/rq10_ucx_check.sh`; `nccl_transports_seen` in `benchmarks/nccl/nccl_tenants.py`.

### A6. Same-node baselines on Della
* **Hypothesis.** A same-node GPU pair on Della reproduces the Adroit laws (2x per competing context, 1/(k+1)).
* **Hardware.** One node with two or more GPUs; an NVLink-connected pair if one exists.
* **Baseline.** Adroit numbers.
* **Metrics.** RQ1 curve; RQ2 slowdown with one competitor; RQ3 share for k = 1, 2, 4.
* **If reproduced**, the Adroit findings are properties of the driver, not of one machine, and the organised
  code is validated on GPUs. **If not** (for example under a different driver, MPS or NVLink), that difference
  is itself a result and must be understood before going cross-node.
* **Reuse.** `benchmarks/cuda_p2p/rq1_baseline.py`, `benchmarks/contention/run_sweep.py --only rq2,rq3`.

### A7. GPU-direct versus host-staged
* **Hypothesis.** Host staging adds a copy-engine stage that is itself shared per CUDA context.
* **Hardware.** Two nodes, GPUDirect available (A4).
* **Baseline.** GPUDirect transfer of the same size.
* **Metrics.** Throughput, latency, and the slowdown each suffers from one local copy-engine competitor.
* **If staging is much more sensitive to local competitors**, the Adroit SGLang result is explained in part and
  fallback paths become a first-class concern. **If not**, look elsewhere for that mechanism.

---

## Phase B — Cross-node communication isolation

**Adjustments made on Della (2026-11-24, after Phase A; user guidance).** (1) Two transports are kept as experimental
baselines throughout: NCCL's default on these nodes (host-staged, `GDR 0`, 5.5 GB/s) and GPUDirect forced
(`NCCL_NET_GDR_LEVEL=SYS`, `GDRDMA`, 10.7 GB/s), to ask whether the *mechanism* changes isolation independently of
bandwidth (sweep blocks `b1h`, `b4h` mirror `b1`, `b4`). (2) Every block has a measured **paced fair-share** reference
(victim alone, software-paced to 1/N of the calibrated rate of the same transport) and an uncontended reference;
results are reported against both. (3) Sustained and bursty competitors are compared at equal average offered load
(50 % duty at 50 ms, 250 ms and 1 s periods, plus a smooth paced 50 % competitor), because equal average bandwidth
does not imply bounded latency interference. (4) For every experiment the GPU-to-NIC topology, GPUDirect
configuration, transport log line and NIC port counters (bytes on the wire) are recorded, so that the path is verified
independently of the throughput achieved (also for Mooncake in Phase D). (5) Negative results are kept and reported.


All Phase B experiments need a **cross-node tenant harness** (status B1): sender and receiver process pairs on
two nodes, with the arrival schedule, logging format and analysis of `benchmarks/common/tenants.py`. The existing
harness is single-node. Build it first, and validate it by reproducing A3/A4 numbers with one tenant.

### B1. One competing tenant across nodes (repeat of RQ2)
* **Hypothesis.** A competing tenant's bulk transfers slow a victim's transfer by more than the fair share
  because RDMA NICs process work requests greedily (Justitia's observation without mediation).
* **Hardware.** Two nodes.
* **Baseline.** The victim alone; and the fair share (2x).
* **Metrics.** Victim FCT distribution (median, p99, max) for 64 MB–4 GB; background throughput.
* **If slowdown ≈ 2x and size-independent**, the NIC shares fairly at this granularity and the communication
  term is bounded and predictable, as on the Adroit copy path. **If ≫ 2x or growing with background transfer
  size**, there is head-of-line blocking on the NIC and the communication term can dominate delta: the project's
  strongest possible evidence.

### B2. Do multiple queue pairs change tenant shares? (repeat of RQ3)
* **Hypothesis.** A tenant that opens k queue pairs obtains more than half of the bandwidth.
* **Hardware.** Two nodes.
* **Baseline.** Both tenants with one queue pair.
* **Metrics.** Share of delivered bytes and victim FCT for k = 1, 2, 4, 8, 16.
* **If the share falls as 1/(k+1)**, the NIC arbitrates per queue pair and tenant fairness requires mediation
  (the queue pair plays the role the CUDA context played on Adroit). **If the share stays at 1/2**, the NIC or
  fabric already enforces something coarser; find out what.
* **Prior evidence.** A Mooncake RFC reports per-flow rates of 194, 193, 97, 49, 24 Gb/s for 1, 2, 4, 8, 16 queue
  pairs on one bonded port (`ib_write_bw`, 64 KB messages), i.e. an equal split per queue pair, and Justitia
  reports the same tendency without mediation ([related_work/papers/tent.md](related_work/papers/tent.md),
  [justitia.md](related_work/papers/justitia.md)). Expect to confirm this; the new information is its effect on
  KV-sized, GPU-memory transfers and on a victim's latency relative to its fair share.

### B3. Small-transfer latency under large competing transfers
* **Hypothesis.** Small transfers (a short prompt's KV) suffer disproportionately, as the 16 MB case hinted on
  Adroit (2.4x p99 under one competitor).
* **Hardware.** Two nodes.
* **Baseline.** Small transfer alone.
* **Metrics.** FCT distribution for 1–64 MB under continuous 1–8 GB background transfers.
* **If tails grow**, short requests are the most exposed tenants. **If not**, exposure scales with size only.

### B4. Shared transfer-engine blocking with real engines
*(TENT slices at 64 KB by default and offers priority classes; the question for B4 is what happens between two
tenants in the same class, with the classic engine and with TENT.)*
* **Hypothesis.** A real engine serving two tenants serves a small transfer after a large one already in
  flight, as the synthetic engine did (102x on Adroit).
* **Hardware.** Two nodes; Mooncake and NIXL (and TENT if obtainable).
* **Baseline.** Each tenant's transfer alone through the same engine.
* **Metrics.** Small-transfer FCT from arrival, for engine defaults and for each queueing/slicing option.
* **If blocking appears**, the engine is where mediation must live, and its slice size is the first knob.
  **If the engine already slices** (TENT does), measure what slicing leaves unsolved: is it tenant-aware, and
  does it bound latency relative to a fair share?

### B5. Chunk-size sweep
* **Hypothesis.** A chunk of a few milliseconds of path time recovers most of the latency for about 1 % of
  throughput, so the knee moves to larger chunks on faster links.
* **Hardware.** Two nodes.
* **Baseline.** Unchunked bulk transfer.
* **Metrics.** Victim FCT and background throughput for chunks of 4 MB–1 GB.
* **If the knee scales with bandwidth**, a rule ("chunk ≈ 3 ms of link time") generalises. **If not**, per-message
  costs of the transport dominate and must be characterised.

### B6. Directional contention
* **Hypothesis.** The two directions of a link are nearly independent (10 % coupling on Adroit).
* **Hardware.** Two nodes.
* **Baseline.** Same-direction competitor.
* **Metrics.** Victim FCT with reverse, same-direction and bidirectional background.
* **If independent**, decode-to-prefill traffic can be ignored. **If coupled**, a decode node's outgoing traffic
  matters to its incoming KV.

### B7. Communication–compute interference
* **Hypothesis.** Incoming KV traffic slows memory-bound decode work, and the effect grows with link speed.
* **Hardware.** Two nodes with GPUDirect; an NVLink pair if available.
* **Baseline.** The kernel alone.
* **Metrics.** Kernel time for the compute-bound, copy and decode-like kernels under incoming traffic at the
  rates Della reaches; ideally a real decode step.
* **If the slowdown is large**, communication and decode delays are not additive and the delay model needs a
  coupling term. **If it stays in single digits**, the additive model stands.

### B8. Default communication versus explicit tenant-level fair sharing
* **Hypothesis.** A simple per-tenant rate limiter or token scheme (Justitia-style) restores each tenant to its
  fair share regardless of process or queue-pair count.
* **Hardware.** Two nodes.
* **Baseline.** Default behaviour from B1–B2; and a measured isolated fair-share run (each tenant limited to
  1/N of the link, alone).
* **Metrics.** Victim FCT against the measured fair-share baseline; aggregate throughput lost.
* **If fair sharing is cheap**, the mechanism side of the project is plausible. **If it costs much throughput or
  cannot bound latency**, identify why before designing anything more elaborate.

---

## Phase C — Topology and incast (three or more nodes)

### C1. Several prefill senders to one decode node
* **Hypothesis.** Fan-in overloads the receiver and delays every tenant's transfer more than pairwise sharing
  predicts.
* **Hardware.** Three or more nodes, if the allocation allows.
* **Baseline.** One sender.
* **Metrics.** Per-sender FCT and throughput vs fan-in (1, 2, 4…); receiver-side and sender-side NIC counters;
  fabric counters where readable.
* **If per-tenant delay grows super-linearly**, receiver-side contention needs its own treatment.
  **If it follows fair sharing**, pairwise results generalise.

### C2. Locate the bottleneck: sender, receiver or fabric
* **Hypothesis.** For KV transfers the bottleneck is at the end hosts, not the fabric (Justitia's finding for its
  workloads).
* **Hardware.** As C1.
* **Baseline.** Each configuration alone.
* **Metrics.** The same load arranged as one-to-many, many-to-one and disjoint pairs; counters at each point.
* **If end-host**, mediation at the transfer engine suffices. **If fabric**, end-host mediation cannot fix it
  and the scope of the project changes.

### C3. Interference versus load and fan-in
* **Hypothesis.** Delay is a function of the number of competing tenants and their duty cycle.
* **Metrics.** Victim delay over a grid of fan-in and offered load.
* **Use.** Produces the model a delta budget for communication would need.

---

## Phase D — Actual disaggregated inference

### D1. SGLang with prefill and decode on separate machines
* **Hypothesis.** The stack runs across nodes on the transport verified in A5.
* **Hardware.** Two nodes.
* **Baseline.** The single-node Adroit run (host-staged TCP fallback).
* **Metrics.** The data path actually used (A5); TTFT and ITL vs prompt length.
* **Reuse.** `serving/sglang/` (the scripts assume one host: addresses, ports and GPU visibility must be
  generalised); `rq10_ucx_check.sh` logic.

### D2. Request and token timestamps; split prefill, communication and decode
* **Hypothesis.** The first-token penalty under contention is located in the transfer stage.
* **Metrics.** Per-request timestamps for prefill start/end, transfer start/end, decode start, each token.
* **If the penalty is in the transfer**, the Adroit SGLang finding is confirmed as a communication effect.
  **If it is elsewhere** (scheduler polling, staging, the router), the unexplained Adroit result has a different
  cause and the hypothesis must be narrowed. A profiler trace of the Adroit configuration (status B9) answers
  the same question for the fallback path.

### D3. Isolated fair-share baseline
* **Hypothesis.** A baseline in which each of N tenants has 1/N of GPU compute, KV-cache capacity and transfer
  path can be constructed and measured.
* **Metrics.** Per-token times `T_k^ISO` for the well-behaved tenant.
* **Note.** This is the piece without which no fairness claim is possible. Decide and document how the path's
  fair share is realised (rate limit, dedicated queue pairs, or separate runs). FairInference itself does not
  measure `T^ISO`: it estimates it with a simulator that gives each user 1/N of GPU memory and compute, driven by
  an affine latency model fitted for one model and GPU (Secs. 5.4–5.6, [note](related_work/papers/fairinference.md)).
  A communication term needs the analogous model of transfer time at a fair share, and a decision on whether the
  baseline is measured or modelled.

### D4. Per-token delta-fairness violations
* **Hypothesis.** With FairInference-style GPU scheduling but unmanaged transfers, a well-behaved tenant's first
  token exceeds `T_0^ISO + delta` under other tenants' KV traffic for realistic delta.
* **Baseline.** D3.
* **Metrics.** Distribution of `T_k^MT − T_k^ISO` per token; fraction above delta for several delta; which
  resource the excess comes from.
* **If violations are frequent and communication-caused**, the project has its core result. **If they are rare
  or small**, communication is second-order for token-latency fairness at these scales — also a result, and the
  project should say so.

### D5. Compare with Adroit
* Relate cross-node results to the single-node laws (per-context sharing, engine blocking, transport effects) and
  state which survive.

---

## Phase E — A possible solution (only if Phase D shows meaningful violations)

### E1. Tenant-aware transfer scheduling
* **Hypothesis.** Scheduling transfer chunks by tenant, not by arrival or by process, bounds each tenant's
  transfer delay relative to its fair share.
* **Baseline.** The engine's default.
* **Design space.** Per-tenant fair sharing; earliest deadline first; least slack first, with deadlines derived
  from each request's token deadline; bounded chunks so preemption latency is bounded.
* **Metrics.** Violation rate and magnitude against D3; aggregate throughput; behaviour under overload.

### E2. Policy comparison
* Default vs fair sharing vs earliest deadline first vs least slack first, with and without chunking, on the
  D4 workload.
* **If a simple policy removes violations at small throughput cost**, that is the system contribution.
  **If no policy does**, characterise the infeasible region.

### E3. Feasibility conditions
* Determine when a guarantee that includes communication is attainable at all (link capacity relative to
  aggregate KV demand, number of tenants, context lengths), in the spirit of FairInference's own feasibility
  theorems.

**Novelty boundary.** Chunking, pacing, priorities, deadline-aware transport and sender-side mediation of
kernel-bypass traffic exist (Justitia, PDQ, pFabric, D3, TENT). TENT already documents priority classes with
separate queue-pair pools, deadline tags, earliest-deadline-first admission and slack promotion (all opt-in),
and is available in SGLang since 13 Nov 2026; its classes are not tenants and its deadlines are not
isolation-relative. Therefore: (1) every Phase E comparison must include TENT's own QoS configurations as
baselines, not only the classic engine; (2) what Phase E can add is the tenant key, deadlines derived from
per-token fair-share deadlines, and composition with the GPU-side scheduler; (3) Nuska, "Stage-Aware Communication
Scheduling for Disaggregated LLM Serving" (arXiv 2603.17456v2, read in full 2026-11-24,
[note](related_work/papers/nuska_stage_aware_scheduling.md)) already provides least-laxity-first scheduling of
prefill-to-decode flows with deadline propagation, layer-granular promotion and overload pruning against an
absolute TTFT SLO; the least-slack-first and earliest-deadline-first options of E1–E2 are therefore **diagnostic
baselines, not contributions**, and Phase E must report whether such SLO-maximising policies (which defer
slack-rich tenants by design) bound a well-behaved tenant's delay relative to its fair share. See
[related_work/POSITIONING.md](related_work/POSITIONING.md) before claiming anything.

---

## Future validation target: RoCE

All of Phase B and C on RoCEv2 with PFC/ECN counters, on a testbed that provides it. Justitia reports larger
anomalies on RoCE than on InfiniBand, so results may differ in magnitude.

---

## First steps on Della (exact commands)

```bash
# 0. on the login node
# (the repository is private: the Della account needs an SSH key registered with GitHub, as was done on Adroit)
git clone git@github.com:sairajv/cos597.git delta-network-fairness && cd delta-network-fairness
git checkout -b della                                   # the tag adroit-baseline-v1 marks the frozen baseline
python -m venv <scratch>/venvs/dnf-analysis && <scratch>/venvs/dnf-analysis/bin/pip install numpy==2.0.2 pandas==2.3.3 matplotlib==3.9.4
DNF_PYTHON=<scratch>/venvs/dnf-analysis/bin/python scripts/check_repo.sh      # must end with CHECK PASSED

# 1. read the cluster's own documentation and limits before requesting anything (partitions, GPU types, time limits)
#    then obtain a GPU allocation the way the cluster prescribes

# 2. inside the allocation, on each node: record the topology BEFORE any measurement
scripts/discover_topology.sh environment/della/$(hostname -s)

# 3. build the benchmark environment (see environment/README.md), then
cp configs/sites/della.env.example configs/sites/della.env && $EDITOR configs/sites/della.env && source configs/sites/della.env
mkdir -p results/della/{raw_results,processed_results,logs}
$DNF_PYTHON benchmarks/common/tenants.py --config configs/smoke_cfg.json --out results/della/raw_results/smoke   # two-tenant smoke test
$DNF_PYTHON benchmarks/cuda_p2p/rq1_baseline.py --rounds 40 | tee results/della/logs/rq1_baseline.log
```

Then Phase A in order. Recommended first three experiments and why: see the end of
[AGENTS.md](AGENTS.md).
