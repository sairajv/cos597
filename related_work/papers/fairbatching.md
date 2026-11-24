# FairBatching — FairBatching: Fairness-Aware Batch Formation for LLM Inference
- **Citation:** Hongtao Lyu, Boyue Liu, Mingyu Wu, Haibo Chen (IPADS, Shanghai Jiao Tong University). arXiv:2510.14392v1, submitted 2025-10-16 (only version); preprint, no venue listed.
- **Links:** https://arxiv.org/abs/2510.14392 ; https://arxiv.org/html/2510.14392v1 ; https://arxiv.org/pdf/2510.14392v1
- **Verification status:** Unmarked statements come from the evidence ledger (full text read 2026-10-31). Statements marked "(re-read 2026-11-24)" were added today from the arXiv HTML v1 (Abstract, Secs. 3.4, 4, 5.1–5.3, 5.5, 6.2). Tables 3 and 4 were re-read today and match the ledger.

## Problem it solves
Sarathi-style stall-free batching protects decode at the expense of prefill. With vLLM, Qwen3-14B and the Qwen-Bailian trace (TTFT SLO 500 ms, TPOT SLO 50 ms): "the aggregate progress of all decode tasks is at least 1,000 tokens ahead of the TPOT target. However, prefill tasks periodically fall behind their TTFT targets" (Sec. 2.4, Figs. 1–2). Stated root cause: "the non-monotonic nature of Time-Between-Tokens (TBT) as a scheduling metric and the rigid decode-prioritizing policy". "Fairness" here means a fair split of compute between prefill and decode tasks, not between tenants.

## Main abstraction
Slack against an absolute SLO envelope (Sec. 3.1): "token_ddl_{i,j} = arrival_i + ttft_slo + tpot_slo × j", "request_ddl_i = token_ddl_{i, next_output_idx}", "slack_i = request_ddl_i − current_time". The deadline does not depend on progress, so a token produced early accumulates slack.

## Mechanism
- Time-based batch capacity (Sec. 3.2): "init_time_budget = max(min_i slack_i, min_i tpot_slo_i)"; step-time model "batch_time = a + b * total_new_tokens + c * total_context" with ±1.3% error, against ±5.2% for a token budget.
- Three-group batch formation (Algorithm 1, Sec. 3.3): urgent decodes (slack below init_time_budget + min_tpot_slo), then prefills, then remaining decodes, each sorted by ascending slack, admitted until the budget is used.
- Prefill Admission Budget (PAB): each engine reports how many more prefill tokens it can take without SLO violations; a cluster load balancer routes on it (Sec. 3.4, Appendix A) (re-read 2026-11-24).
- Implementation: a pluggable scheduler for vLLM v0.10.1.1 (Sec. 4) (re-read 2026-11-24).

## Evaluation
- Hardware (Table 1): LLaMA3.1-8B on 1x A800-80GB-PCIe; Qwen3-14B on 1x H20-96GB-SXM; Qwen3-32B on 2x H20; LLaMA3.3-70B on 4x H20 (re-read 2026-11-24).
- Workloads (Table 2): BurstGPT, QwenTrace, AzureTrace; TTFT SLO 500/500/2000 ms, TPOT SLO 50 ms (re-read 2026-11-24).
- Baselines (Sec. 5.1): vLLM-vanilla (prefill-prioritized) and vLLM-sarathi (stall-free, token budget tuned per test); variants FairBatching-vanilla and FairBatching-PAB (with admission control) (re-read 2026-11-24).
- Headline numbers: Table 4 (Qwen3-14B, QwenTrace, RPS 2.5): P99 TTFT 4585 ms (vLLM-sarathi) against 1998 ms (FairBatching-vanilla), 2.29x; P99 TPOT 614 ms (vLLM-vanilla) against 50 ms. Table 3: peak goodput, geometric mean over four models, +20.0% (vanilla) and +90.1% (PAB) over the best baseline. Cluster level (Sec. 5.5, Fig. 8): data-parallel group of single-GPU Qwen3-14B engines, DP=8, +54.3% on QwenTrace.

## Relation to our work
FairBatching is the SLO-relative counterpart of FairInference; FairInference contrasts itself with it (FairInference Secs. 2.3, 8). It is "PD-collocated", "which avoids KV-cache transfer overhead" (Sec. 6.2), so the transfer path we study does not exist in its system; Sec. 3.3 calls moving a decode task's KV between nodes "a costly operation that introduces significant overhead". What carries over is the form of its controls: an urgency metric and a budget expressed in time. Corresponding Adroit experiments: RQ1 gives the transfer-time model such a budget would need (22.65 GB/s per direction, 16–24 µs fixed cost); RQ4 is the transfer analog of urgency-ordered admission (a chunk-boundary priority yield brought a foreground transfer from 23.9 ms to 13.0 ms with 64 MB chunks, 11.85 ms alone, at about 1% background cost; FIFO chunking alone gained at most 15%); RQ10 shows a real 1P1D deployment adds a transfer this scheduler never sees (TTFT +11..+97 ms with one competing transfer process).

## What it already solves — do NOT claim as novel
- Slack/deadline-driven dynamic priority that beats FIFO and static decode-first ordering inside one engine.
- A time-unit budget backed by a linear step-time model.
- Exporting a per-engine admission budget to a cluster load balancer.
- The observation that static class priority wastes slack.

## What remains unanswered (relative to our question)
- Deadlines are absolute SLOs supplied per request; nothing is measured relative to an isolated or fair-share run.
- The two "classes" are phases of the same requests; no per-tenant accounting. Searched today's full text for "tenant" and "isolation": the only hit is a reference title.
- The step-time model has no communication term; a request whose next token waits on data movement rather than compute is not modeled.
- No P/D disaggregated configuration is evaluated (data-parallel replicas do not move KV).

## Relevant sections and figures
Sec. 2.4 (Figs. 1–2); Sec. 3.1 (slack equations); Sec. 3.2 (time budget, step-time model); Sec. 3.3 (Algorithm 1); Sec. 3.4 and Appendix A (PAB); Sec. 5.1 (Tables 1–2); Sec. 5.2 (Fig. 5, Table 3); Sec. 5.3 (Table 4, Fig. 6); Sec. 5.5 (Fig. 8); Sec. 6.2.

## Claims that still require verification
- Sec. 5.3 prose says P99 TPOT is "12.28x smaller than vLLM-sarathi", but Table 4 gives vLLM-sarathi 49 ms and vLLM-vanilla 614 ms; 614/50 = 12.28 matches vLLM-vanilla. We follow the table; the prose looks like an attribution error in the paper.
- No venue is listed; no code was inspected.
