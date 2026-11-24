# Adroit campaign report

**Question.** Does token-latency fairness survive the communication path in prefill/decode-disaggregated LLM
inference?

**Campaign.** One evening, 31 Oct 2026 (19:47–22:18 EDT), SLURM job 3444078 on `adroit-h11g1`, two NVIDIA A100
80GB PCIe GPUs. 241 benchmark runs plus a real SGLang prefill/decode deployment. Git tag `adroit-baseline-v1`.

**Verdict.** *Promising, but needs cross-node validation.* The communication path shows tenant-visible
interference whose size depends on which unit the hardware and software arbitrate among. **No FairInference
violation was established**: all slowdowns here are relative to an uncontended transfer, and one competing
context costs exactly the fair share (§4). Read [LIMITATIONS.md](LIMITATIONS.md) with this report.

**How to read this report.** Every finding is split into

* **Measured** — numbers computed from saved raw data by the scripts linked beside them;
* **Proposed explanation** — our reasoning about the cause; *not* tested unless it says so;
* **Not established** — what the experiment does not show.

Each finding ends with a traceability table. All paths are relative to the repository root. The memo written
on the night of the campaign is preserved unedited in [adroit_original/SUMMARY.md](adroit_original/SUMMARY.md)
and [adroit_original/EVIDENCE.md](adroit_original/EVIDENCE.md); where this report differs from it, this report
is the corrected statement and the difference is listed in §7.

---

## 1. Setup

### 1.1 Hardware (record: [environment/adroit/](../environment/adroit/), summary: [TOPOLOGY.md](../environment/adroit/TOPOLOGY.md))

```
GPU0  A100 80GB PCIe, bus 61:00.0, NUMA node 0 (CPU socket 0)
  |  PCIe Gen4 x16
CPU socket 0 (Xeon Gold 6442Y) ===== UPI inter-socket link ===== CPU socket 1 (Xeon Gold 6442Y)
                                                                   |  PCIe Gen4 x16
GPU1  A100 80GB PCIe, bus CA:00.0, NUMA node 1 (CPU socket 1)
```

* `nvidia-smi topo -m` reports **SYS** between the two GPUs: PCIe plus the inter-socket link. **There is no
  NVLink between the allocated pair.** Each GPU has an NVLink bridge to a *different* GPU that belonged to
  another user's job (`nvidia-smi nvlink -R`).
* CUDA peer-to-peer access between the pair is enabled; each GPU reports 3 copy engines.
* One ConnectX-6 InfiniBand NIC (`mlx5_0`, 100 Gb/s HDR, on socket 0). No `nvidia_peermem` module is loaded, but
  NCCL's logs show GPUDirect RDMA in use (`via NET/IB/0/GDRDMA`), presumably through dma-buf.
* Only one node was allocated. Every "InfiniBand" run is loopback through one port, with no switch.
* The node's other two A100s were in use by another user all evening and share the PCIe root complexes and the
  UPI link with ours. This is an uncontrolled background. Baselines re-measured in every block moved at most
  0.21 % over the campaign ([drift_baselines.csv](../results/adroit/processed_results/drift_baselines.csv)).

### 1.2 Software ([environment/adroit/versions.txt](../environment/adroit/versions.txt))

Driver 610.57.04; PyTorch 2.8.0+cu128 with NCCL 2.27.3 (benchmarks); `cudaMemcpyPeerAsync` called directly
through ctypes; nvbandwidth v0.10.0; SGLang 0.5.23 with PyTorch 2.14.1+cu130, NIXL 1.5.2, sglang-router 0.3.2;
UCX 1.21.0 (system) and the UCX bundled with NIXL.

### 1.3 Method

* **Tenants are separate OS processes with separate CUDA contexts**, as serving workers of different tenants
  would be ([benchmarks/common/tenants.py](../benchmarks/common/tenants.py)). Where a result concerns transfers
  inside one process, it says so.
* A foreground tenant **A** issues one transfer at scheduled times; a background tenant **B** runs the
  competing pattern. Completion time (FCT) is host wall-clock from issue to completion; CUDA-event time is
  saved alongside.
* The first arrival of each run and arrivals issued more than 5 ms late are excluded (counts are recorded in
  the processed tables). NCCL runs keep all trials and report the late count.
* The main sweep ran twice in interleaved order (repeat 0 of every block, then repeat 1). Repeats agree to
  about 0.1 ms; tables pool them. The extra runs, the shared-engine experiment, the NCCL runs and all SGLang
  runs have **one repeat**.
* "Slowdown" in §2–§3 means FCT divided by the median FCT of the same transfer running **alone** (uncontended).
  §4 restates the results against a fair-share baseline.

---

## 2. The ten findings

### F1. The uncontended path delivers about 22.65 GB/s

**Measured.** `cudaMemcpyPeerAsync` between the two GPUs, 10 sizes from 4 KB to 8 GB, both directions, issued
from the source GPU's copy engine ("push") and from the destination's ("pull"), 40 shuffled rounds (1,600
trials). Fixed cost 16–24 µs; 1 MB already reaches 15–17 GB/s; 64 MB and above run at 22.5–22.67 GB/s. A linear
fit gives 22.63–22.64 GB/s. Direction asymmetry 0.00 %; push equals pull. p99/median is at most 1.01 for 16 MB
and above. 1 GB takes 47.4 ms, 4 GB 189.5 ms, 8 GB 379.5 ms. nvbandwidth agrees: 22.65 (read) and 22.67 (write)
GB/s per direction on copy engines, 20.5 GB/s per direction when both directions run at once (41.0 total),
18.8–20.7 GB/s with SM-kernel copies, host-to-device 25.0 and device-to-host 26.3 GB/s.

**Proposed explanation.** The rate is set by the PCIe Gen4 x16 links and the inter-socket hop; it is typical for
cross-socket peer-to-peer on this class of server. Not investigated further.

**Not established.** Anything about NVLink or network paths, which are 10–20x faster or differently limited.

| | |
|---|---|
| Code | [benchmarks/cuda_p2p/rq1_baseline.py](../benchmarks/cuda_p2p/rq1_baseline.py), [benchmarks/common/commlib.py](../benchmarks/common/commlib.py) |
| Configuration | command line `--rounds 40`; sizes and seed are in the script; [rq1_baseline_meta.json](../results/adroit/raw_results/rq1_baseline_meta.json) |
| Raw | [rq1_baseline.csv](../results/adroit/raw_results/rq1_baseline.csv), [nvbandwidth.json](../results/adroit/raw_results/nvbandwidth.json) |
| Processed | [rq1_summary.csv](../results/adroit/processed_results/rq1_summary.csv), [rq1_fits.json](../results/adroit/processed_results/rq1_fits.json) |
| Figure | [fig1_rq1_baseline.png](../figures/adroit/fig1_rq1_baseline.png) ([analysis/fig1_rq1.py](../analysis/fig1_rq1.py)) |
| Log | [logs/rq1_baseline.log](../results/adroit/logs/rq1_baseline.log) (the analysis asserts it reproduces the medians printed there) |

### F2. One competing CUDA context doubles a transfer's completion time

**Measured.** A = 64 MB, 256 MB or 1 GB every 500 ms; B = a separate process sending in the same direction.
Under any saturating background — continuous 1, 4 or 8 GB transfers, or a single 1/4/8 GB transfer started
together with A or 20 ms earlier — A's median FCT is 5.59 ms (alone 2.98), 23.95 ms (alone 11.85) and 94.3 ms
(alone 47.40): **1.88x, 2.02x, 1.99x**, with p99 2.05x, 2.07x, 2.00x (78 trials per condition, 36 conditions).
A directly measured 4 GB transfer gives 378.6 ms against 189.4 alone, 2.00x (19 trials). The slowdown does not
depend on the size of the background transfer: **a 64 MB transfer started during an 8 GB transfer of another
process is not blocked behind it.** With an intermittent background (25 % or 50 % duty) the distribution is
bimodal: an arrival is either unaffected or takes 2x. The background itself loses 0.4–8.5 % of its throughput.

**Proposed explanation.** The driver time-slices copy-engine work between contexts at a granularity far below
the transfer time, giving each active context an equal share of the path.

**Not established.** That this is a fairness violation: with two tenants, half the path is the fair share (§4).
Behaviour for sub-millisecond transfers is different: a 16 MB transfer shows 1.70x median but 2.40x p99.

| | |
|---|---|
| Code | [benchmarks/common/tenants.py](../benchmarks/common/tenants.py) (`kind=comm`, patterns `arrivals`, `continuous`, `single`); sweep block "RQ2" in [benchmarks/contention/run_sweep.py](../benchmarks/contention/run_sweep.py); 4 GB and 16 MB in [run_extra.py](../benchmarks/contention/run_extra.py) |
| Configuration | [raw_results/rq2/\*_cfg.json](../results/adroit/raw_results/rq2/) (72 runs), [raw_results/extra/](../results/adroit/raw_results/extra/) |
| Raw | [raw_results/rq2/](../results/adroit/raw_results/rq2/) (`<run>_A.csv` foreground, `<run>_B.csv` background) |
| Processed | [rq2_summary.csv](../results/adroit/processed_results/rq2_summary.csv), [rq2_delta_trials.csv](../results/adroit/processed_results/rq2_delta_trials.csv), [extra_summary.csv](../results/adroit/processed_results/extra_summary.csv) |
| Figure | [fig2_rq2_slowdown.png](../figures/adroit/fig2_rq2_slowdown.png) ([analysis/fig2_rq2.py](../analysis/fig2_rq2.py)) |

### F3. The path is shared among CUDA contexts, not among logical tenants

**Measured.** A = one stream of back-to-back 256 MB transfers. When B runs k = 1, 2, 4, 8 **CUDA streams inside
one process**, A keeps 0.500, 0.490, 0.485, 0.488 of the delivered bytes and its per-transfer FCT stays at
23.7–24.5 ms. When B runs k **separate processes**, A's share is 0.500, 0.333, 0.200, 0.111 and its FCT is
23.7, 35.5, 59.2, 106.6 ms (alone 11.85). Both repeats give identical shares to three decimals. Total
throughput stays at 22.4–22.6 GB/s in every case. A CUDA stream created with high priority gains nothing
against another process (2.03x, the same as normal priority). Which GPU's copy engine executes the transfers
(push or pull, in any combination) does not matter (2.01–2.03x).

**Proposed explanation.** Arbitration is round-robin per CUDA context. A tenant's share therefore depends on how
many processes it runs, which is a deployment detail, not a policy.

**Not established.** Whether the same holds under CUDA MPS, on NVLink, or for RDMA queue pairs. The concurrency
unit tested is CUDA streams and processes; these are not queue pairs.

| | |
|---|---|
| Code | sweep block "RQ3" in [run_sweep.py](../benchmarks/contention/run_sweep.py) (`streams=k` versus k tenants); priority and push/pull in [run_extra.py](../benchmarks/contention/run_extra.py) |
| Configuration | [raw_results/rq3/\*_cfg.json](../results/adroit/raw_results/rq3/) (28 runs) |
| Raw | [raw_results/rq3/](../results/adroit/raw_results/rq3/), [raw_results/extra/](../results/adroit/raw_results/extra/) |
| Processed | [rq3_summary.csv](../results/adroit/processed_results/rq3_summary.csv), [rq3_share_runs.csv](../results/adroit/processed_results/rq3_share_runs.csv), [rq3_A_fct_trials.csv](../results/adroit/processed_results/rq3_A_fct_trials.csv), [extra_summary.csv](../results/adroit/processed_results/extra_summary.csv) |
| Figure | [fig3_rq3_share.png](../figures/adroit/fig3_rq3_share.png) ([analysis/fig3_rq3.py](../analysis/fig3_rq3.py)) |

### F4. Against k other contexts a context receives about 1/(k+1) of the bandwidth

**Measured.** The process rows of F3: share 1/2, 1/3, 1/5, 1/9 for k = 1, 2, 4, 8, i.e. FCT 2.0x, 3.0x, 5.0x,
9.0x of the uncontended time. The law extends beyond that sweep: four background processes with four streams
each give 5.12x at 256 MB, 4.96x at 1 GB and 4.99x at 4 GB (945.7 ms against 189.4 ms alone), and 3.34x / 3.30x
when two of the four processes send in the opposite direction.

**Proposed explanation.** Same as F3. The opposite-direction case fits a model in which the two directions are
separate resources with a small coupling (F-direction in §3.1): two same-direction competitors give 3x, plus
about 10 % from reverse traffic.

**Not established.** The law beyond eight processes; any dependence on transfer sizes other than 16 MB–4 GB.

| | |
|---|---|
| Code | sweep blocks "RQ3" and "falsA" in [run_sweep.py](../benchmarks/contention/run_sweep.py); 4 GB in [run_extra.py](../benchmarks/contention/run_extra.py) |
| Configuration | [raw_results/rq3/](../results/adroit/raw_results/rq3/), [raw_results/falsA/](../results/adroit/raw_results/falsA/), [raw_results/extra/](../results/adroit/raw_results/extra/) (`*_cfg.json`) |
| Raw | same directories |
| Processed | [rq3_summary.csv](../results/adroit/processed_results/rq3_summary.csv), [rq9_exceedance.csv](../results/adroit/processed_results/rq9_exceedance.csv), [rq8_interference_vs_context.csv](../results/adroit/processed_results/rq8_interference_vs_context.csv), [extra_summary.csv](../results/adroit/processed_results/extra_summary.csv) |
| Figure | [fig3_rq3_share.png](../figures/adroit/fig3_rq3_share.png), [fig6_rq8_context_length.png](../figures/adroit/fig6_rq8_context_length.png) |

### F5. Inside one transfer-engine context a small transfer waits for a large one (102x)

**Measured.** One process, B = one 8 GB `cudaMemcpyPeerAsync`, A arrives at a random time while B is in flight
(20 trials per point). A = 64 MB issued on the **same CUDA stream**: 304 ms median, 362 ms maximum, against
2.98 ms alone — **102x**. A on a **second stream of the same context**: 259 ms median (87x). A = 256 MB: 313 ms
(26x) on the same stream, 268 ms (23x) on a second stream. B is barely affected (382–391 ms against 379.5 alone).

**Proposed explanation.** Within a context, copy-engine operations are served in submission order regardless of
stream, so the bulk copy holds the path until it completes. The arbitration that protects separate processes
(F2) does not operate inside a process.

**Not established.** That real transfer engines behave this way: this is a synthetic engine issuing raw copies.
Real engines batch, chunk and use their own queues (SGLang sends one all-layer batch per prefill chunk). The
SGLang run (F10) had only one tenant's requests and does not test this.

| | |
|---|---|
| Code | [benchmarks/chunking/queue_engine.py](../benchmarks/chunking/queue_engine.py) (policies `bulk_fifo`, `two_streams`) |
| Configuration | command lines in [scripts/run_post_sweep.sh](../scripts/run_post_sweep.sh) (`--trials 20 --a_bytes 64 MiB / 256 MiB`); [queue_A64MB_meta.json](../results/adroit/raw_results/rq4b/queue_A64MB_meta.json) |
| Raw | [raw_results/rq4b/](../results/adroit/raw_results/rq4b/) |
| Processed | [rq4b_queue_summary.csv](../results/adroit/processed_results/rq4b_queue_summary.csv) |
| Figure | [fig4b_rq4b_queue_engine.png](../figures/adroit/fig4b_rq4b_queue_engine.png) ([analysis/fig4b_queue.py](../analysis/fig4b_queue.py)) |
| Log | [logs/post_sweep.log](../results/adroit/logs/post_sweep.log) |

### F6. Splitting large transfers into chunks restores latency at small throughput cost

**Measured, shared engine (same experiment as F5).** With B issued in chunks and A served at a chunk boundary,
A's median / maximum FCT for 64 MB is 25.5 / 47.7 ms with 1 GB chunks, 9.7 / 13.2 ms with 256 MB, **4.3 / 5.9 ms
with 64 MB**, 3.3 / 3.7 ms with 16 MB and 3.0 / 3.2 ms with 4 MB (alone 2.98). For A = 256 MB: 34.3, 18.6,
**13.2**, 12.1, 11.95 ms (alone 11.85). B's throughput is 22.5 GB/s at 1 GB and 256 MB chunks, 22.4 at 64 MB,
22.1 at 16 MB and 21.2 at 4 MB, against 22.6 unchunked: a cost of about 1 %, 2 % and 7 % at 64, 16 and 4 MB.
Serving A immediately after the chunk in flight ("FIFO at chunk boundary") and explicit priority differ by
1–5 ms; the chunk in flight dominates.

**Measured, separate processes.** B = 8 GB transfers in chunks with a stream synchronisation per chunk. Chunking
alone barely helps A (256 MB: 24.0 ms unchunked, 23.2 at 64 MB chunks, 20.5 at 16 MB) because the driver already
interleaves contexts. Adding a **software yield** (B defers its next chunk while A has a transfer in flight)
returns A to near its uncontended time: 18.0 ms at 256 MB chunks, **13.3 ms at 64 MB** (p99 14.8), 12.3 ms at
16 MB (alone 11.85). B alone loses 0.6 % at 64 MB chunks and 2.7 % at 16 MB.

**Proposed explanation.** The knee near 64 MB corresponds to about 3 ms of path time per chunk: the wait for a
chunk in flight becomes small against the victim's own transfer, while the per-chunk synchronisation cost is
still negligible.

**Not established.** The knee on faster paths (it should scale with bandwidth) or with a real engine. Chunking
with priorities is not new: Justitia's chunk-size trade-off and TENT's slicing predate this
([related_work/](../related_work/)).

| | |
|---|---|
| Code | [benchmarks/chunking/queue_engine.py](../benchmarks/chunking/queue_engine.py) (`chunk_fifo`, `chunk_prio`); across processes: `chunk` and `yield_to` in [tenants.py](../benchmarks/common/tenants.py), sweep block "RQ4" in [run_sweep.py](../benchmarks/contention/run_sweep.py) |
| Configuration | [raw_results/rq4/\*_cfg.json](../results/adroit/raw_results/rq4/) (50 runs); queue engine command lines as in F5 |
| Raw | [raw_results/rq4/](../results/adroit/raw_results/rq4/), [raw_results/rq4b/](../results/adroit/raw_results/rq4b/) |
| Processed | [rq4_summary.csv](../results/adroit/processed_results/rq4_summary.csv), [rq4_runs.csv](../results/adroit/processed_results/rq4_runs.csv), [rq4b_queue_summary.csv](../results/adroit/processed_results/rq4b_queue_summary.csv) |
| Figure | [fig4_rq4_chunking.png](../figures/adroit/fig4_rq4_chunking.png), [fig4b_rq4b_queue_engine.png](../figures/adroit/fig4b_rq4b_queue_engine.png) |

### F7. NCCL-based communication shows much larger interference

**Measured (one repeat, 29 trials per condition).** Each tenant is its own two-rank NCCL communicator in separate
processes, sending with `isend`/`irecv`. Three transports, confirmed from NCCL's debug logs: direct peer-to-peer
(`P2P/CUMEM`), host shared memory (`SHM/direct/direct`) and InfiniBand loopback (`NET/IB/0/GDRDMA`). Alone, a
256 MB transfer takes 13.4, 12.2 and 13.5 ms (20–22 GB/s). With **one competing tenant** sending 1 GB transfers
in the same direction it takes 127.8, 159.4 and 141.5 ms at the median — **9.6x, 13.1x, 10.5x** — and 345, 297,
287 ms at p99 (26x, 24x, 21x). A 1 GB transfer slows 4.5x, 6.0x, 4.7x at the median and 12–24x at p99, with
maxima up to 1.2 s. A competitor sending in the **reverse direction** is as harmful (10.2x, 13.7x, 11.5x). With
four competing tenants the InfiniBand runs give 639 ms median and 1.06 s p99 (47x, 79x). In that condition
27–28 of 29 arrivals on every transport were issued late because the previous transfer was still in flight; on
the peer-to-peer and shared-memory transports the first arrival took 1.45 s and the medians of the remaining
(late) arrivals, 45 ms and 12.6 ms, are not comparable with on-time conditions.

**Proposed explanation.** NCCL moves data with kernels that run on the GPUs' compute engines and wait on their
peer. Kernels from different contexts are time-sliced by the GPU, so a kernel whose peer is descheduled wastes
its slice. The reverse-direction result is the evidence for this: reverse traffic costs copy-engine transfers
only 10 % (§3.1) but costs NCCL transfers as much as same-direction traffic, so the bottleneck is not the link.

**Not established.** The mechanism was inferred, not profiled. One repeat. On the InfiniBand runs the effect of
NIC arbitration cannot be separated from GPU-side scheduling, there is no wire and no switch, and both
directions share one port. These numbers must not be read as cross-node RDMA behaviour.

| | |
|---|---|
| Code | [benchmarks/nccl/nccl_tenants.py](../benchmarks/nccl/nccl_tenants.py), [benchmarks/nccl/run_phase2.py](../benchmarks/nccl/run_phase2.py) (transport selected through `NCCL_*` variables) |
| Configuration | [raw_results/phase2_nccl/\*_cfg.json](../results/adroit/raw_results/phase2_nccl/) (24 runs) |
| Raw | [raw_results/phase2_nccl/](../results/adroit/raw_results/phase2_nccl/) including NCCL debug logs `*_nccl.*.log` |
| Processed | [phase2_nccl_summary.csv](../results/adroit/processed_results/phase2_nccl_summary.csv) (column `nccl_transports_seen`) |
| Figure | [fig_phase2_nccl_transports.png](../figures/adroit/fig_phase2_nccl_transports.png) ([analysis/fig_phase2.py](../analysis/fig_phase2.py)) |

### F8. Bulk-after-prefill versus layerwise KV transfer

**Measured (synthetic prefill, one repeat).** Prefill is modelled as 32 sequential GEMM stages on GPU0; the KV
chunk of each layer is pushed to GPU1 either after the last layer (bulk) or on a second stream as soon as its
layer finishes (layerwise). Three regimes: "32K-like" (4 GiB of KV, about 95 ms per layer), "4K-like" (512 MiB,
about 9 ms per layer) and "stress" (4 GiB, about 4.6 ms per layer, transfer time comparable to compute).

| Regime | Bulk completion | Layerwise completion | Change | Transfer left exposed (bulk → layerwise) |
|---|---|---|---|---|
| 32K-like | 3248 ms | 3078 ms | −5.2 % | 189.5 → 5.9 ms |
| 4K-like | 324 ms | 300 ms | −7.4 % | 23.7 → 0.7 ms |
| stress | 336 ms | 194 ms | −42 % | 189.5 → 46.4 ms |

Overlapping transfer with compute changes compute time by at most 0.4 %. For a second tenant sending 256 MB
every 100 ms: under bulk, 5 %, 15 % and 31 % of its transfers are slowed by more than 10 %, with p99 2.04x,
2.06x, 2.07x; under layerwise, 12 %, 5 % and 47 % are slowed, with p99 1.50x, 1.13x, 2.02x. Summed extra delay
imposed on the second tenant per prefill: bulk 29.8, 11.8, 25.5 ms; layerwise 27.4, 2.9, 32.2 ms.

**Proposed explanation.** Layerwise replaces one long transfer by many short ones. When each layer chunk is
shorter than the victim's transfer the victim is slowed for only part of its duration (milder, more frequent).
When transfer time rivals compute, the chunks merge into a nearly continuous flow and more victims take the full
2x.

**Not established.** Real prefill has a different compute/transfer profile, and no merged layerwise
implementation exists in SGLang to test (see [sglang_kv_transfer.md](../related_work/papers/sglang_kv_transfer.md)).

| | |
|---|---|
| Code | `kind=prefill`, `mode=bulk|layerwise` in [tenants.py](../benchmarks/common/tenants.py); sweep block "RQ5" in [run_sweep.py](../benchmarks/contention/run_sweep.py) |
| Configuration | [raw_results/rq5/\*_cfg.json](../results/adroit/raw_results/rq5/) (13 runs) |
| Raw | [raw_results/rq5/](../results/adroit/raw_results/rq5/) (`*_P.csv` prefill tenant, `*_A.csv` second tenant) |
| Processed | [rq5_prefill_transfer.csv](../results/adroit/processed_results/rq5_prefill_transfer.csv), [rq5_foreground_interference.csv](../results/adroit/processed_results/rq5_foreground_interference.csv) |
| Figure | [fig8_rq5_layerwise.png](../figures/adroit/fig8_rq5_layerwise.png) ([analysis/fig8_rq5.py](../analysis/fig8_rq5.py)) |

### F9. Communication interferes with GPU compute, most for decode-like memory-bound work

**Measured (one repeat, 119 launches per condition).** Three kernels on GPU1 while another process pushes 4 GB
transfers into it at 22.6 GB/s: a compute-bound GEMM (8192³, fp16, 4.01 ms) slows by **0.3 %**; a device-local
2 GiB copy (2.51 ms) by 1.6 %; a decode-like chain of matrix products reading 16 GiB of weights (10.22 ms) by
**6.0 %**. For the decode-like kernel: traffic leaving the GPU costs 1.8 %, the same incoming traffic executed by
the GPU's own copy engine 6.0 % (p99 12 %), traffic in both directions 8.2 %. On the source GPU the same kernels
slow by 0.4 %, 1.3 % and 1.8 %. In the other direction, a 256 MB transfer into a GPU running the decode-like
kernel back-to-back is 4.4 % slower; under back-to-back GEMM its median is unchanged but p99 rises 24 %.

**Proposed explanation.** Incoming transfers write into the GPU's memory and compete for memory bandwidth. The
device-copy kernel moves about 1.7 TB/s, so 22.6 GB/s of incoming data is about 1.3 % of that rate; the 6 % cost
to the decode-like kernel is several times larger than this share, which suggests contention beyond raw
bandwidth (not investigated).

**Not established.** One kernel per class, not real decode steps. On paths 10–20x faster the effect could be
much larger; that must be measured, not extrapolated.

| | |
|---|---|
| Code | `kind=compute` (kernels `gemm`, `membw`, `gemv`) in [tenants.py](../benchmarks/common/tenants.py); sweep block "RQ6" in [run_sweep.py](../benchmarks/contention/run_sweep.py) |
| Configuration | [raw_results/rq6/\*_cfg.json](../results/adroit/raw_results/rq6/) (27 runs) |
| Raw | [raw_results/rq6/](../results/adroit/raw_results/rq6/) (`*_C.csv` compute tenant) |
| Processed | [rq6_compute_slowdown.csv](../results/adroit/processed_results/rq6_compute_slowdown.csv), [rq6b_comm_under_compute.csv](../results/adroit/processed_results/rq6b_comm_under_compute.csv) |
| Figure | [fig5_rq6_compute_slowdown.png](../figures/adroit/fig5_rq6_compute_slowdown.png) ([analysis/fig5_rq6.py](../analysis/fig5_rq6.py)) |

### F10. A real SGLang prefill/decode deployment shows higher time to first token under concurrent transfers

**Measured (one repeat, 6 requests per prompt length).** SGLang 0.5.23, Qwen2.5-0.5B-Instruct (12 KiB of KV per
token), prefill on GPU0, decode on GPU1, NIXL transfer backend, sglang-router, streaming client on the node,
`max_tokens=32`. Competing traffic is the benchmark's copy-engine tenant in separate processes.

| Prompt tokens | TTFT alone | + one competing process (two runs) | + four competing processes (4 streams each) |
|---|---|---|---|
| 512 | 18.5 ms | 38.3 / 30.0 ms | 122.6 ms |
| 2,048 | 20.5 ms | 66.7 / 51.0 ms | 164.0 ms |
| 8,192 | 34.9 ms | 128.3 / 88.1 ms | 317.6 ms |
| 30,000 | 106.6 ms | 203.8 / 163.6 ms | 442.8 ms |

That is +11 to +97 ms (1.5–4.1x) with one competing process and +104 to +336 ms (4–9x) with four. Inter-token
latency is unchanged (1.6–6.5 ms, within 0.1 ms). Ablations on the same stack: a process that only holds CUDA
contexts on both GPUs changes TTFT by −0.7 to −0.1 ms; a CPU-spinning process by −0.4 to +0.7 ms; the same 4 GB
transfers in the **reverse** direction by +0.7 to +1.5 ms; pulled by the destination's copy engine instead of
pushed, +10 to +54 ms (as pushed); the background sent in 64 MB chunks, +7 to +56 ms. With SGLang page size 64
instead of 1, uncontended TTFT improves (18.5 → 12.6 ms at 512 tokens) but the penalty does not shrink (+26 to
+78 ms with one competitor).

**The path actually used.** With `UCX_TLS=cuda_copy,cuda_ipc,tcp,sm,self`, UCX's protocol report shows every
write into the decode GPU selected **"software emulation" over `tcp/ib0`**: GPU0 → host staging → TCP over the
IP-over-InfiniBand interface (kernel loopback) → host → GPU1. `cuda_ipc` was permitted and never chosen;
removing `tcp` breaks NIXL endpoint creation
([rq10_ucx_check.txt](../results/adroit/processed_results/rq10_ucx_check.txt)). This is NIXL/UCX's fallback on
this node, not the peer-to-peer path of F1–F9 and not GPUDirect RDMA.

**Proposed explanation.** The penalty is directional and caused by transfer traffic (idle contexts, CPU load and
reverse traffic do nothing), so it is a communication-path effect. It is far larger than equal sharing of the
measured path bandwidth would add for the request's KV bytes (KV transfer time alone x number of competing
contexts: 0.3–16 ms for one, 1–65 ms for four): the measured increase is 3.5 to 93 times that prediction
(`delta_pred_ms` in `rq10_summary.csv`). Candidates: the host-staging copies on GPU0's copy engine being
issued as many small operations that each pay the per-context time slice; per-fragment copies in the TCP
emulation path; the decode-side transfer polling loop. **None of these was tested.** The page-size ablation rules
out one candidate (per-token transfer descriptors).

**Not established.** The mechanism. Any behaviour on a real cross-node GPUDirect path. Any fairness violation:
the competitor is a synthetic transfer process, not an inference tenant, and no isolated fair-share baseline was
run. The model is small; its KV is ten times smaller per token than Llama-3-8B's.

| | |
|---|---|
| Code | [serving/sglang/](../serving/sglang/): `rq10_launch_pd.sh` (stack), `rq10_client.py` (probe), `rq10_run.sh`, `rq10_ablation.sh`, `rq10_pagesize.sh`, `rq10_ucx_check.sh`, `rq10_ipc.sh`, `kill_bg.sh` |
| Configuration | background tenant configurations [raw_results/rq10/bg_\*.json](../results/adroit/raw_results/rq10/); launch parameters in [logs/rq10_launch_meta.json](../results/adroit/logs/rq10_launch_meta.json); feasibility study [rq10_feasibility.md](../results/adroit/processed_results/rq10_feasibility.md) |
| Raw | [raw_results/rq10/](../results/adroit/raw_results/rq10/) (one CSV per condition, Prometheus snapshots, server logs) |
| Processed | [rq10_summary.csv](../results/adroit/processed_results/rq10_summary.csv), [rq10_ucx_check.txt](../results/adroit/processed_results/rq10_ucx_check.txt) |
| Figure | [fig_rq10_sglang_pd.png](../figures/adroit/fig_rq10_sglang_pd.png) ([analysis/fig_rq10.py](../analysis/fig_rq10.py)) |
| Logs | [logs/rq10_run.log](../results/adroit/logs/rq10_run.log), [rq10_ablation.log](../results/adroit/logs/rq10_ablation.log), [rq10_pagesize.log](../results/adroit/logs/rq10_pagesize.log), [rq10_ucx_check.log](../results/adroit/logs/rq10_ucx_check.log) |

---

## 3. Further results

### 3.1 Directional contention (RQ7)

**Measured.** A sends 0→1. Background in the same direction: 2.02x (256 MB), 1.99x (1 GB). Background in the
reverse direction: **1.10x** for both. Both directions: 2.22x, 2.20x. nvbandwidth: 20.5 GB/s per direction when
both run, against 22.65 alone. **Proposed explanation.** The two directions are nearly independent resources with
about 10 % coupling. Code: sweep block "RQ7" in [run_sweep.py](../benchmarks/contention/run_sweep.py); raw
[raw_results/rq7/](../results/adroit/raw_results/rq7/); processed
[rq7_direction.csv](../results/adroit/processed_results/rq7_direction.csv); figure
[fig_rq7_direction.png](../figures/adroit/fig_rq7_direction.png).

### 3.2 KV-cache sizes (RQ8)

128 KiB per token for Llama-3-8B and 320 KiB for Llama-3-70B (fp16), checked against the published model
configurations. 64 MB corresponds to 512 tokens of Llama-3-8B (205 of 70B), 256 MB to 2K (0.8K), 1 GB to 8K
(3.3K), 4 GB to 32K (13K), 8 GB to 64K (26K). Code [analysis/kv_mapping.py](../analysis/kv_mapping.py); tables
[rq8_kv_mapping.csv](../results/adroit/processed_results/rq8_kv_mapping.csv),
[rq8_interference_vs_context.csv](../results/adroit/processed_results/rq8_interference_vs_context.csv); figure
[fig6_rq8_context_length.png](../figures/adroit/fig6_rq8_context_length.png) (points are measured; dashed lines
are an extrapolation that assumes the slowdown factor is independent of size, which holds from 64 MB to 4 GB).

### 3.3 Delta-budget exceedance (RQ9)

`Delta_comm = FCT(shared) − median FCT(alone)`, compared with budgets of 50, 100, 250, 500 and 1000 ms. This is
called **communication budget exceedance**; it is **not** a FairInference violation (§4).

**Measured.** With one competing context, no transfer up to 1 GB exceeds 50 ms (0 % of trials in all 33 RQ2
conditions; the delay equals the transfer's own time: 2.6, 12, 47 ms). A 4 GB transfer has Delta = 189 ms
(100 % above 100 ms, 0 % above 250 ms). With eight competing processes a 256 MB transfer has Delta = 95 ms
(100 % above 50 ms). With four processes of four streams a 1 GB transfer has Delta = 188 ms (100 % above 100 ms)
and a 4 GB transfer Delta = 756 ms (100 % above 500 ms, 0 % above 1000 ms). Table
[rq9_exceedance.csv](../results/adroit/processed_results/rq9_exceedance.csv); figure
[fig7_rq9_exceedance.png](../figures/adroit/fig7_rq9_exceedance.png); code
[analysis/fig7_rq9.py](../analysis/fig7_rq9.py).

### 3.4 Attempts to falsify the project (all results kept)

| Falsification attempt | Outcome |
|---|---|
| A. At maximum practical background load the foreground changes negligibly | **Failed to falsify**: 5x at 16 background flows ([raw_results/falsA/](../results/adroit/raw_results/falsA/)) |
| B. Interference is always far below plausible delta budgets | **Holds in part**: true for transfers up to 1 GB with one competitor; false for 4 GB or several competitors (§3.3) |
| C. Chunking or prioritisation gives no useful improvement | **Holds across processes without a yield**; false with a software yield and inside a shared engine (F6) |
| D. Latency is dominated by endpoint compute, not communication | **Holds uncontended** (transfer is 6–7 % of the synthetic prefill; 0.3–16 ms of a 18–107 ms TTFT); false under contention (F10) |
| E. Fair sharing already emerges naturally | **Holds per context**; false per tenant once tenants differ in process count (F3, F4) |
| Reverse-direction traffic shares the bottleneck | **False** for copy-engine transfers (1.10x) |
| Hardware stream priority protects a transfer | **False** (2.03x) |
| The SGLang penalty comes from per-token transfer descriptors | **False** (page size 64 does not reduce it) |

---

## 4. The same results against a fair-share baseline (post hoc, derived)

FairInference compares a tenant with an *isolated fair-share execution*. If the transfer path is treated as one
of the shared resources — **our assumption; FairInference does not model the path** — a tenant among N would
complete a transfer in about N times its uncontended time in that baseline. The table restates measured medians
against `N x T_alone`. No fair-share run was executed; this is arithmetic on the saved tables
([analysis/fair_share_reframe.py](../analysis/fair_share_reframe.py),
[derived/adroit_fair_share_reframe.csv](derived/adroit_fair_share_reframe.csv), added 24 Nov 2026).

| Situation (two tenants unless stated) | Measured / uncontended | Measured / fair share |
|---|---|---|
| One competing context, 64 MB–4 GB | 1.88–2.02x | **0.94–1.01** (at the fair share) |
| Competitor uses k CUDA streams in one process | 2.0–2.07x | 1.00–1.03 |
| Competitor uses 2, 4, 8 processes | 3.0x, 5.0x, 9.0x | **1.5, 2.5, 4.5** |
| Competitor uses 4 processes x 4 streams (256 MB, 1 GB, 4 GB) | 5.0–5.1x | 2.5–2.6 |
| Shared engine, small transfer behind an 8 GB bulk copy (256 MB, 64 MB) | 26x, 102x | **13, 51** |
| Shared engine, 8 GB sent in 64 MB chunks with priority | 1.1–1.4x | 0.56–0.72 (better than the fair share: priority favours the small transfer) |
| NCCL, one competing tenant, 256 MB (three transports) | 9.6–13.1x | **4.8–6.5** (p99 10.7–12.9) |
| NCCL, one competing tenant, 1 GB | 4.5–6.0x | 2.3–3.0 (p99 6.1–11.8) |
| NCCL over InfiniBand loopback, four competing tenants (N = 5), 256 MB | 47x | 9.5 |

**Reading.** Equal sharing between two contexts is not unfair. Unfairness relative to the fair share appears
when a tenant can multiply its processes, when tenants share one engine without chunking, and with kernel-based
transports. Whether any of this becomes a token-latency violation in a real deployment depends on the size of
the transfer relative to delta and on the end-to-end baseline, neither of which Adroit establishes. For the
SGLang run no fair-share figure is given: the competitor was not an inference tenant and the baseline is
undefined.

---

## 5. Failed experiments, anomalies and contaminated runs

Original log: [ANOMALIES.md](../results/adroit/processed_results/ANOMALIES.md).

| What | Where | Treatment |
|---|---|---|
| SGLang attempt 1: prefill server crashed during CUDA-graph capture because flashinfer's JIT needs `ninja` | [raw_results/rq10_attempt1_failed/](../results/adroit/raw_results/rq10_attempt1_failed/) | kept; no measurement used. Fixed by installing ninja and using `--attention-backend triton --sampling-backend pytorch` |
| SGLang attempt 2, conditions `comp4` and `nocomp2` **contaminated** | `comp4.csv`, `nocomp2.csv` in [raw_results/rq10/](../results/adroit/raw_results/rq10/) | **excluded from the primary analysis**, kept and labelled in `rq10_summary.csv`. The driver killed only the parent of the background runner; its child processes kept sending. `comp4` ran with five competing contexts instead of four and the "repeat baseline" `nocomp2` ran with five instead of none — its TTFT equals `comp4`'s, which exposed the bug. Replaced by the clean `abl_comp4b` |
| Forcing `cuda_ipc` by removing `tcp` from `UCX_TLS` | [raw_results/rq10_attempt_ipc_failed/](../results/adroit/raw_results/rq10_attempt_ipc_failed/) | kept; NIXL endpoint creation fails ("no peer failure handler"); no measurement on a true `cuda_ipc` path exists |
| NCCL with four competing tenants: 27–28 of 29 arrivals issued late | `*_B4tenants*` in [raw_results/phase2_nccl/](../results/adroit/raw_results/phase2_nccl/) | all trials kept, late count reported (`n_late`); medians for the P2P and shared-memory transports are not comparable with on-time conditions |
| nvbandwidth test `device_to_device_memcpy_write_ce_sm` returned ERROR | [nvbandwidth.json](../results/adroit/raw_results/nvbandwidth.json) | not a valid test name in v0.10.0; ignored |
| Docstrings in the NCCL scripts said the InfiniBand path was host-staged without GPUDirect | as-run scripts | wrong: the logs show `GDRDMA`. Corrected in the organised copies; the as-run copies are unchanged |
| Two automation loops matched their own command line | — | no effect on data |

---

## 6. Assessment

**Evidence for the project.**
1. The transfer path is shared at a granularity (context, queue position, time slice) that is not the tenant, and
   a tenant's share changes with its process count (F3, F4).
2. Inside a shared transfer engine a bulk transfer blocks a small one completely unless the engine chunks (F5, F6).
3. The transport implementation changes the interference by an order of magnitude on the same hardware (F7).
4. A real serving stack shows a first-token penalty under concurrent transfers that bandwidth sharing does not
   explain (F10).
5. Delays scale with context length: 190 ms per competing context for a 32K-token Llama-3-8B request on this path.

**Evidence against the project.**
1. With one competing context the path is shared exactly fairly; there is no head-of-line blocking across
   processes (F2, §4).
2. For transfers up to 1 GB and one competitor the added delay stays below 50 ms (§3.3).
3. Communication perturbs GPU compute by single-digit percentages on this path (F9).
4. Reverse-direction traffic costs only 10 % (§3.1).
5. Everything is one node; nothing here shows that RDMA NICs or fabrics behave the same way, and no end-to-end
   fairness violation was constructed.

**Unexpected.** The exact 1/(k+1) law per context; that an 8 GB copy does not block another process's 64 MB copy
but blocks its own process's completely; that layerwise transfer can hurt more victims while helping the sender;
that the real stack's penalty is far larger than its KV bytes explain; that NIXL silently used a TCP fallback
while a faster transport was enabled.

**What cannot be learned from this hardware** is listed in [LIMITATIONS.md](LIMITATIONS.md). The next
experiments are in [../RESEARCH_PLAN.md](../RESEARCH_PLAN.md).

---

## 7. Differences from the memo written on the night

* The memo's hardware section says "no GPUDirect RDMA"; a later paragraph and this report correct that: NCCL
  used GPUDirect RDMA on the loopback runs.
* The memo calls the delays "interference" throughout and lists "one competing context doubles any transfer's
  latency" as evidence for the project. This report adds the fair-share reading (§4), under which that case is
  not a violation. The memo's own caveat ("no isolated FairInference baseline exists") stands.
* The memo's description of the SGLang path as "NIXL/UCX cuda_ipc, the same path as the microbenchmarks" in the
  figure title predates the transport check; the path was a host-staged TCP fallback (F10).
* Numbers quoted from repeat 0 in a few places of the memo are replaced here by the pooled values of the final
  tables (differences of at most 0.3 ms).

---

## 8. Index of experiments

| Id | Runs | Driver | Raw directory | Analysis | Processed tables | Figure |
|---|---|---|---|---|---|---|
| RQ1 | 1,600 trials | `benchmarks/cuda_p2p/rq1_baseline.py` | `raw_results/rq1_baseline.csv` | `fig1_rq1.py` | `rq1_summary.csv`, `rq1_fits.json` | `fig1_rq1_baseline` |
| nvbandwidth | 12 tests | nvbandwidth v0.10.0 | `raw_results/nvbandwidth.json` | — | — | — |
| RQ2 | 72 | `run_sweep.py` | `raw_results/rq2/` | `fig2_rq2.py` | `rq2_summary.csv`, `rq2_delta_trials.csv` | `fig2_rq2_slowdown` |
| RQ3 | 28 | `run_sweep.py` | `raw_results/rq3/` | `fig3_rq3.py` | `rq3_summary.csv`, `rq3_share_runs.csv`, `rq3_A_fct_trials.csv` | `fig3_rq3_share` |
| RQ4 | 50 | `run_sweep.py` | `raw_results/rq4/` | `fig4_rq4.py` | `rq4_summary.csv`, `rq4_runs.csv` | `fig4_rq4_chunking` |
| RQ4b | 2 (480 trials) | `benchmarks/chunking/queue_engine.py` | `raw_results/rq4b/` | `fig4b_queue.py` | `rq4b_queue_summary.csv` | `fig4b_rq4b_queue_engine` |
| RQ5 | 13 | `run_sweep.py` | `raw_results/rq5/` | `fig8_rq5.py` | `rq5_prefill_transfer.csv`, `rq5_foreground_interference.csv` | `fig8_rq5_layerwise` |
| RQ6 | 27 | `run_sweep.py` | `raw_results/rq6/` | `fig5_rq6.py` | `rq6_compute_slowdown.csv`, `rq6b_comm_under_compute.csv` | `fig5_rq6_compute_slowdown` |
| RQ7 | 8 | `run_sweep.py` | `raw_results/rq7/` | `rq7_direction.py` | `rq7_direction.csv` | `fig_rq7_direction` |
| RQ8 | — | — | — | `kv_mapping.py`, `fig6_rq8.py` | `rq8_kv_mapping.csv/json`, `rq8_interference_vs_context.csv` | `fig6_rq8_context_length` |
| RQ9 | — | — | (RQ2, RQ3, falsA, extra) | `fig7_rq9.py` | `rq9_exceedance.csv` | `fig7_rq9_exceedance` |
| Falsification A | 4 | `run_sweep.py` | `raw_results/falsA/` | `fig7_rq9.py`, `fig6_rq8.py` | `rq9_exceedance.csv` | figs 6, 7 |
| Extra | 13 | `run_extra.py` | `raw_results/extra/` | `extra_analysis.py` | `extra_summary.csv` | figs 6, 7 |
| Phase 2 (NCCL) | 24 | `benchmarks/nccl/run_phase2.py` | `raw_results/phase2_nccl/` | `fig_phase2.py` | `phase2_nccl_summary.csv` | `fig_phase2_nccl_transports` |
| RQ10 (SGLang) | 17 conditions | `serving/sglang/rq10_*.sh` | `raw_results/rq10/` | `fig_rq10.py` | `rq10_summary.csv`, `rq10_ucx_check.txt` | `fig_rq10_sglang_pd` |
| Drift | — | — | all `*alone*` runs | `drift_check.py` | `drift_baselines.csv`, `drift_gpu_state.json` | — |

Paths in this index are relative to `results/adroit/`, `analysis/` and `figures/adroit/`. Every run's wall-clock
start and end, return code and GPU temperature/clock state are in
[manifest.csv](../results/adroit/processed_results/manifest.csv).
