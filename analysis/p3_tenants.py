"""p3_tenants.py — Phase III H candidate 1: two real tenants on the shared sender NIC (plan `tenants`, results/della_p3h/raw_results/p3_tenants).

Tenant A: the standard trace on its own stack (1-QP KV engine); tenant B: a second Qwen3-8B stack whose Mooncake engine uses four queue
pairs (MC_NUM_QP_PER_EP=4), 8 k prompts at a Poisson rate; B's aggregate KV sender is the tenant-level mediator: rate C/2 with a burst
allowance b (token bucket, `burst_mb`), swept over {32, model-chosen, 600, 1500} MB, plus unpaced.
Per condition: A's per-token violation fractions against A_iso (A alone, paced to C/2; from p2_fairness tables p3_tenants_*), A's 8 k /
512 first-token excess; B's own first-token time and KV rate vs B_alone (B's cost of being mediated); B's realized pattern from its KV
log (burst lengths at line rate = the allowance in time units); the wire utilisation.  Outputs: processed_results/p3_tenants_summary.md,
p3_tenants_B.csv; figure fig_p3_11_tenants.png.
"""
import os, sys, glob, json, re, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, q
from p2_common import load_condition, read_kvlog
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
D = f"{RAW}/p3_tenants"
wire = json.load(open(f"{D}/wire.json")) if os.path.exists(f"{D}/wire.json") else {}
C = float(wire.get("wire_gbps", 12.2))
V = pd.read_csv(f"{PROC}/p3_tenants_violations.csv") if os.path.exists(f"{PROC}/p3_tenants_violations.csv") else None
Rq = pd.read_csv(f"{PROC}/p3_tenants_requests.csv") if os.path.exists(f"{PROC}/p3_tenants_requests.csv") else None
rows = []
conds = sorted(set(os.path.basename(p)[:-6] for p in glob.glob(f"{D}/*_B.csv") if not p.endswith(".tokens.csv")))
for c in conds:
    b = pd.read_csv(f"{D}/{c}_B.csv"); b = b[b["http_status"] == 200]
    row = dict(cond=c, n_B=len(b), B_ttft_med=b["ttft_ms"].median(), B_ttft_p90=b["ttft_ms"].quantile(.9), B_e2e_med=b["e2e_ms"].median(), B_reqs_per_s=len(b) / max(1e-9, b["t_sched"].max() - b["t_sched"].min()))
    ctl = f"{D}/ctlB_{c}.json"
    if os.path.exists(ctl): j = json.load(open(ctl)); row.update(B_rate_set=j.get("rate_gbps", 0), B_burst_mb=j.get("burst_mb", np.nan))
    # B's KV log (prefill node): main transfers -> achieved rate, and the line-rate burst length allowed by the bucket
    kv = glob.glob(f"{D}/{c}_B_*.kvlog.csv")
    k = read_kvlog(kv) if kv else None
    if k is not None and len(k):
        subs = k[k["kind"].isin(["sub", "xfer"])]
        if len(subs):
            byt = subs["d"].apply(lambda d: d.get("bytes", 0)); dur = subs["d"].apply(lambda d: max(1e-9, (d.get("t_done") or 0) - (d.get("t_submit") or 0)))
            row.update(B_kv_sub_rate_gbps=float((byt.sum() / dur.sum()) / 1e9), B_kv_GB=float(byt.sum() / 1e9))
    if V is not None:
        for dl in (25, 50, 100, 250):
            g = V[(V["cond"] == c) & (V["bucket"] == "all") & (V["delta_ms"] == dl)]
            if len(g): row[f"A_viol{dl}"] = 100 * g["tok_viol_frac"].iloc[0]
    RqB = pd.read_csv(f"{PROC}/p3_tenants_B_requests.csv") if os.path.exists(f"{PROC}/p3_tenants_B_requests.csv") else None
    if RqB is not None and (RqB["cond"] == c + "_B").any():   # B against B alone (p2_fairness run on the B tenant): its KV stage and first-token excess
        gb = RqB[RqB["cond"] == c + "_B"]; row.update(B_kv_stage_med=gb["kv_stage_ms"].median(), B_kv_stage_base=gb["kv_stage_base_ms"].median(), B_d_first_med=gb["delta_first_ms"].median(), B_d_first_p90=gb["delta_first_ms"].quantile(.9), B_decode_side_med=(gb["ttft_ms"] - gb["wait_sched_ms"] - gb["forward_ms"] - gb["kv_stage_ms"]).median())
    if Rq is not None:
        g = Rq[Rq["cond"] == c]
        for bk in (512, 8192):
            gg = g[g["bucket"] == bk]
            if len(gg): row[f"A_{bk}_d_med"] = gg["delta_first_ms"].median(); row[f"A_{bk}_d_p90"] = gg["delta_first_ms"].quantile(.9); row[f"A_{bk}_kv_rate"] = gg["kv_rate_gbps"].median()
    rows.append(row)
# A-only conditions for completeness
for c in ("A_iso", "A_full", "H_iso"):
    if V is not None and (V["cond"] == c).any():
        row = dict(cond=c, n_B=0)
        for dl in (25, 50, 100, 250):
            g = V[(V["cond"] == c) & (V["bucket"] == "all") & (V["delta_ms"] == dl)]
            if len(g): row[f"A_viol{dl}"] = 100 * g["tok_viol_frac"].iloc[0]
        rows.append(row)
R = pd.DataFrame(rows)
if not len(R): print("no tenants data under", D); sys.exit(0)
ref = R[R["cond"] == "B_alone"]
if len(ref): R["B_ttft_excess_med"] = R["B_ttft_med"] - ref["B_ttft_med"].iloc[0]; R["B_ttft_excess_p90"] = R["B_ttft_p90"] - ref["B_ttft_p90"].iloc[0]
R.to_csv(f"{PROC}/p3_tenants_B.csv", index=False)
md = [f"# Phase III H1 — two real tenants, tenant-level mediation of B with a swept burst allowance (C = {C:.2f} GB/s)\n",
      "A: standard trace, 1-QP KV engine, reference A_iso (alone, paced to C/2).  B: 8 k prompts, 4-QP KV engine, paced to C/2 with burst allowance B_burst_mb (0 = unpaced).  A_viol<d> = % of A's tokens beyond T^ISO + d; B_ttft_excess = B's first token vs B alone.\n",
      R.to_string(index=False, float_format=lambda x: f"{x:.1f}"), ""]
open(f"{PROC}/p3_tenants_summary.md", "w").write("\n".join(md)); print("\n".join(md))
S = R[R["cond"].str.startswith("AB_")].copy()
if len(S) and "A_viol50" in S:
    S["x"] = S["B_burst_mb"].fillna(0); S.loc[S["cond"] == "AB_unpaced", "x"] = 10000; S = S.sort_values("x")
    fig, ax = plt.subplots(figsize=(7.5, 4.2)); labs = [("unpaced" if c == "AB_unpaced" else f"{int(b)} MB") for c, b in zip(S["cond"], S["B_burst_mb"].fillna(0))]
    x = np.arange(len(S))
    for dl, col in ((25, "C0"), (50, "C1"), (100, "C2"), (250, "C3")):
        if f"A_viol{dl}" in S: ax.plot(x, S[f"A_viol{dl}"], marker="o", color=col, label=f"A: tokens > delta = {dl} ms (%)")
    ax2 = ax.twinx(); ax2.bar(x, (S["B_kv_stage_med"] - S["B_kv_stage_base"]) if "B_kv_stage_med" in S else 0, 0.4, alpha=.2, color="grey", label="B: KV-stage cost vs B alone (ms, median)"); ax2.bar(x + 0.2, S["B_ttft_excess_med"] if "B_ttft_excess_med" in S else 0, 0.2, alpha=.5, color="k", label="B: first-token excess (ms, median)"); ax2.set_ylabel("B's cost (ms)")
    ax.set_xticks(x); ax.set_xticklabels(labs); ax.set_xlabel("B's burst allowance (token bucket at rate C/2)"); ax.set_ylabel("A's token violation rate (%)"); ax.legend(loc="upper left"); ax2.legend(loc="upper right")
    ax.set_title("Two real tenants: A's isolation vs the mediator's burst allowance on B (4-QP KV engine)")
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_11_tenants.png"); plt.close(fig)
print("->", PROC, PLOTS)
