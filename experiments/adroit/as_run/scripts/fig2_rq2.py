"""RQ2 + RQ9: foreground slowdown under background communication; communication budget exceedance.
Hypothesis (RQ2): a latency-sensitive transfer A is slowed by concurrent bulk transfer B on the same path.
Support: FCT_A(shared) > FCT_A(alone) beyond baseline jitter, growing with background intensity.
Weaken: FCT_A unchanged (independent resources / strict prioritisation in hardware).
Delta_comm,i = FCT_A,i(shared) - median FCT_A(alone, same size, pooled repeats).
Outputs: processed_results/rq2_summary.csv, rq2_delta_trials.csv (one row per trial), rq9_exceedance.csv, plots/fig2_rq2_*.png
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt

A_SIZES = ["64MB", "256MB", "1GB"]
B_CONDS = [("alone", "none"), ("Bduty25", "B 1GB flows, ~25% duty"), ("Bduty50", "B 1GB flows, ~50% duty"),
           ("Bcont1GB", "B continuous 1GB flows"), ("Bcont4GB", "B continuous 4GB flows"), ("Bcont8GB", "B continuous 8GB flows"),
           ("Btogether1GB", "B single 1GB, same start"), ("Btogether4GB", "B single 4GB, same start"), ("Btogether8GB", "B single 8GB, same start"),
           ("Bbefore1GB", "B single 1GB, 20ms before"), ("Bbefore4GB", "B single 4GB, 20ms before"), ("Bbefore8GB", "B single 8GB, 20ms before")]
DELTAS = [50, 100, 250, 500, 1000]

def b_duty(rq, base, reps=(0, 1), a_df=None):
    """measured fraction of the A-observation window during which B had a transfer in flight"""
    b = pooled(rq, base, "B", reps)
    if b is None or a_df is None or len(a_df) == 0: return 0.0, 0.0
    busy, win = 0.0, 0.0
    for r in sorted(set(a_df["rep"])):
        a = a_df[a_df.rep == r]; bb = b[b.rep == r]
        if len(bb) == 0: continue
        t0, t1 = a.t_issue.min(), a.t_done.max()
        busy += np.clip(bb.t_done, t0, t1).sub(np.clip(bb.t_issue, t0, t1)).clip(lower=0).sum(); win += t1 - t0
    bws = [bb.bytes.sum() / (bb.t_done.max() - bb.t_issue.min()) / 1e9 for r, bb in b.groupby("rep") if len(bb) > 1 and bb.t_done.max() > bb.t_issue.min()]
    bw = float(np.mean(bws)) if bws else 0.0
    return (busy / win if win else 0.0), bw

rows, trials = [], []
for an in A_SIZES:
    alone = pooled("rq2", f"A{an}_alone", "A")
    if alone is None: continue
    alone_c, _ = clean_arrivals(alone); base_med = float(np.median(alone_c.host_ms))
    for key, label in B_CONDS:
        base = f"A{an}_{key}"; a = pooled("rq2", base, "A")
        if a is None: continue
        a_c, dropped = clean_arrivals(a)
        fct = a_c.host_ms.values; delta = fct - base_med
        duty, bbw = b_duty("rq2", base, a_df=a_c) if key != "alone" else (0.0, 0.0)
        s = summ(fct); sd = summ(delta); lo, hi = boot_ci_median(fct)
        row = {"A_size": an, "A_bytes": int(a.bytes.iloc[0]), "cond": key, "cond_label": label, "n_trials": s["n"], "n_dropped_late_or_first": dropped, "reps": len(set(a.rep)),
               "alone_median_ms": base_med, "fct_median_ms": s["median"], "fct_median_ci_lo": lo, "fct_median_ci_hi": hi, "fct_p95_ms": s["p95"], "fct_p99_ms": s["p99"], "fct_max_ms": s["max"],
               "delta_median_ms": sd["median"], "delta_p95_ms": sd["p95"], "delta_p99_ms": sd["p99"], "delta_max_ms": sd["max"],
               "slowdown_median": s["median"] / base_med, "slowdown_p99": s["p99"] / base_med, "B_duty_measured": duty, "B_achieved_GBps": bbw}
        for d in DELTAS: row[f"P_delta_gt_{d}ms"] = float(np.mean(delta > d))
        rows.append(row)
        for i, (f, dl) in enumerate(zip(fct, delta)): trials.append({"A_size": an, "cond": key, "trial": i, "fct_ms": f, "delta_ms": dl})
tab = pd.DataFrame(rows); tab.to_csv(f"{PROC}/rq2_summary.csv", index=False)
pd.DataFrame(trials).to_csv(f"{PROC}/rq2_delta_trials.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(tab[["A_size", "cond", "n_trials", "alone_median_ms", "fct_median_ms", "fct_p99_ms", "delta_median_ms", "delta_p99_ms", "slowdown_median", "slowdown_p99", "B_duty_measured", "B_achieved_GBps"]].round(2).to_string(index=False))

# ---------------- Figure 2: foreground slowdown vs background intensity (+ full distributions)
if len(tab):
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.3))
    ax = axes[0]
    for j, an in enumerate(A_SIZES):
        g = tab[(tab.A_size == an) & (tab.cond.isin(["alone", "Bduty25", "Bduty50", "Bcont1GB", "Bcont4GB", "Bcont8GB"]))].sort_values("B_duty_measured")
        if not len(g): continue
        ax.plot(100 * g.B_duty_measured, g.delta_median_ms, "-o", color=PS.SERIES[j], label=f"A = {an} (median Δ)")
        ax.plot(100 * g.B_duty_measured, g.delta_p99_ms, ":", color=PS.SERIES[j], marker="^", ms=5, label=f"A = {an} (p99 Δ)")
    ax.set_xlabel("background B duty cycle, measured (% of A's window)"); ax.set_ylabel("Δ_comm = FCT_A(shared) − median FCT_A(alone), ms")
    ax.set_title("(a) Δ vs background intensity"); ax.legend(fontsize=7.5, ncol=1); ax.axhline(0, color=PS.AXIS, lw=0.8)
    ax = axes[1]
    show = [("alone", "alone"), ("Bduty25", "B ~25% duty"), ("Bduty50", "B ~50% duty"), ("Bcont1GB", "B cont. 1GB"), ("Bcont8GB", "B cont. 8GB"), ("Bbefore8GB", "B 8GB, 20ms before")]
    tr = pd.DataFrame(trials)
    for j, (key, lab) in enumerate(show):
        x = np.sort(tr[(tr.A_size == "256MB") & (tr.cond == key)].fct_ms.values)
        if len(x): ax.step(x, np.arange(1, len(x) + 1) / len(x), where="post", color=PS.SERIES[j % 8], label=f"{lab} (n={len(x)})", lw=1.6)
    ax.set_xlabel("FCT of A = 256 MB transfer (ms)"); ax.set_ylabel("ECDF"); ax.set_title("(b) FCT distribution, A = 256 MB"); ax.legend(fontsize=7.5)
    ax = axes[2]
    for j, an in enumerate(A_SIZES):
        g = tab[tab.A_size == an].set_index("cond").reindex([k for k, _ in B_CONDS]).dropna(subset=["slowdown_median"])
        ax.plot(range(len(g)), g.slowdown_median, "-o", color=PS.SERIES[j], label=f"A = {an}")
        ax.plot(range(len(g)), g.slowdown_p99, ":", color=PS.SERIES[j], marker="^", ms=5)
    ax.set_xticks(range(len(B_CONDS))); ax.set_xticklabels([k.replace("B", "", 1) if k != "alone" else "alone" for k, _ in B_CONDS], rotation=60, ha="right", fontsize=7.5)
    ax.set_ylabel("slowdown vs alone (solid: median, dotted: p99)"); ax.set_title("(c) Slowdown by condition"); ax.axhline(1, color=PS.AXIS, lw=0.8); ax.axhline(2, color=PS.MUTED, lw=0.8, ls="--"); ax.text(0.1, 2.03, "2× = equal share", fontsize=8, color=PS.INK2); ax.legend(fontsize=8)
    n_tot = int(tab.n_trials.sum())
    fig.suptitle("Fig. 2 — Foreground transfer slowdown under background GPU→GPU communication (same direction, separate processes)", fontsize=10)
    PS.finish(fig, f"{PLOTS}/fig2_rq2_slowdown", caption=f"A: one transfer every 500 ms (n = 40 per run, 2 repeats pooled, first and late-issued arrivals dropped); B: separate process. Path: cudaMemcpyPeerAsync GPU0→GPU1 over PCIe Gen4 x16 + UPI. {n_tot} foreground trials in total. Data: processed_results/rq2_summary.csv, rq2_delta_trials.csv")
    print("fig2 written")
