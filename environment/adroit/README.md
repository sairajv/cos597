# Adroit environment record (adroit-h11g1, SLURM job 3444078, 2026-10-31)

Start with [TOPOLOGY.md](TOPOLOGY.md): the plain-English description of the two allocated GPUs and how they are
connected.

| File | Content |
|---|---|
| `TOPOLOGY.md` | summary of the path: PCIe Gen4 x16 + UPI, no NVLink between the pair, P2P enabled, NIC, GPUDirect finding |
| `nvidia-smi-topo.txt`, `nvidia-smi-nvlink-s.txt`, `nvidia-smi-q.txt` | GPU topology matrix, NVLink link rates, full GPU query |
| `lspci-tv.txt`, `lspci-vvv.txt`, `lscpu.txt`, `meminfo.txt` | PCI tree, CPU sockets and NUMA layout |
| `rdma-link.txt`, `ip-br-link.txt` | RDMA and network interfaces |
| `env_record.json` | PyTorch view: devices, copy-engine count, peer-to-peer attributes, the `libcudart` used |
| `versions.txt` | software versions collected during the campaign |
| `pip_freeze_latagg.txt` | benchmark/analysis environment |
| `pip_freeze_sglang.txt`, `pip_freeze_sglang_full_2026-11-24.txt` | SGLang environment: early (incomplete) and complete freeze |
| `nvbandwidth_cmake.log`, `nvbandwidth_make.log` | build logs of the cross-check tool |
| `os-release.txt`, `uname.txt` | operating system |

The NVLink wiring that showed the pair is *not* NVLink-connected (`nvidia-smi nvlink -R`: GPU0's links go to
4A:00.0, GPU1's to E1:00.0) was read interactively and is recorded in `TOPOLOGY.md`; its raw output was not saved.

## Corrections and redactions

* `versions.txt` ends with "NO nvidia_peermem (no GPUDirect RDMA)". The module is indeed absent, but the
  conclusion is wrong: NCCL later logged `via NET/IB/0/GDRDMA`. `TOPOLOGY.md` has the corrected statement.
* `versions.txt` lists `cudart used via ctypes: .../venvs/faiss/...`: the `latagg` environment extends a second
  environment (`venvs/faiss`) through a `.pth` file, and PyTorch, numpy and the CUDA runtime are imported from
  there (checked 2026-11-24). `pip_freeze_latagg.txt` lists the combined set; the library is
  `nvidia-cuda-runtime-cu12==12.8.90`.
* Redacted on 2026-11-24 for the repository: GPU serial numbers in `nvidia-smi-q.txt` and hardware (MAC/GID)
  addresses in `ip-br-link.txt`. The unredacted files remain in the original directory and in the archive listed
  in [../../reports/ARTIFACT_MANIFEST.md](../../reports/ARTIFACT_MANIFEST.md).

## Hardcoded Adroit assumptions in the as-run scripts

The scripts in `experiments/adroit/as_run/scripts/` contain these site-specific values. The organised copies
replace the first group by environment variables (`configs/sites/adroit.env` holds the Adroit values).

| Assumption | Value on Adroit | Where (as-run) | In the organised code |
|---|---|---|---|
| Project root | `/scratch/network/sv4318/pd_comm_fairness` | 14 scripts (`ROOT=`) | `DNF_SITE` / `DNF_RESULTS_DIR` |
| Benchmark interpreter | `/scratch/network/sv4318/venvs/latagg/bin/python` | sweep drivers, shell drivers | `DNF_PYTHON` |
| SGLang interpreter and `bin/` on `PATH` | `/scratch/network/sv4318/venvs/sglang/...` | `rq10_*.sh` | `DNF_SGLANG_PYTHON` |
| Hugging Face cache and model snapshot | `/scratch/network/sv4318/hf_cache/...Qwen2.5-0.5B-Instruct/snapshots/7ae5576...` | `rq10_launch_pd.sh`, `rq10_client.py` | `DNF_HF_HOME`, `RQ10_MODEL` |
| RDMA device for NCCL | `mlx5_0` | `run_phase2.py` | `DNF_IB_HCA` (default `mlx5_0`) |
| SLURM job | `3444078`, reached with `srun --jobid=3444078 --overlap` | command lines only (runbook) | not in code |

Still assumed by the organised code (not configurable yet):

| Assumption | Where | Consequence elsewhere |
|---|---|---|
| Exactly two visible GPUs with indices 0 (source) and 1 (destination) | sweep definitions (`src=0, dst=1`), `commlib.enable_peer_access(0, 1)`, SGLang launcher (`--base-gpu-id`) | with more GPUs set `CUDA_VISIBLE_DEVICES` to the chosen pair |
| 80 GB of memory per GPU | 8 GB buffers per tenant, 16 GiB of weights for the decode-like kernel, 16 concurrent 1 GB tenants | reduce sizes on smaller GPUs |
| CUDA peer-to-peer access is permitted | `commlib.enable_peer_access` | fails where P2P is unsupported |
| Both ends of every transfer are on one node | `tenants.py` (CUDA peer copies), `nccl_tenants.py` (both ranks spawned locally, rendezvous file in node-local `/tmp/nccl_store_<pid>`, `MASTER_ADDR=127.0.0.1`) | cross-node runs need new launch code |
| SGLang servers, router and client share one host | `rq10_launch_pd.sh` (`RQ10_HOST=127.0.0.1`, ports 30000/30001/8998/8000), client URLs | must be generalised for two machines |
| `libcudart` fallback location | `commlib._find_cudart` (`/usr/local/cuda-12.8/lib64`) | only used if the PyTorch wheel does not ship the runtime |
| 16 CPU cores and 128 GB of host memory in the job | implicit (16 tenants spin-wait; staging buffers) | request comparable resources |
| `nvidia-smi` available without privileges | sweep manifest, SGLang drivers | — |
