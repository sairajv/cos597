"""RQ4: bulk vs chunked background transfer — A latency vs B slowdown Pareto, and chunking throughput overhead.
Hypothesis: chunking B (and letting A run between chunks) reduces A's FCT at some B throughput cost; the useful granularity is where most of the A benefit is reached before B's overhead grows.
Support: A FCT falls with smaller chunks (esp. with yield) while B slowdown rises only at small chunks.
Weaken: A FCT independent of chunk size (hardware already interleaves) — then chunking is irrelevant on this path and only the explicit yield policy matters.
Policies: FIFO (B issues chunks back-to-back, sync per chunk) vs yield (B waits while A has a transfer in flight).
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
CH = ["bulk", "1GB", "256MB", "64MB", "16MB"]

def b_flows(b):
    """per-flow completion (flow index i): last chunk done - first chunk issue"""
    g = b.groupby("i").agg(t0=("t_issue", "min"), t1=("t_done", "max"), nb=("bytes", "sum"), nchunks=("chunk_i", "count"))
    g = g[g.nb == g.nb.max()]  # complete flows only
    return (g.t1 - g.t0) * 1e3, g.nb.sum() / (g.t1.max() - g.t0.min()) / 1e9

rows = []
for rep in (0, 1):
    for cn in CH:
        b = load_run("rq4", f"B8GB_chunk{cn}_alone_r{rep}", "B")
        if b is None: continue
        fl, bw = b_flows(b)
        rows.append({"rep": rep, "A_size": "none", "chunk": cn, "policy": "alone", "B_flow_fct_median_ms": float(np.median(fl)), "B_flows": len(fl), "B_GBps": bw, "A_n": 0})
    for an in ("64MB", "256MB"):
        alone = pooled("rq2", f"A{an}_alone", "A"); alone_c, _ = clean_arrivals(alone); base_med = float(np.median(alone_c.host_ms)) if alone is not None else np.nan
        for cn in CH:
            for pol, suf in (("FIFO", ""), ("yield", "_yield")):
                name = f"A{an}_B8GB_chunk{cn}{suf}_r{rep}"
                a = load_run("rq4", name, "A"); b = load_run("rq4", name, "B")
                if a is None or b is None: continue
                a_c, dropped = clean_arrivals(a); fa = a_c.host_ms.values; fl, bw = b_flows(b)
                # only A arrivals that actually overlapped a B flow in flight
                bint = b.groupby("i").agg(t0=("t_issue", "min"), t1=("t_done", "max"))
                ov = np.array([((bint.t0 < td) & (bint.t1 > ti)).any() for ti, td in zip(a_c.t_issue, a_c.t_done)])
                rows.append({"rep": rep, "A_size": an, "chunk": cn, "policy": pol, "B_flow_fct_median_ms": float(np.median(fl)), "B_flows": len(fl), "B_GBps": bw, "A_n": len(fa), "A_n_overlapping": int(ov.sum()),
                             "A_alone_median_ms": base_med, "A_fct_median_ms": float(np.median(fa)), "A_fct_p95_ms": q(fa, 95), "A_fct_p99_ms": q(fa, 99), "A_fct_max_ms": fa.max(),
                             "A_fct_median_overlap_ms": float(np.median(fa[ov])) if ov.any() else np.nan, "A_fct_p99_overlap_ms": q(fa[ov], 99) if ov.any() else np.nan, "A_dropped": dropped})
tab = pd.DataFrame(rows); tab.to_csv(f"{PROC}/rq4_runs.csv", index=False)
if len(tab):
    base = tab[tab.policy == "alone"].groupby("chunk").B_flow_fct_median_ms.mean(); bulk_alone = base.get("bulk", np.nan)
    tab["B_slowdown_vs_bulk_alone"] = tab.B_flow_fct_median_ms / bulk_alone
    agg = tab.groupby(["A_size", "chunk", "policy"]).agg(reps=("rep", "count"), B_flow_fct_ms=("B_flow_fct_median_ms", "mean"), B_slowdown=("B_slowdown_vs_bulk_alone", "mean"), B_GBps=("B_GBps", "mean"),
                                                        A_alone_ms=("A_alone_median_ms", "mean"), A_med_ms=("A_fct_median_ms", "mean"), A_p99_ms=("A_fct_p99_ms", "mean"), A_max_ms=("A_fct_max_ms", "max"), A_med_overlap_ms=("A_fct_median_overlap_ms", "mean"), A_p99_overlap_ms=("A_fct_p99_overlap_ms", "mean"), A_n=("A_n", "sum")).reset_index()
    agg["chunk_order"] = agg.chunk.map({c: i for i, c in enumerate(CH)}); agg = agg.sort_values(["A_size", "policy", "chunk_order"])
    agg.to_csv(f"{PROC}/rq4_summary.csv", index=False)
    pd.set_option("display.width", 250); print(agg.drop(columns="chunk_order").round(2).to_string(index=False))
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.0))
    for p, an in enumerate(["64MB", "256MB"]):
        ax = axes[p]
        for j, pol in enumerate(["FIFO", "yield"]):
            g = agg[(agg.A_size == an) & (agg.policy == pol)].sort_values("chunk_order")
            if not len(g): continue
            ax.plot(g.B_slowdown, g.A_p99_ms, "-", color=PS.SERIES[j], lw=1.2, alpha=0.6)
            ax.scatter(g.B_slowdown, g.A_p99_ms, color=PS.SERIES[j], s=40, label=f"{pol}: A p99", zorder=3, marker="^")
            ax.scatter(g.B_slowdown, g.A_med_ms, color=PS.SERIES[j], s=28, label=f"{pol}: A median", zorder=3, marker="o", facecolors="none")
            for _, r in g.iterrows(): ax.annotate(r.chunk, (r.B_slowdown, r.A_p99_ms), textcoords="offset points", xytext=(5, 4), fontsize=7, color=PS.INK2)
        al = agg[(agg.A_size == an)].A_alone_ms.dropna()
        if len(al): ax.axhline(float(al.iloc[0]), color=PS.MUTED, ls="--", lw=1, label="A alone (median)")
        ax.set_xlabel("B slowdown = B 8 GB flow time / bulk-alone flow time"); ax.set_ylabel(f"A FCT, {an} (ms)"); ax.set_title(f"({'ab'[p]}) Pareto: A latency vs B slowdown, A = {an}"); ax.legend(fontsize=7); ax.axvline(1, color=PS.AXIS, lw=0.8)
    ax = axes[2]
    g = tab[tab.policy == "alone"].groupby("chunk").agg(B_GBps=("B_GBps", "mean"), lo=("B_GBps", "min"), hi=("B_GBps", "max")).reindex(CH)
    ax.bar(range(len(CH)), g.B_GBps, color=PS.SERIES[2], width=0.6); ax.errorbar(range(len(CH)), g.B_GBps, yerr=[g.B_GBps - g.lo, g.hi - g.B_GBps], fmt="none", ecolor=PS.INK2, capsize=3)
    for i, v in enumerate(g.B_GBps): ax.text(i, v + 0.3, f"{v:.2f}", ha="center", fontsize=8, color=PS.INK2)
    ax.set_xticks(range(len(CH))); ax.set_xticklabels(["bulk (8 GB)"] + CH[1:]); ax.set_xlabel("B chunk size (sync after every chunk)"); ax.set_ylabel("B standalone throughput (GB/s)"); ax.set_title("(c) Throughput cost of chunking (B alone)"); ax.set_ylim(0, 26); ax.axhline(22.65, color=PS.MUTED, lw=1, ls=":")
    fig.suptitle("Fig. 4 — Bulk vs chunked background transfer: foreground latency vs background slowdown (B: 8 GB flows GPU0→GPU1; A: random arrivals during B)", fontsize=10)
    PS.finish(fig, f"{PLOTS}/fig4_rq4_chunking", caption="A: 40 arrivals per run, uniformly jittered (0–300 ms) on a 600 ms period, 2 repeats pooled; B: separate process, 8 GB per flow, chunk = per-cudaMemcpyPeerAsync size with a stream sync after each chunk. 'yield' = B defers its next chunk while A has a transfer in flight (strict foreground priority, software). Path: cudaMemcpyPeerAsync, PCIe Gen4 x16 + UPI. Data: processed_results/rq4_summary.csv, rq4_runs.csv")
    print("fig4 written")
