# AGENTS.md — handoff for autonomous research agents

You are continuing a research project on token-latency fairness in prefill/decode-disaggregated LLM inference.
The previous agent worked on Princeton's Adroit cluster; you will most likely work on Della. You have this
repository and nothing else: no earlier conversation, no memory of the Adroit work. Everything you need is
here. If something is missing, say so in `CHANGELOG.md` rather than guessing.

## 1. Before you do anything

Read, in this order:

1. [README.md](README.md) — the problem, the hypothesis and how it changed.
2. [EXPERIMENT_STATUS.md](EXPERIMENT_STATUS.md) — what is finished, what needs validation, what does not exist.
3. [RESEARCH_PLAN.md](RESEARCH_PLAN.md) — the phases for Della, with hypotheses and decision rules.
4. [reports/ADROIT_REPORT.md](reports/ADROIT_REPORT.md) and [reports/LIMITATIONS.md](reports/LIMITATIONS.md) —
   every result with its code, data and caveats.
5. [related_work/POSITIONING.md](related_work/POSITIONING.md) — what already exists and must not be claimed.
   Then read, in full, the one paper there marked *abstract only* (Nuska, arXiv 2603.17456): it is the closest
   prior work found and nobody on this project has read it yet.

Then run `scripts/check_repo.sh`. It must end with `CHECK PASSED` before you change anything.

## 2. Rules

**Reuse.**
* Reuse the existing implementations instead of starting from scratch. The transfer primitive
  (`benchmarks/common/commlib.py`), the multi-tenant runner (`benchmarks/common/tenants.py`), the sweep
  definitions, the SGLang launcher and client, and the analysis scripts all work and encode decisions that cost
  time to get right (arrival scheduling, exclusion rules, cleanup of background processes).
* Preserve the methodology across hardware so results stay comparable: tenants as separate processes;
  scheduled arrivals; first and late arrivals excluded and counted; an uncontended baseline in every block;
  interleaved repeats; one CSV row per transfer; the run's configuration saved beside its data.

**Know what you are measuring.**
* Validate the topology and the actual transport before interpreting any result. Run
  `scripts/discover_topology.sh` on every node first.
* Never assume that an enabled communication backend is the one in use. On Adroit, NIXL was configured with
  `cuda_ipc` and silently used TCP software emulation; the two allocated GPUs were not connected by NVLink
  although each had an NVLink bridge. Read the library's own transport log
  ([benchmarks/rdma/README.md](benchmarks/rdma/README.md)).
* State the baseline of every slowdown: uncontended, or fair share.

**Evidence.**
* Save raw measurements and logs for every run, including failed ones. One row per transfer or request.
* Keep provenance: the exact command, configuration, software versions, node and time of every run
  (`manifest.csv`, `*_cfg.json`, `*_meta.json` show the pattern).
* Record failed experiments, anomalies and negative results where the next reader will find them
  (`results/<site>/processed_results/ANOMALIES.md`, the report, `EXPERIMENT_STATUS.md`). Do not delete them.
* Do not re-run a configuration until the result looks favourable. If you repeat, keep every repeat.
* Distinguish observations, hypotheses and confirmed mechanisms in everything you write. A cause is confirmed
  only by an experiment that isolates it from the alternatives.
* Make analysis reproduce the run's own numbers before reporting a table (the RQ1 analysis asserts this).

**Claims.**
* Do not claim a FairInference violation without the correct isolated fair-share baseline. A slowdown relative
  to an uncontended run is not a violation. No violation has been established so far.
* Do not claim novelty without checking `related_work/`. Chunking, pacing, priorities, deadline-aware transport
  and tenant-aware mediation of RDMA traffic exist (Justitia, PDQ, pFabric, D3, TENT).
* Do not present single-node or loopback results as cross-node RDMA behaviour.

**Do no harm to existing work.**
* Do not overwrite existing experimental results. `results/adroit/` is frozen (`FROZEN` marker, tag
  `adroit-baseline-v1`); the drivers refuse to write there. Put new work under `results/<site>/` with
  `DNF_SITE=<site>`. When a campaign is complete, add a `FROZEN` marker and a checksum file to its directory.
* Do not edit `experiments/adroit/as_run/`. It is the exact code that produced the Adroit results.
* Do not force-push or rewrite history. Work on a branch; commit small and often.
* Never commit credentials, tokens, private keys, model weights, virtual environments, caches or papers.
  Keep the repository private.

**Housekeeping.**
* Update `EXPERIMENT_STATUS.md` after every experiment suite, and `CHANGELOG.md` with every change of substance.
* Respect Princeton cluster policies and your resource allocation: read the cluster's documentation before
  requesting resources; never run workloads on login nodes; request only the GPUs and time you will use; do not
  hold GPUs idle; release allocations when done; stay within storage quotas; compute nodes may have no internet
  access, so download models and packages on the login node. If the user has given instructions about how to
  obtain or use allocations, follow those over anything written here.
* Prioritise experiments by scientific information gain, not by how many you can complete. Before each
  experiment write down the hypothesis, what result would support it and what result would weaken it.

## 3. Working conventions

| Thing | Convention |
|---|---|
| Site | `export DNF_SITE=della` (or `source configs/sites/della.env`); results in `results/della/`, figures in `figures/della/`, environment record in `environment/della/` |
| Interpreters | `DNF_PYTHON` (benchmarks, analysis), `DNF_SGLANG_PYTHON` (SGLang environment) |
| Results layout | `results/<site>/raw_results/<experiment>/<run>_{<tenant>.csv,cfg.json,meta.json}`, `processed_results/`, `logs/` |
| Run naming | `<condition>_r<repeat>`; never reuse a name for a different configuration |
| Analysis | `bash analysis/make_all.sh`; for a frozen site set `DNF_ANALYSIS_OUT=<dir>` |
| Background processes | stop them with `serving/sglang/kill_bg.sh` and check that no stray GPU process remains before the next condition: leftover processes contaminated two Adroit conditions |
| GPU work on one machine | serialise it. Two experiments on the same GPUs or path at the same time invalidate both |

## 4. Known traps (each cost time on Adroit)

* **The GPU pair you are given may not be the pair you think.** Check `nvidia-smi topo -m` and `nvlink -R`.
* **A transfer library may fall back silently.** Check its log every time the environment changes.
* **Killing a parent does not kill its children.** Python `multiprocessing` children survive `kill <parent>`.
* **`pgrep -f` / `pkill -f` match your own command line** when the pattern appears in it.
* **flashinfer's JIT needs `ninja`**; without it SGLang's prefill server dies at start-up. The Adroit runs used
  `--attention-backend triton --sampling-backend pytorch`.
* **NCCL communicators from separate processes on the same GPUs** slow each other by an order of magnitude; do
  not mistake this for a property of the link.
* **`nccl_tenants.py` and `tenants.py` are single-node.** Cross-node experiments need a new launcher.
* **Node-local `/tmp` may be private to a job and empty at start.** Do not rely on files surviving there.
* **Home directories may be small.** Keep environments, caches and results on scratch storage; set
  `PIP_CACHE_DIR`, `HF_HOME` and JIT cache directories explicitly.
* **The other GPUs of a shared node are an uncontrolled background.** Re-measure baselines in every block.

## 5. The first three experiments on Della, and why

1. **Topology and transport validation (Phase A1–A5).** Until the physical path, GPUDirect availability and the
   transport each library actually selects are known, no later number can be interpreted. On Adroit both the
   GPU pair and the SGLang transport turned out to be different from what the configuration suggested.
2. **One competing tenant across nodes with real RDMA, and the queue-pair multiplicity test (Phase B1–B2).**
   This is the experiment with the highest information gain. If a competing tenant's bulk transfers delay a
   victim far beyond the fair share, or if a tenant gains bandwidth by opening more queue pairs, the
   communication path is a first-order threat to token-latency fairness and needs a mechanism. If the NIC
   shares fairly and predictably, as the GPU copy path did, the term is bounded and the project reduces to
   budget accounting. Either outcome decides the direction of everything after it.
3. **SGLang with prefill and decode on separate machines, with per-phase timestamps and a verified data path
   (Phase D1–D2), followed immediately by the isolated fair-share baseline (D3).** The Adroit deployment showed a
   first-token penalty that bandwidth sharing does not explain, on a fallback path. Repeating it on the real
   path with the delay split into prefill, transfer and decode shows whether the penalty is a communication
   effect at all, and the baseline is the prerequisite for any fairness claim.

Shared-engine blocking with real engines (Phase B4) comes next: it needs the least new infrastructure after
the cross-node harness exists and it is where a mechanism would live.
