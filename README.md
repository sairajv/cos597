# delta-network-fairness

**Does token-latency fairness survive the communication path in disaggregated LLM inference?**

This repository holds a research project on performance isolation for multi-tenant LLM serving when the
prefill and decode phases run on different GPUs or machines. It contains the complete first experimental
campaign (Princeton **Adroit** cluster, 31 Oct 2026, two A100 GPUs in one node), all code that produced it, all
raw and processed measurements, a related-work ledger, and the plan for the next phase on the **Della** cluster
(real cross-node communication).

* Baseline tag: `adroit-baseline-v1`. Everything under `results/adroit/` and `figures/adroit/` is frozen.
* Verdict of the Adroit campaign: **promising, but needs cross-node validation** ([report](reports/ADROIT_REPORT.md), [limitations](reports/LIMITATIONS.md)).
* **No FairInference violation has been demonstrated yet.** The Adroit runs measure communication interference
  against an uncontended transfer, which is not the baseline the fairness guarantee is defined against (see §5).

If you are an autonomous agent continuing this work, read [AGENTS.md](AGENTS.md) first.

---

## 1. Background: prefill, decode and the KV cache

A transformer language model answers a request in two phases.

* **Prefill** processes the whole prompt in one (or a few) forward passes. All prompt tokens are processed in
  parallel, so prefill is compute-bound and its duration determines the **time to first token (TTFT)**.
* **Decode** then generates the answer one token at a time. Each step is a small forward pass that reads the
  model weights and the request's cached state, so decode is memory-bandwidth-bound and its step time determines
  the **inter-token latency (ITL)**, also called time per output token.

Decode is cheap only because prefill leaves behind the **KV cache**: for every layer, the attention keys and
values of every token seen so far. Without it each new token would require reprocessing the whole prompt. The
cache is large:

```
KV bytes per token = 2 (K and V) x layers x KV heads x head dimension x bytes per element
Llama-3-8B  : 2 x 32 x 8 x 128 x 2 B (fp16) = 128 KiB per token  ->  32K-token context = 4 GiB
Llama-3-70B : 2 x 80 x 8 x 128 x 2 B        = 320 KiB per token  ->  32K-token context = 10 GiB
```

(Computed by [analysis/kv_mapping.py](analysis/kv_mapping.py) from the model configurations in
[related_work/model_configs.json](related_work/model_configs.json).)

## 2. Why serving systems separate prefill and decode

Prefill and decode want different things. Prefill wants large bursts of compute and determines TTFT; decode
wants steady, low-latency small steps and determines ITL. Run on the same GPU they interfere: a long prefill
stalls every in-flight decode step, and decode batches delay prefill. **Prefill/decode (P/D) disaggregation**
runs the phases on separate GPU pools so each can be batched, scheduled and scaled for its own latency target
(Splitwise, DistServe; notes in [related_work/papers/](related_work/papers/)).

The price is that the KV cache produced by prefill must be **transferred** to the decode worker before decoding
can start. Depending on the system, the first streamed token is produced before the transfer (the prefill worker
emits it, as in Splitwise, so the transfer delays the second token) or after it (in the SGLang deployment we
measured, time to first token rose under competing transfers while later tokens were unaffected). That transfer
travels over a path — PCIe, NVLink, or a network with RDMA — that is
shared by every request of every tenant. Production systems (SGLang with Mooncake or NIXL, KVDirect, P/D-Serve)
work hard to make this transfer fast. Whether it is *isolated between tenants* is the question of this project.

## 3. FairInference and delta-token fairness

[FairInference](related_work/papers/fairinference.md) (arXiv:2609.18112) defines performance isolation for
multi-tenant LLM serving in terms of token latency rather than token counts.

* **Isolated execution** is one "where each client is assigned its fair share of resources, such as GPU memory
  capacity, bandwidth, and compute, and the resource usage of any client can not exceed their fair share"
  (Sec. 3). "Bandwidth" there means GPU memory bandwidth.
* **delta-token fairness**: "For a well-behaved client, if a token is generated after duration d in isolated
  execution, then this token must be generated within d + delta time units in multi-tenant execution, i.e.,
  within a maximum delay (delta) independent of the demand of other clients." Every token *k* gets the deadline
  `T_k^MT <= T_k^ISO + delta` (Sec. 4.1).
* **Mechanisms**: a deadline-driven scheduler for prefill and decode batches, and a KV cache with per-tenant
  reservations protected from eviction (Secs. 5.1–5.2).
* **Budget**: delta is split additively over exactly the resources those mechanisms control —
  `delta_0 = delta_cache + delta_prefill` for the first token and `delta_k = delta_decode` afterwards
  (Sec. 5.3.1).
* **Scope**: evaluated on one A100 with Llama-3 8B. Composition with other delta-fair systems and multi-GPU
  deployments are named as future work (Secs. 3, 9).

The fairness target is therefore *tenant-relative* and *baseline-relative*: a tenant must not be much slower
than it would be alone **on its fair share** of the system, no matter what other tenants do.

## 4. Why communication can fall outside that model

In a P/D deployment an early token of every request (the first or the second, see §2) also waits for a KV
transfer. That transfer

1. is not one of the delay terms in FairInference's budget, so no part of delta is allotted to it;
2. is not controlled by either mechanism, so nothing bounds how much other tenants' transfers delay it;
3. is arbitrated by whatever the hardware and the transfer software arbitrate among — CUDA contexts, operating
   system processes, queue positions inside a transfer engine, RDMA queue pairs, NIC ports — none of which is a
   tenant.

Prior networking work shows such paths can be badly unfair without mediation
([Justitia](related_work/papers/justitia.md), NSDI 2022), and transfer engines already have slicing and traffic
classes ([TENT](related_work/papers/tent.md), merged into SGLang on 13 Nov 2026; its classes are foreground and
background, not tenants — see [sglang_kv_transfer.md](related_work/papers/sglang_kv_transfer.md)). What has not been examined is whether
the result is isolation *relative to a tenant's fair share, end to end, at the token level*.

## 5. The hypothesis and how the Adroit experiments changed it

**Before Adroit.** "Communication between prefill and decode introduces a separately shared resource whose
interference is not covered by FairInference's guarantee."

**What Adroit showed** (two A100 80GB PCIe on different CPU sockets of one node, no NVLink between them,
22.65 GB/s over PCIe + UPI; full detail with code/data links in [reports/ADROIT_REPORT.md](reports/ADROIT_REPORT.md)):

| Observation (measured) | Number |
|---|---|
| Uncontended path | 22.65 GB/s per direction, symmetric, jitter below 1 % at 16 MB and above |
| One competing CUDA context (process), copy-engine transfers | 2.0x at every size from 64 MB to 4 GB; no head-of-line blocking |
| k competing processes | victim's share is 1/(k+1): 3.0x, 5.0x, 9.0x for k = 2, 4, 8 |
| k competing CUDA streams inside one process | share unchanged (0.49) |
| Two transfers inside ONE process (a shared transfer engine) | a 64 MB transfer behind an 8 GB transfer takes 304 ms instead of 2.98 ms (102x) |
| Chunking the large transfer in that engine | 64 MB chunks: 1.1–1.4x at about 1 % throughput cost |
| NCCL (kernel-based) transports, incl. InfiniBand loopback | 10–13x median, 20–48x p99 from one competing tenant |
| Bulk vs layerwise KV transfer | layerwise cuts completion 5–42 % but spreads interference over more victims |
| Decode-like memory-bound kernel under incoming transfers | +6 %; compute-bound GEMM +0.3 % |
| Real SGLang 1 prefill + 1 decode | TTFT +11…+97 ms with one competing transfer process, +104…+336 ms with four |

**What that means for the hypothesis.** The first two rows together are the important correction. With two
tenants, an isolated fair-share execution would give each tenant half of the path, so a transfer would take
2x its uncontended time *in the baseline itself*. The measured 2.0x with one competing context is therefore
**exactly the fair share, not a violation** ([reports/derived/adroit_fair_share_reframe.csv](reports/derived/adroit_fair_share_reframe.csv)).
Interference beyond the fair share appeared only where the unit being arbitrated was not the tenant:

* a tenant that exposes more processes takes proportionally more of the path (2.5x the victim's fair-share time
  with four processes, 4.5x with eight);
* inside a shared transfer engine the unit is the queued operation, and a small transfer waits for a large one
  (13–51x its fair-share time);
* with kernel-based transports the unit is a GPU time slice, and one competing tenant costs 2–7x the fair-share
  time at the median with second-scale tails.

**Current hypothesis.** Token-latency isolation fails across the communication path *to the extent that the
unit the hardware and transfer software arbitrate among — CUDA context, process, queue position, GPU time
slice, RDMA queue pair, NIC port — differs from the tenant*. A delta-fair system therefore needs (a) a
communication term in its delay budget and (b) tenant-aware mediation of the transfer path. Whether this
produces real per-token fairness violations in a cross-node deployment, and how large, is open.

## 6. Tenant fairness is not process-, context- or QP-level sharing

| Level at which sharing happens | Who enforces it | What we know |
|---|---|---|
| CUDA context (one per process) | GPU driver, copy engines | equal round-robin share per context; measured on Adroit (RQ2, RQ3) |
| CUDA stream within a context | driver | no share of its own; FIFO within the context, so a bulk copy blocks a small one (RQ3, RQ4b) |
| CUDA stream priority | driver | no effect across processes (extra runs) |
| GPU time slice between contexts | GPU scheduler | kernel-based transfers (NCCL) slow each other 10–50x; mechanism inferred, not profiled (phase 2) |
| Queue position in a transfer engine | serving software | head-of-line blocking; removed by chunking (RQ4b, synthetic engine) |
| RDMA queue pair | NIC | Justitia reports more QPs take more bandwidth without mediation; **not measured by us** (loopback only) |
| NIC port, switch, fabric | network | **not measured**; needs two or more nodes |
| **Tenant** | nobody, by default | the level at which the fairness guarantee is stated |

A tenant may own one process or sixteen, one queue pair or many, and may share a transfer engine with every
other tenant. Fair sharing among any of the lower rows gives tenant fairness only by coincidence.

## 7. The abstraction we are working toward

*End-to-end performance isolation across GPU and communication resources*: extend the delta-fair model so that
a token's deadline accounts for every shared resource it traverses,

```
T_k^MT  <=  T_k^ISO + delta_cache + delta_prefill + delta_comm      (k = the first token produced after the KV transfer)
```

where `T^ISO` includes the transfer at the tenant's fair share of the path, and `delta_comm` is enforced by a
tenant-aware transfer scheduler (bounded chunks, per-tenant shares, deadline or slack ordering) rather than by
whatever the driver or NIC happens to do.

Most ingredients of this exist and are **not** the contribution. The rule that delay bounds of delta-fair stages
add up is stated in Delta Fair Sharing, so a communication term is an application of that rule. Chunking,
pacing, priority classes and deadline-ordered transfers exist in Justitia, PDQ, pFabric, D3 and TENT (which
also carries deadline tags and an unenforced tenant-keyed contract); slack-aware scheduling of prefill-to-decode
transfers for TTFT SLOs is the subject of Nuska (arXiv 2603.17456, read in full on 2026-11-24: stage-aware,
least-laxity-first scheduling against an absolute SLO, with no tenant or isolation baseline). What no source we read provides is the
measurement and the missing pieces specific to communication: whether a well-behaved tenant's token latency
stays within delta of its isolated fair-share latency when other tenants load the transfer path, what a fair
share of that path is when hardware arbitrates among contexts, queue positions and queue pairs rather than
tenants, and a transfer scheduler whose deadlines are isolation-relative and compose with a GPU-side delta-fair
scheduler. See [related_work/POSITIONING.md](related_work/POSITIONING.md) for what must not be claimed as novel.

## 8. What is implemented

| Topic | Code | Notes |
|---|---|---|
| Topology and transport discovery | [scripts/discover_topology.sh](scripts/discover_topology.sh) | transcription of the commands used on Adroit, plus cross-node additions |
| CUDA peer-to-peer transfer primitive | [benchmarks/common/commlib.py](benchmarks/common/commlib.py) | `cudaMemcpyPeerAsync` through ctypes with explicit stream and device |
| Baseline bandwidth vs size (RQ1) | [benchmarks/cuda_p2p/](benchmarks/cuda_p2p/) | also nvbandwidth cross-check |
| Multi-tenant runner (foreground/background, chunking with software yield, compute kernels, bulk vs layerwise prefill, direction) | [benchmarks/common/tenants.py](benchmarks/common/tenants.py) | each tenant is a separate process |
| Sweeps for RQ2–RQ7, maximum-load falsification, extra sizes/priorities | [benchmarks/contention/](benchmarks/contention/) | 215 runs on Adroit |
| Shared transfer engine: blocking and chunk-size sweep (RQ4b) | [benchmarks/chunking/](benchmarks/chunking/) | one process serving two tenants |
| NCCL tenants on three transports (P2P, shared memory, InfiniBand) | [benchmarks/nccl/](benchmarks/nccl/) | single node only |
| RDMA / GPUDirect validation notes | [benchmarks/rdma/](benchmarks/rdma/) | how the transport actually used was verified |
| SGLang 1 prefill + 1 decode, client, ablations, transport check | [serving/sglang/](serving/sglang/) | NIXL/UCX; ran on a host-staged fallback path |
| KV sizes, delta-budget exceedance, all tables and figures | [analysis/](analysis/) | regenerates byte-identical outputs from raw data |
| Fair-share reframing of the slowdowns (post hoc) | [analysis/fair_share_reframe.py](analysis/fair_share_reframe.py) | derived, not measured |

Every implementation is the code that ran. The exact scripts as executed on Adroit, with their hardcoded paths,
are frozen in [experiments/adroit/as_run/](experiments/adroit/as_run/); the organised copies differ only by the
path and site edits recorded in [experiments/adroit/as_run/derive_reorganized.py](experiments/adroit/as_run/derive_reorganized.py).
**The organised drivers have not been re-executed on GPUs** (no allocation was available when the repository
was assembled); they are verified by syntax checks, by regenerating all 239 saved run configurations
identically, and by regenerating every table and figure from the raw data.

## 9. Repository layout

```
README.md  AGENTS.md  RESEARCH_PLAN.md  EXPERIMENT_STATUS.md  CHANGELOG.md
environment/        how to build the software environments; adroit/ = hardware and software record of the node used
benchmarks/         common/ (transfer primitive, multi-tenant runner, paths)  cuda_p2p/  contention/  chunking/  nccl/  rdma/
serving/sglang/     prefill/decode stack launcher, streaming client, experiment and ablation drivers
analysis/           one script per research question; make_all.sh regenerates everything
scripts/            topology discovery, repository self-test, post-sweep chain, shell environment helper
configs/            site configuration files (sites/*.env) and the two-tenant smoke configuration
experiments/adroit/ runbook of the campaign, old-to-new path map, as_run/ frozen original scripts
results/adroit/     raw_results/ (one CSV row per transfer or kernel launch), processed_results/, logs/   [frozen]
figures/adroit/     the twelve figures (PNG and PDF)                                                      [frozen]
related_work/       evidence ledger, per-paper notes, sources, positioning
reports/            ADROIT_REPORT.md, LIMITATIONS.md, ARTIFACT_MANIFEST.md, original memo, derived tables
```

## 10. How to reproduce

**A. Check the repository and regenerate the Adroit analysis (no GPU, about two minutes).**

```bash
python -m venv ~/dnf-analysis && ~/dnf-analysis/bin/pip install numpy==2.0.2 pandas==2.3.3 matplotlib==3.9.4
DNF_PYTHON=~/dnf-analysis/bin/python scripts/check_repo.sh
```

The self-test compiles every script, verifies checksums of the frozen scripts and results, checks that the
sweep drivers still generate the saved run configurations, regenerates all tables and figures into a temporary
directory and compares them with the baseline.

**B. Re-run the GPU benchmarks on a node with two GPUs.** See [benchmarks/README.md](benchmarks/README.md).
In short:

```bash
cp configs/sites/della.env.example configs/sites/della.env   # edit, then:
source configs/sites/della.env                                # sets DNF_SITE, DNF_PYTHON, ...
mkdir -p results/$DNF_SITE/{raw_results,processed_results,logs}
scripts/discover_topology.sh environment/$DNF_SITE/$(hostname -s)   # FIRST: know the path you are measuring
$DNF_PYTHON benchmarks/cuda_p2p/rq1_baseline.py --rounds 40 | tee results/$DNF_SITE/logs/rq1_baseline.log
$DNF_PYTHON benchmarks/contention/run_sweep.py --reps 2        # resumable; about 90 minutes on Adroit
bash scripts/run_post_sweep.sh                                 # extra runs, shared engine, NCCL transports
bash analysis/make_all.sh                                      # tables and figures for the new site
```

New results go to `results/<site>/`; the drivers refuse to write into a directory that contains a `FROZEN`
marker, so the Adroit baseline cannot be overwritten.

**C. SGLang prefill/decode.** See [serving/sglang/README.md](serving/sglang/README.md) and
[environment/README.md](environment/README.md).

The exact commands, order and timings of the original campaign are in
[experiments/adroit/README.md](experiments/adroit/README.md).

## 11. What remains

The single-node results cannot answer the research question. The next phase, on Della, is laid out in
[RESEARCH_PLAN.md](RESEARCH_PLAN.md): validate the real hardware and transport, repeat the highest-value
contention experiments across nodes with real RDMA queue pairs, study fan-in, run SGLang prefill and decode on
separate machines with an isolated fair-share baseline, and only then build a tenant-aware transfer scheduler.
[EXPERIMENT_STATUS.md](EXPERIMENT_STATUS.md) lists every experiment with its status and whether it must be
repeated.

## 12. Conventions

* `DNF_SITE` names the machine a run belongs to; results, figures and environment records are kept per site.
* Raw data is never edited. Negative results, failed attempts and contaminated runs stay in the repository and
  are labelled ([results/adroit/processed_results/ANOMALIES.md](results/adroit/processed_results/ANOMALIES.md)).
* Reports separate what was **measured** from what is a **proposed explanation**.
* "Slowdown" always states its baseline: uncontended, or fair-share.


## Phase II (2026-11-25): end-to-end token-latency isolation with a measured fair-share baseline

Branch `phase2`, results `results/della_p2/`. Question: is enforcing a tenant's fair share of communication sufficient for its
per-token bound, or is communication/inference coordination needed? Read [reports/PHASE2_MEMO.md](reports/PHASE2_MEMO.md) (ten
answers and the recommendation), then [reports/PHASE2_REPORT.md](reports/PHASE2_REPORT.md) (evidence), [EXPERIMENT_STATUS.md](EXPERIMENT_STATUS.md)
§D, [related_work/PHASE2_MECHANISMS.md](related_work/PHASE2_MECHANISMS.md) and [related_work/POSITIONING.md](related_work/POSITIONING.md) §6.
New code: `serving/sglang/dnf_patch/` (instrumented, paceable, schedulable KV sender), `slurm/p2_serving.sbatch`, `slurm/p2_incast.sbatch`,
harness blocks b11–b13, `analysis/p2_*.py`, `scripts/nic_sample.py`.


## Phase III (2026-11-25/26): predictive end-to-end isolation

Branch `phase3`, results `results/della_p3/` (frozen).  Question: can token-latency isolation be predicted and enforced from existing
resource-level guarantees (average bandwidth; bandwidth plus bounded service lag), or does the inference execution structure have to
enter the translation?  Read [reports/PHASE3_MEMO.md](reports/PHASE3_MEMO.md) (twelve answers, recommendation B: compositional
isolation paper), then [reports/PHASE3_REPORT.md](reports/PHASE3_REPORT.md) (§1 burst generator, §2–3 burst-duration boundary in the
harness and in serving, §4 controlled replication incl. exclusive nodes, §5 models A/B/C on 39 held-out conditions, §6 chunk size x
context, §7 NVLink, §8 offline configuration search, §9 arrival rate, §10 admission between chunks, §11 multiple bottlenecks),
[reports/PHASE3_PLAN.md](reports/PHASE3_PLAN.md), [EXPERIMENT_STATUS.md](EXPERIMENT_STATUS.md) §E,
[related_work/PHASE3_ABSTRACTIONS.md](related_work/PHASE3_ABSTRACTIONS.md), [reports/PAPER_DRAFT.md](reports/PAPER_DRAFT.md).
New code: sender-driven burst generator (`benchmarks/xnode/xnode_tenants.py`), harness blocks b14*/b15, `run_p3_nvlink.py`,
`slurm/p3_*.sbatch`, `analysis/p3_*.py`, `scripts/p3_analyse.sh`; figures `figures/della_p3/fig_p3_*`.
