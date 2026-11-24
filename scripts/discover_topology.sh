#!/bin/bash
# discover_topology.sh [OUT_DIR] — record the GPU, PCIe, NUMA and network topology of the node it runs on.
#
# Run it INSIDE a GPU allocation on every node that takes part in an experiment (e.g. `srun --jobid=<id> --overlap -w <node> ...`),
# BEFORE interpreting any measurement.  It only reads system state.
#
# Provenance: sections 1-6 are a transcription of the commands that were run interactively on adroit-h11g1 on 2026-10-31
# (their outputs are in environment/adroit/).  Section 7 was added on 2026-11-24 for cross-node work and has NOT been run on
# Adroit.  As a single script this file was only executed on a login node (no GPU) to check that every command degrades
# gracefully; treat a first run on a new cluster as a test of the script as well.
OUT=${1:-topology_$(hostname -s)_$(date +%Y%m%d_%H%M%S)}; mkdir -p "$OUT"
run() { local f=$1; shift; { echo "\$ $*"; "$@" 2>&1; echo "[exit $?]"; } > "$OUT/$f"; }
sh_run() { local f=$1; shift; { echo "\$ $*"; bash -c "$*" 2>&1; echo "[exit $?]"; } > "$OUT/$f"; }

# 1. identity and scheduler context
sh_run identity.txt 'hostname; date; uname -a; cat /etc/os-release; echo "SLURM_JOB_ID=${SLURM_JOB_ID:-} SLURM_JOB_NODELIST=${SLURM_JOB_NODELIST:-} SLURM_JOB_GPUS=${SLURM_JOB_GPUS:-} SLURM_STEP_GPUS=${SLURM_STEP_GPUS:-} CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-}"; nproc; free -g'
# 2. GPUs: models, bus ids, PCIe link, NVLink wiring (which GPU each NVLink actually connects to), peer-to-peer support
run nvidia-smi.txt nvidia-smi
run nvidia-smi-q.txt nvidia-smi -q
run nvidia-smi-topo.txt nvidia-smi topo -m
run nvidia-smi-nvlink-s.txt nvidia-smi nvlink -s
run nvidia-smi-nvlink-R.txt nvidia-smi nvlink -R
run nvidia-smi-nvlink-p.txt nvidia-smi nvlink -p
run nvidia-smi-nvlink-c.txt nvidia-smi nvlink -c
run nvidia-smi-gpu-query.txt nvidia-smi --query-gpu=index,driver_version,name,pci.bus_id,memory.total,pcie.link.gen.max,pcie.link.width.max,pcie.link.gen.current,pcie.link.width.current --format=csv
run nvidia-smi-apps.txt nvidia-smi --query-compute-apps=gpu_uuid,pid,process_name,used_memory --format=csv
# 3. PCI tree, CPU sockets and NUMA placement of GPUs and NICs
run lspci-tv.txt lspci -tv
run lspci-vvv.txt lspci -vvv
sh_run lspci-filtered.txt 'lspci | egrep -i "nvidia|mellanox|infiniband|ethernet|bridge"'
run lscpu.txt lscpu
sh_run pci-numa-links.txt 'for d in /sys/bus/pci/devices/*; do v=$(cat $d/vendor 2>/dev/null); if [ "$v" = "0x10de" ] || [ "$v" = "0x15b3" ]; then echo "$(basename $d) vendor=$v class=$(cat $d/class) numa=$(cat $d/numa_node) link=$(cat $d/current_link_speed 2>/dev/null) x$(cat $d/current_link_width 2>/dev/null) max=$(cat $d/max_link_speed 2>/dev/null) x$(cat $d/max_link_width 2>/dev/null)"; fi; done'
# 4. network / RDMA devices
run ip-br-link.txt ip -br link
run ip-br-addr.txt ip -br addr
run rdma-link.txt rdma link show
run ibv_devices.txt ibv_devices
run ibv_devinfo.txt ibv_devinfo
sh_run ib-sysfs.txt 'for p in /sys/class/infiniband/*/ports/*; do echo "$p rate=$(cat $p/rate 2>/dev/null) link_layer=$(cat $p/link_layer 2>/dev/null) state=$(cat $p/state 2>/dev/null) phys=$(cat $p/phys_state 2>/dev/null)"; done; ls -la /dev/infiniband 2>&1'
sh_run kernel-modules.txt 'lsmod | grep -E "peermem|nv_peer|nvidia|ib_core|mlx5|rdma_ucm|ib_uverbs|xpmem|knem" | awk "{print \$1}" | sort | tr "\n" " "'
# 5. communication libraries and tools
sh_run ucx.txt 'which ucx_info ucx_perftest; ucx_info -v; ucx_info -d | grep -iE "^# *(Memory domain|Transport|Device):" | sort | uniq -c | sort -rn'
sh_run tools.txt 'for t in nvcc nsys nvbandwidth ucx_perftest ib_write_bw ib_read_bw ib_send_lat ibstat ibdev2netdev perfquery numactl; do printf "%s: " $t; which $t 2>/dev/null || echo MISSING; done; ls /usr/lib64/libibverbs* /usr/lib64/libmlx5* 2>&1 | head; ls -d /usr/local/cuda* 2>&1'
sh_run modules.txt 'module avail 2>&1 | grep -iE "cuda|nccl|anaconda|nsight|nvhpc|openmpi|ucx" | head -60'
# 6. PyTorch / CUDA runtime view (peer access, copy engines); needs DNF_PYTHON with torch
if [ -n "${DNF_PYTHON:-}" ]; then
  REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
  sh_run torch-env-record.txt "cd $REPO/benchmarks/common && $DNF_PYTHON -c 'import json, commlib as C; import torch; n=torch.cuda.device_count(); [C.enable_peer_access(0, j) for j in range(1, n)]; print(json.dumps(C.env_record(), indent=1))'"
else echo "DNF_PYTHON not set: skipped torch env record" > "$OUT/torch-env-record.txt"; fi
# 7. (added 2026-11-24, not run on Adroit) extra detail for cross-node RDMA work
run ibstat.txt ibstat
run ibdev2netdev.txt ibdev2netdev
run ibv_devinfo-v.txt ibv_devinfo -v
run numactl-H.txt numactl -H
sh_run gdr-indicators.txt 'echo "nvidia_peermem loaded: $(lsmod | grep -c nvidia_peermem)"; echo "nv_peer_mem loaded: $(lsmod | grep -c nv_peer_mem)"; uname -r; modinfo -F version mlx5_core 2>&1; ofed_info -s 2>&1; cat /proc/driver/nvidia/version 2>&1; echo "NOTE: on Adroit no peermem module was loaded, yet NCCL used GPUDirect RDMA through dma-buf (log line: via NET/IB/0/GDRDMA). Module presence alone does not decide; check the transport log of the library you use."'
sh_run nic-counters.txt 'for p in /sys/class/infiniband/*/ports/*; do echo "== $p"; for c in port_xmit_data port_rcv_data port_xmit_packets port_rcv_packets port_xmit_wait port_rcv_errors; do [ -r $p/counters/$c ] && echo "$c $(cat $p/counters/$c)"; done; ls $p/hw_counters 2>/dev/null | tr "\n" " "; echo; done'
echo "topology record written to $OUT/ ($(ls "$OUT" | wc -l) files)"
