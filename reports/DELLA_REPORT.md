# Della campaign report (in progress)

**Question.** Does communication interference between tenants violate tenant-relative performance isolation on a real
cross-node GPU network, and if so through which resource and by how much?

**Status.** Started 2026-11-24. This file is rewritten as results arrive; every number links to its raw data. Sections
marked *pending* have no data yet. Companion: [EXPERIMENT_STATUS.md](../EXPERIMENT_STATUS.md) §C,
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

## 3. Cross-node contention (Phase B) — *in progress*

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

## 4. Same-node reproduction (Phase A6) — *pending* (job 18320009; fallback 18320013)
## 5. Disaggregated inference under contention and per-token fairness (Phase D) — *pending*
## 6. Existing mechanisms as baselines (Phase E) — *not started*

## 7. Limitations specific to Della so far
1. The two GPUs of our allocation share the node with two GPUs of other jobs (PCIe root, NIC, host memory): an
   uncontrolled background. Re-measured baselines bound it, as on Adroit.
2. GPU and NIC are on different NUMA nodes on the `sxm` nodes used so far; GPUDirect must be forced and verified per
   library, and results on a NIC-local GPU may differ.
3. One HDR100 NIC per node: 12.5 GB/s is 7.5x slower than the intra-node NVLink pair, so cross-node KV transfer, not
   the GPU-side copy, is the bottleneck of a P/D deployment on this hardware.
4. Fabric topology (switch hops between the two nodes) not yet recorded; the node pairs differ between jobs
   (l09g5/6, l07g6/l09g7), so the path may differ in hop count between runs.
5. `ucx_perftest` refuses cuda<->cuda memory on the compute nodes for both the put and the tag tests ("Unsupported
   memory types", jobs 18312279 and 18314076) although its CUDA module loads on the login node; a loopback diagnostic
   is attached to job 18320004. GPU-memory RDMA bandwidth is therefore established with NCCL (`GDRDMA`, 10.7 GB/s)
   and with the SGLang/Mooncake transfer itself (9.1 GB/s), not with UCX.
