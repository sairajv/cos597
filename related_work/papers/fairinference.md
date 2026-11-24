# FairInference — Token Latency Fairness: Performance Isolation for Multi-Tenant LLM Serving
- **Citation:** Dev Bali, Soujanya Ponnapalli, Yichuan Wang, Natacha Crooks, Scott Shenker, Matei Zaharia (UC Berkeley). arXiv:2609.18112v1, submitted 2026-09-16 (only version); preprint, no venue listed.
- **Links:** https://arxiv.org/abs/2609.18112 ; https://arxiv.org/html/2609.18112v1 ; https://arxiv.org/pdf/2609.18112v1
- **Verification status:** Unmarked statements come from the evidence ledger (full text read 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the arXiv HTML v1. All quotes below were re-checked against the HTML today. The numbers of Tables 1, 4 and 7 are ledger-only.

## Problem it solves
Multi-tenant LLM engines couple clients through FIFO batching and the shared KV cache; a high-demand client can make a well-behaved client's TTFT "60x worse" (Sec. 2.2). Throughput-fair schedulers (VTC, DLPM) do not bound token latency; SLO schedulers (FairBatching, Kairos) bound absolute latency, not latency relative to isolation (Secs. 2.3, 8).

## Main abstraction
- **Isolated execution** (Sec. 3): "one where each client is assigned its fair share of resources, such as GPU memory capacity, bandwidth, and compute, and the resource usage of any client can not exceed their fair share". "Bandwidth" is GPU memory bandwidth (Sec. 2: "compute, memory bandwidth, and memory capacity"). Sec. 4.1: "each client runs alone on a dedicated fair-share slice of resources (e.g., 1/N of the system resources with N clients)".
- **δ-token fairness** (Sec. 3): "For a well-behaved client, if a token is generated after duration d in isolated execution, then this token must be generated within d+δ time units in multi-tenant execution, i.e., within a maximum delay (δ) independent of the demand of other clients." Deadline: "d^k = T_k^ISO + δ, ∀k" (Sec. 4.1). Well-behaved means usage at or below the fair share.
- **Additive delay decomposition** (Sec. 5.3.1): "δ_0 = δ^cache + δ_B^prefill" for the first token, "δ_k = δ_B^decode" for k>0; deadlines d_0 = T_0^ISO + δ_prefill + δ_cache and d_k = T_k^ISO + δ_decode (Sec. 5.3.2).

## Mechanism
- δ-fair scheduler (Algorithm 2, Sec. 5.1): prefill queue and decode set ordered earliest-deadline-first; a prefill is admitted only if no decode deadline is violated; clients below fair share go first.
- δ-fair KV cache (Algorithm 3, Sec. 5.2): reservation ρ_i = max(f_i − R_i^cache, 0) is protected from LRU eviction.
- T^ISO is estimated, never measured: a simulator models each user "with its fair share (1/N-th) of the current system's GPU memory and compute" (Sec. 5.6) from an affine latency model fitted for Llama-3 8B on A100-80GB (Secs. 5.4, 6) (re-read 2026-11-24).
- Assumptions (Secs. 4.1, 5.5): D_B^MT ≤ D_B^ISO (pooled decode never slower than isolated decode) and a bounded prefill rate, R < δ_decode / (P_p (δ_decode + D_p)) (Theorem 2). The first-token budget is split 80% cache / 20% prefill; built on SGLang v0.3.0 (Sec. 6).

## Evaluation
- Hardware (Sec. 7): "a single A100 GPU with 80 GB", Llama-3 8B Instruct, KV cache of about 320,000 tokens.
- Baselines (Sec. 7): plain SGLang, VTC, DLPM, and a static 1/N partition of KV memory that leaves the SGLang scheduling loop unchanged (re-read 2026-11-24).
- Workloads: 4-client microbenchmarks, e.g. Workload 2 with three well-behaved clients (50 completion tokens) and one high-demand client (6,000) (Sec. 7.1.2); an 8-client WildChat macrobenchmark (Sec. 7.2); δ ∈ {0, 1 s, 5 s}.
- Table 4 (Workload 2, p99 TTFT): plain SGLang 217 s, VTC 92.5 s, static partition 0.90 s, FairInference δ=0 1.07 s.
- Table 7 (macrobenchmark, p99 TTFT): SGLang 512 s, VTC 171 s, DLPM 273 s, FairInference 1.07 s (δ=0) and 1.36 s (δ=5 s).

## Relation to our work
This is the guarantee we test. Its fair-share resource list and delay terms are GPU-local; P/D disaggregation inserts a KV transfer before the second token that no term covers. Corresponding Adroit experiments:
- RQ1: uncontended transfer time (22.65 GB/s; 8 GB = 380 ms), a candidate transfer analog of T^ISO.
- RQ2/RQ3: one competing process = 2.00x transfer time; k processes = 1/(k+1) share (9.0x at k=8).
- RQ9: extra delay against δ. One competitor never exceeded 50 ms up to 1 GB; eight competitors exceeded 50 ms at 256 MB in 100% of trials.
- RQ10: real SGLang 1P1D, TTFT +11..+97 ms with one competing transfer process, +104..+336 ms with four; inter-token latency unchanged.

Caveat: our slowdowns are relative to an uncontended transfer, while FairInference's reference is a 1/N fair share. A 2.0x slowdown with two equal tenants is what a fair-share path would give. We have not established a violation relative to an isolated fair-share baseline.

## What it already solves — do NOT claim as novel
- Isolation-relative, per-token latency fairness, the δ knob and per-token deadlines.
- Bounding GPU compute/batching and KV-cache eviction/restoration interference on one GPU.
- An additive δ budget, and the stated idea that δ-fair stages compose (Sec. 3).
- Estimating isolated latency with a model because the hardware cannot be partitioned (Sec. 4.2.2).

## What remains unanswered (relative to our question)
- No communication term: no δ_comm, no transfer-time model, no definition of a fair share of an inter-GPU path.
- Whether the headroom assumption has a transfer analog: batching gives D^MT ≤ D^ISO, whereas our fixed-bandwidth path conserved throughput under sharing (RQ3).
- Composition is untested ("In future work, we intend to evaluate the composition property", Sec. 3); "multi-GPU settings" are future work (Sec. 9).
- Whether one FairInference scheduler per GPU keeps the end-to-end bound when transfers share a path.

## Relevant sections and figures
Sec. 3; Sec. 4.1 and Fig. 3; Sec. 4.2.2; Algorithms 2–3 (Secs. 5.1–5.2); Secs. 5.3.1–5.3.2; Secs. 5.4–5.6; Sec. 6; Sec. 7 (Tables 4, 7); Table 1; Secs. 8–9.

## Claims that still require verification
- Reading "bandwidth" in the Sec. 3 definition as GPU memory bandwidth is our inference from Sec. 2; the paper does not say interconnects are excluded.
- Workload 1 (Sec. 7.1.1, Table 3) is not used: the text gives both 10 and 12 prompts for the well-behaved client.
- No code was inspected.
