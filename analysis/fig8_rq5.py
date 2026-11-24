"""RQ5: bulk-after-prefill vs layerwise (pipelined) KV transfer — completion time, compute slowdown from overlap, and interference caused to a foreground tenant.
Hypothesis: layerwise hides most transfer time (lower completion) but turns one short bulk flow into a long low-intensity flow, changing (possibly worsening) a concurrent tenant's latency distribution.
Support: completion(layerwise) < completion(bulk); A's FCT distribution under layerwise differs from bulk (more arrivals affected, each less).  Weaken: no difference in A's distribution.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
SC = [("32k", "8B@32K-like: 4 GiB KV, ~90 ms/layer"), ("4k", "8B@4K-like: 512 MiB KV, ~9 ms/layer"), ("stress", "stress: 4 GiB KV, ~4.5 ms/layer")]
rows, arows = [], []
aal = load_run("rq5", "A256MB_alone_100ms_r0", "A"); aal_c, _ = clean_arrivals(aal) if aal is not None else (None, 0); amed = float(np.median(aal_c.host_ms)) if aal is not None else np.nan
for sn, sl in SC:
    for mode in ("bulk", "layerwise"):
        for fg in ("alone", "A256MB"):
            name = f"P{sn}_{mode}_{fg}_r0"; p = load_run("rq5", name, "P")
            if p is None: continue
            pc, _ = clean_arrivals(p); tot = pc.event_ms.values; comp = pc.compute_ms.values
            rows.append({"scenario": sn, "scenario_label": sl, "mode": mode, "foreground": fg, "n": len(tot), "kv_bytes": int(p.bytes.iloc[0]), "layers": int(p.layers.iloc[0]),
                         "completion_median_ms": float(np.median(tot)), "completion_p99_ms": q(tot, 99), "compute_median_ms": float(np.median(comp)), "exposed_transfer_median_ms": float(np.median(tot - comp)),
                         "ideal_transfer_ms": int(p.bytes.iloc[0]) / 22.65e9 * 1e3})
            if fg == "A256MB":
                a = load_run("rq5", name, "A"); ac, dropped = clean_arrivals(a); x = ac.host_ms.values; s = summ(x)
                # fraction of A arrivals that overlapped a prefill in flight
                ov = np.array([((p.t_issue < td) & (p.t_done > ti)).any() for ti, td in zip(ac.t_issue, ac.t_done)])
                arows.append({"scenario": sn, "mode": mode, "n": s["n"], "A_alone_median_ms": amed, "A_fct_median_ms": s["median"], "A_fct_p95_ms": s["p95"], "A_fct_p99_ms": s["p99"], "A_fct_max_ms": s["max"], "A_slowdown_median": s["median"] / amed, "A_slowdown_p99": s["p99"] / amed,
                              "frac_arrivals_overlapping_prefill": float(ov.mean()), "frac_arrivals_slowed_gt10pct": float(np.mean(x > 1.1 * amed)), "A_delta_sum_ms_per_prefill": float((x - amed).clip(min=0).sum() / max(len(pc), 1))})
                for v in x: arows.append({"scenario": sn, "mode": mode, "_trial_fct_ms": v})
tab = pd.DataFrame(rows); tab.to_csv(f"{PROC}/rq5_prefill_transfer.csv", index=False)
atab = pd.DataFrame([r for r in arows if "_trial_fct_ms" not in r]); atab.to_csv(f"{PROC}/rq5_foreground_interference.csv", index=False)
trials = pd.DataFrame([r for r in arows if "_trial_fct_ms" in r])
pd.set_option("display.width", 250)
if len(tab): print(tab.drop(columns="scenario_label").round(2).to_string(index=False))
if len(atab): print(atab.round(3).to_string(index=False))
if len(tab):
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.0))
    ax = axes[0]; g = tab[tab.foreground == "alone"]; xs = np.arange(len(SC)); w = 0.36
    for j, mode in enumerate(("bulk", "layerwise")):
        gg = g[g["mode"] == mode].set_index("scenario").reindex([s for s, _ in SC])
        ax.bar(xs + (j - 0.5) * w, gg.compute_median_ms, w, color=PS.SERIES[j], label=f"{mode}: compute", alpha=0.55)
        ax.bar(xs + (j - 0.5) * w, gg.exposed_transfer_median_ms, w, bottom=gg.compute_median_ms, color=PS.SERIES[j], label=f"{mode}: exposed transfer")
        for x_, (c, e, t) in zip(xs + (j - 0.5) * w, zip(gg.compute_median_ms, gg.exposed_transfer_median_ms, gg.completion_median_ms)): ax.text(x_, t, f"{t:.0f}", ha="center", va="bottom", fontsize=7, color=PS.INK2)
    ax.set_xticks(xs); ax.set_xticklabels(["8B@32K-like\n4 GiB KV", "8B@4K-like\n512 MiB KV", "stress\n4 GiB, fast layers"], fontsize=8); ax.set_ylabel("prefill + KV transfer completion, median (ms)"); ax.set_title("(a) Completion: bulk vs layerwise (alone)"); ax.legend(fontsize=7)
    ax = axes[1]
    if len(atab):
        for j, mode in enumerate(("bulk", "layerwise")):
            gg = atab[atab["mode"] == mode].set_index("scenario").reindex([s for s, _ in SC])
            ax.bar(xs + (j - 0.5) * w, 100 * gg.frac_arrivals_slowed_gt10pct, w, color=PS.SERIES[j], label=f"{mode}")
            for x_, (f, p99) in zip(xs + (j - 0.5) * w, zip(gg.frac_arrivals_slowed_gt10pct, gg.A_slowdown_p99)):
                if np.isfinite(f): ax.text(x_, 100 * f + 1, f"p99\n{p99:.2f}×", ha="center", va="bottom", fontsize=7, color=PS.INK2)
    ax.set_xticks(xs); ax.set_xticklabels(["32K-like", "4K-like", "stress"], fontsize=8); ax.set_ylabel("foreground arrivals slowed > 10 % (%)"); ax.set_title("(b) Interference caused to another tenant\n(bars: share of arrivals hit; text: p99 slowdown)"); ax.legend(fontsize=7, loc="upper left"); ax.set_ylim(0, 60)
    ax = axes[2]
    if len(trials):
        for j, mode in enumerate(("bulk", "layerwise")):
            for i, (sn, ls) in enumerate([("32k", "-"), ("stress", "--")]):
                x = np.sort(trials[(trials["mode"] == mode) & (trials.scenario == sn)]._trial_fct_ms.values)
                if len(x): ax.step(x, np.arange(1, len(x) + 1) / len(x), where="post", color=PS.SERIES[j], ls=ls, label=f"{mode}, {sn} (n={len(x)})", lw=1.5)
        if aal is not None:
            x = np.sort(aal_c.host_ms.values); ax.step(x, np.arange(1, len(x) + 1) / len(x), where="post", color=PS.MUTED, label=f"A alone (n={len(x)})", lw=1.2)
    ax.set_xlabel("A FCT (ms)"); ax.set_ylabel("ECDF"); ax.set_title("(c) Foreground latency distribution"); ax.legend(fontsize=7)
    fig.suptitle("Fig. 8 — Bulk-after-prefill vs layerwise KV transfer (synthetic 32-layer prefill on GPU0, KV pushed to GPU1): completion and cross-tenant interference", fontsize=9.5)
    PS.finish(fig, f"{PLOTS}/fig8_rq5_layerwise", caption="Prefill = 32 sequential GEMM stages on a compute stream; KV chunk per layer transferred on a second stream (layerwise) or all at once after the last layer (bulk), cudaMemcpyPeerAsync GPU0→GPU1. Foreground A = separate process, 256 MB every 100 ms. Data: processed_results/rq5_prefill_transfer.csv, rq5_foreground_interference.csv")
    print("fig8 written")
