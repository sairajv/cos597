# SGLang prefill/decode disaggregation (RQ10)

A real SGLang deployment with one prefill server and one decode server, a load balancer, a streaming latency
probe, and drivers that measure time to first token (TTFT) and inter-token latency (ITL) while other processes
move data between the same GPUs. Results: [../../reports/ADROIT_REPORT.md](../../reports/ADROIT_REPORT.md) (F10).
The pre-run code study with file:line citations into SGLang 0.5.23 is
[../../results/adroit/processed_results/rq10_feasibility.md](../../results/adroit/processed_results/rq10_feasibility.md).

**Read this first.** On Adroit the KV cache did *not* travel over the path the configuration suggested. NIXL/UCX
was given `UCX_TLS=cuda_copy,cuda_ipc,tcp,sm,self` and selected TCP "software emulation" over the IP-over-InfiniBand
interface with host staging. Always run `rq10_ucx_check.sh` (or the equivalent for your backend) before trusting
a measurement.

## Files

| File | Role | Ran on Adroit? |
|---|---|---|
| `rq10_launch_pd.sh {start\|stop\|status\|env}` | launches prefill (GPU0), decode (GPU1) and `sglang-router` in prefill/decode mode; waits for health; redirects all caches off the home directory | yes (`RQ10_BACKEND=nixl`) |
| `rq10_client.py` | CPU-only streaming probe: per request prompt tokens, send time, TTFT, every chunk time, end time, server-side usage; synthetic prompts trimmed to an exact token count; Prometheus snapshots before/after | yes |
| `rq10_run.sh` | main conditions: no competition, one competing context, four processes x four streams, repeat baseline | yes — the last two conditions of that run are **contaminated** (see below) |
| `rq10_ablation.sh` | idle CUDA contexts, CPU spinner, reverse-direction traffic, pull-side traffic, chunked background, clean one- and four-process repeats | yes |
| `rq10_pagesize.sh` | the same with `--page-size 64` | yes |
| `rq10_ucx_check.sh` | prints which UCX protocol NIXL selects | yes |
| `rq10_ipc.sh` | tries to force `cuda_ipc` by removing `tcp` from `UCX_TLS` | yes — **fails** (NIXL endpoint creation) |
| `kill_bg.sh` | kills background tenants *including their multiprocessing children* and reports stray GPU processes | yes (added after the contamination) |
| `hold_ctx.py`, `cpu_spin.py` | ablation helpers: hold CUDA contexts without traffic; burn one CPU core | yes |

Backends `mooncake`, `mooncake_tcp` and `mooncake_p2p` are supported by the launcher and were **never run**.

## Running

```bash
source configs/sites/<site>.env     # DNF_SITE, DNF_PYTHON (benchmark env), DNF_SGLANG_PYTHON, DNF_HF_HOME, RQ10_MODEL
bash serving/sglang/rq10_launch_pd.sh env      # print the resolved configuration without launching
bash serving/sglang/rq10_ucx_check.sh          # which transport is really used?
bash serving/sglang/rq10_run.sh                # main conditions  -> results/<site>/raw_results/rq10/*.csv
bash serving/sglang/rq10_ablation.sh
$DNF_PYTHON analysis/fig_rq10.py               # table + figure (via analysis/make_all.sh)
```

All drivers run on the GPU node itself (on Adroit: `srun --jobid=<job> --overlap --ntasks=1 --export=ALL bash ...`).
Server logs go to `results/<site>/logs/rq10_{prefill,decode,lb,launch}.log`.

Settings used on Adroit: `--mem-fraction-static 0.55 --attention-backend triton --sampling-backend pytorch`
(the default flashinfer backends need `ninja` on `PATH` for JIT compilation), model Qwen2.5-0.5B-Instruct,
`max_tokens=32`, six measured requests and one warm-up per prompt length, lengths 512–30,000 tokens.

## Known problems

* **Contamination (fixed).** In the first complete run the driver killed only the parent of the background
  traffic generator; its child processes kept sending. `comp4` therefore ran against five competing contexts and
  `nocomp2` against five instead of none. Both are kept, labelled CONTAMINATED in `rq10_summary.csv`, and
  excluded from conclusions. Every condition now logs `gpu-apps-before:` so leftovers are visible.
* **Single host only.** Addresses default to `127.0.0.1`, both GPUs are visible to both servers
  (`RQ10_GPU_MODE=base_gpu_id`), and the client runs on the same node. A two-machine deployment needs changes to
  the launcher and the drivers.
* **One tenant.** All requests come from one client; the background is synthetic transfer traffic, not another
  tenant's inference. The transfer engine never serves two tenants.
* **`kill_bg.sh` kills every `multiprocessing.spawn` child of the user on the node.** Do not run it beside
  unrelated Python jobs.
* **Unknown mechanism.** Why TTFT rises far more than bandwidth sharing predicts was not determined.
