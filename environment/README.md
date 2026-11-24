# Software environments

Two Python environments were used on Adroit. Neither is committed; this directory records how to rebuild them.
Compute nodes on Princeton clusters generally have no internet access: build environments and download models on
a login node, on scratch storage (home directories are small).

## 1. Benchmark and analysis environment

Used for everything under `benchmarks/` and `analysis/`.

| | Adroit value |
|---|---|
| Python | 3.9.25 (system `/usr/bin/python3`) |
| PyTorch | 2.8.0+cu128 (bundles CUDA runtime 12.8 and NCCL 2.27.3) |
| numpy / pandas / matplotlib | 2.0.2 / 2.3.3 / 3.9.4 |
| Full freeze | [adroit/pip_freeze_latagg.txt](adroit/pip_freeze_latagg.txt) (92 packages; the environment predates this project and contains unrelated packages) |

```bash
python3 -m venv <scratch>/venvs/dnf-bench
export PIP_CACHE_DIR=<scratch>/pip_cache
<scratch>/venvs/dnf-bench/bin/pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
<scratch>/venvs/dnf-bench/bin/pip install numpy==2.0.2 pandas==2.3.3 matplotlib==3.9.4
export DNF_PYTHON=<scratch>/venvs/dnf-bench/bin/python
```

Notes
* The benchmarks call `cudaMemcpyPeerAsync` from `libcudart`, which `commlib.py` locates inside the PyTorch
  wheel's `nvidia/cuda_runtime` package. A different PyTorch/CUDA build should work as long as that library is
  found (`commlib.CUDART_PATH` is recorded in every environment record); this has only been run with the versions
  above.
* On a different driver or GPU generation choose the PyTorch build that matches; record the result with
  `scripts/discover_topology.sh` (it writes `torch-env-record.txt` when `DNF_PYTHON` is set).
* Analysis alone needs only [requirements-analysis.txt](requirements-analysis.txt).

## 2. SGLang environment

Used for `serving/sglang/`.

| | Adroit value |
|---|---|
| Python | 3.12.7 (`module load anaconda3/2024.10`) |
| sglang | 0.5.23 (`pip install "sglang[all]"`), sglang-kernel 0.4.10, flashinfer-python 0.7.2 |
| PyTorch | 2.14.1+cu130 (pulled in by sglang) |
| sglang-router | 0.3.2 (the prefill/decode load balancer; not part of the sglang package) |
| NIXL | nixl 1.5.2 + nixl-cu13 1.5.2 (bundles its own UCX) |
| Mooncake | mooncake-transfer-engine 0.3.13.post1 (installed, never run) |
| ninja | 1.13.2 (needed by flashinfer's JIT; the venv `bin/` must be on `PATH`) |
| Full freeze | [adroit/pip_freeze_sglang_full_2026-11-24.txt](adroit/pip_freeze_sglang_full_2026-11-24.txt) (251 packages, taken from the unchanged venv). The earlier [adroit/pip_freeze_sglang.txt](adroit/pip_freeze_sglang.txt) was taken before NIXL and Mooncake were installed. |

```bash
module load anaconda3/2024.10            # any Python >= 3.10
python3 -m venv <scratch>/venvs/sglang
export PIP_CACHE_DIR=<scratch>/pip_cache
<scratch>/venvs/sglang/bin/pip install --upgrade pip
<scratch>/venvs/sglang/bin/pip install "sglang[all]==0.5.23"
<scratch>/venvs/sglang/bin/pip install sglang-router==0.3.2 nixl==1.5.2 nixl-cu13==1.5.2 mooncake-transfer-engine==0.3.13.post1 ninja==1.13.2
export DNF_SGLANG_PYTHON=<scratch>/venvs/sglang/bin/python
```

The environment is about 11 GB. On Adroit the install commands were `pip install "sglang[all]"` (unpinned, which
resolved to 0.5.23 on 2026-10-31) followed by the extra packages; the pinned form above has not been executed.

Model (download on the login node; the servers run with `HF_HUB_OFFLINE=1`):

```bash
export HF_HOME=<scratch>/hf_cache
<scratch>/venvs/sglang/bin/python -c "from huggingface_hub import snapshot_download; print(snapshot_download('Qwen/Qwen2.5-0.5B-Instruct'))"
export RQ10_MODEL=<printed snapshot path>     # Adroit used revision 7ae557604adf67be50417f59c2c2f167def9a775
```

## 3. Third-party tools

| Tool | Version used | How |
|---|---|---|
| nvbandwidth | v0.10.0, commit `82fc4e8` (2026-07-21), <https://github.com/NVIDIA/nvbandwidth> | `cmake -DCMAKE_CUDA_ARCHITECTURES=80 .. && make -j8` with CUDA toolkit 12.8 and Boost program_options; logs in [adroit/nvbandwidth_cmake.log](adroit/nvbandwidth_cmake.log), [adroit/nvbandwidth_make.log](adroit/nvbandwidth_make.log) |
| nccl-tests | commit `afd59ab` (2026-10-05), <https://github.com/NVIDIA/nccl-tests> | cloned, **not built, not used** |
| Nsight Systems | 2026.2.1 (`/usr/local/bin/nsys` on Adroit nodes) | present, not used |
| UCX | 1.21.0 system build with `cuda_ipc`, `cuda_copy`, `rc_mlx5`, `dc_mlx5`; NIXL bundles its own | — |

Sources of third-party tools are not committed.

## 4. Per-site records

`adroit/` holds the hardware and software record of the node used ([adroit/README.md](adroit/README.md)). Create
`<site>/<node>/` for every new machine with `scripts/discover_topology.sh`.
