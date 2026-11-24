"""RQ4b: shared software transfer engine (one process) — A latency vs B slowdown across chunk sizes and policies."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
CH = ["bulk", "1GB", "256MB", "64MB", "16MB", "4MB"]
tabs = []
for an in ("64MB", "256MB"):
    p = f"{RAW}/rq4b/queue_A{an}.csv"
    if not os.path.exists(p): continue
    d = pd.read_csv(p); d["A_size"] = an; tabs.append(d)
if not tabs: print("no rq4b data yet"); raise SystemExit
d = pd.concat(tabs); g = d.groupby(["A_size", "policy", "chunk"]).agg(n=("trial", "count"), A_alone_ms=("A_alone_ms", "first"), A_fct_median_ms=("A_fct_ms", "median"), A_fct_p90_ms=("A_fct_ms", lambda x: np.percentile(x, 90)), A_fct_max_ms=("A_fct_ms", "max"),
                                                                 B_alone_ms=("B_alone_ms", "first"), B_fct_median_ms=("B_fct_ms", "median"), B_GBps=("B_GBps", "median"), total_median_ms=("total_ms", "median")).reset_index()
g["B_slowdown"] = g.B_fct_median_ms / g.B_alone_ms; g["A_slowdown_median"] = g.A_fct_median_ms / g.A_alone_ms; g["A_slowdown_max"] = g.A_fct_max_ms / g.A_alone_ms
g["chunk_order"] = g.chunk.map({c: i for i, c in enumerate(CH)}); g = g.sort_values(["A_size", "policy", "chunk_order"]); g.to_csv(f"{PROC}/rq4b_queue_summary.csv", index=False)
pd.set_option("display.width", 250); print(g.drop(columns="chunk_order").round(2).to_string(index=False))
fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.3))
for p, an in enumerate(("64MB", "256MB")):
    ax = axes[p]; gg = g[g.A_size == an]
    for j, (pol, lab, mk) in enumerate([("bulk_fifo", "bulk B, A queued on same stream", "s"), ("two_streams", "bulk B, A on 2nd stream", "D"), ("chunk_fifo", "chunked B, A after current chunk", "o"), ("chunk_prio", "chunked B, A before next chunk", "^")]):
        h = gg[gg.policy == pol].sort_values("chunk_order")
        if not len(h): continue
        ax.scatter(h.B_slowdown, h.A_fct_median_ms, color=PS.SERIES[j], marker=mk, s=42, label=f"{lab} (median)", zorder=3)
        ax.scatter(h.B_slowdown, h.A_fct_max_ms, color=PS.SERIES[j], marker=mk, s=42, facecolors="none", zorder=3, label=f"{lab} (max)" if False else None)
        ax.plot(h.B_slowdown, h.A_fct_median_ms, color=PS.SERIES[j], lw=1, alpha=0.5)
        for _, r in h.iterrows(): ax.annotate(r.chunk, (r.B_slowdown, r.A_fct_median_ms), textcoords="offset points", xytext=(5, 3), fontsize=7, color=PS.INK2)
    if len(gg): ax.axhline(float(gg.A_alone_ms.iloc[0]), color=PS.MUTED, ls="--", lw=1, label="A alone")
    ax.set_yscale("log"); ax.set_xlabel("B slowdown = B flow time / B alone"); ax.set_ylabel(f"A FCT from arrival, {an} (ms)\nfilled = median, hollow = max"); ax.set_title(f"({'ab'[p]}) Shared engine, A = {an}"); ax.legend(fontsize=6.5); ax.axvline(1, color=PS.AXIS, lw=0.8)
ax = axes[2]
for j, an in enumerate(("64MB", "256MB")):
    h = g[(g.A_size == an) & (g.policy == "chunk_prio")].sort_values("chunk_order")
    if len(h): ax.plot(range(len(h)), h.A_fct_median_ms, "-o", color=PS.SERIES[j], label=f"A = {an}: A FCT median"); ax.plot(range(len(h)), h.A_fct_max_ms, ":", marker="^", ms=5, color=PS.SERIES[j], label=f"A = {an}: A FCT max")
h = g[(g.A_size == "64MB") & (g.policy == "chunk_prio")].sort_values("chunk_order")
ax2 = ax.twinx() if False else None
if len(h):
    ax.set_xticks(range(len(h))); ax.set_xticklabels([f"{c}\nB {v:.1f} GB/s" for c, v in zip(h.chunk, h.B_GBps)], fontsize=7.5)
ax.set_yscale("log"); ax.set_xlabel("B chunk size (priority policy); B standalone throughput below"); ax.set_ylabel("A FCT (ms)"); ax.set_title("(c) Granularity vs A latency"); ax.legend(fontsize=7)
fig.suptitle("Fig. 4b — Shared software transfer engine (one process/context serving both tenants): bulk vs chunked, FIFO vs priority", fontsize=10)
PS.finish(fig, f"{PLOTS}/fig4b_rq4b_queue_engine", caption="B: one 8 GB flow; A arrives at a random time in [5%, 50%] of B's duration; 20 trials per point. All copies cudaMemcpyPeerAsync GPU0→GPU1 issued from ONE process. Data: processed_results/rq4b_queue_summary.csv, raw_results/rq4b/")
print("fig4b written")
