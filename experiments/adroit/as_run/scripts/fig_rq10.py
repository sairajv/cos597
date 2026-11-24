"""RQ10: real SGLang 1P1D (Qwen2.5-0.5B-Instruct, NIXL/UCX cuda_ipc over the same PCIe+UPI path): TTFT vs prompt length
under no competing communication / 1 competing context / 4 competing processes.  Overlays the Δ predicted from the
microbenchmarks: Δ_pred = KV_bytes(prompt) / 22.65 GB/s × (number of competing contexts) — the per-context sharing law."""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
D = f"{RAW}/rq10"; kv = json.load(open(f"{PROC}/rq8_kv_mapping.json"))["models"]
bpt = next(v for k, v in kv.items() if "0.5b" in k.lower().replace("_", ".") or "0_5b" in k.lower())["kv_bytes_per_token_fp16"]
BW = json.load(open(f"{PROC}/rq1_fits.json"))["0->1 src"]["asymptotic_GBps"]
COND = [("nocomp", "no competing communication", 0), ("comp1", "1 competing context (4 GB flows)", 1), ("comp4", "CONTAMINATED: 4 new + 1 leftover competing contexts", 5), ("nocomp2", "CONTAMINATED: 5 leftover competing contexts (meant as baseline)", 5)]
ABL = [("abl_nocomp", "ablation: no competition", 0), ("abl_ctx_only", "ablation: process holding CUDA contexts, no traffic", 0), ("abl_cpu_spin", "ablation: one CPU-spinning process, no CUDA", 0),
       ("abl_comp1_reverse", "ablation: 1 context, 4 GB flows 1→0 (reverse)", 1), ("abl_comp1_pull", "ablation: 1 context, 4 GB flows 0→1 pulled by GPU1's CE", 1), ("abl_comp1_chunk64", "ablation: 1 context, 0→1 in 64 MB chunks (sync per chunk)", 1),
       ("abl_comp1b", "ablation: 1 context, 4 GB flows 0→1 (repeat of comp1)", 1), ("abl_comp4b", "ablation: 4 competing processes × 4 streams (clean rerun)", 4), ("abl_nocomp2", "ablation: no competition (after)", 0)]
PS64 = [("ps64_nocomp", "page-size 64: no competition", 0), ("ps64_comp1", "page-size 64: 1 competing context", 1), ("ps64_comp4", "page-size 64: 4 competing processes", 4), ("ps64_nocomp2", "page-size 64: no competition (after)", 0)]
IPC = [("ipc_nocomp", "UCX cuda_ipc forced: no competition", 0), ("ipc_comp1", "UCX cuda_ipc forced: 1 competing context", 1), ("ipc_comp4", "UCX cuda_ipc forced: 4 competing processes", 4), ("ipc_nocomp2", "UCX cuda_ipc forced: no competition (after)", 0)]
COND = COND + ABL + PS64 + IPC
rows = []
for tag, lab, k in COND:
    p = f"{D}/{tag}.csv"
    if not os.path.exists(p): continue
    d = pd.read_csv(p); d = d[(d.phase == "measure") & (d.http_status == 200) & d.ttft_ms.notna()]
    for L, g in d.groupby("target_tokens"):
        pt = int(g.prompt_tokens.replace("", np.nan).dropna().astype(float).median()) if g.prompt_tokens.notna().any() else int(L)
        rows.append({"cond": tag, "cond_label": lab, "competitors": k, "target_tokens": int(L), "prompt_tokens": pt, "n": len(g), "ttft_median_ms": g.ttft_ms.median(), "ttft_p90_ms": g.ttft_ms.quantile(0.9), "ttft_max_ms": g.ttft_ms.max(),
                     "e2e_median_ms": g.e2e_ms.median(), "itl_mean_ms": g.itl_mean_ms.astype(float).mean(), "kv_bytes": pt * bpt, "kv_transfer_alone_ms": pt * bpt / (BW * 1e9) * 1e3, "delta_pred_ms": pt * bpt / (BW * 1e9) * 1e3 * k})
tab = pd.DataFrame(rows)
if not len(tab): print("no rq10 data"); raise SystemExit
base = tab[tab.cond == "nocomp"].set_index("target_tokens").ttft_median_ms; base_abl = tab[tab.cond == "abl_nocomp"].set_index("target_tokens").ttft_median_ms if (tab.cond == "abl_nocomp").any() else base
base_ps = tab[tab.cond == "ps64_nocomp"].set_index("target_tokens").ttft_median_ms if (tab.cond == "ps64_nocomp").any() else base
base_ipc = tab[tab.cond == "ipc_nocomp"].set_index("target_tokens").ttft_median_ms if (tab.cond == "ipc_nocomp").any() else base
ref = np.where(tab.cond.str.startswith("abl_"), tab.target_tokens.map(base_abl), np.where(tab.cond.str.startswith("ps64_"), tab.target_tokens.map(base_ps), np.where(tab.cond.str.startswith("ipc_"), tab.target_tokens.map(base_ipc), tab.target_tokens.map(base))))
tab["delta_ttft_median_ms"] = tab.ttft_median_ms - ref; tab["ttft_slowdown"] = tab.ttft_median_ms / ref
tab.to_csv(f"{PROC}/rq10_summary.csv", index=False); pd.set_option("display.width", 250); print(tab.round(2).to_string(index=False))
fig, axes = plt.subplots(1, 3, figsize=(16, 4.4))
ax = axes[0]
for j, (tag, lab, k) in enumerate([("nocomp", "no competing communication", 0), ("abl_comp1b", "1 competing context (4 GB flows 0→1)", 1), ("abl_comp4b", "4 competing processes × 4 streams", 4), ("ps64_nocomp", "page-size 64: no competition", 0), ("ipc_nocomp", "cuda_ipc forced: no competition", 0), ("ipc_comp1", "cuda_ipc forced: 1 competing context", 1)]):
    g = tab[tab.cond == tag].sort_values("target_tokens")
    if len(g): ax.plot(g.prompt_tokens, g.ttft_median_ms, "-o", color=PS.SERIES[j], label=f"{lab} (median)"); ax.plot(g.prompt_tokens, g.ttft_p90_ms, ":", marker="^", ms=4, color=PS.SERIES[j])
g = tab[tab.cond == "nocomp"].sort_values("target_tokens")
if len(g): ax.plot(g.prompt_tokens, g.kv_transfer_alone_ms, "--", color=PS.MUTED, label="KV transfer time alone (RQ1 bandwidth × KV bytes)")
ax.set_xscale("log", base=2); ax.set_yscale("log"); ax.set_xlabel("prompt tokens"); ax.set_ylabel("TTFT (ms; solid: median, dotted: p90)"); ax.set_title("(a) TTFT vs prompt length, SGLang 1P1D"); ax.legend(fontsize=7)
ax = axes[1]
for j, (tag, lab, k) in enumerate([("comp1", "1 competing context (run 1)", 1), ("abl_comp1b", "1 competing context (run 2)", 1), ("abl_comp4b", "4 competing processes", 4), ("ps64_comp1", "1 competing context, page-size 64", 1), ("ipc_comp1", "1 competing context, cuda_ipc forced", 1), ("ipc_comp4", "4 competing processes, cuda_ipc forced", 4)]):
    g = tab[tab.cond == tag].sort_values("target_tokens")
    if len(g): ax.plot(g.prompt_tokens, g.delta_ttft_median_ms, "-o", color=PS.SERIES[j], label=f"{lab}: measured ΔTTFT")
    if len(g) and tag in ("abl_comp1b", "abl_comp4b"): ax.plot(g.prompt_tokens, g.delta_pred_ms, "--", color=PS.SERIES[j], label=f"  KV-bytes prediction (k = {k})")
ax.axhline(0, color=PS.AXIS, lw=0.8); ax.set_xscale("log", base=2); ax.set_xlabel("prompt tokens"); ax.set_ylabel("ΔTTFT vs no competition (ms)"); ax.set_title("(b) Measured vs predicted communication delay"); ax.legend(fontsize=7)
ax = axes[2]; abl = tab[tab.cond.str.startswith("abl_") & (tab.cond != "abl_nocomp")]
if len(abl):
    tags = [t for t, _, _ in ABL if t != "abl_nocomp" and (abl.cond == t).any()]; Ls = sorted(abl.target_tokens.unique()); w = 0.8 / max(len(Ls), 1)
    for i, L in enumerate(Ls):
        g = abl[abl.target_tokens == L].set_index("cond").reindex(tags)
        ax.bar(np.arange(len(tags)) + (i - (len(Ls) - 1) / 2) * w, g.delta_ttft_median_ms, w, color=PS.SEQ_BLUE[min(1 + i, 6)], label=f"{L} tokens")
    ax.set_xticks(range(len(tags))); ax.set_xticklabels([t.replace("abl_", "").replace("_", " ") for t in tags], rotation=30, ha="right", fontsize=8); ax.axhline(0, color=PS.AXIS, lw=0.8)
    ax.set_ylabel("ΔTTFT vs ablation baseline, median (ms)"); ax.set_title("(c) Ablation: what in a competing process inflates TTFT?"); ax.legend(fontsize=7)
fig.suptitle("RQ10 — Real prefill/decode disaggregation (SGLang 0.5.23, NIXL/UCX, Qwen2.5-0.5B-Instruct) under competing GPU0→GPU1 traffic", fontsize=9.5)
PS.finish(fig, f"{PLOTS}/fig_rq10_sglang_pd", caption=f"Prefill on GPU0, decode on GPU1, KV over the same PCIe Gen4 x16 + UPI path; KV = {bpt/1024:.0f} KiB/token (fp16, 24 layers × 2 KV heads × 64). n per point in processed_results/rq10_summary.csv; competing traffic from scripts/tenants.py in separate processes.")
print("rq10 figure written")
