"""RQ3: logical tenant bandwidth share vs exposed concurrency (CUDA streams within one process, or separate processes).
Hypothesis (uncertain by design): B exposing k concurrent streams/processes takes a larger share of the path than A with 1 stream.
Support: share_A falls toward 1/(k+1) (per-flow sharing).  Weaken: share_A stays ~0.5 (per-tenant/per-context sharing) or path is simply saturated.
Concurrency unit tested: (i) CUDA streams inside ONE process/context ("str"); (ii) separate processes = separate CUDA contexts ("proc").  NOT RDMA QPs.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
KS = [1, 2, 4, 8]

def window_bw(dfs, trim=0.5):
    """dfs: {tenant: df}. Common steady-state window; returns {tenant: GB/s}, window length, rows per tenant"""
    w0 = max(d.t_issue.min() for d in dfs.values()) + trim; w1 = min(d.t_done.max() for d in dfs.values()) - trim
    out = {}
    for t, d in dfs.items():
        g = d[(d.t_issue >= w0) & (d.t_done <= w1)]; out[t] = (g.bytes.sum() / (w1 - w0) / 1e9, len(g), g)
    return out, w1 - w0

rows, fct_rows = [], []
for rep in (0, 1):
    for variant in ("str", "proc"):
        for k in KS:
            name = f"A_B{k}{variant}_r{rep}"
            a = load_run("rq3", name, "A")
            if a is None: continue
            bs = {}
            if variant == "str":
                bs["B"] = load_run("rq3", name, "B")
            else:
                for i in range(k): bs[f"B{i}"] = load_run("rq3", name, f"B{i}")
            if any(v is None for v in bs.values()): continue
            res, wl = window_bw({"A": a, **bs})
            bwA = res["A"][0]; bwB = sum(res[t][0] for t in bs); fa = res["A"][2].host_ms.values
            rows.append({"rep": rep, "variant": variant, "k": k, "window_s": wl, "BW_A_GBps": bwA, "BW_B_GBps": bwB, "BW_total_GBps": bwA + bwB, "share_A": bwA / (bwA + bwB),
                         "A_flows_in_window": len(fa), "A_fct_median_ms": float(np.median(fa)), "A_fct_p99_ms": q(fa, 99), "A_fct_max_ms": fa.max() if len(fa) else np.nan,
                         "ref_per_flow_fair": 1 / (k + 1), "ref_per_tenant_fair": 0.5})
            for f in fa: fct_rows.append({"rep": rep, "variant": variant, "k": k, "fct_ms": f})
    # standalone references
    a = load_run("rq3", f"A_alone_r{rep}", "A")
    if a is not None:
        res, wl = window_bw({"A": a}); fa = res["A"][2].host_ms.values
        rows.append({"rep": rep, "variant": "alone", "k": 0, "window_s": wl, "BW_A_GBps": res["A"][0], "BW_B_GBps": 0.0, "BW_total_GBps": res["A"][0], "share_A": 1.0, "A_flows_in_window": len(fa), "A_fct_median_ms": float(np.median(fa)), "A_fct_p99_ms": q(fa, 99), "A_fct_max_ms": fa.max(), "ref_per_flow_fair": 1, "ref_per_tenant_fair": 1})
        for f in fa: fct_rows.append({"rep": rep, "variant": "alone", "k": 0, "fct_ms": f})
    for k in KS:
        b = load_run("rq3", f"B{k}str_alone_r{rep}", "B")
        if b is not None:
            res, wl = window_bw({"B": b}); rows.append({"rep": rep, "variant": "Balone_str", "k": k, "window_s": wl, "BW_A_GBps": 0.0, "BW_B_GBps": res["B"][0], "BW_total_GBps": res["B"][0], "share_A": 0.0, "A_flows_in_window": 0, "A_fct_median_ms": np.nan, "A_fct_p99_ms": np.nan, "A_fct_max_ms": np.nan, "ref_per_flow_fair": np.nan, "ref_per_tenant_fair": np.nan})
    bs = {f"B{i}": load_run("rq3", f"B8proc_alone_r{rep}", f"B{i}") for i in range(8)}
    if all(v is not None for v in bs.values()):
        res, wl = window_bw(bs); tot = sum(res[t][0] for t in bs)
        rows.append({"rep": rep, "variant": "Balone_proc", "k": 8, "window_s": wl, "BW_A_GBps": 0.0, "BW_B_GBps": tot, "BW_total_GBps": tot, "share_A": 0.0, "A_flows_in_window": 0, "A_fct_median_ms": np.nan, "A_fct_p99_ms": np.nan, "A_fct_max_ms": np.nan, "ref_per_flow_fair": np.nan, "ref_per_tenant_fair": np.nan})
tab = pd.DataFrame(rows); tab.to_csv(f"{PROC}/rq3_share_runs.csv", index=False)
pd.DataFrame(fct_rows).to_csv(f"{PROC}/rq3_A_fct_trials.csv", index=False)
agg = tab.groupby(["variant", "k"]).agg(reps=("rep", "count"), share_A=("share_A", "mean"), share_A_min=("share_A", "min"), share_A_max=("share_A", "max"), BW_A=("BW_A_GBps", "mean"), BW_B=("BW_B_GBps", "mean"), BW_total=("BW_total_GBps", "mean"),
                                       A_fct_median_ms=("A_fct_median_ms", "mean"), A_fct_p99_ms=("A_fct_p99_ms", "mean"), A_flows=("A_flows_in_window", "sum")).reset_index()
agg.to_csv(f"{PROC}/rq3_summary.csv", index=False)
pd.set_option("display.width", 250); print(agg.round(3).to_string(index=False))

if len(agg):
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 3.9))
    ax = axes[0]
    for j, (variant, lab) in enumerate([("str", "B = k CUDA streams, 1 process"), ("proc", "B = k processes × 1 stream")]):
        g = agg[agg.variant == variant].sort_values("k")
        if len(g): ax.errorbar(g.k, g.share_A, yerr=[g.share_A - g.share_A_min, g.share_A_max - g.share_A], fmt="-o", color=PS.SERIES[j], label=lab, capsize=3)
    ax.plot(KS, [1 / (k + 1) for k in KS], "--", color=PS.MUTED, lw=1, label="per-flow fair: 1/(k+1)"); ax.axhline(0.5, color=PS.MUTED, lw=1, ls=":", label="per-tenant fair: 1/2")
    ax.set_xscale("log", base=2); ax.set_xticks(KS); ax.set_xticklabels(KS); ax.set_xlabel("B concurrency k (streams or processes)"); ax.set_ylabel("A's share  BW_A / (BW_A + BW_B)"); ax.set_ylim(0, 1.05); ax.set_title("(a) Tenant A share vs B concurrency"); ax.legend(fontsize=7.5)
    ax = axes[1]
    for j, variant in enumerate(["str", "proc"]):
        g = agg[agg.variant == variant].sort_values("k")
        if len(g): ax.plot(g.k, g.A_fct_median_ms, "-o", color=PS.SERIES[j], label=f"{variant}: median"); ax.plot(g.k, g.A_fct_p99_ms, ":", marker="^", ms=5, color=PS.SERIES[j], label=f"{variant}: p99")
    al = agg[agg.variant == "alone"]
    if len(al): ax.axhline(float(al.A_fct_median_ms.iloc[0]), color=PS.MUTED, lw=1, ls="--", label="A alone (median)")
    ax.set_xscale("log", base=2); ax.set_xticks(KS); ax.set_xticklabels(KS); ax.set_xlabel("B concurrency k"); ax.set_ylabel("A per-flow FCT, 256 MB (ms)"); ax.set_title("(b) A flow completion time vs B concurrency"); ax.legend(fontsize=7.5)
    ax = axes[2]
    for j, variant in enumerate(["str", "proc"]):
        g = agg[agg.variant == variant].sort_values("k")
        if len(g): ax.plot(g.k, g.BW_total, "-o", color=PS.SERIES[j], label=f"A+B total, {variant}")
    g = agg[agg.variant == "Balone_str"].sort_values("k")
    if len(g): ax.plot(g.k, g.BW_B, "-s", color=PS.SERIES[2], label="B alone, k streams")
    ax.axhline(22.65, color=PS.MUTED, lw=1, ls=":", label="single-flow plateau 22.65 GB/s")
    ax.set_xscale("log", base=2); ax.set_xticks(KS); ax.set_xticklabels(KS); ax.set_xlabel("concurrency k"); ax.set_ylabel("aggregate bandwidth (GB/s)"); ax.set_title("(c) Path saturation"); ax.legend(fontsize=7.5); ax.set_ylim(0, 26)
    fig.suptitle("Fig. 3 — Logical tenant bandwidth share vs exposed concurrency (A: 1 stream of 256 MB flows; B: k streams or k processes of 256 MB flows; both saturating, GPU0→GPU1)", fontsize=9.5)
    PS.finish(fig, f"{PLOTS}/fig3_rq3_share", caption=f"10 s runs, 2 repeats (error bars = min/max over repeats); throughput measured in the common steady-state window (0.5 s trimmed at both ends). Concurrency unit: CUDA streams in one context, or separate processes/contexts — not RDMA QPs. Path: cudaMemcpyPeerAsync, PCIe Gen4 x16 + UPI. Data: processed_results/rq3_summary.csv, rq3_share_runs.csv")
    print("fig3 written")
