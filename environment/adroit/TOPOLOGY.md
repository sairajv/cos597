# Hardware topology of the two allocated GPUs (adroit-h11g1, SLURM job 3444078, 2026-10-31)

Plain-English description (every statement below is backed by a file in this directory):

```
GPU0 (A100 80GB PCIe, bus 61:00.0, NUMA node 0, CPU socket 0)
   │  PCIe Gen4 x16 (16 GT/s, 16 lanes) to Intel "PCIe Gen5 Port A" root port 60:01.0
   │
 CPU socket 0 (Xeon Gold 6442Y, 24 cores)  ═══ UPI inter-socket link ═══  CPU socket 1 (Xeon Gold 6442Y)
                                                                             │
                                                                             │  PCIe Gen4 x16 to root port c9:01.0
GPU1 (A100 80GB PCIe, bus CA:00.0, NUMA node 1, CPU socket 1)
```

* `nvidia-smi topo -m` reports **SYS** between GPU0 and GPU1: "Connection traversing PCIe as well as the SMP
  interconnect between NUMA nodes (e.g., QPI/UPI)".  There is **no NVLink between the two allocated GPUs**.
* Each allocated GPU *does* have an NVLink bridge, but to a **different** GPU that belongs to another user's job:
  GPU0 (61:00.0) ↔ 4A:00.0 (12 links), GPU1 (CA:00.0) ↔ E1:00.0 (12 links) (`nvidia-smi nvlink -R`).  Those
  NVLinks are irrelevant to (and unusable for) our pair.
* CUDA peer access GPU0↔GPU1 is **enabled and supported** (cudaDeviceCanAccessPeer = 1, P2P perf rank 0,
  native atomics not supported).  cudaMemcpyPeerAsync therefore moves data GPU→root complex→UPI→root complex→GPU
  without host staging.  3 copy engines (asyncEngineCount) per GPU.
* Measured (RQ1, nvbandwidth): 22.65 GB/s per direction (copy engines), 41.0 GB/s aggregate when both directions
  run at once (20.5 each), 18.8–20.7 GB/s with SM-based copies, 1.29 µs SM-to-SM round-trip latency.
  H2D 25.0 GB/s, D2H 26.3 GB/s per GPU.  PCIe Gen4 x16 raw is 31.5 GB/s; ~22.6 GB/s is a typical achieved rate
  for cross-socket P2P on this class of server.
* Network: one Mellanox ConnectX-6 (mlx5_0, 0D:00.0, NUMA node 0), InfiniBand, 100 Gb/s (HDR, 2X),
  port ACTIVE; ib_uverbs/rdma_cm loaded, `/dev/infiniband/uverbs0` is world-rw; UCX 1.21 with rc_mlx5/dc_mlx5,
  cuda_ipc, cuda_copy.  No `nvidia_peermem` module is loaded, **but GPUDirect RDMA works through dma-buf**: NCCL
  2.27 with P2P and SHM disabled reports `via NET/IB/0/GDRDMA` (phase 2 logs, raw_results/phase2_nccl/*_nccl.*.log),
  i.e. the NIC reads/writes GPU memory directly.  Only one node is allocated, so the RDMA experiments are NIC
  **loopback** on a single 100 Gb/s port (both directions and all tenants share that one port and its PCIe link on
  socket 0; GPU1 on socket 1 reaches the NIC across UPI).
* 1 GbE management NIC (Broadcom BCM5720, eno8303) — not used.
* Two other A100s (4A:00.0 on socket 0, E1:00.0 on socket 1) are in use by another user's jobs during our run.
  They share the CPU root complexes and the UPI link with our GPUs; this is an **uncontrolled background** we
  cannot observe.  Mitigation: baseline (alone) conditions are re-measured in every block and both repeats
  (see processed_results/manifest.csv and the drift section of SUMMARY.md).

What the same-node copies are NOT: they are not RDMA queue pairs, not GPUDirect RDMA, not RoCE, not a fabric.
The NCCL "ib" transport runs in phase 2 are real `mlx5_0` RDMA queue pairs with GPUDirect RDMA, but in loopback on
one port with no switch.

Files: nvidia-smi-topo.txt, nvidia-smi-nvlink-s.txt, nvidia-smi-q.txt, lspci-tv.txt, lspci-vvv.txt, lscpu.txt,
rdma-link.txt, ip-br-link.txt, env_record.json (torch/cudart/P2P attributes), versions.txt.
