"""RQ7: directional contention — does reverse-direction background traffic slow a forward transfer?
Hypothesis: PCIe/UPI are full-duplex, so reverse traffic should cost little; same-direction traffic halves bandwidth.
Support: Breverse slowdown ~1.0-1.1, Bsame ~2, Bboth ~ Bsame (+ small).  Weaken: Breverse ~ Bsame (single shared bottleneck).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
CONDS = [("alone", "alone"), ("Bsame", "B 4 GB flows 0→1 (same direction)"), ("Breverse", "B 4 GB flows 1→0 (reverse)"), ("Bboth", "B both directions")]
rows = []
for an in ("256MB", "1GB"):
    base = load_run("rq7", f"A{an}_alone_r0", "A")
    if base is None: continue
    bc, _ = clean_arrivals(base); bmed = float(np.median(bc.host_ms))
    for ck, cl in CONDS:
        a = load_run("rq7", f"A{an}_{ck}_r0", "A")
        if a is None: continue
        ac, dropped = clean_arrivals(a); x = ac.host_ms.values; s = summ(x)
        bws = {}
        for t in ("B", "B2"):
            b = load_run("rq7", f"A{an}_{ck}_r0", t)
            if b is not None: bws[t] = b.bytes.sum() / (b.t_done.max() - b.t_issue.min()) / 1e9
        rows.append({"A_size": an, "cond": ck, "cond_label": cl, "n": s["n"], "alone_median_ms": bmed, "fct_median_ms": s["median"], "fct_p99_ms": s["p99"], "fct_max_ms": s["max"], "delta_median_ms": s["median"] - bmed, "delta_p99_ms": s["p99"] - bmed,
                     "slowdown_median": s["median"] / bmed, "slowdown_p99": s["p99"] / bmed, "B_0to1_GBps": bws.get("B", 0.0) if ck != "Breverse" else 0.0, "B_1to0_GBps": bws.get("B2", bws.get("B", 0.0) if ck == "Breverse" else 0.0)})
tab = pd.DataFrame(rows); tab.to_csv(f"{PROC}/rq7_direction.csv", index=False)
pd.set_option("display.width", 250); print(tab.round(3).to_string(index=False))
if len(tab):
    fig, ax = plt.subplots(figsize=(6.5, 3.8)); w = 0.38
    for j, an in enumerate(("256MB", "1GB")):
        g = tab[tab.A_size == an].set_index("cond").reindex([c for c, _ in CONDS])
        ax.bar(np.arange(len(CONDS)) + (j - 0.5) * w, g.slowdown_median, w, color=PS.SERIES[j], label=f"A = {an} (median)"); ax.scatter(np.arange(len(CONDS)) + (j - 0.5) * w, g.slowdown_p99, color=PS.INK, s=14, marker="_", zorder=3)
    ax.axhline(1, color=PS.AXIS, lw=0.8); ax.axhline(2, color=PS.MUTED, lw=0.8, ls="--"); ax.set_xticks(range(len(CONDS))); ax.set_xticklabels(["alone", "same dir.", "reverse dir.", "both dir."]); ax.set_ylabel("A slowdown (bar: median, tick: p99)"); ax.set_title("RQ7 — Directional contention on the PCIe/UPI path (A: GPU0→GPU1)"); ax.legend(fontsize=8)
    PS.finish(fig, f"{PLOTS}/fig_rq7_direction", caption="A: 40 arrivals at 250 ms spacing; B: separate process(es), continuous 4 GB cudaMemcpyPeerAsync flows. Data: processed_results/rq7_direction.csv")
    print("rq7 figure written")
