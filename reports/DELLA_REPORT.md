# Della campaign report (complete for two nodes, 2026-11-25)

**Question.** Does communication interference between tenants violate tenant-relative performance isolation on a real
cross-node GPU network, and if so through which resource and by how much?

**Status.** Started 2026-11-24, two-node campaign closed 2026-11-25 (results frozen: `results/della/FROZEN`). Every number
links to its raw data. Open items that need more than two nodes are listed in §7 and §8. Companion: [EXPERIMENT_STATUS.md](../EXPERIMENT_STATUS.md) §C,
[LIMITATIONS.md](LIMITATIONS.md) (Adroit; a Della limitations list is at the end of this file).

Each experiment is reported as: hypothesis · configuration · baseline · measured result · evidence · alternative
explanations · limitations · next question. "Measured" and "proposed explanation" are kept apart as in the Adroit report.

---

## 1. Hardware and software (measured, job 18306577, nodes della-l09g5 and della-l09g6)

Record: [environment/della/della-l09g5/](../environment/della/della-l09g5/), [della-l09g6/](../environment/della/della-l09g6/).

```
node della-l09g[5,6]  (AMD, 2 sockets, 48 cores, 1 TB; RHEL 9.8, kernel 5.14, OFED 26.04, NVIDIA driver 615.71.10, nvidia_peermem loaded)
  GPU0 A100-SXM4-80GB  bus 81:00.0  NUMA 1 ──NV4 (4 NVLinks)── GPU1 A100-SXM4-80GB  bus C1:00.0  NUMA 1      <- the two GPUs of our allocation
  (two more A100-SXM4 at 01:00.0 and 41:00.0 on NUMA 0 belong to other jobs: uncontrolled background, as on Adroit)
  NIC  mlx5_0 ConnectX-6, InfiniBand, 100 Gb/s (2X HDR = HDR100), bus 25:00.0, NUMA 0   -> GPU-to-NIC path crosses the socket interconnect
della-l09g5 <── InfiniBand fabric (switch count not yet established) ──> della-l09g6
```

* A second node type seen in job 18314076 (`della-l02g8/10`, Intel Icelake, feature `pcie`): 4x A100 80GB **PCIe**
  (no NVLink), **two** ConnectX-6 NICs, one per socket (`4b:00.0` NUMA 0, `98:00.0` NUMA 1), so every GPU has a
  NIC on its own socket. Host RDMA between these nodes: 11.7–11.8 GB/s (`tag_bw`), the same as the SXM pair.
* Allocation: 2 of 4 GPUs per node; `nvidia-smi topo -m` reports **NV4** between our pair and NODE to the NIC.
* Differences from Adroit: SXM (NVLink) instead of PCIe-only GPUs; AMD host; GPU and NIC on different NUMA nodes;
  `nvidia_peermem` present (Adroit: absent, GPUDirect via dma-buf).
* Software: benchmark venv torch 2.8.0+cu128 / NCCL 2.27.3 (identical to Adroit); SGLang 0.5.23 + Mooncake 0.3.14 +
  NIXL 1.5.2 (Adroit: Mooncake 0.3.13.post1, never run).

## 2. Path validation (Phase A)

### 2.1 Same-node pair: NVLink, 94 GB/s (measured)
RQ1 on GPU0→GPU1 of della-l09g5, `cudaMemcpyPeerAsync`, 40 rounds ([raw](../results/della/raw_results/rq1_baseline.csv),
[log](../results/della/logs/rq1_baseline.log)): 16 MB 0.196 ms (85.8 GB/s), 64 MB 0.731 ms (91.8), 256 MB 2.871 ms
(93.5), 1 GB 11.43 ms (93.9), 4 GB 45.68 ms (94.0), 8 GB 91.86 ms (93.5); p99/median ≤ 1.02 at 16 MB and above; the
two directions agree within 0.1 %. Adroit's PCIe+UPI path gave 22.65 GB/s: this pair is **4.15x faster**.

### 2.2 The organised runner works on GPUs; the one-competitor law holds on NVLink (measured)
Smoke test (A = 256 MB every 100 ms, B = continuous 4 GB, separate processes;
[raw](../results/della/raw_results/smoke_A.csv)): A median **5.48 ms, p99 6.04 ms** (n = 39) against 2.87 ms alone
(RQ1) = **1.91x**; B ran at 92.2 GB/s. Adroit: 1.98–2.02x on PCIe. *Proposed explanation*: the same per-context
round-robin of copy-engine work, now on NVLink. *Not established*: anything beyond one competitor (the same-node sweep
is queued as job 18320009).

### 2.3 Cross-node path: 11.6 GB/s host RDMA; NCCL host-staged by default (5.5 GB/s), 10.7 GB/s with GPUDirect forced (measured)
*Host memory, `ucx_perftest ucp_put_bw/lat`, della-l07g6 → della-l09g7, job 18312279*
([raw](../results/della/raw_results/a3_ucx/ucx_host.csv)): 4 KB 4.3 GB/s (put latency 4.1 µs), 64 KB 10.5 GB/s, 1 MB
11.4 GB/s, 16–64 MB **11.6–11.7 GB/s**, 256 MB–1 GB 11.4 GB/s: 93 % of the 12.5 GB/s HDR100 line rate. The fabric and
NICs are sound.

*NCCL, one GPU per node, isend/irecv, 10 rounds* ([raw](../results/della/raw_results/a5_nccl_xnode/)):

| Setting | Log evidence | 1 GB | 256 MB | 16 MB | 1 MB |
|---|---|---|---|---|---|
| default (job 18306577, l09g5→l09g6) | `via NET/IB/0`, `GDR 0` | 193.7 ms, **5.5 GB/s** | 48.7 ms | 3.08 ms | 0.25 ms |
| `NCCL_NET_GDR_LEVEL=LOC` (GDR off) | `GDR 0` | 196.0 ms, 5.5 GB/s | 48.8 ms | 3.05 ms | 0.24 ms |
| `NCCL_NET_GDR_LEVEL=SYS` (job 18312279, l07g6→l09g7) | `via NET/IB/0/GDRDMA`, `GDR 1` | 100.7 ms, **10.7 GB/s** | 24.9 ms | 1.47 ms | 0.09 ms |

**Measured**: by default NCCL stages through host memory on these nodes and reaches 44 % of line rate; with GPUDirect
forced it reaches 85 %. *Proposed explanation*: GPU (NUMA 1) and NIC (NUMA 0) are on different sockets, beyond
NCCL's default GDR distance (PXB), so GDR is disabled unless requested; `nvidia_peermem` is loaded, so forcing it
works. The remaining 15 % against host RDMA is consistent with the GPU→NIC path crossing the socket interconnect
(not isolated: a NIC-local GPU was not available in these allocations). **Consequence for the campaign**: every
cross-node run sets `NCCL_NET_GDR_LEVEL=SYS` and records the transport line; a library that does not force it
(as SGLang's NIXL/UCX path appears not to, §2.4) runs host-staged.

### 2.4 SGLang prefill and decode on separate nodes: both engines use the HCA (measured, job 18307356)
Stack: prefill della-l09g5 GPU0 → decode della-l09g6 GPU0, sglang-router on the batch host, Qwen2.5-0.5B-Instruct,
`--enable-request-time-stats-logging`; probe of 4 requests at 512/2048/8192 prompt tokens, `max_tokens=32`
([raw](../results/della/raw_results/pd_check/)).

| Backend | Evidence of the path | TTFT 512 / 2048 / 8192 tokens | ITL p50 |
|---|---|---|---|
| Mooncake (`--disaggregation-ib-device mlx5_0`) | `Using RDMA transport`, `RDMA device: mlx5_0`, `registered 58 buffers` (GPU memory registered directly), decode `Received RDMA ready ACK` | 24.4 / 27.1 / 38.7 ms | 1.6–2.7 ms |
| NIXL (UCX, `UCX_NET_DEVICES=mlx5_0:1`) | UCX protocol tables: `rc_mlx5/mlx5_0:1`, "remote memory write by ucp_put* **from host memory** to cuda/dev" and "to host" — the sender side is host-staged | 25.0 / 25.7 / 37.1 ms | 1.7–2.7 ms |

Both run over real InfiniBand queue pairs (no TCP fallback, unlike Adroit).

**Per-request split from the prefill server's `Finish` lines** (`forward_entry_time`, `prefill_finished_time`,
`request_finished_ts`; the prefill request finishes when its KV transfer has completed). Mooncake run:

| prompt tokens | prefix cached | KV | compute (forward entry → prefill finished) | transfer (prefill finished → finished) | implied rate |
|---|---|---|---|---|---|
| 8192 | 2042 (first request) | 96 MB | 85.9 ms | **10.0 ms** | **9.1 GB/s** |
| 2047 | 507 (first) | 24 MB | 16.7 ms | 3.9 ms | 5.9 GB/s |
| 8192 | 8191 (repeats) | 96 MB | 20.5 ms | 2.1 ms | (overlapped, see below) |
| 512 | 511 (repeats) | 6 MB | 16 ms | 2.4 ms | — |

*Caveats found by this probe and fixed before the fairness runs*: (1) the probe prompts were identical per length, so
from the second request on the prefill's radix cache served them (`cached_input_len = input_len − 1`); for those
requests the KV transfer overlaps the 16–20 ms "forward" window and the 2 ms residue is not the transfer (96 MB in
2 ms would exceed the link). Only the first, uncached request per length measures compute and transfer separately:
**9.1 GB/s for 96 MB, about 75 % of the 12.5 GB/s line rate**, with compute of 86 ms for 6150 new tokens of the 0.5B
model. The trace client now gives every request a unique leading clause. (2) The engines' own `transfer_speed`
metric is not comparable between them (76 GB/s Mooncake vs 4.6 GB/s NIXL for the same 96 MB) and is not used.
*Not established*: the rate at other sizes without the cache, the NIXL split (same method, pending), and whether the
remaining 25 % is the cross-socket GPU-to-NIC path or per-page descriptor overhead (page size 1).

## 3. Cross-node contention (Phase B) — *blocks b1–b10, b1h, b4h done*

Harness: `benchmarks/xnode/xnode_tenants.py` driven by `run_xnode_sweep.py`; victim A on GPU 0 and competitor B on GPU 1 of
each node, both using the node's single HDR100 NIC (`mlx5_0`, NUMA 0; GPUs on NUMA 0/1). One NCCL communicator per flow,
`NCCL_P2P_DISABLE=1`, `NCCL_SHM_DISABLE=1`. Transport taken from the NCCL log of every run. In-job calibration of the
uncontended rate with a 10 s continuous 1 GB stream: 12.2 GB/s with GPUDirect (`NET/IB/0/GDRDMA`), 5.5 GB/s host-staged
(`NET/IB/0`). Three configurations per victim schedule: uncontended, paced to 1/2 of the calibrated rate (measured
fair-share baseline), and with the competitor. Tables: `processed_results/xnode_summary.csv`, `xnode_manifest.csv`
(per-run transport, NIC counter deltas); figure `figures/della/xnode_slowdown.png`.

### 3.1 One continuous competitor, GPUDirect transport (block b1, job 18320004, della-l08g1 -> della-l09g6)

**Hypothesis.** A single continuous competitor on the shared NIC slows the victim's transfers by more than the fair share
(2x) on the InfiniBand path. **Result: not supported.** For 64 MB, 256 MB and 1 GB victim transfers arriving every 0.5 s,
median completion time with one continuous 1 GB or 8 GB competitor is 1.90–1.99x the uncontended time, and within 2 %
of the *measured* paced fair-share baseline (ratio 0.995–1.02). The competitor's chunk size (1 GB vs 8 GB transfers) does
not matter at this granularity.

| victim | uncontended median (p99) | paced 1/2 link (config B) | with B continuous 1 GB | with B continuous 8 GB | ratio to measured fair share |
|---|---|---|---|---|---|
| 64 MB | 5.67 ms (7.78) | 10.5 ms | 10.8 ms (p99 11.7) | 10.8 ms (p99 12.3) | 1.02 / 1.02 |
| 256 MB | 21.9 ms (29.3) | 43.5 ms | 43.5 ms (p99 44.3) | 43.6 ms (p99 44.3) | 1.00 / 1.00 |
| 1 GB | 87.7 ms (96.6) | 175 ms | 174 ms (p99 175) | 175 ms (p99 176) | 0.995 / 0.997 |

The competitor received 9.5–11.6 GB/s while the victim was active (the victim occupies the link only part of the time),
and 12.2 GB/s alone. Tail latency under contention is *tighter* than uncontended (p99/median 1.01 vs 1.37 for 64 MB): the
uncontended tail is dominated by start-up jitter of the first transfers, the contended time by deterministic sharing.

**Evidence.** 13 runs, 29 clean arrivals each; all runs report `NET/IB/0/GDRDMA` (GPUDirect confirmed per run); NIC
counters on both nodes match the harness bytes to within 1 % for the competitor runs and show at most 0.08 GB/s of
traffic from other jobs (the first five runs overlapped the warm-up of fairness job 18320005 on della-l09g6 and other
users' jobs on the remaining GPUs; the nodes were not exclusive for this job). **Alternatives considered.** The 2x could be
the artefact of the victim and competitor having identical NCCL configurations (same QP count, same message size
class): blocks b2 (k flows / k queue pairs) and b5 (chunk size) test this. **Limitation.** One repetition, one node pair
(both SXM nodes), GPUDirect only; the host-staged repetition is block b1h (job 18320545). **Next.** b2–b3 (job 18320544),
b4–b6 and the host-staged blocks (18320545).


### 3.2 One competitor with several flows or several queue pairs (block b2, job 18320544, della-l09g6 -> della-l09g7, exclusive nodes)

**Hypothesis.** A tenant that opens k connections or k InfiniBand queue pairs (QPs) takes k/(k+1) of the link, so the
victim gets 1/(k+1) instead of its per-tenant share 1/2. **Result: supported for queue pairs, not for flows.** Victim:
256 MB every 0.5 s (30 arrivals). Competitor: continuous 1 GB transfers, either as k NCCL communicators ("flows", one
QP each by default) or as one communicator with `NCCL_IB_QPS_PER_CONNECTION=k`.

| competitor | victim median (p99) | slowdown vs uncontended (21.9 ms) | ratio to per-tenant fair share (measured paced 1/2, 43.5 ms) | measured paced 1/(k+1) run | competitor GB/s |
|---|---|---|---|---|---|
| 1 flow, 1 QP (b1) | 43.5 ms (44.3) | 1.98 | 1.00 | — | 10.5 |
| 2 flows | 44.1 ms (44.4) | 2.01 | 1.01 | 64.9 ms | 10.2 |
| 4 flows | 32.4 ms (34.3) | 1.48 | 0.75 | 108 ms | 6.5 |
| 8 flows | 54.8 ms (127) | 2.50 (p99 4.34) | 1.26 | 194 ms | 2.9 |
| 1 flow, 2 QPs | 63.5 ms (64.2) | 2.89 | 1.46 | 64.9 ms | 11.8 |
| 1 flow, 4 QPs | 101 ms (103) | 4.60 | 2.32 | 108 ms | 11.7 |
| 1 flow, 8 QPs | 166 ms (168) | 7.56 | 3.82 | 194 ms | 11.7 |

With k QPs the victim's completion time lands on the measured 1/(k+1) paced run (within 2–14 %): **the HCA arbitrates per
queue pair, not per tenant**, and the only difference from the b1 run is the environment variable. This is a tenant-relative
violation of 1.5x, 2.3x and 3.8x beyond the per-tenant fair share, with the competitor's own throughput unchanged
(11.7–11.8 GB/s). Opening k flows (k processes on the competitor's GPU, one communicator each) does *not* achieve this: the competitor's
throughput collapses (10.2 -> 6.5 -> 2.9 GB/s for 2, 4, 8 flows; the GPU time-slices the k processes' send kernels, §3.8 —
the first version of this section blamed NCCL proxy threads, a guess) and the victim is at or below
its fair share in the median, but with 8 flows the victim's tail grows to 4.3x (p99 127 ms) although the competitor gains
nothing. **Evidence.** All runs `NET/IB/0/GDRDMA`; NIC counters match the harness bytes to within 1 %; no other job on
either node (exclusive allocation). **Alternatives.** The 1/(k+1) law could be an artefact of NCCL's striping across QPs
rather than NIC arbitration; the host-staged repetition (b1h, job 18320545) and a Mooncake/NIXL competitor (Phase D reruns)
test whether the engine matters. **Limitation.** One repetition; one competitor tenant; QPs on the same HCA port.

**Repetition (job 18355193, della-l09g6 -> della-l09g7, exclusive).** The queue-pair results reproduce exactly: k = 2 / 4 / 8 QPs give 2.88x / 4.60x / 7.59x (first run 2.90x / 4.60x / 7.57x), paced 1/(k+1) baselines within 0.1 ms. The multi-communicator runs do not: with 4 and 8 communicators the competitor reached 10.4 and 6.6 GB/s in the repetition against 6.5 and 2.9 GB/s in the first run, and the victim's slowdown moved from 1.48x to 2.01x (4 flows) while staying 2.5x (8 flows). The collapse of a multi-communicator sender is therefore real but of variable magnitude (it depends on how the k proxy threads interleave), whereas per-QP arbitration is deterministic.

### 3.3 Small victim transfers under a bulk competitor (block b3, job 18320544)

**Hypothesis.** Small transfers (1, 4, 16 MB every 0.2 s, 60 arrivals) issued while a bulk competitor (continuous 1 GB or
8 GB) holds the link see more than 2x, because a whole competitor message is ahead of them. **Result: not supported.**

| victim | uncontended median (p99) | paced 1/2 | with B 1 GB | with B 8 GB | slowdown (median / p99) |
|---|---|---|---|---|---|
| 16 MB | 1.39 ms (1.50) | 2.30 ms | 2.55 ms (2.71) | 2.55 ms (2.71) | 1.84 / 1.81 |
| 4 MB | 0.332 ms (0.361) | 0.333 ms* | 0.479 ms (0.561) | 0.520 ms (0.679) | 1.44–1.57 / 1.55–1.88 |
| 1 MB | 0.172 ms (0.217) | 0.167 ms* | 0.155 ms (0.194) | 0.118 ms (0.133) | 0.90–0.69 (faster) |

\* The software pacer works in 4 MB chunks, so for transfers of at most 4 MB the paced run equals the uncontended run and
is not a fair-share baseline; the model N x alone applies. Competitor message size (1 GB vs 8 GB) does not matter, so the
victim is not waiting behind whole competitor messages: the HCA interleaves at a much finer granularity. Sub-millisecond
transfers are dominated by fixed costs (~0.1 ms) and are slightly *faster* when the link is busy (warm GPU/NIC state).
Competitor throughput 12.2–12.6 GB/s throughout.

### 3.4 Direction of the competitor (block b6, job 18334217, della-l08g3 -> della-l09g6, exclusive nodes)

**Hypothesis.** A competitor sending in the opposite direction over the same HCA does not slow the victim (full-duplex
link, as RQ7 on NVLink); a competitor sending both ways costs the victim its same-direction share. **Result: supported.**
Victim 256 MB every 0.5 s, GPUDirect, uncontended 21.9 ms:

| competitor (continuous 4 GB) | victim median (p99) | slowdown | ratio to measured fair share (1/2 link) | competitor rate |
|---|---|---|---|---|
| same direction (A -> B) | 43.6 ms (44.2) | 1.99x | 1.00 | 11.6 GB/s |
| reverse direction (B -> A) | 23.1 ms (24.7) | 1.05x | 0.53 | 11.9 GB/s |
| both directions (one communicator) | 33.6 ms (34.7) | 1.53x | 0.52 | 14.7 GB/s summed over both directions |

The reverse flow is essentially free (NIC counters: 216 GB received at node A while the victim sent 8.6 GB), so direction
is a dimension along which "sharing a NIC" is not contention at all. The bidirectional communicator costs the victim less
than a same-direction one (1.53x against 1.99x) because its send and receive sides are driven by one proxy thread and its
A -> B half gets less than a dedicated flow would (90.8 GB sent from A, 86.8 GB from B in the window, 7.3 GB/s each way).
**Evidence.** 4 runs, 29 arrivals each, `NET/IB/0/GDRDMA` in every run, exclusive nodes, counters on both nodes.
**Limitation.** One repetition. The run of this block in job 18320545 hung because the reverse-direction flow's TCP
rendezvous was hosted at the wrong node (rank 0 = sender hosts it); fixed in `xnode_tenants.py`, rerun here.

### 3.5 Host-staged transport: a victim and a competitor that both stage through host memory do not contend (blocks b1h, b4h, job 18334217, exclusive nodes)

**Hypothesis.** With the default NCCL transport (`NET/IB/0`, GPU -> pinned host buffer -> RDMA, 5.5 GB/s per flow,
§2.3) the one-competitor law of §3.1 holds at the host-staged rate: a victim slows to ~2x against a continuous
competitor. **Result: not supported — the victim is not slowed at all.** Uncontended host-staged victims run at
4.9–5.2 GB/s (64 MB 13.0 ms, 256 MB 49.7 ms, 1 GB 205 ms); a continuous 1 GB host-staged competitor leaves them at 13.2 /
49.8 / 198 ms (1.01x / 1.00x / 0.97x, p99 within 2 %), while the competitor itself keeps 5.1–5.4 GB/s. The paced baseline
(victim alone at half the host-staged rate, 2.7 GB/s) is 1.8–2.0x, so the victim sits at 0.48–0.55 of the "fair share" it
would be entitled to if the host-staged rate were the shared resource. It is not: two host-staged flows add up to
10.1–10.5 GB/s on the wire, under the 12.2 GB/s the link carries, so the bottleneck of this transport is each process's own
staging pipeline (device-to-host copy and proxy thread), a resource the tenants do not share. Four host-staged competitor
communicators (b1h `B4flows`) collapse to 2.3 GB/s in total (the §3.2 effect, now also at this transport) and cost the victim
1.07x. Bursty host-staged competitors (b4h, 250 ms and 50 ms on/off) cost 1.01x and 1.03x, the continuous one 1.05x with
random victim arrivals.

| victim (host-staged) | uncontended median (p99) | paced 1/2 host rate | with B continuous 1 GB host-staged | slowdown | wire total while both active |
|---|---|---|---|---|---|
| 64 MB | 13.0 ms (15.4) | 23.8 ms | 13.2 ms (13.2) | 1.01x | 4.9 + 5.2 = 10.1 GB/s |
| 256 MB | 49.7 ms (54.3) | 97.3 ms | 49.8 ms (51.5) | 1.00x | 5.1 + 5.4 = 10.5 GB/s |
| 1 GB | 205 ms (209) | 391 ms | 198 ms (201) | 0.97x | 5.0 + 5.1 = 10.1 GB/s |

**Consequence for the fairness question.** Which transport a tenant uses decides whether it is *in* the contention at all:
on this link a GPUDirect tenant and a GPUDirect neighbour share the wire exactly (§3.1), two host-staged tenants do not touch
each other, and the mixed cases are the interesting ones — a host-staged neighbour at 5.5 GB/s took almost as much from the
8B GPUDirect KV path as a saturating one (§5.2), and a GPUDirect neighbour hurt the NIXL path (§5.3). The right fair-share
baseline is therefore the share of the *wire*, not of the tenant's own uncontended rate; `xnode_analysis.py` reports both
(`fairshare_model_ms` uses the wire rate) and the host-staged rows above are the case where they differ. **Evidence.** 15
runs, 29–39 arrivals each, `NET/IB/0` (no GDRDMA) in every run, counters on both nodes, exclusive nodes. **Limitation.** One
repetition; the mixed case (GPUDirect victim vs host-staged competitor, and the reverse) is not in the NCCL harness yet and
is block b7 (§3.6). **Next.** §6 mechanisms.

### 3.6 Mixed transports and remedies (block b7, job 18349948, della-l09g6 -> della-l09g7, exclusive nodes)

**Hypotheses.** (i) A host-staged neighbour, although capped at 5.3 GB/s by its own pipeline, takes its full per-QP share
from a GPUDirect victim; a GPUDirect neighbour conversely cannot take from a host-staged victim what that victim does not
demand. (ii) The 1/(k+1) loss to a k-QP neighbour (§3.2) is removed by giving the victim the same number of QPs (QP
parity) and only reduced by bounding the neighbour's message size. **Result: both supported.** Victim 256 MB every 0.4 s,
uncontended 21.9 ms (GPUDirect) / 49.8 ms (host-staged); transports and QP counts verified per process in the NCCL logs
(the mixed runs show `NET/IB/0/GDRDMA` in the victim's processes and `NET/IB/0` in the neighbour's, or the reverse).

| victim | neighbour (continuous) | victim median (p99) | slowdown | ratio to measured fair share (1/2 of the victim's own rate) |
|---|---|---|---|---|
| GPUDirect | 1 GB GPUDirect, 1 QP (reference) | 43.4 ms (43.9) | 1.99x | 1.00 |
| GPUDirect | 1 GB **host-staged** (5.45 GB/s) | 39.0 ms (39.5) | **1.78x** | 0.90 |
| GPUDirect | 4 MB transfers, GPUDirect | 38.7 ms (39.4) | 1.77x | 0.89 |
| GPUDirect | 1 GB GPUDirect, **4 QPs** | 100.7 ms (102.8) | **4.60x** | 2.32 |
| GPUDirect | 4 QPs, 1 GB in 4 MB chunks | 86.0 ms (88.3) | 3.93x | 1.99 |
| GPUDirect **with 4 QPs** | 1 GB GPUDirect, 4 QPs | 43.6 ms (44.0) | **1.99x** | 1.01 |
| GPUDirect with 4 QPs | none | 21.8 ms (22.3) | 1.00x (vs 1 QP alone) | — |
| host-staged | 1 GB **GPUDirect**, 1 QP | 51.6 ms (66.0) | **1.04x** (p99 1.10x) | 0.52 |
| host-staged | 1 GB GPUDirect, **4 QPs** | 101.3 ms (102.6) | **2.04x** | 1.01 |

**A per-QP max-min model explains every row.** The HCA serves active queue pairs round-robin; a QP whose demand is below
its round-robin share keeps its demand, and the rest is shared by the others. A host-staged flow demands 5.3 GB/s, less
than half of the 12.3 GB/s wire, so it keeps 5.3 GB/s and the GPUDirect victim gets the remaining ~7 GB/s: 256 MB in
38–39 ms, as measured (1.78x). The same asymmetry protects a host-staged victim from a saturating GPUDirect neighbour
(1.04x): its 5 GB/s is below its per-QP share, so it is served in full and the neighbour absorbs the loss. That protection
ends exactly when the share falls below the demand: against a 4-QP neighbour the victim's single QP is one of five, 12.3/5
= 2.45 GB/s (predicted 109 ms, measured 101 ms, i.e. 2.65 GB/s), and the host-staged victim is slowed 2.04x, the
GPUDirect one 4.60x. A neighbour sending 4 MB messages costs the GPUDirect victim 1.77x: bounded messages reduce the
neighbour's own throughput more than the victim's loss, so message size is not what the victim pays for at this scale.

**Remedies.** *QP parity* — giving the victim the same four QPs — restores the victim to exactly its paced fair share
(1.99x, ratio 1.01) at no uncontended cost (21.8 vs 21.9 ms alone). *Bounding the multi-QP neighbour's messages* to 4 MB
reduces the loss from 4.60x to 3.93x only (the victim still holds one QP in five; chunking just adds per-message
overhead to the neighbour). So the mechanism that suffices against lane multiplication on this fabric is one that equalises
the number of arbitration lanes per tenant — or, equivalently, makes the HCA arbitrate per tenant rather than per QP — not
one that shapes message sizes. **Evidence.** 13 runs, 29 arrivals each, exclusive nodes, per-process NCCL logs, counters
on both nodes; calibration in this job 12.27 GB/s GPUDirect, 5.32 GB/s host-staged. **Alternatives considered.** The
host-staged neighbour's smaller cost (1.78x vs 1.99x) could be the lower load rather than the max-min effect; the §3.4
bidirectional run (1.53x at ~7 GB/s same-direction demand) and this row fall on the same max-min curve (victim rate =
wire minus the neighbour's demand), which the load-only reading does not predict for the host-staged *victim* (1.04x).
**Limitation.** One repetition; QP parity tested only at k = 4. **Next.** The same remedies in the serving system
(Mooncake / NIXL QP counts) once the 8B diagnostic (job 18349950) has located where its 80–90 ms per request arise.

**Repetition (job 18355193).** All 13 b7 runs repeated: every slowdown within 0.06 of the first run (host-staged neighbour 1.72x vs 1.78x; host-staged victim vs GPUDirect neighbour 0.97x vs 1.04x, vs 4-QP neighbour 1.92x vs 2.04x; QP parity 1.99x both times; 4 MB bounds 3.94x vs 3.93x; `Bqp4` 4.60x both times).

### 3.7 Fabric service levels as a per-class fair share; QP parity at k = 8 (block b8, job 18355669, della-l08g4 -> della-l08g6, exclusive nodes)

**Hypotheses.** (i) If the subnet manager maps InfiniBand service levels (SL) to distinct virtual lanes, a victim on SL 1 is
arbitrated as a class of its own against a neighbour on SL 0, whatever the neighbour's QP count; the traffic class
field (TC) has no such effect on InfiniBand. (ii) QP parity restores the fair share at k = 8 as it did at k = 4, and
partial parity gives the victim its QP fraction. **Result: both supported.** Victim 256 MB every 0.35 s, GPUDirect,
uncontended 21.9 ms (identical on SL 1); settings verified per process in the NCCL logs (`NCCL_IB_SL set by environment
to 1`, `NCCL_IB_TC ... 106`, `NCCL_IB_QPS_PER_CONNECTION ... 2/4/8`).

| victim | neighbour (continuous 1 GB, SL 0) | victim median (p99) | slowdown | ratio to measured 1/2-link share | predicted by per-QP max-min |
|---|---|---|---|---|---|
| SL 0, 1 QP | 4 QPs | 100.3 ms (101.9) | 4.59x | 2.32 | 1/5 of the wire: 4.9x |
| **SL 1**, 1 QP | 4 QPs | **46.1 ms (47.0)** | **2.11x** | 1.06 | — (per-class: 2x) |
| SL 1, 1 QP | 1 QP | 43.6 ms (44.1) | 1.99x | 1.01 | 2x |
| TC 106, 1 QP | 4 QPs | 100.4 ms (102.7) | 4.59x | 2.32 | 4.9x |
| SL 0, 1 QP | 8 QPs | 166.2 ms (168.2) | 7.60x | 3.84 | 1/9: 8.9x |
| SL 0, **8 QPs** | 8 QPs | 43.6 ms (44.1) | **1.99x** | 1.01 | 2x |
| SL 0, 2 QPs | 8 QPs | 97.1 ms (97.9) | 4.44x | 2.24 | 2/10 of the wire: 5x |

**A service level of its own gives the tenant a per-class share that lane multiplication cannot dilute.** Against the 4-QP
neighbour the SL 1 victim gets 46 ms instead of 100 ms, within 6 % of its paced half-link time; against a 1-QP neighbour it
gets exactly the same 2x as on SL 0, so the service level does not grant priority, it makes the arbiter share between
*classes* first (SL 0 and SL 1 at equal weight) and between QPs only inside a class. Whether that arbiter is the sending
HCA's virtual-lane arbitration on the saturated egress link or the switch's cannot be told from end-host counters; either
way it is fabric QoS configured by the subnet manager (which evidently maps SL 1 to its own VL here), not an end-host
mechanism. The TC field is inert on this InfiniBand fabric, as expected (it carries DSCP/ECN meaning on RoCE). QP parity
is exact at k = 8 as at k = 4, and partial parity gives the victim close to its QP fraction (2 of 10 lanes: 4.44x measured,
5x predicted; the victim's QPs are slightly favoured, as in every k-QP run).

**Consequence for the fairness question.** Two mechanisms restore a tenant's fair share against a neighbour that multiplies
lanes on this fabric, and both are per-tenant arbitration in disguise: equalising the number of lanes per tenant
(end-host, requires knowing the neighbour's QP count, or a per-tenant QP budget enforced for everyone), or mapping tenants
to distinct service levels (fabric, limited to the SL/VL classes the subnet manager provides, at most 15 — a per-class, not a
per-tenant, abstraction). Bounded messages and traffic classes do not. **Evidence.** 10 runs, 29 arrivals each, exclusive
nodes, per-process NCCL logs, counters on both nodes; LIDs 0xd2 / 0xd4, SM LID 0xba, 100 Gb/s 2X HDR. **Limitation.** One
repetition; SL 1 only here — block b10 (§3.8) adds SL 2 and finds it arbitrated together with SL 0, so this fabric exposes two
usable classes among SL 0–2; the serving-side
counterpart (`MC_IB_SL=1` for the KV engine, job 18355671) is in §6. **Next.** §6.

### 3.8 Two tenants inside one service-level class against a lane-multiplying third (blocks b9 and b10, jobs 18358312 and 18364699, exclusive nodes)

**Hypothesis (the discriminating test of §8 Q7).** With tenants A and A2 on service level 1 and a 4-QP tenant B on service
level 0, the class protects A against B (§3.7) but not against A2: inside the class the HCA is back to per-QP arbitration,
so A2 adding lanes should cost A as much as B's lanes did without classes. Predictions from per-QP / per-class max-min for
A's 256 MB (12.27 GB/s wire, 21.9 ms alone): three tenants with one lane each, A at 1/3 of the wire (65 ms); all on SL 0 with
B at 4 QPs, 1/6 (131 ms); A + A2 on SL 1, 1/4 (87 ms); A2 with 4 QPs inside the class, 1/10 (219 ms); equal lane budget
(4 QPs each), 1/3; one class per tenant (SL 1 / SL 2 / SL 0), 1/3 if SL 2 is a class of its own.

**Configuration (b10).** Three tenants, one process per GPU: A (victim, GPU 0, 256 MB every 0.25 s, 29 arrivals), A2
(continuous 1 GB, GPU 2 — the other socket; the job took all four GPUs, `--gres=gpu:4`) and B (continuous 1 GB, GPU 1); SL
and QP count per process verified in the NCCL logs (`NCCL_IB_SL set by environment to 1/2`, `NCCL_IB_QPS_PER_CONNECTION
set by environment to 4` in exactly the intended processes). della-l09g4 -> della-l09g7. Paced references: 1/2 of the wire
43.3 ms (1.98x), 1/3 64.9 ms (2.97x). A2 alone on GPU 2 moves 10.6 GB/s (cross-socket GPUDirect; 12.27 from GPU 0/1), enough
to take any share up to that.

| configuration (b10) | A median (p90) ms | slowdown | predicted | A2 / B GB/s while A sends |
|---|---|---|---|---|
| A vs A2, 1 QP each (N = 2 reference) | 43.4 (44.0) | **1.98x** | 2x | 9.5 / — |
| A, A2, B: 1 QP each | 65.4 (65.8) | **2.99x** | 3x | 5.4 / 5.5 |
| no classes, B with 4 QPs | 124.8 (125.5) | **5.71x** | 6x | 2.4 / 8.8 |
| A + A2 on SL 1 (1 QP each), B 4 QPs on SL 0 | 85.9 (86.2) | **3.93x** | 4x | 4.8 / 6.3 |
| A (1 QP) + A2 (4 QPs) on SL 1, B 4 QPs on SL 0 | 193.9 (196.0) | **8.87x** | 10x | 5.1 / 6.1 |
| A, A2, B: 4 QPs each (equal lane budget) | 65.1 (65.8) | **2.98x** | 3x | 5.5 / 5.5 |
| A on SL 1, A2 on SL 2, B 4 QPs on SL 0 | 45.6 (46.0) | **2.08x** | 3x if SL 2 is a class | 2.3 / 8.1 |
| control: A2 and B as two processes on GPU 1, 1 QP each (b9 layout) | 44.0 (44.3) | **2.01x** | 3x | 5.3 / 5.3 |

**Result.** (i) *Per-QP max-min holds for three tenants*: one lane each gives exactly 1/3 (2.99x), four lanes each exactly
1/3 (2.98x), and a 4-lane third tenant pushes the 1-lane victim to 1/6 (5.71x, 0.95 of the prediction) while taking 3.7x
the throughput of the other 1-lane tenant (8.8 vs 2.4 GB/s) — the lane rule applies between continuous flows as well as to
the bursty victim. (ii) *A class protects against the other class only.* A and A2 on SL 1 receive the class half (B is held
at 6.3 GB/s) and split it per lane: 1/4 exactly (3.93x). When A2 brings four lanes into the class, B is still held at 6.1
GB/s but A falls to **1/10 of the wire (8.87x, 0.89 of the prediction)**: the class protection against B is undone from
within, and a victim on a shared service level is worse off than with no classes at all (5.71x). This is the measured
answer to Q7: inside a class the arbiter's key is the lane, and nothing represents the tenant. (iii) *One class per tenant
runs out of classes.* SL 2 is not a class of its own on this fabric: A2 on SL 2 received 2.3 GB/s against B's 8.1 (the 1:4
lane ratio of a shared class), i.e. SL 2 is arbitrated together with SL 0, while A alone on SL 1 took the whole SL 1 half
(2.08x — more than its 1/3, at A2's expense). The subnet manager's SL-to-VL map decides how many classes exist (two among
SL 0–2 here) and the class share is fair per class, not per tenant. (iv) *An equal lane budget* restores the exact share
(2.98x), but only because every tenant was configured to it. (v) *The b9 control*: with A2 and B as two processes on one
GPU the victim gets 1/2 (2.01x) instead of 1/3 — the GPU time-slices the two processes and together they present about one
tenant's demand (5.3 GB/s each, 11.9 together when A is idle; 12.27 for one process alone), which is the confound of b9.

**b9 (job 18358312, della-l08g5 -> della-l09g7): the first attempt, confounded.** The allocation had two GPUs per node, so A2
and B shared GPU 1 and each was capped at 5.2–5.8 GB/s whatever its QP count or service level; every three-tenant result was
compressed towards the 1/3 share — `A_A2_Bqp4` 2.69x, `Asl1_A2sl1_Bqp4` 2.07x, `Asl1_A2sl1qp4_Bqp4` 2.77x, `Aqp4_A2qp4_Bqp4`
1.96x, `Asl1_A2sl2_Bqp4` 2.03x (victim period 0.3 s; references 1.98x / 2.97x). The predicted order survived (1/3 = 1/3 <
1/4 < 1/6 < 1/10 appeared as 1.96 ≈ 2.03 < 2.07 < 2.69 < 2.77), the magnitudes did not; b10 reproduces the order with the
predicted magnitudes. **Reinterpretation of §3.2's multi-communicator collapse.** The harness runs each "flow" of a tenant
as its own process on the tenant's GPU, so the k-flow competitor of §3.2 (10.2 -> 6.5 -> 2.9 GB/s for 2, 4, 8 flows) and the
four host-staged flows of §3.5 (2.3 GB/s) were k time-sliced processes on one GPU; the collapse is the GPU's time slicing of
their send kernels, not a NIC or proxy-thread effect, and its run-to-run variability (§3.2 repetition) is the variability of
the slice schedule. It does not affect any single-process result (every per-QP, service-level, transport and direction
measurement in §3.1–3.7), and the k-QP competitor is the right model of a lane-multiplying tenant.

**Evidence.** Per-process NCCL logs (`xnode_b9/`, `xnode_b10/*_nccl.*.log`); per-message timings of A2 and B (`*_A2.csv`,
`*_B.csv`); `nvidia-smi topo -m` with four GPUs in the b10 job log (GPU 2/3 on NUMA 1; `job_18364699_env.txt`); compute
mode Default (`environment/della/della-l08g5`); 9 + 11 runs, 29 arrivals each; counters on both nodes. **Alternatives.** A2's
cross-socket path (10.6 GB/s ceiling) could lower A2's demand below its share only above 10.6 GB/s, which no configuration
reaches; the 5–11 % shortfall from the 1/6 and 1/10 predictions is in the direction of the victim getting slightly more than
its lane share, as in §3.2 (0.92–0.96 of 1/(k+1)). **Limitations.** One repetition of each block; SL 2's behaviour is known
only as observed arbitration (the SM's map is not visible, §7.7); two nodes, so no fan-in. **Next.** Incast (>= 3 nodes).

## 4. Same-node reproduction (Phase A6, job 18320009, della-l08g1 GPU 0 -> GPU 1, NV4 NVLink 94 GB/s)

The Adroit sweep drivers ran unchanged (`rq2`, `rq3`, `rq7`, `rq4b`, NCCL phase 2); tables `processed_results/rq2_summary.csv`,
`rq3_summary.csv`, `rq7_direction.csv`, `rq4b_queue_summary.csv`, `phase2_summary.csv`; figures `figures/della/`. Baseline drift over
the 40-minute job: 256 MB medians within 1.9 %, 1 GB within 5.5 % (`drift_baselines.csv`). Another user's single-GPU job was
on the node (recorded in `logs/job_18320009_env.txt`); the pair's NVLink is private to it.

* **One competitor (RQ2), copy engines.** Continuous 1/4/8 GB competitor: 64 MB victim 1.57–1.68x, 256 MB 1.88–1.93x,
  1 GB 1.95–1.96x; competitor started before the victim 1.9–2.0x; 25 % / 50 % duty cycles: median 1.0x, p99 1.7–2.3x.
  Nothing above 2x: the copy-engine path shares an NVLink pair fairly, as on Adroit's PCIe path.
* **Streams vs processes (RQ3).** k competing *processes* leave the victim exactly 1/(k+1) of the link (0.500, 0.333,
  0.200, 0.111 for k = 1, 2, 4, 8); k *streams* inside one competing process leave it 0.48–0.50 whatever k. The same
  structure as the queue-pair result across nodes (§3.2): the fabric arbitrates per endpoint (process/context, queue
  pair), not per tenant, and a tenant multiplies its share by multiplying endpoints.
* **Direction (RQ7).** Competitor in the same direction 1.89–1.95x; reverse direction 1.00x (NVLink is full duplex);
  both directions 1.87–1.96x.
* **Head-of-line blocking and chunking (RQ4b).** 64 MB victim behind an 8 GB bulk transfer on one engine: 73.6 ms
  (99x its 0.74 ms); a second stream does not help (62.7 ms, 85x); chunking the bulk transfer does: 64 MB chunks 1.17 ms
  (1.57x) at 2 % cost to the bulk tenant, 16 MB chunks 0.83 ms (1.12x) at 9 %, 4 MB 1.03x at 34 %.
* **NCCL transports (phase 2; jobs 18320009 and 18326333, `processed_results/phase2_summary.csv`).** Victim 256 MB / 1 GB every
  0.5 s against one continuous 1 GB competitor on a second communicator, three transports forced by environment:

  | transport (log line) | alone 256 MB / 1 GB | one competitor, same direction | reverse direction | 4 competing tenants (256 MB; fair share 1/5 = 5x) |
  |---|---|---|---|---|
  | `P2P/CUMEM/read` (SM kernels, NVLink) | 2.9 / 12.1 ms | **4.09x / 5.71x** (p99 11.1x / 11.5x) | 2.29x / 4.22x | **27.5x** (p99 30.8x), competitors 42 GB/s |
  | `SHM/direct/direct` (host memory) | 50.8 / 205 ms (5.3 GB/s) | 7.5x / 2.2x (p99 11.4x / 11.3x) | 3.6x / 2.2x | 5.8x (p99 27x) |
  | `NET/IB/0/GDRDMA` (HCA loopback, same node) | 33.5 / 117 ms (8–9 GB/s) | 6.0x / 2.0x (p99 8.3x / 7.9x) | 6.1x / 2.4x | 16.9x (p99 39x) |

  Every NCCL transport exceeds the per-tenant fair share with a single competitor, and the reverse direction is not free
  although NVLink and the HCA are full duplex: the contention is in NCCL's kernels and proxy threads, not on the link. Four
  competing tenants push the victim far beyond 1/(N) (27x on P2P against a 5x fair share). The copy-engine path in the
  bullets above and the cross-node single-QP path (§3.1) are fair; the kernel-driven transport is the same-node mechanism
  that violates isolation, reproducing Adroit. (Many `shm`/`ib` arrivals were issued late because the previous transfer was
  still in flight; medians are over all trials, `n_late` in the table. The first attempt at the 4-tenant P2P run hung and
  was rerun.)

## 5. Disaggregated inference under contention and per-token fairness (Phase D) — *complete for two nodes, incl. neighbour diagnostic*

Stack: SGLang 0.5.23, prefill on della-l09g6 GPU 0, decode on della-l09g7 GPU 0, router on the batch host, exclusive
nodes; Qwen2.5-0.5B (12 KiB of KV per token), triton attention backend. Tenant A: Poisson 1 req/s, prompts 512 / 2048 /
8192 tokens cycled, 48 output tokens, 90 s (86 requests). Conditions: `alone`, `nic1` / `nic4` (1 or 4 NCCL flows between
GPU 1 of the two nodes, same direction as the KV traffic), `tenantB` (B: Poisson 2 req/s, 16 k-token prompts, 8 output
tokens through the same stack), `alone2`. Jobs 18320542 (Mooncake, RDMA, GPU memory registered) and 18320543 (NIXL/UCX,
sender host-staged). Analysis `analysis/pd_fairness.py` (prefill and decode logs joined through `bootstrap_room`: the
router gives the two halves of a request different rids); tables `pd_fair_*` and `pd_fair_nixl_*`; figures
`pd_fair_first_token_cdf.png`, `pd_fair_nixl_first_token_cdf.png`.

**Two defects of this first round, both now fixed for the reruns.** (1) The conditions replayed the *same* trace, so from
the second condition on every request of A was served from the prefill's radix cache (`cached_input_len = input_len - 1`
for 100 % of A's requests in `nic1`, `nic4`, `tenantB`, `alone2`; 0 % in `alone`). `alone` therefore measures uncached
prefill (8 k tokens: 132 ms first token = 115 ms forward + overlapped KV send) and is not the baseline for the other
conditions; `alone2` (cached, uncontended) is, and all comparisons below use it. B's requests were new and uncached. The
trace client now adds a per-run nonce to every prompt. (2) The NIC-delta line printed by the job used wrong fields
(raw counter files are correct and were used here).

**NIC saturation does not touch the KV path of a tenant below its share (negative result).** With one competitor flow
sustaining 12.24 GB/s over GPUDirect for the whole 130 s window (1.6 TB on the wire, counters on both nodes), A's first-token
time for 8 k-token prompts is 39.1 ms median / 48.7 ms p99 (Mooncake) against 40.8 / 50.3 ms uncontended; 512- and
2 k-token prompts likewise unchanged; later tokens unchanged (violation rate 0.2 % at delta = 0, 0 % at delta >= 50 ms).
Four competitor flows (9.9 GB/s in the Mooncake run; only 4.2 GB/s in the NIXL run, the multi-communicator collapse of
§3.2) give the same picture. NIXL shows a small effect for 8 k prompts under `nic1`: 42.5 vs 39.5 ms median (1.08x), its
transfer tail 5.5 vs 2.1 ms. Interpretation: in the cached regime the 96 MB KV send takes ~21 ms (4.6 GB/s effective,
layer-wise pipelined), below the 6 GB/s fair share, so per-QP arbitration leaves it unharmed; this is consistent with §3.1
and does not yet test a tenant whose transfer demand approaches its share (the 8B rerun does: 1.15 GB per 8 k prompt).

**A heavy inference co-tenant produces large per-token violations through the prefill scheduler, not the network.**
B's 16 k-token uncached prefills take 405 ms median (triton backend) at 2 req/s, i.e. the prefill GPU is busy most of the
time; A's median first-token time is unchanged for 512- and 8 k-token prompts (40 ms) but its p99 is 850–970 ms, its
prefill queueing p99 350–520 ms, and the four 2 k-token requests that were co-batched with a B chunk took 236 ms (9.2x).
Violation rates of A (baseline alone2 + (N-1) x transfer_alone, N = 2): delta = 0: 42 %; 25 ms: 40 %; 50 ms: 34 %;
100 ms: 32 %; 250 ms: 21 %; 500 ms: 8–9 %; 1000 ms: 1.2 % (both backends within 2 points). KV bytes on the wire during
`tenantB`: 39 GB in 90 s = 0.43 GB/s, 3.5 % of the link. This is the FairInference "non-delta-fair scheduler" case (FCFS
chunked prefill), not communication interference; the extended (transfer-stage) contract is not exercised by it.

### 5.2 Qwen3-8B, Mooncake, unique prompts (job 18326437, della-l09g4 prefill -> della-l09g6 decode, exclusive nodes)

Same trace for A (1 req/s, 512 / 2 k / 8 k prompts); KV 144 KiB per token, so 78 MB / 300 MB / 1.15 GB per request
(45.9 GB on the wire in the 90 s uncontended window). Every request of every condition was uncached (`cached` = 0; the
per-run nonce works). Conditions in order: `alone`, `nic1` (one GPUDirect NCCL flow, 12.3 GB/s, 1.6 TB in the window),
`nic1h` (host-staged NCCL flow, 5.5 GB/s, 0.72 TB), `nicburst` (GPUDirect flow, 50 ms on / 50 ms off, 1.42 TB), `nic4`,
`tenantB` (B: 0.5 req/s, 8 k prompts, 31 requests, prefill 790 ms each), `alone2`. Baseline `alone2`; `alone` agrees with it
to 2 % at the median but carries a first-condition tail (p99 2.6 s vs 1.4 s, 7 % of its requests > 1 s late even against
`alone2`), so the first condition of a job is again not used as the baseline. Tables `pd_fair_8b_*`.

| A's prompt | uncontended: first token = prefill forward + exposed KV tail | `nic1` 12 GB/s GPUDirect | `nic1h` 5.5 GB/s host-staged | `nicburst` | `nic4` | `tenantB` |
|---|---|---|---|---|---|---|
| 512 tok (78 MB KV) | 304 ms = 110 + 10 | 390 ms = 204 + 16 (**+86 ms, 1.28x**) | 376 = 186 + 14 (+72) | 366 (+62) | 394 (+90) | 612 (+308, queueing) |
| 2 k tok (300 MB) | 204 ms = 187 + 28 | 222 = 211 + 51 (+18, 1.09x) | 219 (+15) | 222 (+18) | 225 (+21) | 433 (+229) |
| 8 k tok (1.15 GB) | 816 ms = 787 + 68 | 903 = 876 + 157 (+87, 1.11x) | 885 (+69) | 896 (+80) | 901 (+85) | 926 (+110) |

SGLang sends each layer's KV while the next layer computes, so under contention the cost appears mostly as a longer prefill
"forward" (the pass waits for its sends) plus a longer exposed tail. Per-token violation rates of A against
T^ISO = T^alone2 + (N-1) x exposed tail (first token / later tokens):

| delta | `nic1` | `nic1h` | `nicburst` | `nic4` | `tenantB` |
|---|---|---|---|---|---|
| 25 ms | 15 % / 13 % | 13 % / 11 % | 15 % / 12 % | 13 % / 11 % | 42 % / 41 % |
| 50 ms | 14 % / 12 % | 3.5 % / 1.4 % | 8 % / 6 % | 12 % / 10 % | 40 % / 41 % |
| 100 ms | 2.3 % / 1.2 % | 2.3 % / 1.2 % | 3.5 % / 1.2 % | 2.3 % / 1.2 % | 38 % / 39 % |
| 250 ms | 1.2 % / 0.9 % | 1.2 % / 0.9 % | 1.2 % / 0.9 % | 1.2 % / 0.9 % | 33 % / 28 % |
| 1000 ms | 0 | 0 | 0 | 0 | 19 % / 15 % |

**What the network competitor does (corrected by §5.4).** A saturating single-QP competitor costs A's 8 k-token requests +86 ms (paired per-request difference, median; p90 +90), its 2 k requests +22 ms and its 512-token requests +6 ms at the median but +88 ms at p90. The medians in the table above are of bimodal distributions for the 512- and 2 k-token rows (a short request whose KV send waits behind a long one of the same tenant, §5.4), so the row "+86 ms, 1.28x" for 512 tokens and the "~9x in the communication stage" drawn from it in the first version of this section were artefacts of comparing mixture medians; the paired table `pd_fair_8b_paired.csv` replaces them. The costs are what per-QP max-min sharing of the *largest* transfer predicts (1.15 GB at half the wire = +95 ms; 300 MB = +24 ms; 78 MB = +6 ms), inherited by the short requests queued behind it. The host-staged competitor at 5.5 GB/s costs +69 ms (predicted +75 for a 6.8 GB/s remainder), 50 ms bursts +81 ms, four communicators +84 ms. The per-token consequence: 14 % of A's tokens more than 50 ms late, 2 % more than 100 ms.

**What the inference co-tenant does (large, compute-side).** B's 790 ms prefills at 0.5 req/s (prefill GPU ~40 % busy, 0.6
GB/s of KV) push 33 % of A's tokens more than 250 ms and 19 % more than 1 s beyond the baseline, through prefill
queueing (A's queue p99 0.5–0.8 s); A's exposed KV tail also doubles (130 vs 68 ms for 8 k) because B's 1.15 GB sends
share the HCA. B itself: first token 1.4 s median, 3.1 s p99.

**Reruns of the 0.5B round** with unique prompts and the two extra conditions: 18326438 (Mooncake) and 18326439 (NIXL), both in
§5.3.

### 5.3 Qwen2.5-0.5B rerun with unique prompts, Mooncake (job 18326438, della-l09g6 prefill -> della-l09g7 decode, exclusive nodes)

Same seven conditions as §5.2 (`alone`, `nic1`, `nic1h`, `nicburst`, `nic4`, `tenantB` with B at 2 req/s and 16 k-token
prompts as in round 1, `alone2`); every request of every condition uncached (`cached` = 0), 3.8 GB of KV on the wire in each
A-only window (6 / 24 / 96 MB per 512 / 2 k / 8 k prompt), no co-tenant job on either node (`logs/job_18326438_env.txt`).
`alone` and `alone2` agree to 1 ms at every prompt length (17.3 / 32.4 / 133 ms vs 18.1 / 33.1 / 136 ms), so this job has no
first-condition artefact and `alone` is the baseline; `alone2` against it still shows 59 % "violations" at delta = 0 and 1.2 %
at 50–100 ms, which is the noise floor of the metric (one or two late requests in 86). Tables `pd_fair_v2_*`, figure
`pd_fair_v2_first_token_cdf.png`.

| A's prompt (KV) | uncontended: first token = prefill forward + exposed KV tail | `nic1` 12 GB/s GPUDirect | `nic1h` 5.5 GB/s host-staged | `nicburst` | `nic4` | `tenantB` |
|---|---|---|---|---|---|---|
| 512 tok (6 MB) | 17.8 ms = 10.3 + 2.9 | 17.4 = 10.3 + 3.1 (0.99x) | 17.8 (1.00x) | 18.0 (1.02x) | 18.0 (1.01x) | 119 (6.7x, p99 869) |
| 2 k tok (24 MB) | 32.4 ms = 23.7 + 4.7 | 33.3 = 25.1 + 6.3 (1.03x) | 33.9 (1.04x) | 34.6 (1.04x) | 34.4 (1.04x) | 65 (2.0x, p99 926) |
| 8 k tok (96 MB) | 132.8 ms = 115.9 + 2.7 | 132.6 (0.99x) | 132.9 (1.00x) | 132.5 (1.00x) | 132.0 (0.99x) | 205 (1.5x, p99 985) |

(Medians of the 25-request bucket at each length; the 1–4 requests whose nonce tokenised to one token less are listed
separately in the tables. The 8 k exposed tail is *smaller* than the 2 k one because the layer-wise pipeline hides more of
the send when each layer's compute is longer.)

**Network competitors: nothing beyond the fair-share allowance, in every form tested (negative result, now with uncached
transfers).** The exposed KV tail grows by 0.2–2 ms (1.1x–1.4x of a 3–5 ms stage), i.e. less than the one-neighbour
allowance of one extra transfer time, and the first token moves by at most 2 ms at the median. Violation rates of A against
T^ISO = T^alone + (N-1) x exposed tail are **0 % at every delta >= 25 ms for `nic1`, `nic1h`, `nicburst` and `nic4`**
(first and later tokens); at delta = 0 they are 2–12 % (51–62 % against the uncontended run, which is what millisecond-scale
jitter looks like against a reference measured once). This confirms the round-1 negative result without the prefix-cache
defect, and it is the cleanest statement so far of the condition under which simple fair sharing suffices: when a tenant's
transfer stage is a few milliseconds and well below its share, a saturating neighbour on the same HCA — GPUDirect or
host-staged, continuous or 50 ms bursts, one flow or four — is invisible to its tokens.

**The contrast with the 8B run (resolved in §5.4).** The same competitor costs the 8B tenant 80–90 ms per 8 k request and the 0.5B tenant at most 2 ms because the cost is the bandwidth share of the tenant's largest transfer: 1.15 GB at half the wire is +95 ms and is only partly hidden behind 790 ms of prefill compute, 96 MB at half the wire is +8 ms and is hidden entirely behind 116 ms of compute by the layer-wise pipeline (per layer 4 MB in 0.66 ms against 4.8 ms of compute).

**Inference co-tenant: larger violations than in round 1, because A's own prefills are now real.** B's 16 k-token uncached
prefills (405 ms each at 2 req/s, prefill GPU ~80 % busy) queue A's prefills behind them: A's prefill queueing p99 is
510 ms at every prompt length, co-batched requests see their forward pass stretched 3–5x (54 ms instead of 10 ms for 512
tokens), and A's first-token p99 is 0.87–0.98 s. Violation rates of A: delta = 0: 56 %; 25 ms: 52 %; 50 ms: 49 %; 100 ms:
41 %; 250 ms: 29 %; 500 ms: 13 %; 1000 ms: 1.2 % (round 1 with cached prefills: 21 % at 250 ms). KV bytes of both tenants on
the wire: 39 GB in 90 s = 0.43 GB/s, 3.5 % of the link; the network is not the mechanism, FCFS chunked prefill is.

**NIXL/UCX rerun (job 18326439, della-l08g3 prefill -> della-l09g6 decode, exclusive nodes; tables `pd_fair_nixl_v2_*`,
figure `pd_fair_nixl_v2_first_token_cdf.png`).** Same seven conditions, all uncached, 3.8 GB of KV per A-only window;
`alone` and `alone2` agree to 1.4 ms. Uncontended first token 16.2 / 31.8 / 134.2 ms with an exposed KV tail of 2.5 / 4.3 /
2.2 ms (512 / 2 k / 8 k). The NIXL path reacts to the competitor where Mooncake did not, but still inside the allowance:

| A's prompt | uncontended tail | `nic1` 12 GB/s GDR | `nicburst` | `nic1h` 5.5 GB/s | `nic4` (4 communicators, 6.8 GB/s) | first token under `nic1` |
|---|---|---|---|---|---|---|
| 512 tok | 2.5 ms | 3.4 (1.3x) | 3.5 | 3.0 | 3.4 | 18.1 vs 16.2 ms (1.07x) |
| 2 k tok | 4.3 ms | 7.9 (1.8x) | 8.2 | 6.0 | 6.0 | 35.0 vs 31.8 ms (1.12x) |
| 8 k tok | 2.2 ms | 5.4 (2.4x) | 5.1 | 2.4 | 2.3 | 136.3 vs 134.2 ms (1.02x) |

The exposed transfer stage grows by 3–4 ms under a saturating GPUDirect neighbour, continuous or bursty alike, which for the
8 k prompt is 2.4x its uncontended value — beyond the 2x bandwidth share, the same sign as the 8B result, at a scale that
costs no token more than a few milliseconds (0 % violations at delta >= 25 ms, 8–35 % at delta = 0 against 79 % for the
uncontended repeat). Unlike the 8B run, the host-staged neighbour at 5.5 GB/s and the four-communicator neighbour (which
collapses to 6.8 GB/s, 0.89 TB in the window, the effect of §3.2) inflict less than half of that: here the inflation
tracks the competitor's offered load. Mooncake's transfer stage under the same `nic1` competitor grew by 0.2–1.7 ms and not
at all for 8 k prompts, so of the two KV engines the UCX one is the more exposed at this scale; both stay within the
one-neighbour allowance. Co-tenant B (NIXL): first-token medians 3.4x / 5.3x / 1.5x, p99 0.9–1.0 s, queueing p99 515–521 ms,
violations 54 % at 25 ms, 50 % at 50 ms, 42 % at 100 ms, 29 % at 250 ms, 15 % at 500 ms, 1.2 % at 1 s — within 3 points
of the Mooncake run at every delta, as expected for a scheduler-side mechanism.

### 5.4 Qwen3-8B diagnostic: load, message size and queue pairs of the neighbour (job 18349950, della-l09g6 prefill -> della-l09g7 decode, exclusive nodes)

Conditions `alone`, `nic1` (12 GB/s GPUDirect, 1 QP), `nicpaced3` (same flow paced to 3.15 GB/s in 64 MB messages: large
messages, 26 % load), `nicsmall` (4 MB messages back to back, 9.8 GB/s), `nicqp4` (1 flow with `NCCL_IB_QPS_PER_CONNECTION=4`,
11.9 GB/s), `alone2`; all uncached, 45.9 GB of KV per A-only window; `alone` and `alone2` agree per request to 1 ms at
the median and 2 ms at p90, so `alone` is the baseline. Tables `pd_fair_8b_mech_*`; the new `pd_fair*_paired.csv` tables
hold the per-request differences used below.

**Why per-request pairing is needed (and what it reveals about the tenant alone).** The trace is deterministic per seed, so
request k is the same prompt at the same arrival time in every condition. The first-token time of A's 512-token prompts is
bimodal *uncontended*: 63–81 ms when the request arrives more than ~0.8 s after the previous 8 k-token request, but
600–920 ms when it arrives within 0.25 s of one (idx 12: 0.10 s after an 8 k request, 715 ms; idx 15: 0.04 s, 768 ms;
idx 6: 0.20 s, 609 ms; idx 3: 0.63 s, 210 ms), and the same requests are slow in `alone2`, in the earlier 8B job, and in
every condition. The short request's own prefill forward ends after ~109 ms (it is co-batched with the long one), but the
decode receives its 78 MB of KV only when the long request's 1.15 GB has arrived: **inside one tenant, a small KV transfer
waits behind a large one of the same tenant for up to 0.7 s** (FIFO in the KV sender; 13 of 25 short requests, and the 2 k
requests likewise, p75 456 ms against 190 ms). This is the head-of-line effect of RQ4b (§4) in the serving system itself,
not a cross-tenant one, but it means the *median* of a condition's 512-token row is a mixture, and §5.2's "+86 ms for 512
tokens" compared two medians of such mixtures. The table below uses paired differences to the baseline request instead.

| A's prompt (KV) | `nic1` 12 GB/s, 1 QP | `nicpaced3` 3.15 GB/s | `nicsmall` 9.8 GB/s, 4 MB msgs | `nicqp4` 12 GB/s, 4 QPs | `nic1h` 5.5 GB/s host-staged (job 18326437) |
|---|---|---|---|---|---|
| 512 tok (78 MB): median / p90 of the paired extra first-token time | +8 / +92 ms | +4 / +37 | +5 / +72 | **+236 / +362** | +5 / +70 |
| 2 k tok (300 MB) | +21 / +29 | +8 / +15 | +17 / +27 | **+89 / +321** | +16 / +27 |
| 8 k tok (1.15 GB) | +89 / +95 | +30 / +38 | +70 / +79 | **+332 / +346** | +69 / +79 |
| 8 k: predicted by per-QP max-min (victim rate = wire minus neighbour's demand, or wire / #QPs) | +95 (6.1 GB/s) | +32 (9.1 GB/s) | +95 (6.1 GB/s) | +375 (2.45 GB/s) | +75 (6.8 GB/s) |
| first-token violations > 50 / 100 / 250 ms | 14 % / 3.5 % / 1.2 % | 0 / 0 / 0 | 4.7 % / 3.5 % / 1.2 % | **71 % / 54 % / 44 %** | 3.5 % / 2.3 % / 1.2 % |

**The cost is bandwidth sharing of the tenant's largest transfer, not per-operation latency (correction of §5.2).** The
per-QP max-min model of §3.6 predicts the 8 k-token cost of every neighbour within 10–25 % (and the 2 k cost: +24 predicted
vs +21 measured for `nic1`, +8.5 vs +8 for `nicpaced3`, +98 vs +89 for `nicqp4`), including the paced neighbour: at 3.15
GB/s it keeps its demand and the KV path gets the remaining 9.1 GB/s, so the 1.15 GB transfer costs +32 ms (measured +30).
The 4 MB-message neighbour costs less than the model (+70 vs +95) because its per-message gaps are filled by the victim, and
the host-staged neighbour behaves as a 5.5 GB/s demand (+69 vs +75 predicted). The 512-token requests pay +6 ms at the
median, exactly 78 MB at half the wire, and +92 ms at p90: those are the requests waiting behind an 8 k transfer, which
inherit its +90 ms. Nothing in these numbers requires a per-operation penalty; the "9x in the communication stage" of §5.2
was the ratio of two mixture medians. The 0.5B tenant (§5.3) is unharmed for the same reason: its largest transfer is 96 MB
(+8 ms at half the wire), hidden behind 116 ms of prefill compute by the layer-wise pipeline.

**Lane multiplication by the neighbour is the one network mechanism that produces violations at the level of a compute
co-tenant.** With four QPs the neighbour reduces the KV path to one lane in five (2.7 GB/s measured, 2.45 predicted): 1.15 GB
takes 0.43 s longer, and 71 % of A's first tokens are more than 50 ms late, 44 % more than 250 ms — against 14 % / 1.2 % for
the same neighbour with one QP and 33–40 % / 28–33 % for the inference co-tenant of §5.2. Later tokens follow the first
(79 % / 43 %). **Evidence.** Per-process NCCL logs confirm `NET/IB/0/GDRDMA` and `QPS_PER_CONNECTION=4` for `nicqp4`; the
neighbour's own CSVs give 11.92 / 3.15 / 9.84 / 11.93 GB/s for the four conditions; NIC counters on both nodes; no co-tenant
jobs. **Alternatives considered.** The `nicsmall` gap-filling could instead be lower neighbour load (9.8 GB/s); both readings
give the same prediction direction. **Limitations.** One repetition; one QP count; Mooncake only (NIXL's exposed tail reacted
more strongly in §5.3). **Next.** QP parity for the KV engine (Mooncake's QP count per connection) as the serving-side
remedy, and chunk interleaving in the KV sender for the intra-tenant head-of-line wait.

## 6. Existing mechanisms as baselines (Phase E)

The mechanisms tested are the simplest ones that the earlier sections point at, applied where they can be applied without
changing SGLang: in the NCCL harness (§3.6, §3.7) and through Mooncake 0.3.14's environment knobs (`MC_NUM_QP_PER_EP`,
`MC_IB_SL`, `MC_USE_TENT`; found in `engine.so`, documented at kvcache-ai.github.io/Mooncake). The classic Mooncake engine
has no fairness or priority scheduler; its TENT runtime has three priority tiers and optional deadlines, but through its own
request API, which SGLang 0.5.23's connector does not use — only the backend switch can be tested here. Each serving run:
Qwen3-8B, conditions `alone`, `nicqp4` (the 4-QP neighbour of §5.4, the one network neighbour that reached co-tenant-level
violations), `nic1`, `alone2`; paired per-request differences to `alone` (`pd_fair_8b_<mech>_paired.csv`).

| mechanism (victim side) | where | against a 4-QP neighbour | against a 1-QP neighbour | uncontended cost |
|---|---|---|---|---|
| none (reference) | NCCL harness, §3.6 / serving, §5.4 | 4.60x / 8 k prompt +332 ms, 71 % > 50 ms, 44 % > 250 ms | 1.99x / +89 ms, 14 % > 50 ms | — |
| QP parity (victim gets as many QPs as the neighbour) | NCCL harness, §3.6–3.7 | **1.99x** (k = 4 and 8) | — | none |
| QP parity in the KV engine (`MC_NUM_QP_PER_EP=4`, job 18355670) | serving | **+172 ms**, 50 % > 50 ms, **3.5 % > 250 ms** | **+37 ms** (was +89) | none (585 vs 590 ms for 512 tok) |
| bounded messages (neighbour sends 4 MB) | NCCL harness, §3.6 | 3.93x | 1.77x | — |
| IB service level of its own (`NCCL_IB_SL=1`) | NCCL harness, §3.7 | **2.11x** | 1.99x | none |
| IB service level in the KV engine (`MC_IB_SL=1`, job 18355671) | serving | **+93 ms, 14 % > 50 ms, 1.2 % > 250 ms** (= the 1-QP neighbour) | +93 ms (unchanged) | none |
| Mooncake TENT runtime (`MC_USE_TENT=1`, job 18355672) | serving | **no effect**: +332 ms, 72 % > 50 ms, 42 % > 250 ms (the wheel has no TENT code; §6.3) | +86 ms (unchanged) | none |
| chunk interleaving of the sender (RQ4b) | same-node harness, §4 | removes the small-behind-large head-of-line wait | | |

### 6.1 QP parity inside the KV transfer engine (job 18355670, della-l08g4 prefill -> della-l08g6 decode, exclusive nodes)

Giving Mooncake four QPs per endpoint halves the damage of the 4-QP neighbour but does not restore the one-lane-each share:
the 8 k request's extra time falls from +332 to +172 ms (2 k: +89 -> +44; 512: +236 -> +66 at the median), first-token
violations from 71 % to 50 % at 50 ms and from 44 % to 3.5 % at 250 ms. Equal lanes should give half the wire (+95 ms for
1.15 GB); the KV path got 4.3 GB/s instead, so not all four QPs carry the layer-wise slices at once (the engine's two
worker threads and per-slice QP choice decide that; the engine does not report it). Against the ordinary 1-QP neighbour
the four-QP engine now takes *more* than its share: +37 ms instead of +89 (the KV path at ~7.5 GB/s of 12.3), i.e. the
remedy is itself lane multiplication seen from the neighbour. Uncontended first-token times are unchanged (585 / 203 / 820
ms). **Reading.** End-host lane parity works only as *parity*: a tenant that adds lanes to defend itself against one
neighbour becomes the aggressor towards another, which is why per-QP arbitration cannot be fixed by end-host configuration
alone — it needs either a per-tenant lane budget enforced for everyone or a per-tenant/per-class arbiter (§3.7).

### 6.2 An InfiniBand service level for the KV engine (job 18355671, `MC_IB_SL=1`, della-l08g4 -> della-l08g6, exclusive nodes)

With Mooncake's QPs on service level 1 and the neighbour on service level 0, the 4-QP neighbour costs the tenant exactly
what the 1-QP neighbour costs: +93 / +24 / +7 ms per 8 k / 2 k / 512-token request at the median (1-QP neighbour in the same
job: +93 / +23 / +7; 4-QP neighbour without the service level, §5.4: +332 / +89 / +236), p90 +102 / +37 / +99 for both
neighbours, first-token violations 14 % > 50 ms, 3.5 % > 100 ms, 1.2 % > 250 ms for both (§5.4 without SL: 71 / 54 / 44 %).
The remaining cost is the per-class half of the wire for the tenant's 1.15 GB transfer (+95 ms predicted), i.e. the fair
share by construction. Uncontended first-token times are unchanged (589 / 202 / 826 ms; `alone2` within 1 ms per request),
so the service level costs nothing when there is no neighbour. **Reading.** On this fabric the subnet manager's SL-to-VL
mapping already provides a per-class fair share that end-host lane multiplication cannot dilute; a KV engine only has to
mark its QPs. The limits are those of §3.7: it is a per-class, not per-tenant, abstraction (at most 15 SLs, and the
arbitration weights and the number of VLs actually configured are the operator's choice, not the tenant's), it protects a
class against another class but not tenants inside one class against each other (two tenants on SL 1 are back to per-QP
arbitration), and it does nothing about the intra-tenant head-of-line wait of §5.4 or the compute co-tenant of §5.2.
**Evidence.** `MC_IB_SL=1` recorded in `path_record.txt` and the job environment; NCCL neighbour at SL 0 (default); 4 x 86
requests; counters on both nodes.

### 6.3 Mooncake's TENT runtime (job 18355672, `MC_USE_TENT=1`, della-l08g5 prefill -> della-l09g7 decode, exclusive nodes) — negative result

**Hypothesis.** Switching the KV engine to Mooncake's TENT runtime (Transfer Engine NEXT: its own transport scheduler
with three priority tiers and optional deadlines) changes how the tenant's KV slices are queued at the HCA, and so changes
its exposure to a lane-multiplying neighbour even at the default tier. **Result.** The switch did nothing, because it could
not: the installed wheel (`mooncake-transfer-engine` 0.3.14, the version SGLang 0.5.23 pins) recognises the variable
(`MC_USE_TENT` and `MC_USE_TEV1` are in `engine.so`'s string table next to "initialization failed") but contains no TENT
code — not one `tent` symbol or source path in any of the package's shared objects — and the engine start-up log is
line-for-line the classic engine's (`transfer_engine_impl.cpp` topology discovery, `rdma_transport.cpp` with
`workers_per_ctx=2`, "Using RDMA transport"), identical to the §6.1/§6.2 runs. The measurements are accordingly a third
repetition of §5.4's two network neighbours with the untreated engine: the 1-QP neighbour costs +86 / +22 / +6 ms per 8 k /
2 k / 512-token request at the median (§5.4: +89 / +21 / +8; p90 +92 / +35 / +92), the 4-QP neighbour +332 / +87 / +239
(§5.4: +332 / +89 / +236; p90 +355 / +333 / +368); first-token violations 14 % > 50 ms and 1.2 % > 250 ms against one QP,
72 % and 42 % against four (§5.4: 71 % / 44 %). Uncontended first tokens 600 / 205 / 823 ms (`alone2`; `alone` within 1 ms
per request), within the run-to-run spread of the della-l08g4 -> della-l08g6 pair of §6.1–6.2 (585–589 / 202–203 / 820–826
ms) although this job's nodes are in different name groups (l08 / l09); whether that means extra switch hops is unknown
(§7.4), but if it does they add nothing measurable to a 1.15 GB transfer at 12 GB/s.
**Reading.** TENT's priority tiers and deadlines remain untested in this campaign, and they could only be tested by building
Mooncake from source with TENT enabled *and* changing SGLang's connector to issue prioritised transfers (the connector
calls the classic batch-transfer API). The reproducibility of the neighbour costs across three jobs and two node pairs
(within 3 ms at the median) is itself a result: the per-QP max-min cost is a property of the HCA arbitration, not of a
particular pair of nodes or a particular hour. **Evidence.** `MC_USE_TENT=1` in `path_record.txt` and
`job_18355672_env.txt`; engine log `results/della/logs/pdfair_mooncake_8b_tent_prefill.log` lines 10–23; `strings` of
`engine.so` (0 matches for `tent::`, `_ZN4tent`, `tent/`); tables `pd_fair_8b_tent_{violations,ttft_split,paired}.csv`;
figure `pd_fair_8b_tent_first_token_cdf.png`. **Limitation.** A flag that is parsed but has nothing behind it fails
silently; the launch script now cannot tell the difference, so TENT must stay "not tested" rather than "tested, no effect".

## 7. Limitations specific to Della so far
1. Jobs up to 18320004 shared their nodes with other jobs (PCIe root, NIC, host memory): an uncontrolled background, which
   contaminated one fairness job (kept as `pd_fair_contaminated_18320005`). Every two-node job from 18320544 on is `--exclusive`
   and records co-located jobs at start (none).
2. GPU and NIC are on different NUMA nodes on the `sxm` nodes used so far; GPUDirect must be forced and verified per
   library, and results on a NIC-local GPU may differ.
3. One HDR100 NIC per node: 12.5 GB/s is 7.5x slower than the intra-node NVLink pair, so cross-node KV transfer, not
   the GPU-side copy, is the bottleneck of a P/D deployment on this hardware.
4. Fabric topology (switch hops between the two nodes) is not recorded: `ibnetdiscover` / `ibtracert` need UMAD access, which
   the login node refuses. HCA LIDs, SM LID and link rate are recorded per node from job 18355669 on. The node pairs differ
   between jobs (l08g1/l09g6, l09g6/l09g7, l08g3/l09g6, l09g4/l09g6, l08g4/l08g6), so hop counts may differ between runs; the
   one-neighbour law and the per-QP ratios reproduced across all pairs.
5. `ucx_perftest` refuses cuda<->cuda memory on the compute nodes for both the put and the tag tests ("Unsupported
   memory types", jobs 18312279 and 18314076) although its CUDA module loads on the login node; a loopback diagnostic
   is attached to job 18320004. GPU-memory RDMA bandwidth is therefore established with NCCL (`GDRDMA`, 10.7 GB/s)
   and with the SGLang/Mooncake transfer itself (9.1 GB/s), not with UCX.
6. One repetition for most blocks; b2 and b7 were repeated (per-QP effects to 0.02x; the multi-communicator collapse varies).
10. Multi-process tenants (k flows, and the second and third tenants of block b9) ran as several processes on one GPU, which the GPU time-slices in its default compute mode; their demand is capped at roughly the wire divided by the number of processes, so those results measure the GPU's slice schedule as much as the NIC (§3.8). Block b10 (`--gres=gpu:4`, one process per GPU) removed the confound for the three-tenant test (§3.8); the k-flow results of §3.2/§3.5 stand only as "k processes on one GPU do not multiply lanes".
7. Service levels 1 and 2 only; the SL-to-VL map and VL arbitration weights of the subnet manager are not visible to us (SL 2
   was found to share SL 0's arbitration, §3.8), so §3.7, §3.8 and §6.2 show what *this* fabric's configuration does, not what
   InfiniBand QoS does in general.
8. Neighbours are NCCL flows (and one SGLang co-tenant); the serving mechanisms were tested on Qwen3-8B with Mooncake only.
   No incast (>= 3 nodes), no cross-node compute co-tenancy, no RoCE.
9. The first-token time of short prompts is bimodal even uncontended (§5.4); condition medians for 512- and 2 k-token prompts
   are therefore mixtures, and only the paired per-request tables (`pd_fair*_paired.csv`) should be cited for them.

## 8. Answers to the research questions, as far as the Della evidence goes

**Q1. Does the interference persist across the InfiniBand fabric?** Partly. With one queue pair per tenant a saturating
neighbour costs a victim exactly its fair share — 1.90–1.99x, within 2 % of the paced half-link baseline, for 64 MB to 1 GB
transfers, bursty or continuous, whatever the chunk size (§3.1, §3.4, §3.5). Interference *beyond* the fair share appears
in three places: when the neighbour has k queue pairs (victim at 1/(k+1) of the wire: 2.9x / 4.6x / 7.6x for k = 2 / 4 / 8,
reproduced to 0.02x, §3.2, §3.7); on the same node, where every NCCL kernel-level transport exceeds the share (4.1x–7.5x
for two tenants, 27x for four on P2P, §4); and inside the serving system, where the inflated time of a tenant's *largest*
KV transfer is paid by every smaller request queued behind it (§5.4). Mixed transports and reverse flows do not add
interference: a reverse-direction neighbour is free, two host-staged flows do not touch each other, and a GPUDirect/host-
staged pair shares by per-QP max-min (§3.4–3.6). With three tenants the same rule gives 1/3 with equal lanes and 1/6 against a
4-lane third (§3.8).

**Q2. Fabric or implementation?** The arbitration is a fabric property: the HCA (and VL arbiter) serves active queue pairs
round-robin with max-min semantics, and classes (service levels) before queue pairs (§3.6, §3.7; reproduced with three tenants to
5–11 % of the prediction, §3.8). What a tenant *presents*
to that arbiter — how many queue pairs, which transport and hence what demand, how transfers are issued — is an
implementation choice, and the interference beyond fair share arises exactly where an implementation choice (more lanes)
meets per-lane arbitration. The within-tenant head-of-line wait (a 78 MB send waiting 0.7 s behind a 1.15 GB send, §5.4) is
pure implementation (FIFO in the KV sender).

**Q3. How far beyond the fair share?** One lane each: ratio to the measured fair share 0.995–1.02. k lanes against one:
1.46x / 2.32x / 3.84x beyond the per-tenant share (k = 2 / 4 / 8). Mixed transports: the lower-demand flow keeps its
demand (host-staged victim vs GPUDirect neighbour 1.04x; GPUDirect victim vs host-staged neighbour 1.78x, 0.90 of the
share). Same node: 2.0x–3.8x beyond the share for two tenants on NCCL's kernel transports (§4). In the serving system the
network neighbours stay at or below the fair-share allowance for the 0.5B model (0 % violations at delta >= 25 ms, §5.3)
and cost the 8B model its bandwidth share of the largest transfer (+89 ms per 8 k request for a saturating 1-QP neighbour,
+30 for a 3 GB/s one, +332 for a 4-QP one; all within 10–25 % of the max-min prediction, §5.4).

**Q4. Token-latency violations?** Against T^ISO = T^alone + (N-1) x transfer_alone: network neighbours with one lane
produce none for the 0.5B tenant and 14 % of first tokens > 50 ms, 2–3.5 % > 100 ms, 1.2 % > 250 ms for the 8B tenant; a
4-lane neighbour produces 71 % > 50 ms and 44 % > 250 ms, the level of a compute co-tenant (33–50 % > 50 ms, 28–44 % >
250 ms, through prefill queueing with 3.5 % of the link in use, §5.2–5.4). Later tokens follow the first token. The
tenant's own traffic adds, uncontended, a bimodal first-token time for short prompts (63–81 ms or 600–920 ms, §5.4).

**Q5. Which mechanisms suffice?** (a) *A fabric service level of its own*: complete against lane multiplication, no
uncontended cost, in the harness (4.59x -> 2.11x) and in the KV engine (`MC_IB_SL=1`: the 4-QP neighbour costs exactly what
a 1-QP neighbour costs, 1.2 % > 250 ms instead of 44 %), §3.7, §6.2 — but a class protects only against *other* classes, the
fabric has few of them (SL 2 shares SL 0's arbitration here), and the class share is fair per class, not per tenant (§3.8).
(b) *Lane parity*: exact in the harness (1.99x at k = 4 and 8; an equal budget for three tenants gives exactly 1/3, §3.8), partial in the KV engine (+332 -> +172 ms) and double-edged — the four-QP engine over-takes against a
one-QP neighbour (§3.6, §6.1). (c) *Bounded messages*: no (4.60x -> 3.93x; the neighbour's load, not its message size, is
what the victim pays for). (d) *Neighbour pacing*: works through max-min (a 3 GB/s neighbour costs +30 ms) but is the
neighbour's choice, not the victim's. (e) *Chunk interleaving in the sender*: the remedy for the within-tenant head-of-line
wait, shown on NVLink (RQ4b, §4), not yet in the KV engine. (f) Nothing tested touches the compute co-tenant (a scheduler
problem, FairInference's domain). (g) *TENT as a backend*: not testable — the pinned Mooncake wheel parses `MC_USE_TENT` but ships no TENT code, so the run reproduced the untreated engine to within 3 ms (§6.3).

**Q6. What remains after Nuska, Justitia and TENT?** Justitia's end-host pacing and per-tenant tokens would address lane
multiplication at the sender; this campaign did not run Justitia, but shows that the fabric's own classes already do the
same at zero cost when the operator maps tenants to service levels. Nuska orders a tenant's flows by laxity against an SLO
and would remove the within-tenant head-of-line wait, but with an SLO objective rather than a share. TENT offers three
priority tiers and optional deadlines through its own API (not reachable from SGLang 0.5.23, and absent from the pinned
wheel, §6.3), and in any case orders a tenant's *own* transfers — it has no notion of a neighbouring tenant. What none of them provides,
and what the measurements call for, is *per-tenant* sharing inside a class: two tenants on the same service level are back
to per-QP arbitration — measured in §3.8, a 4-lane class-mate takes the victim from 1/4 to 1/10 of the wire while the other
class is untouched — and a tenant that defends itself with more lanes becomes the aggressor towards the next one.

**Q7. Evidence for a new abstraction?** The evidence is for a *tenant key at the arbiter*: today the de facto key is the
queue pair (end-host configurable, hence gameable: §3.2, §6.1), and the only fabric-level key is the service level
(operator-assigned, class-level, and scarce — two usable classes among SL 0–2 on this fabric: §3.7, §3.8, §6.2). The
three-tenant test (§3.8) shows both existing keys falling short structurally rather than quantitatively: inside one class a
4-lane class-mate takes the victim from 1/4 to 1/10 of the wire while the other class keeps its half (the class is fair per
class, not per tenant); a class per tenant restores the victim's share only until the classes run out, and then at a
class-mate's expense; an equal lane budget restores exactly 1/3 but only because every tenant was configured to it. A
per-tenant share therefore needs either a lane budget enforced on everyone or an arbiter that weighs by tenant rather than
by lane or class; the per-request deadlines that the within-tenant wait (§5.4) calls for are a second, orthogonal need.
What two nodes cannot settle is the fan-in case — several prefill senders into one decode node (incast, >= 3 exclusive
nodes, not run) — and whether a RoCE fabric with ECN/PFC behaves like this HDR fabric.

