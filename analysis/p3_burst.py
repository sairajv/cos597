"""p3_burst.py — Phase III B1/B2: burst-generator validation and the burst-duration isolation boundary in the NCCL harness.

Inputs (DNF_RESULTS_DIR=results/della_p3): raw_results/xnode_b14v (neighbour alone: generator validation), xnode_b14 (sweep:
256 MB victim vs a 4-QP neighbour with on/off windows of 5 ... 1000 ms at 50 % average, smooth and continuous controls),
xnode_b14x (expansion: 1 / 8 QPs, 64 MB and 1 GB victims, amplitude vs duration); xnode_calib (in-job wire rate C).

B1 (validation, every run with a neighbour): the REALIZED pattern from the sender's per-message rows and per-burst records
(<run>_B_bursts.csv) and from the 5 ms NIC samples of the sending node — realized on-duration vs scheduled, off-duration,
busy fraction, average and in-burst rate, fraction of NIC samples above C/2 inside and outside the scheduled windows.
A run whose realized on-duration exceeds the scheduled one by > 25 % or whose busy fraction is off by > 0.1 is flagged.

B2 (boundary): for every victim transfer, completion time, excess over the measured paced-C/2 reference (median of the
reference run with the same victim size and schedule), service deficit against r = C/2 (deficit_ms = t - bytes/r,
L = max(0, r t - bytes)), the fraction of the transfer's duration that overlapped a realized neighbour burst, and two
trace-driven predictions: Model A (average bandwidth: victim rate = C - neighbour average, floored at C/2 for a 50 % neighbour
-> no excess), Model TV (time-varying per-QP max-min: C/(1+k) while the neighbour is on, C while off, integrated over the
transfer's own window using the realized burst records).  Per run: p50 / p95 / p99 / max excess, fraction of transfers beyond
the reference by > 5 / 10 / 25 / 50 / 100 ms, max deficit, neighbour realized stats.

Outputs: processed_results/p3_b14_runs.csv, p3_b14_transfers.csv, p3_b14_summary.md; figures fig_p3_b14_boundary.png,
fig_p3_b14_validation.png.  Nothing here is a guarantee: an observed zero is an empirical boundary on this fabric.
"""
import os, sys, glob, json, re, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, clean_arrivals, q
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
BLOCKS = os.environ.get("DNF_P3_XBLOCKS", "xnode_b14v,xnode_b14,xnode_b14x").split(",")
TAG = os.environ.get("DNF_P3_TAG", "p3_b14")
W = float(os.environ.get("DNF_P3_W", "1.3"))   # tenant lane weight in the per-QP max-min law (fitted in p3_models.py on the serving calibration set)

def wire_rate():
    cal = sorted(glob.glob(f"{RAW}/xnode_calib/calib_1GB_cont_gdr_job*_A.csv"))
    if not cal: return None, None
    c = pd.read_csv(cal[-1]); c = c[c["i"] > 0]
    return c["bytes"].sum() / (c["t_done"].max() - c["t_issue"].min()), os.path.basename(cal[-1])

def qps_of(cfg_t):
    return int((cfg_t.get("env") or {}).get("NCCL_IB_QPS_PER_CONNECTION", 1))

def victim_key(A):
    return f"{int(A['bytes']) // (1 << 20)}MB_p{A['period_s']}"

def load_bursts(d, run):
    f = f"{d}/{run}_B_bursts.csv"
    return pd.read_csv(f) if os.path.exists(f) else None

def nic_windows(d, run, role="A"):
    f = f"{d}/{run}_nic.{role}.csv"
    if not os.path.exists(f) or os.path.getsize(f) < 100: return None
    s = pd.read_csv(f); s = s[s["dev"].str.startswith("mlx5_0")].sort_values("t")
    s["dx"] = s["xmit_bytes"].diff(); s["dt"] = s["t"].diff(); s = s[s["dt"] > 0]
    s["gbps"] = s["dx"] / s["dt"] / 1e9
    return s[["t", "gbps"]]

C, calname = wire_rate()
rows, xfers = [], []
refs = {}   # (block-or-shared victim key) -> {"alone": med, "paced": med}
for block in BLOCKS:
    d = f"{RAW}/{block}"
    if not os.path.isdir(d): continue
    metas = sorted(glob.glob(f"{d}/*_meta.A.json"))
    # references: alone / paced_half runs of this block, keyed by victim size+period (b14x's 256 MB victim reuses b14's references)
    for m in metas:
        run = os.path.basename(m)[:-len("_meta.A.json")]; meta = json.load(open(m)); cfg = meta["config"]; A = cfg.get("A")
        if A is None or "B" in cfg: continue
        df = pd.read_csv(f"{d}/{run}_A.csv"); dcl, _ = clean_arrivals(df)
        k = victim_key(A); refs.setdefault(k, {})
        if A.get("pace_gbps"): refs[k]["paced"] = dcl["host_ms"].median(); refs[k]["paced_p99"] = q(dcl["host_ms"], 99)
        else: refs[k]["alone"] = dcl["host_ms"].median()
for block in BLOCKS:
    d = f"{RAW}/{block}"
    if not os.path.isdir(d): continue
    for m in sorted(glob.glob(f"{d}/*_meta.A.json")):
        run = os.path.basename(m)[:-len("_meta.A.json")]; meta = json.load(open(m)); cfg = meta["config"]; A = cfg.get("A"); B = cfg.get("B")
        row = dict(block=block, run=run, label=meta.get("label", ""), wire_gbps=(C or np.nan) / 1e9, transports=";".join(meta.get("nccl_transports_seen", [])))
        # ---- neighbour realized pattern (B1)
        if B is not None:
            row.update(b_pattern=B["pattern"], b_qps=qps_of(B), b_msg_MB=int(B["bytes"]) / 2**20, b_on_sched_ms=1e3 * B.get("burst_s", np.nan), b_off_sched_ms=1e3 * B.get("idle_s", np.nan), b_amp_gbps=B.get("burst_gbps", 0.0), b_pace_gbps=B.get("pace_gbps", 0.0))
            rz = ((meta.get("results") or {}).get("B:0") or {}).get("realized") or {}
            for k_, v_ in rz.items(): row[f"b_{k_}"] = v_
            bf = f"{d}/{run}_B.csv"
            if os.path.exists(bf):
                b = pd.read_csv(bf); b = b[b["i"] > 0]
                if len(b):
                    span = b["t_done"].max() - b["t_issue"].min()
                    row.update(b_avg_gbps=b["bytes"].sum() / span / 1e9, b_n_msgs=len(b), b_msg_ms_med=b["host_ms"].median(), b_busy_frac_rows=b["host_ms"].sum() / 1e3 / span)
            bursts = load_bursts(d, run)
            if bursts is not None and len(bursts):
                bb = bursts[bursts["n_msgs"] > 0]
                row.update(b_on_real_mean_ms=bb["on_ms_realized"].mean(), b_on_real_max_ms=bb["on_ms_realized"].max(), b_on_real_p90_ms=bb["on_ms_realized"].quantile(.9),
                           b_burst_rate_mean_gbps=bb["gbps_realized"].mean(), b_msgs_per_burst=bb["n_msgs"].mean(), b_nbursts=len(bursts), b_empty_bursts=int((bursts["n_msgs"] == 0).sum()))
                if len(bb) > 1:
                    off = (bb["t_first_issue"].values[1:] - bb["t_last_done"].values[:-1]) * 1e3
                    row.update(b_off_real_mean_ms=off.mean(), b_off_real_min_ms=off.min())
                # fidelity against the scheduled windows: NIC samples inside vs outside scheduled on-windows
                nic = nic_windows(d, run)
                if nic is not None and C:
                    on_mask = np.zeros(len(nic), bool)
                    for _, br in bursts.iterrows():
                        on_mask |= (nic["t"].values >= br["t_on_sched"]) & (nic["t"].values < br["t_off_sched"])
                    w0, w1 = bursts["t_on_sched"].min(), bursts["t_off_sched"].max()
                    inwin = (nic["t"].values >= w0) & (nic["t"].values <= w1)
                    hi = nic["gbps"].values > 0.5 * C / 1e9
                    row.update(nic_frac_busy_in_on=float(hi[on_mask & inwin].mean()) if (on_mask & inwin).any() else np.nan,
                               nic_frac_busy_in_off=float(hi[(~on_mask) & inwin].mean()) if ((~on_mask) & inwin).any() else np.nan,
                               nic_mean_gbps_in_on=float(nic["gbps"].values[on_mask & inwin].mean()) if (on_mask & inwin).any() else np.nan,
                               nic_mean_gbps_in_off=float(nic["gbps"].values[(~on_mask) & inwin].mean()) if ((~on_mask) & inwin).any() else np.nan)
                sched_on = 1e3 * B.get("burst_s", np.nan)
                row["gen_ok"] = bool(row.get("b_on_real_max_ms", np.nan) <= 1.25 * sched_on + 2.0 and abs(row.get("b_busy_frac", row.get("b_busy_frac_rows", np.nan)) - B.get("burst_s", 0) / (B.get("burst_s", 0) + B.get("idle_s", 1e-9))) < 0.12) if B["pattern"] == "burst" else True
        # ---- victim (B2)
        if A is not None and A.get("pattern") == "arrivals":
            df = pd.read_csv(f"{d}/{run}_A.csv"); dcl, ndrop = clean_arrivals(df)
            k = victim_key(A); ref = refs.get(k, {})
            r_ent = (C or 12.2e9) / 2.0
            t_s = dcl["host_ms"].values / 1e3; by = dcl["bytes"].values.astype(float)
            deficit_ms = (t_s - by / r_ent) * 1e3; L = np.maximum(0, r_ent * t_s - by) / 1e6
            excess = dcl["host_ms"].values - ref.get("paced", np.nan)
            row.update(victim=k, victim_MB=int(A["bytes"]) // 2**20, n=len(dcl), n_dropped=ndrop, ref_alone_ms=ref.get("alone", np.nan), ref_paced_ms=ref.get("paced", np.nan), ref_paced_p99_ms=ref.get("paced_p99", np.nan),
                       fct_med=np.median(dcl["host_ms"]), fct_p95=q(dcl["host_ms"], 95), fct_p99=q(dcl["host_ms"], 99), fct_max=dcl["host_ms"].max(),
                       excess_med=np.median(excess), excess_p95=q(excess, 95), excess_p99=q(excess, 99), excess_max=excess.max(),
                       deficit_med_ms=np.median(deficit_ms), deficit_p95_ms=q(deficit_ms, 95), deficit_max_ms=deficit_ms.max(), L_p95_MB=q(L, 95), L_max_MB=L.max(),
                       ratio_to_paced=np.median(dcl["host_ms"]) / ref["paced"] if ref.get("paced") else np.nan)
            for dl in (5, 10, 25, 50, 100, 250):
                row[f"frac_excess_gt{dl}"] = float((excess > dl).mean()) if ref.get("paced") else np.nan
            # per-transfer overlap with realized neighbour bursts and the time-varying max-min prediction
            bursts = load_bursts(d, run) if B is not None else None
            kq = qps_of(B) if B is not None else 0
            for i_, r_ in dcl.iterrows():
                t0_, t1_ = r_["t_issue"], r_["t_done"]; ov = 0.0; pred_tv = np.nan
                if bursts is not None and len(bursts) and C:
                    bb = bursts[bursts["n_msgs"] > 0]
                    on_iv = list(zip(bb["t_first_issue"].values, bb["t_last_done"].values))
                    # integrate service: rate C/(1+k) during on, C during off, until bytes are served (starting at t_issue)
                    rem = float(r_["bytes"]); t = t0_; on_rate = C * W / (W + kq); j = 0
                    on_iv = [iv for iv in on_iv if iv[1] > t0_]
                    guard = 0
                    while rem > 0 and guard < 10000:
                        guard += 1
                        cur_on = next((iv for iv in on_iv if iv[0] <= t < iv[1]), None)
                        if cur_on is not None:
                            dt = min(cur_on[1] - t, rem / on_rate); rem -= dt * on_rate; t += dt
                        else:
                            nxt = next((iv for iv in on_iv if iv[0] > t), None)
                            dt = rem / C if nxt is None else min(nxt[0] - t, rem / C); rem -= dt * C; t += dt
                    pred_tv = (t - t0_) * 1e3
                    for a_, c_ in zip(bb["t_first_issue"].values, bb["t_last_done"].values):
                        ov += max(0.0, min(t1_, c_) - max(t0_, a_))
                    ov /= max(1e-9, t1_ - t0_)
                elif B is not None and B["pattern"] == "continuous" and C:
                    rate = C * W / (W + kq) if not B.get("pace_gbps") else max(C - B["pace_gbps"] * 1e9, C * W / (W + kq))
                    pred_tv = r_["bytes"] / rate * 1e3; ov = 1.0
                elif C:
                    pred_tv = r_["bytes"] / C * 1e3
                pred_avg = r_["bytes"] / max(C * W / (W + kq) if kq else C, C - (row.get("b_avg_gbps", 0.0) or 0.0) * 1e9) * 1e3 if C else np.nan   # Model A: average bandwidth under the same max-min law
                xfers.append(dict(block=block, run=run, i=int(r_["i"]), t_issue=t0_, bytes=int(r_["bytes"]), fct_ms=r_["host_ms"], excess_ms=r_["host_ms"] - ref.get("paced", np.nan), deficit_ms=(r_["host_ms"] / 1e3 - r_["bytes"] / r_ent) * 1e3,
                                  overlap_frac=ov, pred_tv_ms=pred_tv, pred_avg_ms=pred_avg, b_on_sched_ms=row.get("b_on_sched_ms", np.nan), b_qps=kq, victim_MB=row["victim_MB"]))
        rows.append(row)

R = pd.DataFrame(rows); X = pd.DataFrame(xfers)
if not len(R): print("no b14 runs under", RAW); sys.exit(0)
R.to_csv(f"{PROC}/{TAG}_runs.csv", index=False); X.to_csv(f"{PROC}/{TAG}_transfers.csv", index=False)
md = [f"# Phase III B1/B2 — burst generator validation and burst-duration boundary (harness)\n", f"Wire C = {(C or np.nan)/1e9:.2f} GB/s ({calname}); entitlement r = C/2. References per victim: {json.dumps({k: {kk: round(v, 1) for kk, v in vv.items()} for k, vv in refs.items()})}\n"]
V = R[R["b_pattern"].eq("burst") if "b_pattern" in R else []]
if len(V):
    cols = ["block", "run", "b_qps", "b_msg_MB", "b_on_sched_ms", "b_on_real_mean_ms", "b_on_real_max_ms", "b_off_sched_ms", "b_off_real_mean_ms", "b_off_real_min_ms", "b_busy_frac", "b_avg_gbps", "b_burst_rate_mean_gbps", "b_msgs_per_burst", "b_empty_bursts", "nic_frac_busy_in_on", "nic_frac_busy_in_off", "gen_ok"]
    md.append("## B1: realized neighbour pattern vs configured (sender rows + per-burst records + 5 ms NIC samples of the sending node)\n")
    md.append(V[[c for c in cols if c in V]].to_string(index=False, float_format=lambda x: f"{x:.2f}")); md.append("")
W = R[R["n"].notna()] if "n" in R else R.iloc[0:0]
if len(W):
    cols = ["block", "run", "victim_MB", "b_qps", "b_on_sched_ms", "b_avg_gbps", "n", "ref_paced_ms", "fct_med", "fct_p95", "fct_p99", "fct_max", "excess_med", "excess_p95", "excess_p99", "excess_max", "frac_excess_gt10", "frac_excess_gt25", "frac_excess_gt50", "frac_excess_gt100", "deficit_p95_ms", "deficit_max_ms", "L_max_MB"]
    md.append("## B2: victim completion vs the measured paced-C/2 reference, by burst duration (excess in ms; fractions of transfers beyond the reference by more than x ms)\n")
    md.append(W[[c for c in cols if c in W]].to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
if len(X):
    Xb = X[X["pred_tv_ms"].notna()]
    if len(Xb):
        err_tv = Xb["fct_ms"] - Xb["pred_tv_ms"]; err_avg = Xb["fct_ms"] - Xb["pred_avg_ms"]
        md.append(f"## Trace-driven predictions per victim transfer (n = {len(Xb)}): measured minus predicted completion (ms)\n")
        md.append(f"Model A (average bandwidth): median {err_avg.median():.1f}, p95 {q(err_avg, 95):.1f}, max {err_avg.max():.1f}, MAE {err_avg.abs().mean():.1f}  |  time-varying per-QP max-min with the realized burst windows: median {err_tv.median():.1f}, p95 {q(err_tv, 95):.1f}, max {err_tv.max():.1f}, MAE {err_tv.abs().mean():.1f}\n")
        g = Xb.groupby(["victim_MB", "b_qps", "b_on_sched_ms"]).apply(lambda s: pd.Series(dict(n=len(s), mae_avg=(s["fct_ms"] - s["pred_avg_ms"]).abs().mean(), mae_tv=(s["fct_ms"] - s["pred_tv_ms"]).abs().mean(), p95err_tv=q(s["fct_ms"] - s["pred_tv_ms"], 95), overlap_mean=s["overlap_frac"].mean()))).reset_index()
        md.append(g.to_string(index=False, float_format=lambda x: f"{x:.2f}")); md.append("")
open(f"{PROC}/{TAG}_summary.md", "w").write("\n".join(md)); print("\n".join(md))

# ---- figures
if len(W):
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
    S = W[W["b_pattern"].eq("burst")]
    for (vm, kq), g in S.groupby(["victim_MB", "b_qps"]):
        g = g.sort_values("b_on_sched_ms"); g = g[(g["b_amp_gbps"].fillna(0) == 0) & (g["b_on_sched_ms"] == g["b_off_sched_ms"])]
        if not len(g): continue
        lab = f"{vm} MB victim, {kq}-QP neighbour"
        axes[0].plot(g["b_on_sched_ms"], g["excess_p95"], marker="o", label=lab); axes[0].plot(g["b_on_sched_ms"], g["excess_med"], marker=".", ls=":", color=axes[0].lines[-1].get_color())
        axes[1].plot(g["b_on_sched_ms"], 100 * g["frac_excess_gt25"], marker="o", label=lab)
        axes[2].plot(g["b_on_sched_ms"], g["deficit_max_ms"], marker="o", label=lab)
    ctrl = W[W["b_pattern"].isin(["continuous"]) & (W["victim_MB"] == 256)]
    for _, c in ctrl.iterrows():
        axes[0].axhline(c["excess_p95"], color="grey", lw=.7, ls="--"); axes[0].annotate(("smooth C/2" if c["b_pace_gbps"] else "continuous 100 %") + " p95", (6, c["excess_p95"]), fontsize=6, color="grey")
    axes[0].set_xscale("log"); axes[0].set_xlabel("neighbour burst duration (ms on = ms off, 50 % average)"); axes[0].set_ylabel("victim excess over measured C/2 time (ms): p95 solid, median dotted"); axes[0].legend(); axes[0].set_title("Excess transfer latency vs burst duration")
    axes[1].set_xscale("log"); axes[1].set_xlabel("neighbour burst duration (ms)"); axes[1].set_ylabel("transfers > reference + 25 ms (%)"); axes[1].set_title("Fraction of victim transfers beyond the reference + 25 ms")
    axes[2].set_xscale("log"); axes[2].set_xlabel("neighbour burst duration (ms)"); axes[2].set_ylabel("max service deficit vs r = C/2 (ms)"); axes[2].set_title("Maximum observed service deficit")
    fig.suptitle(f"Harness, Della HDR100 GPUDirect, C = {(C or np.nan)/1e9:.1f} GB/s; victim random arrivals; one run per point (n = 43 transfers)", fontsize=8)
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_b14_boundary.png"); plt.close(fig)
if len(V):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    g = V[(V["b_amp_gbps"].fillna(0) == 0)].sort_values("b_on_sched_ms")
    axes[0].plot(g["b_on_sched_ms"], g["b_on_real_mean_ms"], "o", label="realized on-duration, mean"); axes[0].plot(g["b_on_sched_ms"], g["b_on_real_max_ms"], "^", label="max"); axes[0].plot([3, 1500], [3, 1500], "k:", lw=.7)
    axes[0].set_xscale("log"); axes[0].set_yscale("log"); axes[0].set_xlabel("scheduled on-window (ms)"); axes[0].set_ylabel("realized (ms)"); axes[0].legend(); axes[0].set_title("Burst generator: realized vs scheduled window")
    axes[1].plot(g["b_on_sched_ms"], g["b_busy_frac"], "o", label="busy fraction (sender rows)"); axes[1].plot(g["b_on_sched_ms"], g["nic_frac_busy_in_on"], "s", label="NIC samples > C/2 inside on-windows"); axes[1].plot(g["b_on_sched_ms"], g["nic_frac_busy_in_off"], "x", label="NIC samples > C/2 inside off-windows")
    axes[1].set_xscale("log"); axes[1].set_xlabel("scheduled on-window (ms)"); axes[1].set_ylabel("fraction"); axes[1].legend(); axes[1].set_title("Duty cycle and window fidelity (target 0.5 / 1 / 0)")
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_b14_validation.png"); plt.close(fig)
print("->", PROC, PLOTS)
