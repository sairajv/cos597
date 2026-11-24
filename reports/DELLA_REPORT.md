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
is queued as job 18307355).

### 2.3 Cross-node NCCL: host-staged by default, 5.5 GB/s of a 12.5 GB/s link (measured)
`benchmarks/xnode/nccl_xnode_check.py`, one GPU per node, isend/irecv, 10 rounds
([raw](../results/della/raw_results/a5_nccl_xnode/)): 1 GB in 193.7 ms (**5.54 GB/s**), 256 MB 48.7 ms, 16 MB 3.08 ms,
1 MB 0.25 ms, 64 KB 0.086 ms. NCCL's log: `NET/IB : Using [0]mlx5_0:1/IB`, channels `via NET/IB/0` and
`Connected all rings ... GDR 0`: **no GPUDirect**. With GDR explicitly disabled the numbers are identical (5.48 GB/s),
confirming the default run was already host-staged. *Proposed explanation*: NCCL's default `NCCL_NET_GDR_LEVEL` (PXB)
does not allow GPUDirect when GPU (NUMA 1) and NIC (NUMA 0) are on different sockets. *Pending*: the forced-GDR run
(`NCCL_NET_GDR_LEVEL=SYS`, job 18311948) and the UCX host/GPU-memory measurements (the first attempt failed on a
script bug, fixed).

### 2.4 SGLang prefill and decode on separate nodes over Mooncake RDMA (job 18307356, *in progress*)
The stack (prefill della-l09g5 GPU0 → decode della-l09g6 GPU0, sglang-router on the batch host, Mooncake with
`--disaggregation-ib-device mlx5_0`) came up; the decode log shows `rdma_endpoint.cpp: Received RDMA ready ACK` and
the first 512-token request transferred 6.00 MB of KV. Transport evidence and the NIXL run: pending.

## 3. Cross-node contention (Phase B) — *pending* (job 18311970)
## 4. Same-node reproduction (Phase A6) — *pending* (job 18307355)
## 5. Disaggregated inference under contention and per-token fairness (Phase D) — *pending*
## 6. Existing mechanisms as baselines (Phase E) — *not started*

## 7. Limitations specific to Della so far
1. The two GPUs of our allocation share the node with two GPUs of other jobs (PCIe root, NIC, host memory): an
   uncontrolled background. Re-measured baselines bound it, as on Adroit.
2. GPU and NIC are on different NUMA nodes on the `sxm` nodes used so far; GPUDirect must be forced and verified per
   library, and results on a NIC-local GPU may differ.
3. One HDR100 NIC per node: 12.5 GB/s is 7.5x slower than the intra-node NVLink pair, so cross-node KV transfer, not
   the GPU-side copy, is the bottleneck of a P/D deployment on this hardware.
4. Fabric topology (switch hops between the two nodes) not yet recorded.
