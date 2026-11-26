"""p3_figures.py — Phase III publication figures from the processed tables (robust to missing inputs).
  fig_p3_1_boundary.png      token violation rate vs competing burst duration (serving, per delta) + harness excess vs duration (per victim size / QPs)
  fig_p3_2_heatmap.png       burst duration x delta heat map of the token violation rate (serving), with the largest tolerated window per delta
  fig_p3_3_allowance.png     largest tested burst window compatible with a target violation rate, per delta (empirical, not a bound)
  fig_p3_4b_chunk_trace.png  prefill chunk size vs stages of the Poisson trace (plan chunk); the long-sequence figure fig_p3_4_chunk.png is made by p3_chunk.py
  fig_p3_5_replication.png   Phase II vs Phase III (non-exclusive, exclusive) replication of the decisive conditions
Every figure states workload, hardware, transport, reference and n in its title or caption text.
"""
import os, sys, glob, json, re, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P2 = f"{REPO}/results/della_p2/processed_results"
def rd(name, base=PROC):
    p = f"{base}/{name}"; return pd.read_csv(p) if os.path.exists(p) else None
def win_of(cond):
    m = re.search(r"burst(\d+)ms", cond); return int(m.group(1)) if m else (1000 if "burst1s" in cond else (250 if "burst250" in cond and "ms" not in cond else np.nan))
done = []
CAP = "Qwen3-8B, SGLang 0.5.23 + Mooncake, GPUDirect RDMA over HDR100 (Della); reference = measured isolated C/2 execution of the same 86-request trace; one run per point"

# ---- fig 1: boundary
V = rd("p3_burst_violations.csv"); B = rd("p3_b14_runs.csv")
if V is not None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3))
    S = V[(V["bucket"] == "all") & V["cond"].str.contains("burst")].copy(); S["win"] = S["cond"].map(win_of)
    for dl, col in ((25, "C0"), (50, "C1"), (100, "C2"), (250, "C3")):
        g = S[S["delta_ms"] == dl].sort_values("win"); axes[0].plot(g["win"], 100 * g["tok_viol_frac"], marker="o", color=col, label=f"delta = {dl} ms")
        if dl in (50,) and "tok_viol_ci_lo" in g: axes[0].fill_between(g["win"], 100 * g["tok_viol_ci_lo"], 100 * g["tok_viol_ci_hi"], color=col, alpha=.15)
    sm = V[(V["bucket"] == "all") & (V["cond"] == "M2_qp4_half") & (V["delta_ms"] == 50)]
    if len(sm): axes[0].axhline(100 * sm["tok_viol_frac"].iloc[0], color="grey", ls="--", lw=.8); axes[0].annotate("smooth paced neighbour (same average), delta = 50", (11, 100 * sm["tok_viol_frac"].iloc[0] + 1.5), fontsize=7, color="grey")
    axes[0].set_xscale("log"); axes[0].set_xlabel("competing 4-QP neighbour: burst window (ms on = ms off, 50 % duty, line-rate amplitude)"); axes[0].set_ylabel("tokens with T^MT > T^ISO + delta (%)")
    axes[0].set_title("Serving: token violation rate vs burst duration (shaded: 95 % request-bootstrap CI at 50 ms)"); axes[0].legend()
    if B is not None:
        Bb = B[B["b_pattern"].eq("burst") & (B["b_amp_gbps"].fillna(0) == 0) & (B["b_on_sched_ms"] == B["b_off_sched_ms"])]
        for (vm, kq), g in Bb.groupby(["victim_MB", "b_qps"]):
            g = g.sort_values("b_on_sched_ms"); axes[1].plot(g["b_on_sched_ms"], g["excess_p95"], marker="o", label=f"{int(vm)} MB victim, {int(kq)}-QP neighbour (p95)")
        axes[1].axhline(0, color="grey", lw=.6); axes[1].set_xscale("log"); axes[1].set_xlabel("burst window (ms)"); axes[1].set_ylabel("victim transfer excess over measured C/2 time, p95 (ms)"); axes[1].set_title("Harness: per-transfer excess vs burst duration (43 transfers per point)"); axes[1].legend(fontsize=6.5)
    fig.suptitle(CAP, fontsize=7.5); fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_1_boundary.png"); plt.close(fig); done.append(1)
    # ---- fig 2: heat map
    deltas = [25, 50, 100, 250, 500]; wins = sorted(S["win"].dropna().unique())
    M = np.full((len(deltas), len(wins)), np.nan)
    for i, dl in enumerate(deltas):
        for j, w_ in enumerate(wins):
            g = S[(S["delta_ms"] == dl) & (S["win"] == w_)]
            if len(g): M[i, j] = 100 * g["tok_viol_frac"].iloc[0]
    fig, ax = plt.subplots(figsize=(7.5, 3.8)); im = ax.imshow(M, aspect="auto", cmap="Reds", vmin=0, vmax=50)
    ax.set_xticks(range(len(wins))); ax.set_xticklabels([f"{int(w_)}" for w_ in wins]); ax.set_yticks(range(len(deltas))); ax.set_yticklabels([f"{d}" for d in deltas])
    ax.set_xlabel("competing burst window (ms on = ms off, 4 QPs, 50 % duty)"); ax.set_ylabel("delta (ms)")
    for i in range(len(deltas)):
        for j in range(len(wins)):
            if not np.isnan(M[i, j]): ax.text(j, i, f"{M[i, j]:.0f}" if M[i, j] >= 0.95 else ("0" if M[i, j] == 0 else f"{M[i, j]:.1f}"), ha="center", va="center", fontsize=8, color="black" if M[i, j] < 30 else "white")
    plt.colorbar(im, ax=ax, label="tokens beyond T^ISO + delta (%)"); ax.set_title("Isolation boundary: violation rate by burst duration and delta (serving)")
    fig.suptitle(CAP, fontsize=7); fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_2_heatmap.png"); plt.close(fig); done.append(2)
    # ---- fig 3: largest tolerated window per delta and target
    rows = []
    for dl in deltas:
        for tgt in (0.0, 0.01, 0.05):
            g = S[S["delta_ms"] == dl].sort_values("win"); ok = g[g["tok_viol_frac"] <= tgt + 1e-9]
            # largest window such that it and every shorter window are within target
            best = np.nan
            for w_ in sorted(g["win"]):
                if all(g[g["win"] <= w_]["tok_viol_frac"] <= tgt + 1e-9): best = w_
                else: break
            rows.append(dict(delta=dl, target=tgt, max_window_ms=best))
    A = pd.DataFrame(rows); A.to_csv(f"{PROC}/p3_burst_allowance.csv", index=False)
    fig, ax = plt.subplots(figsize=(6.5, 3.6)); x = np.arange(len(deltas)); w = 0.26
    for k_, (tgt, lab) in enumerate(((0.0, "0 % of tokens"), (0.01, "<= 1 %"), (0.05, "<= 5 %"))):
        y = [A[(A["delta"] == d) & (A["target"] == tgt)]["max_window_ms"].iloc[0] for d in deltas]
        ax.bar(x + (k_ - 1) * w, [0 if np.isnan(v) else v for v in y], w, label=f"target {lab}")
    ax.set_xticks(x); ax.set_xticklabels([f"{d} ms" for d in deltas]); ax.set_yscale("log"); ax.set_ylabel("largest tested burst window within target (ms)"); ax.set_xlabel("delta (token-latency isolation target)")
    ax.set_title("Empirical burst allowance per delta (tested windows 10 ms ... 1 s; not a worst-case bound)"); ax.legend()
    fig.suptitle(CAP, fontsize=7); fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_3_allowance.png"); plt.close(fig); done.append(3)

# ---- fig 5: replication of the decisive conditions (Phase II main/fairshare/fairshare2/chunk vs p3_replicate non-exclusive and exclusive)
def viol(V, cond, dl):
    if V is None: return np.nan
    g = V[(V["cond"] == cond) & (V["bucket"] == "all") & (V["delta_ms"] == dl)]; return 100 * g["tok_viol_frac"].iloc[0] if len(g) else np.nan
sets = [("Phase II", {"C_nic1": rd("p2_main_violations.csv", P2), "D_nicqp4": rd("p2_main_violations.csv", P2), "E_nicqp8": rd("p2_main_violations.csv", P2), "M2_qp4_half": rd("p2_fairshare_violations.csv", P2), "M2_qp4_burst250": rd("p2_fairshare2_violations.csv", P2), "M2_qp4_burst1s": rd("p2_fairshare2_violations.csv", P2), "D_nicqp4_c2k": rd("p2_chunk_violations.csv", P2), "H_half_rep": rd("p2_main_violations.csv", P2)}),
        ("Phase III non-exclusive", {c: rd("p3_replicate_violations.csv") for c in ("C_nic1", "D_nicqp4", "E_nicqp8", "M2_qp4_half", "M2_qp4_burst250", "M2_qp4_burst1s", "H_half_rep")} | {"D_nicqp4_c2k": rd("p3_replicate_c2k_violations.csv")}),
        ("Phase III exclusive", {c: rd("p3_replicate_excl_violations.csv") for c in ("C_nic1", "D_nicqp4", "E_nicqp8", "M2_qp4_half", "M2_qp4_burst250", "M2_qp4_burst1s", "H_half_rep")} | {"D_nicqp4_c2k": rd("p3_replicate_excl_c2k_violations.csv")})]
if any(v is not None for _, d in sets[1:] for v in d.values()):
    conds = ["H_half_rep", "C_nic1", "D_nicqp4", "E_nicqp8", "M2_qp4_half", "M2_qp4_burst250", "M2_qp4_burst1s", "D_nicqp4_c2k"]
    labs = ["baseline repeat", "1-QP neighbour", "4 QPs", "8 QPs", "4 QPs paced C/2", "4 QPs 250 ms bursts", "4 QPs 1 s bursts", "4 QPs, chunk 2048"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4)); x = np.arange(len(conds)); w = 0.26
    for ax, dl in zip(axes, (50, 250)):
        for k_, (name, d) in enumerate(sets):
            ax.bar(x + (k_ - 1) * w, [viol(d.get(c), c, dl) for c in conds], w, label=name)
        ax.set_xticks(x); ax.set_xticklabels(labs, rotation=25, ha="right"); ax.set_ylabel(f"tokens beyond T^ISO + {dl} ms (%)"); ax.set_title(f"delta = {dl} ms"); ax.legend()
    fig.suptitle("Replication of the decisive Phase II conditions: Phase II (non-exclusive pairs, old burst generator) vs Phase III on one pair (non-exclusive) and on exclusive nodes; " + CAP, fontsize=7)
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_5_replication.png"); plt.close(fig); done.append(5)

# ---- fig 4: chunk size (plan chunk) — from the stage tables of each stack
rows = []
for f in sorted(glob.glob(f"{PROC}/p3_chunk*_stages.csv")):
    st = pd.read_csv(f); m = re.search(r"_c(\d+)_stages", f)
    for _, r in st.iterrows():
        mm = re.search(r"_c(\d+)$", r["cond"])
        if mm: rows.append(dict(chunk=int(mm.group(1)), cond=r["cond"].rsplit("_c", 1)[0], bucket=r["bucket"], forward=r["forward"], kv_stage=r["kv_stage"], ttft=r["ttft"], kv_total=r["kv_total"]))
if rows:
    T = pd.DataFrame(rows); fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    for bk, g in T[T["cond"] == "L_full"].groupby("bucket"):
        g = g.sort_values("chunk"); axes[0].plot(g["chunk"], g["kv_stage"], marker="o", label=f"{bk} tokens"); axes[2].plot(g["chunk"], g["forward"], marker="o", label=f"{bk} tokens")
    axes[0].set_xscale("log", base=2); axes[0].set_xlabel("prefill chunk size (tokens)"); axes[0].set_ylabel("exposed KV stage, alone unpaced (ms)"); axes[0].set_title("Exposed communication vs chunk size"); axes[0].legend()
    axes[2].set_xscale("log", base=2); axes[2].set_xlabel("prefill chunk size (tokens)"); axes[2].set_ylabel("prefill forward time (ms)"); axes[2].set_title("Compute cost vs chunk size"); axes[2].legend()
    R4 = []
    for f in sorted(glob.glob(f"{PROC}/p3_chunk*_requests.csv")):
        Rq = pd.read_csv(f)
        for (c, bk), g in Rq.groupby(["cond", "bucket"]):
            mm = re.search(r"_c(\d+)$", c)
            if mm and c.startswith("L_qp4"): R4.append(dict(chunk=int(mm.group(1)), bucket=bk, d_med=g["delta_first_ms"].median(), d_p90=g["delta_first_ms"].quantile(.9)))
    if R4:
        R4 = pd.DataFrame(R4)
        for bk, g in R4.groupby("bucket"):
            g = g.sort_values("chunk"); axes[1].plot(g["chunk"], g["d_med"], marker="o", label=f"{bk} tokens (median)"); axes[1].plot(g["chunk"], g["d_p90"], marker=".", ls=":", color=axes[1].lines[-1].get_color())
        axes[1].set_xscale("log", base=2); axes[1].set_xlabel("prefill chunk size (tokens)"); axes[1].set_ylabel("first-token excess vs own C/2 baseline under a 4-QP neighbour (ms)"); axes[1].set_title("Interference exposure vs chunk size (median solid, p90 dotted)"); axes[1].legend(fontsize=6.5)
    fig.suptitle("Open-loop long-prompt sequence (2 k / 8 k / 16 k / 32 k, 3 each); " + CAP, fontsize=7); fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_4b_chunk_trace.png"); plt.close(fig); done.append(4)
# ---- fig 7: service deficit of the request's KV transfer vs its first-token excess (serving, all held-out and calibration conditions)
Rq = None
for tag in ("p3_models_h4", "p3_models_h3", "p3_models_h2", "p3_models_h1"):
    Rq = rd(f"{tag}_requests.csv")
    if Rq is not None: break
if Rq is not None and "meas_kv_total_ms" in Rq:
    Q = Rq[Rq["nb_k"] > 0].copy(); Q["deficit_ms"] = Q["meas_kv_total_ms"] - Q["S_MB"] * 1e6 / (Q["wire_gbps"] * 1e9 / 2.0) * 1e3   # completion beyond the entitled C/2 time
    Q = Q[Q["deficit_ms"].notna()]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for bk, mk in ((512, "."), (2048, "x"), (8192, "o")):
        g = Q[Q["bucket"] == bk]; axes[0].scatter(g["deficit_ms"], g["meas_delta_first_ms"], s=8, marker=mk, alpha=.35, label=f"{bk}-token requests")
    lim = max(50, Q["deficit_ms"].quantile(.995)); axes[0].plot([-100, lim], [-100, lim], "k:", lw=.7); axes[0].set_xlim(-120, lim); axes[0].set_ylim(-150, lim * 1.3)
    axes[0].set_xlabel("service deficit of the request's own KV transfer: on-wire time − bytes / (C/2)  (ms)"); axes[0].set_ylabel("first-token excess over the isolated execution (ms)"); axes[0].legend(fontsize=7); axes[0].set_title("Per request: communication deficit vs token excess (dotted: equality)")
    g = Q[Q["bucket"] == 8192]
    for (ch), gg in g.groupby("chunk"): axes[1].scatter(gg["deficit_ms"], gg["meas_delta_first_ms"], s=9, alpha=.45, label=f"8 k requests, chunk {ch}")
    axes[1].plot([-100, lim], [-100, lim], "k:", lw=.7); axes[1].set_xlim(-120, lim); axes[1].set_ylim(-150, lim * 1.3); axes[1].set_xlabel("service deficit of the 8 k request's KV (ms)"); axes[1].set_ylabel("first-token excess (ms)"); axes[1].legend(fontsize=7)
    axes[1].set_title("The same for 8 k requests by prefill chunk size: overlap turns deficit into less excess")
    fig.suptitle(f"{len(Q)} requests from {Q['cond'].nunique()} conditions with a competing tenant; " + CAP, fontsize=7); fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_7_deficit.png"); plt.close(fig); done.append(7)
print("figures produced:", done, "->", PLOTS)
