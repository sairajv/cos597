"""p2_figures.py — publication figures for Phase II from the processed tables of analysis/p2_fairness.py (per plan) and
analysis/p2_xnode_servicelag.py.  Robust to missing plans: each figure is produced when its inputs exist.
  fig_p2_1_baselines.png      measured fair-share isolated first-token time vs the analytical estimate (plan main)
  fig_p2_2_excess_qps.png     per-token excess over the measured baseline under 1 / 4 / 8 competing QPs (plan main)
  fig_p2_3_violation_delta.png violation rate vs delta per mechanism (main: none; mech: SL, QP parity; fairshare: aggregate pacing)
  fig_p2_4_bursts.png         equal average bandwidth, different burst patterns (plan fairshare R4_*, harness b11)
  fig_p2_5_short_blocking.png short-request latency when arriving during a long request's prefill / transfer (plan sched S_*)
  fig_p2_6_designs.png        default / fair-only / deadline-only / combined (plan sched H6_*)
  fig_p2_7_tradeoff.png       throughput (KV GB/s of A and neighbour) vs isolation (violations at 100 ms) for every condition
  fig_p2_8_incast.png         two-node vs three-node contention (harness b12/b13)
"""
import os, sys, glob, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
def rd(name):
    p = f"{PROC}/{name}"; return pd.read_csv(p) if os.path.exists(p) else None
def tokens(plan):
    T = rd(f"p2_{plan}_tokens.csv"); return T
LAB = {"M2_qp4_half": "4-QP smooth C/2", "M2_qp4_burst50": "4-QP 50 ms bursts", "A_full": "A: alone, full capacity", "B_half": "B: alone, C/2 (measured baseline)", "H_half_rep": "H: repeat of B", "C_nic1": "C: 1-QP neighbour", "D_nicqp4": "D: 4-QP neighbour", "E_nicqp8": "E: 8-QP neighbour",
       "C2_nic1": "C (repeat)", "D2_nicqp4": "D (repeat)", "A2_full": "A (repeat)", "F_nicqp4_sl1": "F: 4-QP neighbour, KV on SL 1", "G_nicqp4_qp4": "G: 4-QP neighbour, QP parity", "F1_nic1_sl1": "1-QP neighbour, SL 1", "G1_nic1_qp4": "1-QP neighbour, QP parity",
       "M2_qp4_half": "4-QP neighbour paced to C/2", "M2_qp8_half": "8-QP neighbour paced to C/2", "M2_qp4_burst50": "4-QP neighbour 50 ms bursts (50 %)", "M2_both_half": "both paced to C/2",
       "M2_qp4_burst250": "4-QP neighbour 250 ms bursts (50 %)", "M2_qp4_burst1s": "4-QP neighbour 1 s bursts (50 %)", "M2_qp4_batch4GB": "4-QP neighbour 4 GB batches (50 %)",
       "R4_smooth_half": "smooth C/2", "R4_burst50ms": "50 ms on/off", "R4_burst250ms": "250 ms on/off", "R4_burst1s": "1 s on/off", "R4_batch2GB": "2 GB batches", "R4_batch4GB": "4 GB batches", "R4_cont_full": "continuous (100 %)",
       "H6_default": "default", "H6_fair": "fair sharing only", "H6_deadline": "deadline (slack) only", "H6_combined": "combined"}
done = []
# ---- fig 1: measured vs analytical baseline
AN = rd("p2_main_analytical_vs_measured.csv")
if AN is not None and len(AN):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    g = AN.groupby("bucket").agg(full=("ttft_full", "median"), an=("ttft_an", "median"), meas=("ttft_meas", "median"), lo=("ttft_meas", lambda s: s.quantile(.25)), hi=("ttft_meas", lambda s: s.quantile(.75))).reset_index()
    x = np.arange(len(g)); w = 0.27
    axes[0].bar(x - w, g["full"], w, label="alone, full capacity (A)"); axes[0].bar(x, g["an"], w, label="analytical: A + 1 x exposed KV tail"); axes[0].bar(x + w, g["meas"], w, yerr=[g["meas"] - g["lo"], g["hi"] - g["meas"]], capsize=2, label="measured: alone at C/2 (B)")
    axes[0].set_xticks(x); axes[0].set_xticklabels([f"{b} tokens" for b in g["bucket"]]); axes[0].set_ylabel("isolated first-token time (ms, median; bars p25–p75)"); axes[0].legend(); axes[0].set_title("Isolated fair-share baseline: analytical vs measured")
    for bk, gg in AN.groupby("bucket"):
        xs = np.sort(gg["meas_minus_an_first"]); axes[1].plot(xs, np.arange(1, len(xs) + 1) / len(xs), label=f"{bk} tokens")
    axes[1].axvline(0, color="grey", lw=.8); axes[1].set_xlabel("measured minus analytical first-token time (ms)"); axes[1].set_ylabel("CDF over paired requests"); axes[1].legend(); axes[1].set_title("Error of the analytical estimate per request")
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p2_1_baselines.png"); plt.close(fig); done.append(1)
# ---- fig 2: per-token excess under 1/4/8 QPs
T = tokens("main")
if T is not None:
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for cond, col in (("H_half_rep", "grey"), ("A_full", "black"), ("C_nic1", "C0"), ("D_nicqp4", "C1"), ("E_nicqp8", "C3")):
        g = T[T["cond"] == cond]
        if not len(g): continue
        for ax, sel, ttl in ((axes[0], g["k"] == 0, "first token"), (axes[1], g["k"] > 0, "later tokens")):
            xs = np.sort(g[sel]["delta_ms"]); ax.plot(xs, np.arange(1, len(xs) + 1) / len(xs), color=col, label=LAB.get(cond, cond)); ax.set_title(f"Excess over the measured baseline, {ttl}")
    for ax in axes:
        for dl in (50, 100, 250): ax.axvline(dl, color="grey", lw=.5, ls="--")
        ax.set_xscale("symlog", linthresh=10); ax.set_xlabel("T^MT_k - T^ISO_k (ms)"); ax.set_ylabel("CDF over tokens"); ax.legend()
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p2_2_excess_qps.png"); plt.close(fig); done.append(2)
# ---- fig 3: violation rate vs delta per mechanism
rows = []
for plan, conds in (("main", ["C_nic1", "D_nicqp4", "E_nicqp8", "H_half_rep"]), ("mech", ["F_nicqp4_sl1", "G_nicqp4_qp4"]), ("fairshare", ["M2_qp4_half", "M2_qp8_half", "M2_both_half", "M2_qp4_burst50"]), ("fairshare2", ["M2_qp4_burst250", "M2_qp4_burst1s", "M2_qp4_batch4GB"]), ("sched", ["H6_fair", "H6_deadline", "H6_combined"])):
    V = rd(f"p2_{plan}_violations.csv")
    if V is None: continue
    for c in conds:
        g = V[(V["cond"] == c) & (V["bucket"] == "all") & (V["delta_ms"] > 0)]
        if len(g): rows.append((plan, c, g))
if rows:
    fig, ax = plt.subplots(figsize=(7.5, 5.2))
    for plan, c, g in rows: ax.plot(g["delta_ms"], 100 * g["tok_viol_frac"], marker="o", ms=3, label=f"{LAB.get(c, c)}", ls="-" if plan == "main" else "--")
    ax.set_xscale("log"); ax.set_xlabel("delta (ms)"); ax.set_ylabel("tokens later than T^ISO + delta (%)"); ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=3, fontsize=7); ax.set_title("Per-token violation rate vs delta, by mechanism (baseline: measured C/2 execution)")
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p2_3_violation_delta.png"); plt.close(fig); done.append(3)
# ---- fig 4: bursts at equal average
V = rd("p2_fairshare_violations.csv"); P = rd("p2_fairshare_pacer.csv"); SL = rd("p2_xnode_servicelag.csv")
V2 = rd("p2_fairshare2_violations.csv"); P2 = rd("p2_fairshare2_pacer.csv")
if V is not None and V2 is not None:
    V = pd.concat([V, V2[V2["cond"].str.startswith("M2_qp4_")]]); P = pd.concat([P, P2]) if P is not None else P2
if V is not None or SL is not None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.2))
    if V is not None:
        cs = [c for c in ("R4_smooth_half", "R4_burst50ms", "R4_burst250ms", "R4_burst1s", "R4_batch2GB", "R4_batch4GB", "R4_cont_full", "M2_qp4_half", "M2_qp4_burst50", "M2_qp4_burst250", "M2_qp4_burst1s", "M2_qp4_batch4GB") if c in set(V["cond"])]
        for dl, col in ((50, "C0"), (100, "C1"), (250, "C3")):
            y = [100 * V[(V["cond"] == c) & (V["bucket"] == "all") & (V["delta_ms"] == dl)]["tok_viol_frac"].iloc[0] for c in cs]
            axes[0].plot(range(len(cs)), y, marker="o", color=col, label=f"delta = {dl} ms")
        if P is not None:
            ax2 = axes[0].twinx(); ax2.bar(range(len(cs)), [P[P["cond"] == c]["neighbour_gbps"].iloc[0] if len(P[P["cond"] == c]) else 0 for c in cs], alpha=.15, color="grey"); ax2.set_ylabel("neighbour average GB/s (bars)")
        axes[0].set_xticks(range(len(cs))); axes[0].set_xticklabels([LAB.get(c, c) for c in cs], rotation=25, ha="right"); axes[0].set_ylabel("token violations (%)"); axes[0].legend(); axes[0].set_title("Serving: neighbours at ~50 % average load; 1 QP (left) vs 4 QPs (right)")
    if SL is not None:
        g = SL[SL["block"] == "xnode_b11"]
        if len(g):
            x = np.arange(len(g)); axes[1].bar(x - .2, g["fct_med"], .4, label="median"); axes[1].bar(x + .2, g["fct_p99"], .4, label="p99")
            if "ratio_to_paced_half" in g: axes[1].axhline(g["fct_med"].iloc[0] if False else np.nan)
            axes[1].set_xticks(x); axes[1].set_xticklabels([r.replace("A256MB_", "").replace("_r0", "") for r in g["run"]], rotation=25, ha="right"); axes[1].set_ylabel("victim 256 MB completion (ms)"); axes[1].legend(); axes[1].set_title("Harness: victim transfers under the same patterns")
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p2_4_bursts.png"); plt.close(fig); done.append(4)
# ---- fig 5: short requests during long requests (sequence runs)
SQ = rd("p2_sched_sequences.csv"); SQ2 = rd("p2_chunk_sequences.csv")
if SQ is not None:
    if SQ2 is not None: SQ = pd.concat([SQ, SQ2[SQ2["cond"] == "S_default_c2k"]])
    S = SQ[SQ["kind"] != "L"].copy()
    order = ["s2S", "s7S", "s10S", "s3S", "s9S", "s4S", "s5S", "s6S1", "s6S2", "s6S3", "s8S", "s10S2", "s7M"]
    piv = S.pivot_table(index="tenant", columns="cond", values="ttft_excess_ms").reindex([o for o in order if o in set(S["tenant"])])
    cols = [c for c in ("S_default", "S2_default", "S_fifo", "S_rr", "S_srtf", "S_edf", "S_slack", "S_default_c2k") if c in piv.columns]; piv = piv[cols]
    fig, ax = plt.subplots(figsize=(11, 4.2)); piv.plot(kind="bar", ax=ax, width=0.85)
    ax.set_ylabel("first-token excess over the same request alone (ms)"); ax.set_xlabel("scenario (s2/s7/s10/s3: short arrives 0.10/0.30/0.40/0.60 s into a long prefill; s9: behind two longs; s4/s5/s6: during the long KV transfer; s8: before the long)")
    ax.set_title("Short requests around a long request, uncontended: transfer-order policy and prefill chunk size"); ax.legend(ncol=4, fontsize=7)
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p2_5_short_blocking.png"); plt.close(fig); done.append(5)
# ---- fig 6: 2x2 designs
V = rd("p2_sched_violations.csv")
if V is not None and (V["cond"].str.startswith("H6_")).any():
    cs = [c for c in ("H6_default", "H6_fair", "H6_deadline", "H6_combined") if c in set(V["cond"])]
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    for dl, col in ((50, "C0"), (100, "C1"), (250, "C3")):
        ax.plot(range(len(cs)), [100 * V[(V["cond"] == c) & (V["bucket"] == "all") & (V["delta_ms"] == dl)]["tok_viol_frac"].iloc[0] for c in cs], marker="o", color=col, label=f"delta = {dl} ms")
    ax.set_xticks(range(len(cs))); ax.set_xticklabels([LAB.get(c, c) for c in cs]); ax.set_ylabel("token violations (%)"); ax.set_title("Tenant-level vs request-level scheduling against a 4-QP neighbour"); ax.legend()
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p2_6_designs.png"); plt.close(fig); done.append(6)
# ---- fig 7: throughput vs isolation
pts = []
for plan in ("main", "mech", "fairshare", "sched", "chunk"):
    V = rd(f"p2_{plan}_violations.csv"); P = rd(f"p2_{plan}_pacer.csv"); Rq = rd(f"p2_{plan}_requests.csv")
    if V is None or P is None or Rq is None: continue
    for c in P["cond"]:
        v = V[(V["cond"] == c) & (V["bucket"] == "all") & (V["delta_ms"] == 100)]
        if not len(v): continue
        p = P[P["cond"] == c].iloc[0]; kvr = Rq[Rq["cond"] == c]["kv_rate_gbps"].median() if "kv_rate_gbps" in Rq else np.nan
        pts.append(dict(plan=plan, cond=c, viol100=100 * v["tok_viol_frac"].iloc[0], neighbour=p.get("neighbour_gbps", np.nan), kv_rate=kvr))
if pts:
    Pp = pd.DataFrame(pts); fig, ax = plt.subplots(figsize=(7, 4.2))
    for plan, g in Pp.groupby("plan"): ax.scatter(g["neighbour"].fillna(0) + g["kv_rate"].fillna(0), g["viol100"], label=plan)
    for _, r in Pp.iterrows(): ax.annotate(r["cond"], (float(np.nan_to_num(r["neighbour"]) + np.nan_to_num(r["kv_rate"])), r["viol100"]), fontsize=6)
    ax.set_xlabel("delivered bandwidth: neighbour average + tenant KV rate (GB/s)"); ax.set_ylabel("tokens later than T^ISO + 100 ms (%)"); ax.set_title("Throughput vs isolation"); ax.legend()
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p2_7_tradeoff.png"); plt.close(fig); done.append(7)
# ---- fig 8: incast
if SL is not None and (SL["block"] == "xnode_b13").any():
    g = SL[SL["block"].isin(["xnode_b12", "xnode_b13"])]
    fig, ax = plt.subplots(figsize=(10, 4)); x = np.arange(len(g)); ax.bar(x - .2, g["ratio_to_paced_half"], .4, label="median / measured C/2 time"); ax.bar(x + .2, g["fct_p99"] / g["fct_med"] * g["ratio_to_paced_half"], .4, label="p99 / measured C/2 time")
    ax.axhline(1, color="grey", lw=.8); ax.set_xticks(x); ax.set_xticklabels([f"{b[-3:]}:{r.replace('_r0', '')}" for b, r in zip(g["block"], g["run"])], rotation=35, ha="right", fontsize=7); ax.set_ylabel("victim completion relative to its fair share"); ax.legend(); ax.set_title("Two-node (b12, shared sender NIC) vs three-node incast (b13)")
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p2_8_incast.png"); plt.close(fig); done.append(8)
print("figures produced:", done, "->", PLOTS)
