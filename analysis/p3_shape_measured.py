"""p3_shape_measured.py — Phase III H: measured prefill chunk schedules (plan `shape`, jobs 18409637 + 18414232): isolation vs compute cost.

Per schedule (its own C/2 reference in the same job): tokens beyond T^ISO + 25 / 50 / 100 ms under the saturating 4-QP neighbour (and
250 ms bursts where run), 8 k / 2 k / 512 median first-token excess, and the compute cost = mean prefill forward per request of the
isolated run (the trace's GPU prefill time; the 8 k request's own forward is inflated by co-batched short requests and is not the cost).
Inputs: processed_results/p3_shape_<sched>_{requests,violations}.csv (p2_fairness per schedule).  Outputs: p3_shape_measured.csv/.md,
fig_p3_14_shape.png.
"""
import os, sys, glob, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import PROC, PLOTS
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
R = pd.concat([pd.read_csv(f) for f in glob.glob(f"{PROC}/p3_shape_*_requests.csv")]).drop_duplicates(["cond", "idx"]).reset_index(drop=True)
V = pd.concat([pd.read_csv(f) for f in glob.glob(f"{PROC}/p3_shape_*_violations.csv")]).drop_duplicates(["cond", "bucket", "delta_ms"])
scheds = sorted(set(c[len("B_half_"):] for c in R["cond"] if c.startswith("B_half_")))
rows = []
for sc in scheds:
    iso = R[R["cond"] == f"B_half_{sc}"]; row = dict(schedule=sc, n_iso=len(iso), fwd_mean_ms=iso["forward_ms"].mean(), fwd_8k_med_ms=iso[iso["bucket"] == 8192]["forward_ms"].median())
    for nb, tag in (("D_nicqp4", "qp4"), ("M2_qp4_burst250", "burst250")):
        c = f"{nb}_{sc}"; g = R[R["cond"] == c]
        if not len(g): continue
        for bk in (512, 2048, 8192): row[f"{tag}_{bk}_med"] = g[g["bucket"] == bk]["delta_first_ms"].median(); row[f"{tag}_{bk}_p90"] = g[g["bucket"] == bk]["delta_first_ms"].quantile(.9)
        for dl in (25, 50, 100):
            vv = V[(V["cond"] == c) & (V["bucket"] == "all") & (V["delta_ms"] == dl)]
            if len(vv): row[f"{tag}_viol{dl}"] = 100 * vv["tok_viol_frac"].iloc[0]
    rows.append(row)
S = pd.DataFrame(rows)
base = S[S["schedule"] == "u8192"]["fwd_mean_ms"].iloc[0] if (S["schedule"] == "u8192").any() else np.nan
S["cost_vs_u8192_pct"] = 100 * (S["fwd_mean_ms"] / base - 1)
S.to_csv(f"{PROC}/p3_shape_measured.csv", index=False)
md = ["# Measured prefill chunk schedules (plan shape; each against its own C/2 reference; 4-QP neighbour and 250 ms bursts)\n",
      "cost = mean prefill forward per request in the isolated run (relative to uniform 8192).  u = uniform, t = tail (cmax -> tail), g = geometric (halving to the tail).\n",
      S.to_string(index=False, float_format=lambda x: f"{x:.1f}"), ""]
open(f"{PROC}/p3_shape_measured.md", "w").write("\n".join(md)); print("\n".join(md))
fig, ax = plt.subplots(figsize=(6.5, 4))
for _, r in S.iterrows():
    kind = r["schedule"][0]; col = {"u": "C0", "t": "C1", "g": "C3"}[kind]
    ax.scatter(r["cost_vs_u8192_pct"], r["qp4_viol50"], color=col, s=50, zorder=3); ax.annotate(r["schedule"], (r["cost_vs_u8192_pct"], r["qp4_viol50"]), textcoords="offset points", xytext=(5, 4), fontsize=7.5)
ax.set_xlabel("prefill compute cost vs uniform 8192 (%)"); ax.set_ylabel("tokens beyond T^ISO + 50 ms under a 4-QP neighbour (%)")
ax.set_title("Chunk schedules: isolation vs compute (uniform / tail / geometric)"); ax.grid(alpha=.3)
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([], [], marker="o", ls="", color=c, label=l) for c, l in (("C0", "uniform"), ("C1", "tail"), ("C3", "geometric"))])
fig.suptitle("Della, Qwen3-8B, standard trace; schedules measured against their own C/2 reference (jobs 18409637, 18414232)", fontsize=7.5)
fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_14_shape.png"); plt.close(fig); print("->", PLOTS)
