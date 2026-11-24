# Does token-latency fairness survive the communication path in disaggregated LLM inference?
**Research memo — overnight evidence package, 2026-10-31/11-01, two A100 80GB PCIe (adroit-h11g1).**
All numbers are from the final pooled analysis (processed_results/*.csv); figures in plots/; every raw trial in raw_results/.

## Research question
FairInference (arXiv:2609.18112) guarantees δ-token fairness, T_k^MT ≤ T_k^ISO + δ, for a well-behaved tenant by
bounding two GPU-side delay sources — compute/batching (δ_prefill, δ_decode) and KV-cache admission (δ_cache) — on a
single GPU. Under prefill/decode disaggregation every first token additionally traverses a KV-cache transfer path that
is shared by all tenants' transfers and is controlled by neither mechanism. We ask whether that path can add a delay
Δ_comm that is (i) non-trivial relative to plausible δ budgets, (ii) caused by *other* tenants' traffic rather than the
tenant's own transfer size, and (iii) not removed by what the hardware/driver does on its own — i.e. whether the
guarantee needs a third, communication-side term and mechanism.

## Existing evidence (see related_work/README.md and evidence_ledger.csv, 68 claims)
* **FairInference** defines isolation over "GPU memory capacity, bandwidth, and compute" (Sec. 3), splits δ additively
  into δ_cache + δ_prefill (first token) and δ_decode (later tokens) (Sec. 5.3.1), and evaluates on one A100 with
  Llama-3 8B (Sec. 7). Composition and multi-GPU are explicitly future work (Secs. 3, 9). No communication term exists.
* **Justitia** (NSDI'22) shows, *without* its mechanism, that one bandwidth-hungry RDMA flow inflates a small flow's
  99th-percentile latency 2.23× (IB) to 4× (RoCEv2) and that 16 bulk flows inflate it 139× while the bulk flows are
  unaffected (Sec. 3.1, Figs. 3–4); a sender with more QPs gets proportionally more bandwidth (App. E.2); it attributes
  this to greedy WQE processing at the end-host RNIC, not the fabric (Sec. 3.3). *With* Justitia, equal shares are
  restored independent of message size and QP count (Fig. 13) using chunking (5 KB–1 MB) plus pacing, the explicit
  "isolation–utilisation" trade-off (Sec. 4.4, App. D Fig. 38).
* **FairBatching** schedules the GPU batch by SLO slack (token deadlines relative to arrival, not to isolation), is
  P/D-colocated by design and names KV-transfer overhead as the reason (Secs. 3.1, 6.2).
* **Splitwise / DistServe / KVDirect / P/D-Serve / NetKV** optimise transfer *speed, placement or goodput*: uncontended
  KV transfer is <7 % of prompt time (Splitwise Fig. 14), <0.1 % of latency over NVLink (DistServe 6.3); naive transfers
  can run at 13 % efficiency (KVDirect Sec. 3) and "vary dramatically, even leading to hundreds of milliseconds" under
  multi-hop conflicts (P/D-Serve 2.2.3). None measures per-tenant isolation of the transfer path.
* **SGLang (main @ fc32cbff, 2026-10-31)**: Mooncake and NIXL backends, same-node 1P1D is the documented first example;
  KV is sent per *prefill chunk* as one all-layer batched transfer through a small number of shared transfer queues;
  layerwise transfer is **not** merged (PR #19931 closed; #23515/#34905/#38309 open). Open PR #47025 (TENT backend)
  reports foreground KV-transfer P99 of 22.8 ms under a busy NIC vs 0.84 ms with separate foreground/background QP pools
  — the community already observes the interference we hypothesise, on RoCE.

## Hardware (environment/TOPOLOGY.md)
GPU0 (61:00.0, socket 0) ↔ PCIe Gen4 x16 ↔ root complex ↔ **UPI** ↔ root complex ↔ PCIe Gen4 x16 ↔ GPU1 (CA:00.0, socket 1).
`nvidia-smi topo -m` = SYS; **no NVLink between the allocated pair** (each GPU's NVLink bridge goes to another user's
GPU). CUDA P2P enabled, 3 copy engines per GPU. Measured 22.65 GB/s per direction, 41.0 GB/s bidirectional aggregate,
4 KB latency 16–24 µs (RQ1, nvbandwidth agrees). One ConnectX-6 100 Gb/s IB NIC; GPUDirect RDMA works through dma-buf
(NCCL logs `NET/IB/0/GDRDMA`) although no nvidia_peermem module is loaded.
The other two A100s on the node belong to another job and share the root complexes/UPI: an uncontrolled background,
mitigated by re-measuring every baseline in every block — baselines moved ≤0.2 % over the night (drift_baselines.csv).
Same-node copies are **not** RDMA QPs; phase 2 adds NCCL over SM kernels, host SHM and IB loopback (real QPs with
GPUDirect, one port, no switch) for comparison.

## Results
Every number below is the pooled median unless stated; n = foreground trials; "alone" = same transfer with nothing else
running. Path = cudaMemcpyPeerAsync unless stated. Tenants = separate processes/CUDA contexts.

### RQ1 — Baseline path (Fig. 1)
Hypothesis: constant overhead + asymptotic bandwidth. Experiment: 10 sizes (4 KB–8 GB) × 2 directions × push/pull, 40
shuffled rounds. Result: fixed cost 16–24 µs; 1 MB already at 15–17 GB/s; ≥64 MB at 22.5–22.67 GB/s; p99/median ≤ 1.01
at ≥16 MB; direction asymmetry 0.00 %; push = pull. Interpretation: the path is a stable, symmetric 22.65 GB/s pipe;
an 8 GB KV state (64K tokens of Llama-3-8B) costs 380 ms even uncontended. Confidence: high (1 600 trials, two tools).

### RQ2 — Background communication slows a latency-sensitive transfer (Fig. 2)
Hypothesis: a concurrent bulk transfer increases a small transfer's FCT. Result: under any saturating same-direction
background (1/4/8 GB flows, continuous, "together" or "20 ms before"), A's FCT is **2.00× alone** at every size
(64 MB 2.98→5.6 ms; 256 MB 11.85→23.9 ms; 1 GB 47.4→94.2 ms), p99 2.06–2.07×, and is **independent of the background
transfer size**: an 8 GB background does not block a 64 MB transfer for 380 ms — the two contexts' copies are
interleaved at fine granularity and each gets half the path. Intermediate background duty (25 %, 50 %) gives a bimodal
FCT distribution: unaffected or 2× (Fig. 2b). Interpretation: the Justitia-style *anomaly* exists here only in its mild
form (2×, like Justitia's 2.23× on IB for one bulk flow); there is **no head-of-line blocking** and the bulk flow loses
only 3–6 %. Δ_comm equals A's own uncontended time: 2.6 ms at 64 MB, 12 ms at 256 MB, 47 ms at 1 GB. Confidence: high
(36 conditions × 78 trials over 2 repeats; repeats agree to 0.1 ms).

### RQ3 — Concurrency changes the logical tenant share — but only *process* concurrency (Fig. 3)
Experiment: A = 1 stream of 256 MB flows; B = k ∈ {1,2,4,8} CUDA streams in one process, or k processes.
Result: streams — A's share stays 0.49–0.50 and A's per-flow FCT 23.7→24.5 ms (k = 1→8); processes — A's share is
**exactly 1/(k+1)** (0.50, 0.33, 0.20, 0.11) and A's FCT 23.7 → 35.5 → 59.2 → **106.6 ms** (9.0× alone) while total
throughput stays 22.5 GB/s. Interpretation: the hardware/driver arbitrates copy-engine work **per CUDA context**, round
robin; a tenant that exposes more *contexts* (worker processes, TP ranks, replicas) takes proportionally more of the
path, exactly the QP-count effect Justitia reports (App. E.2) with contexts in the role of QPs. "Fair" sharing emerges
naturally only per context, not per tenant. Confidence: high (clean 1/(k+1) law; concurrency unit = CUDA streams /
processes, **not** RDMA QPs).

### RQ4 — Bulk vs chunked background; what granularity buys the latency (Fig. 4)
Experiment: B = 8 GB flows, chunk ∈ {bulk, 1 GB, 256 MB, 64 MB, 16 MB} with a stream sync per chunk; A arrives at random
times; policies FIFO (no coordination) and *yield* (B defers its next chunk while A is in flight).
Result: FIFO chunking barely helps (A = 256 MB: 24.0 → 23.3 → 20.5 ms at 16 MB) because the hardware already
interleaves; with *yield*, A returns to its uncontended latency as chunks shrink: 24.0 (bulk) → 18.0 (256 MB) →
**13.3 ms at 64 MB** (alone 11.85) → 12.3 ms at 16 MB, while B's throughput cost is 1 % (64 MB) to 3 % (16 MB) alone and
B's flow time rises 3–6 % with A present. Interpretation: across contexts the *mechanism* that matters is software
priority at a chunk boundary, not chunking per se; **64 MB (≈3 ms of path time) captures ~90 % of the achievable latency
benefit for ~1 % throughput**, 16 MB ~97 % for ~3 %. Confidence: high (2 repeats agree to 0.1 ms).

### RQ4b — The realistic case: one transfer engine (one process/context) serving both tenants (Fig. 4b)
Real P/D stacks move every tenant's KV through one transfer-engine process per GPU, so the relevant queue is *inside one
CUDA context*. Experiment: one process, B = one 8 GB copy, A arrives at a random point of B; 20 trials per point.
Result: **head-of-line blocking is total within a context**: A = 64 MB queued on the same stream takes 304 ms median /
362 ms max (alone 2.98 ms, **102×**); on a *separate* CUDA stream of the same context still 259 ms (87×); A = 256 MB:
313 ms (26×) / 268 ms (23×). Chunking B restores latency at chunk granularity: with 1 GB chunks A waits ≤1 chunk
(25–34 ms median, 48–57 max); 256 MB → 9.7 / 18.6 ms; **64 MB → 4.3 / 13.2 ms (1.4× / 1.1×)**; 16 MB → 3.3 / 12.1 ms;
4 MB → 3.0 / 11.9 ms, at B throughput cost 0.6 % (1 GB) … 1 % (64 MB) … 2–5 % (16 MB) … 7–9 % (4 MB) (rq4b_queue_summary.csv).
FIFO-at-chunk-boundary and explicit priority are within 1–5 ms of each other (the chunk in flight dominates).
Interpretation: the hardware's per-context fairness (RQ2/RQ3) is invisible to tenants that share a transfer engine;
there, a bulk KV transfer blocks an urgent one for its full duration — Justitia's HOL-blocking anomaly (Sec. 2.2)
reproduced on the GPU copy path — and **chunk size is the whole design knob**: 64 MB chunks (≈3 ms) give 90–97 % of
the achievable latency for ~1 % throughput; 16 MB (≈0.7 ms) ≈ 98 % for 2–5 %. SGLang's current engine sends one
all-layer batch per *prefill chunk* (8192 tokens ≈ 1 GiB of KV for Llama-3-8B), i.e. it sits at the ~1 GB point of this
curve. Confidence: high (clean, monotone, reproducible; synthetic engine).

### Extra copy-engine checks (extra_summary.csv)
Directly measured 4 GB foreground (32K tokens of Llama-3-8B): 1 competitor 2.00× (Δ 189 ms), 4 processes 4.99×
(**Δ 756 ms**, > 500 ms in 100 % of trials). 16 MB foreground: 1 competitor 1.70× median / 2.40× p99 (Δ_p99 1.05 ms),
16 flows 3.7× / 6.4× — at sub-ms transfers the per-context time-slice quantum shows up as tail, not shift.
Push vs pull (which GPU's copy engine executes) changes nothing (2.01–2.03×). A **high-priority CUDA stream buys
nothing** across processes (2.03×): hardware priority does not reach the copy path, only software yield does.

### RQ5 — Bulk-after-prefill vs layerwise transfer (Fig. 8)
Synthetic 32-layer prefill on GPU0 (GEMM stages), KV pushed to GPU1 per layer (layerwise) or after the last layer (bulk);
three regimes: 8B@32K-like (4 GiB, ~95 ms/layer), 8B@4K-like (512 MiB, ~9 ms/layer), stress (4 GiB, ~4.6 ms/layer).
Result: completion 3248→3078 ms (−5.2 %), 324→300 ms (−7.4 %), 336→194 ms (−42 %); compute slowed by overlap ≤0.4 %.
Interference to a foreground tenant (256 MB every 100 ms): bulk hits 5 % / 15 % / 31 % of arrivals, each at the full
2× (p99 2.04–2.07×); layerwise hits 12 % / 5 % / 47 % with p99 **1.50× / 1.13× / 2.02×**. Interpretation: layerwise
hides the sender's exposed transfer almost completely and, when prefill is compute-dominated, makes the interference
*milder but more frequent* (128 MiB layer chunks ≈ 6 ms are shorter than the victim's transfer); when transfer time
rivals compute, layerwise turns one bulk flow into a near-continuous flow and *more* foreground arrivals take the full
2× hit (sum of Δ per prefill 32 ms vs 25 ms). Confidence: medium-high (synthetic prefill; real attention/compute mix
differs).

### RQ6 — Communication vs GPU compute (Fig. 5)
Result on GPU1 (KV destination) under 22.6 GB/s incoming traffic: GEMM 8192³ **+0.3 %**, 2 GiB device copy +1.6 %,
decode-like 16 GiB GEMV **+6.0 %** (+8.2 % bidirectional, +1.8 % when traffic leaves the GPU). Reverse: a 256 MB
transfer into a GPU that runs GEMV back-to-back is 4.4 % slower; under GEMM its p99 rises 24 % (occasional 14.7 ms).
Interpretation: the hypothesis (memory-bound decode is hurt more than compute-bound prefill) is **directionally
supported but small on PCIe**: 22 GB/s of DMA writes cost a decode-like kernel 6 %, more than their 1.4 % share of HBM
bandwidth. The "GPU delay + network delay" model is perturbed at the few-percent level here; on NVLink/RDMA at
10–20× the bandwidth this term could be first-order and must be re-measured. Confidence: medium (one kernel per class).

### RQ7 — Directional contention
A (0→1) under B: same direction 2.02×, **reverse direction 1.10×**, both 2.22× (256 MB); 1 GB: 1.99× / 1.10× / 2.20×.
Interpretation: the two directions are largely independent resources with ~10 % coupling (nvbandwidth: 20.5 vs 22.65
GB/s per direction when bidirectional). A decode→prefill reverse flow is nearly free; prefill→decode flows contend.

### RQ8 — KV-equivalent context lengths (Fig. 6; rq8_kv_mapping.csv)
KV/token = 2·L·H_kv·d·2 B: Llama-3-8B 128 KiB, Llama-3-70B 320 KiB (verified against HF configs). 64 MB ≙ 512 (8B) /
205 (70B) tokens; 256 MB ≙ 2K / 0.8K; 1 GB ≙ 8K / 3.3K; 4 GB ≙ 32K / 13K; 8 GB ≙ 64K / 26K. Thus "32K context, Llama-3-8B"
= 4 GiB = 190 ms uncontended on this path, Δ_comm = +190 ms under one competing context, +760 ms under four.

### RQ9 — Communication budget exceedance (Fig. 7)
P(Δ_comm > δ) over all measured conditions: with **one** competing context Δ never exceeds 50 ms for transfers ≤1 GB
(≤8K tokens of 8B); with 8 competing contexts a 256 MB transfer exceeds 50 ms in 100 % of trials (Δ = 95 ms); with
4 competing processes a 1 GB transfer exceeds 100 ms in 100 % of trials (Δ = 188 ms) but never 250 ms. Directly
directly measured 4 GB foreground: Δ = 189 ms (1 competitor, 100 % > 100 ms, 0 % > 250 ms) and 756 ms (4 competing
processes, 100 % > 500 ms). Because Δ ≈ T_alone × (number of competing contexts in the same
direction), the exceedance boundary is a line in (context length × competing contexts): δ = 100 ms is crossed at
~8K tokens with 1 competitor, ~2K tokens with 4, ~1K tokens with 8 (Llama-3-8B).

### Phase 2 — The same experiment over NCCL: SM-kernel P2P, host shared memory, InfiniBand loopback (real RDMA QPs, GPUDirect)
One repeat, 30 arrivals per condition, each tenant its own 2-rank NCCL communicator in separate processes
(phase2_nccl_summary.csv; transport confirmed from NCCL logs: `P2P/CUMEM`, `SHM/direct/direct`, `NET/IB/0/GDRDMA`).
Alone, all three move 256 MB in 12.2–13.5 ms (20–22 GB/s; the IB "loopback" never touches the wire, the NIC's own
PCIe link bounds it). Under **one** competing NCCL tenant, a 256 MB transfer slows **9.6× / 13.1× / 10.5× at the
median and 26× / 24× / 21× at p99** (P2P / SHM / IB), with maxima of 0.3–0.6 s; a 1 GB transfer 4.5–6.0× median and
12–24× p99 (up to 1.2 s). **Reverse-direction** background hurts just as much (10–14× median) — so this is not the link:
NCCL send/recv are *kernels* that spin on both GPUs, and kernels from different contexts are time-sliced by the GPU;
a kernel whose peer is descheduled burns its slice. With four competing tenants the first arrival took 1.45 s on P2P
and SHM (28/29 later arrivals were issued late) and the IB path gave 639 ms median / 1.06 s p99 (47× / 79×).
Interpretation: **the transport implementation, not the physical path, decides the order of magnitude of
cross-tenant interference**: copy-engine transfers (cudaMemcpy, Mooncake/NIXL cuda_ipc) see a clean per-context 2×;
SM-kernel transfers (NCCL-based KV connectors, custom copy kernels) from separate processes see 10–50× with heavy
tails and cannot be protected by chunking alone. On the IB path these are real queue pairs with GPUDirect RDMA on a
ConnectX-6, but one port in loopback, no switch, one repeat — the magnitude must be re-measured cross-node.
Confidence: medium (large, consistent effect across three transports; single repeat; mechanism inferred from the
reverse-direction result, not isolated with a profiler).

### RQ10 — Real SGLang prefill/decode disaggregation on the same path (fig_rq10_sglang_pd, rq10_summary.csv)
Setup: SGLang 0.5.23, Qwen2.5-0.5B-Instruct (12 KiB of KV per token), prefill on GPU0, decode on GPU1, NIXL/UCX
transfer backend (UCX_TLS = cuda_copy, cuda_ipc, tcp, sm, self), sglang-router in P/D mode. **Exact path actually
used (processed_results/rq10_ucx_check.txt, UCX_PROTO_INFO): UCX selected "software emulation over tcp/ib0" for every
write into the decode GPU — i.e. GPU0 → host staging (cuda_copy) → TCP over the IP-over-InfiniBand interface (kernel
loopback) → host → GPU1; cuda_ipc was permitted but never chosen** (UCX warned "accelerated IB support was not found").
So RQ10 measures NIXL/UCX's host-staged fallback on this node, not the copy-engine P2P path of RQ1–RQ9; the staging
copies still use GPU0's copy engine, which is where the competing context bites. Forcing cuda_ipc by removing tcp from UCX_TLS breaks NIXL endpoint creation ("no peer failure handler"),
so no measurement on a true cuda_ipc path exists here (rq10_ucx_check.txt)., Triton attention, streaming client on the node, 6 measured requests per
prompt length (512–30 000 tokens), max_tokens = 32. Competing traffic = the RQ2/RQ3 copy-engine tenants in separate
processes (the stack's own processes are the only other GPU users; a per-condition `gpu-apps-before` line proves it).
Result (ms, TTFT median; ΔTTFT vs the clean baseline of the same run):
| prompt tokens | alone | +1 competing context (run 1 / run 2) | +4 competing processes | KV-bytes prediction (k = 1 / 4) |
|---|---|---|---|---|
| 512 | 18.5 | 38.3 / 30.0 (Δ +20 / +11) | 122.6 (Δ +104) | 0.3 / 1.1 |
| 2 048 | 20.5 | 66.7 / 51.0 (Δ +46 / +30) | 164.0 (Δ +143) | 1.1 / 4.4 |
| 8 192 | 34.9 | 128.3 / 88.1 (Δ +93 / +53) | 317.6 (Δ +282) | 4.5 / 17.8 |
| 30 000 | 106.6 | 203.8 / 163.6 (Δ +97 / +57) | 442.8 (Δ +336) | 16.3 / 65.1 |
Inter-token latency is unchanged (1.6–6.5 ms, ±0.1) — decode on GPU1 is not affected; the whole penalty lands on
TTFT. **The real system's first-token penalty is 3–40× larger than the KV-byte share predicts.** Ablation (same stack):
a process merely holding CUDA contexts on both GPUs: Δ ≈ −0.5 ms; a CPU-spinning process: Δ ≈ 0; the same 4 GB flows in
the **reverse** direction: Δ +1 ms; pulled by GPU1's copy engine instead of pushed: same as pushed (+10/32/54/52);
background in 64 MB chunks (sync per chunk, no yield): +7/22/42/56. Page size 64 instead of 1 (64× fewer, larger KV
pages): uncontended TTFT improves (18.5 → 12.6 ms at 512 tokens) but the contended penalty does **not** shrink
(+26/52/78/68 with 1 competitor; +129/241/332/368 with 4) — so the excess is not caused by per-token descriptor
granularity. Interpretation: in a real P/D stack, same-direction DMA from another process inflates TTFT by tens to
hundreds of milliseconds through a **mechanism beyond bandwidth share that we did not isolate** (candidates, given the
host-staged path: the D2H staging copies on GPU0's copy engine, which the competing context halves and which are issued
as many small operations that each pay the per-context time-slice we measured for sub-ms transfers (16 MB: 2.4× p99);
the TCP software-emulation path's own per-fragment copies; the decode-side transfer polling loop). It is *directional* and *traffic-caused*, i.e. a communication-path effect, but its size cannot be read off
link bandwidth. Negative result kept: comp4/nocomp2 of the first run were contaminated by leftover background processes
(ANOMALIES.md); the clean rerun (`abl_comp4b`) is what the table shows. Confidence: medium (clean ablation, two runs
agree within 2×; mechanism unmeasured; 0.5B model, tiny KV).

## Strongest evidence FOR the project
1. Δ_comm is real, deterministic and **set by other tenants**: one competing context doubles any transfer's latency;
   k competing contexts multiply it by k+1 (RQ2, RQ3) — a term FairInference's δ decomposition does not contain.
2. The effect **scales with context length**: 1 GB (8K tokens of 8B) already carries 47 ms with one competitor and
   188 ms with four; 32K-context transfers carry 190 ms per competitor (RQ8/RQ9) — comparable to FairInference's own
   δ ∈ {0, 1, 5} s only at the top, but larger than typical TTFT SLO slack.
3. Hardware fairness is **per context, not per tenant** (RQ3): a tenant with more worker processes takes a larger share,
   so a FairInference-style scheduler that is unaware of the path cannot bound a well-behaved tenant's first-token delay.
4. A cheap software mechanism works: chunk-boundary priority at 64 MB granularity returns a victim transfer to within
   10 % of isolation for ~1 % background throughput (RQ4) — the analogue of Justitia's chunking, with a known Pareto.
5. Inside one transfer engine — the realistic deployment — a bulk KV transfer blocks a small one for its full duration
   (100×, RQ4b), and in a real SGLang 1P1D stack another process's traffic inflates TTFT by 3–40× more than bandwidth
   sharing predicts (RQ10): the term is both larger and less predictable than a link model suggests.

## Strongest evidence AGAINST the project
1. On this path there is **no head-of-line blocking**: the worst case with one competitor is a clean 2×, never a wait
   behind an 8 GB transfer (RQ2, Fig. 2). Justitia's 139× anomaly does not appear; the hardware already time-slices.
2. For sub-GB transfers (≤8K tokens of 8B) and ≤1 competitor, Δ_comm (<50 ms) is small against plausible δ budgets
   and against FairInference's evaluated δ values (RQ9) — "falsification B" holds in that regime.
3. Communication perturbs GPU compute by only 0.3–8 % here (RQ6): the "GPU delay + network delay" additive model is
   almost right on PCIe.
4. Reverse-direction traffic costs only 10 % (RQ7): a prefill→decode flow is not slowed by decode→prefill traffic.
5. Everything above is same-node, host-less copy-engine DMA with per-context arbitration by the NVIDIA driver — RDMA
   NICs arbitrate differently (greedy WQE processing, Justitia Sec. 2.2), so magnitudes do not transfer.

## What we learned that was unexpected
* The arbitration unit on the GPU copy path is the **CUDA context**, round-robin, with throughput conserved: a 1/(k+1)
  law holds to three decimals (RQ3). Streams inside a context do not change shares; processes do.
* An 8 GB copy does **not** block a 64 MB copy from another context (RQ2) — the opposite of the RNIC behaviour Justitia
  starts from — **but inside one context it blocks completely (102×, RQ4b)**: the arbitration that protects tenants in
  separate processes does nothing for tenants sharing one transfer engine, which is how real P/D stacks are built.
* Layerwise transfer can make cross-tenant interference **worse in frequency** while better in magnitude (RQ5).
* Incoming DMA costs a decode-like kernel 6 % — four times its bandwidth share — while outgoing DMA costs 2 % (RQ6).
* The transport implementation sets the order of magnitude: copy engines give 2× per competitor, NCCL/SM-kernel
  transports 10–50× with second-scale tails, including on real RDMA queue pairs (phase 2).
* A real P/D stack pays 3–40× more TTFT than its KV bytes explain when another process moves data in the same
  direction, and the obvious cause (per-token transfer descriptors) is not it (RQ10 page-size ablation).

## What cannot be learned from two A100s on one node
* **Cross-node InfiniBand / true RDMA QPs across a fabric**: whether greedy WQE processing produces the 2–139× latency
  anomalies Justitia measured on real KV transfers; whether per-QP vs per-tenant arbitration holds on the NIC under
  real wire bandwidth. Phase 2's IB-loopback runs use real QPs with GPUDirect, but one port, no wire, no switch, and
  their 10–50× result is dominated by GPU-side kernel time-slicing that a profiler must separate from NIC arbitration.
* **RoCE / PFC / ECN counters, fabric congestion, incast** from several prefill workers into one decode worker.
* **Multiple prefill/decode workers, TP sharding** of the KV transfer (NetKV-style multi-shard flows), real transfer
  engines' queueing (Mooncake batch, NIXL) under multi-tenant *request* load — RQ10 has one tenant's requests against
  synthetic background traffic, with a 0.5B model whose KV is 10× smaller per token than Llama-3-8B's.
* **NVLink / NVSwitch**: 10–20× higher bandwidth changes every Δ by that factor and may change the RQ6 compute coupling.
* The *end-to-end* FairInference comparison: no isolated FairInference baseline exists here, so "exceedance" never means
  "violation".

## Next three experiments (ranked by information gain)
1. **Two-node RDMA KV-transfer multi-tenancy with the real transfer engine (Mooncake/NIXL over ConnectX-6, GDR).**
   If a competing tenant's bulk KV flows inflate a victim's transfer p99 by ≫2× (Justitia-like HOL blocking) it means
   the communication term dominates δ at any context length and needs a mechanism (QP pools, pacing, chunk priority);
   if the NIC time-slices like the copy engine (≈2×, k+1 law) it means the term is bounded and predictable and a
   budget-accounting fix suffices.
2. **Per-tenant context accounting in a real P/D system**: give tenant B more worker processes/TP ranks than A and
   measure A's TTFT under FairInference-style GPU scheduling. If A's first-token delay grows with B's process count, the
   guarantee is broken by a resource outside the scheduler's model; if not, the serving stack's single transfer engine
   serialises everything and the problem moves to its software queue (RQ4b).
3. **Chunk-priority transport in SGLang (64 MB chunks, foreground/background intents, cf. PR #47025) under the RQ4
   workload**: if victim TTFT returns to within 10 % of isolation at <3 % throughput cost, the mechanism side of the
   project is validated end-to-end; if the gain vanishes behind prefill compute, communication is second-order for the
   model sizes where P/D is used.

## Project verdict
**PROMISING BUT NEEDS CROSS-NODE VALIDATION.**
Why not "strong": on the copy-engine path the interference is bounded and regular (exactly 2× per competing context, no
head-of-line blocking across processes, ≤10 % from reverse traffic), sub-GB transfers with one competitor stay under a
50 ms budget, and communication barely touches GPU compute — a careful δ accounting could absorb this term. Why not
"weak": three results say the term cannot be ignored: (1) hardware fairness is per *context*, so a tenant with more
worker processes takes a proportionally larger share and a victim's transfer latency grows as k+1 — unbounded by
anything FairInference controls; (2) inside one transfer engine, which is how P/D stacks are built, a bulk KV transfer
blocks a small one for its whole duration (100×) unless the engine chunks at ≈64 MB — a design knob that does not exist
in the GPU scheduler's model; (3) in a real SGLang 1P1D deployment the measured first-token penalty from another
process's traffic is 3–40× what bandwidth sharing predicts (tens to hundreds of ms), and on SM-kernel/NCCL transports
the penalty is 10–50× with heavy tails. All of this is one node, one PCIe path, loopback RDMA, one repeat for the NCCL
and SGLang parts. The decisive experiments are cross-node: whether an RDMA NIC arbitrates per QP like the copy engine
does per context (bounded, k+1) or greedily (Justitia's 139×), and whether a chunk-priority transport bounds the term.
