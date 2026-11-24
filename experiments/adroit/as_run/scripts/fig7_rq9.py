"""RQ9: communication budget exceedance P(Delta_comm > delta) for delta in {50,100,250,500,1000} ms, across all measured foreground conditions.
NOT a FairInference violation: no isolated FairInference baseline is constructed; Delta_comm is purely the transfer-path excess latency.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
DELTAS = [50, 100, 250, 500, 1000]
rq2 = pd.read_csv(f"{PROC}/rq2_summary.csv"); alone = {r.A_bytes: r.alone_median_ms for _, r in rq2[rq2.cond == "alone"].iterrows()}
for pat in ("A4GB_alone_r0", "A16MB_alone_r0"):
    a = load_run("extra", pat, "A")
    if a is not None:
        ac, _ = clean_arrivals(a); alone[int(a.bytes.iloc[0])] = float(np.median(ac.host_ms))
rows = []
tr = pd.read_csv(f"{PROC}/rq2_delta_trials.csv")
for (an, cond), g in tr.groupby(["A_size", "cond"]):
    if cond == "alone": continue
    rows.append({"group": "RQ2", "A_size": an, "cond": cond, "n": len(g), "delta_median_ms": g.delta_ms.median(), "delta_p99_ms": g.delta_ms.quantile(0.99), "delta_max_ms": g.delta_ms.max(), **{f"P>{d}": float((g.delta_ms > d).mean()) for d in DELTAS}})
for src, pats in (("rq3", [(f"A_B{k}{v}", f"B {k} {v}") for k in (1, 2, 4, 8) for v in ("str", "proc")]), ("falsA", [("A256MB_B4proc4str", "16 flows"), ("A1GB_B4proc4str", "16 flows"), ("A256MB_B4proc4str_bidir", "16 flows bidir"), ("A1GB_B4proc4str_bidir", "16 flows bidir")]),
                  ("extra", [("A4GB_Bcont4GB", "B cont 4GB"), ("A4GB_B8str", "B 8 str"), ("A4GB_B4proc4str", "16 flows"), ("A16MB_Bcont4GB", "B cont 4GB"), ("A16MB_B4proc4str", "16 flows")])):
    for pat, lab in pats:
        a = pooled(src, pat, "A", reps=(0, 1) if src != "extra" else (0,))
        if a is None: continue
        nb = int(a.bytes.iloc[0]); am = alone.get(nb)
        if am is None: continue
        ac, _ = clean_arrivals(a) if src in ("falsA", "extra") else (a, 0); d = ac.host_ms.values - am
        rows.append({"group": src.upper(), "A_size": human_bytes(nb), "cond": lab, "n": len(d), "delta_median_ms": float(np.median(d)), "delta_p99_ms": q(d, 99), "delta_max_ms": d.max(), **{f"P>{dd}": float(np.mean(d > dd)) for dd in DELTAS}})
tab = pd.DataFrame(rows); tab.to_csv(f"{PROC}/rq9_exceedance.csv", index=False)
pd.set_option("display.width", 250); print(tab.round(3).to_string(index=False))
FULL = tab.copy()
# figure shows representative rows only (every RQ2 single-flow condition gives the same 2x result; full table in the CSV)
keep = tab[((tab.group == "RQ2") & tab.cond.isin(["Bcont4GB", "Bduty50"])) | ((tab.group == "RQ3") & tab.cond.str.contains("proc")) | (tab.group == "FALSA") | (tab.group == "EXTRA")].copy()
tab = keep.sort_values(["A_size", "group", "cond"], key=lambda c: c.map({"16MB": 0, "64MB": 1, "256MB": 2, "1GB": 3, "4GB": 4}) if c.name == "A_size" else c)
if len(tab):
    tab["label"] = tab.apply(lambda r: f"{r.group}: A={r.A_size}, {r.cond} (n={r.n})", axis=1)
    M = tab[[f"P>{d}" for d in DELTAS]].values
    fig, ax = plt.subplots(figsize=(8.5, 0.34 * len(tab) + 1.8))
    im = ax.imshow(M, cmap=plt.matplotlib.colors.LinearSegmentedColormap.from_list("blues", PS.SEQ_BLUE), vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(DELTAS))); ax.set_xticklabels([f"δ = {d} ms" for d in DELTAS]); ax.set_yticks(range(len(tab))); ax.set_yticklabels(tab.label, fontsize=7.5); ax.grid(False)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, f"{100*M[i,j]:.0f}%", ha="center", va="center", fontsize=7.5, color="#ffffff" if M[i, j] > 0.55 else PS.INK)
    ax.set_title("Fig. 7 — Communication budget exceedance: fraction of foreground trials with Δ_comm > δ\n(representative conditions; every single-flow RQ2 condition is 0 % at all δ — see rq9_exceedance.csv)", fontsize=9.5)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02); cb.set_label("P(Δ_comm > δ)")
    PS.finish(fig, f"{PLOTS}/fig7_rq9_exceedance", caption="Δ_comm = FCT_A(shared) − median FCT_A(alone, same size). Measured on the PCIe Gen4 x16 + UPI path between two A100s; 'communication budget exceedance', not a FairInference violation (no isolated FairInference baseline exists here). Data: processed_results/rq9_exceedance.csv")
    print("fig7 written")
