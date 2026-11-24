# RDMA and GPUDirect validation

No stand-alone RDMA benchmark exists in this repository yet. This directory records **how the transport that was
actually used was verified on Adroit**, because that verification is the part most likely to be skipped and it
changed the interpretation of two experiments.

## 1. What devices exist

`scripts/discover_topology.sh` records `rdma link show`, `/sys/class/infiniband/*/ports/*/{rate,link_layer,state}`,
`/dev/infiniband`, loaded kernel modules and UCX transports. On `adroit-h11g1`: one ConnectX-6 (`mlx5_0`),
InfiniBand, 100 Gb/s (2X HDR), port ACTIVE, `uverbs0` world-accessible, no `nvidia_peermem` module, UCX 1.21 with
`rc_mlx5`, `dc_mlx5`, `cuda_ipc`, `cuda_copy`. `ibv_devices`, `ibstat` and the perftest tools were not installed.

## 2. NCCL: force a transport and read which one was used

`benchmarks/nccl/run_phase2.py` selects the transport with environment variables and `nccl_tenants.py` runs with
`NCCL_DEBUG=INFO`, writing one log per process (`<run>_nccl.<host>.<pid>.log`).

| Wanted transport | Variables | Log line that confirms it |
|---|---|---|
| Direct GPU peer-to-peer | `NCCL_P2P_LEVEL=SYS` | `Channel 00/0 : 0[0] -> 1[1] via P2P/CUMEM` |
| Host shared memory | `NCCL_P2P_DISABLE=1` | `... via SHM/direct/direct` |
| Network (InfiniBand) | `NCCL_P2P_DISABLE=1 NCCL_SHM_DISABLE=1 NCCL_IB_HCA=<dev> NCCL_NET_GDR_LEVEL=SYS` | `NET/IB : Using [0]mlx5_0:1/IB ...` and `... via NET/IB/0/GDRDMA` |

`GDRDMA` in the channel line means GPUDirect RDMA: the NIC reads and writes GPU memory. Its absence (plain
`NET/IB/0`) means host staging. On Adroit the line was `via NET/IB/0/GDRDMA` although no peer-memory module was
loaded — do not infer GPUDirect availability from `lsmod`.

```bash
grep -hE "via (NET|SHM|P2P)|NET/IB|Using network" results/<site>/raw_results/phase2_nccl/<run>_nccl.*.log | sort | uniq -c
```

`analysis/fig_phase2.py` extracts the same information into the column `nccl_transports_seen` of
`phase2_nccl_summary.csv`. Evidence from Adroit: `results/adroit/raw_results/phase2_nccl/ib_*_nccl.*.log`.

## 3. UCX / NIXL: ask UCX which protocol it selected

`serving/sglang/rq10_ucx_check.sh` starts the SGLang stack with `UCX_PROTO_INFO=y UCX_PROTO_ENABLE=y`, sends two
requests and greps the protocol tables UCX prints per endpoint. On Adroit every table for writes into GPU memory
read

```
| 0..inf | software emulation | tcp/ib0 |
```

that is, host-staged TCP over the IP-over-InfiniBand interface, with `cuda_ipc` enabled but never selected
(`results/adroit/processed_results/rq10_ucx_check.txt`, logs in `results/adroit/raw_results/rq10/logs_ucxcheck/`).
Removing `tcp` from `UCX_TLS` made NIXL's endpoint creation fail (`serving/sglang/rq10_ipc.sh`,
`results/adroit/raw_results/rq10_attempt_ipc_failed/`).

## 4. Limits of what was validated

* All of this is on one node. The InfiniBand runs are loopback through one port: real queue pairs, no wire, no
  switch.
* GPUDirect was confirmed for NCCL only. Mooncake and NIXL over RDMA were not run.
* No bandwidth or latency was measured with host memory over InfiniBand, and no NIC counters were read.

## 5. What a cross-node validation needs (not implemented)

Host-memory RDMA bandwidth and latency between two nodes (perftest or `ucx_perftest`), the same with GPU memory,
the transport log of each library across nodes, and NIC counters before and after each run. See
RESEARCH_PLAN.md, Phase A.
