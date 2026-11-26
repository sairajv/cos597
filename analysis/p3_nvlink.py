"""p3_nvlink.py — Phase III G: burst-duration sensitivity on a same-node NVLink pair (block nvlink_b16, benchmarks/contention/run_p3_nvlink.py).

Same questions as p3_burst.py on InfiniBand, on the copy-engine path where the lane multiplier is k processes (k contexts -> 1/(k+1)):
per run, the victim's completion vs the in-block references (alone, paced to 1/2 of the pair rate), excess percentiles, fraction
beyond the reference by > 1 / 2.5 / 5 / 10 ms (the NVLink timescale is ~8x shorter), the competitors' realized pattern (busy fraction,
in-burst rate, realized window), and the time-varying per-context max-min prediction (victim at C/(1+k) inside windows, C outside)
integrated over each transfer's own window.  Transfer sizes: 2 GB (matched timescale to 256 MB on HDR100) and 256 MB (equal bytes).
Outputs: processed_results/p3_nvlink_runs.csv, p3_nvlink_summary.md; figure fig_p3_10_nvlink.png.
"""
import os, sys, glob, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, clean_arrivals, q
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
d = f"{RAW}/nvlink_b16"
cal = f"{d}/calib_A.csv"; C = None
if os.path.exists(cal):
    c = pd.read_csv(cal); c = c[c["i"] > 0]; C = c["bytes"].sum() / (c["t_done"].max() - c["t_issue"].min())

def union(iv):
    out = []; cur = None
    for a_, b_ in sorted(iv):
        if cur is None or a_ > cur[1]:
            if cur: out.append(tuple(cur))
            cur = [a_, b_]
        else: cur[1] = max(cur[1], b_)
    if cur: out.append(tuple(cur))
    return out

rows = []; refs = {}
metas = sorted(glob.glob(f"{d}/*_meta.json")) if os.path.isdir(d) else []
for m in metas:
    run = os.path.basename(m)[:-len("_meta.json")]
    if run == "calib": continue
    cfg = json.load(open(f"{d}/{run}_cfg.json")); A = cfg.get("A")
    if A is None or A.get("pattern") != "arrivals": continue
    df = pd.read_csv(f"{d}/{run}_A.csv"); dcl, nd = clean_arrivals(df)
    k = f"{int(A['bytes']) // (1 << 20)}MB"
    if not any(x.startswith("B") for x in cfg):
        refs.setdefault(k, {})["paced" if A.get("pace_gbps") else "alone"] = dcl["host_ms"].median()
for m in metas:
    run = os.path.basename(m)[:-len("_meta.json")]
    if run == "calib": continue
    cfg = json.load(open(f"{d}/{run}_cfg.json")); A = cfg.get("A")
    if A is None or A.get("pattern") != "arrivals": continue
    df = pd.read_csv(f"{d}/{run}_A.csv"); dcl, nd = clean_arrivals(df); k = f"{int(A['bytes']) // (1 << 20)}MB"; ref = refs.get(k, {})
    Bs = [x for x in cfg if x.startswith("B")]; kproc = len(Bs); B0 = cfg[Bs[0]] if Bs else None
    exc = dcl["host_ms"].values - ref.get("paced", np.nan)
    row = dict(run=run, label=cfg.get("_label", ""), victim_MB=k, n=len(dcl), n_dropped=nd, pair_gbps=(C or np.nan) / 1e9, k_proc=kproc, b_pattern=B0["pattern"] if B0 else "none", b_on_ms=1e3 * B0.get("burst_s", 0) if B0 else np.nan, b_msg_MB=(B0["bytes"] / 2**20) if B0 else np.nan,
               ref_alone_ms=ref.get("alone", np.nan), ref_paced_ms=ref.get("paced", np.nan), fct_med=np.median(dcl["host_ms"]), fct_p95=q(dcl["host_ms"], 95), fct_p99=q(dcl["host_ms"], 99), fct_max=dcl["host_ms"].max(),
               excess_med=np.median(exc), excess_p95=q(exc, 95), excess_p99=q(exc, 99), excess_max=exc.max(), ratio_to_paced=np.median(dcl["host_ms"]) / ref["paced"] if ref.get("paced") else np.nan, ratio_to_alone=np.median(dcl["host_ms"]) / ref["alone"] if ref.get("alone") else np.nan)
    for dl in (1, 2.5, 5, 10, 25): row[f"frac_excess_gt{dl}"] = float((exc > dl).mean()) if ref.get("paced") else np.nan
    # competitors' realized pattern (all k processes): union of message windows
    iv = []; tot = 0.0
    for b in Bs:
        f = f"{d}/{run}_{b}.csv"
        if os.path.exists(f):
            bb = pd.read_csv(f); bb = bb[bb["i"] > 0]; iv += list(zip(bb["t_issue"], bb["t_done"])); tot += bb["bytes"].sum()
    if iv:
        u = union(iv); span = max(b_ for _, b_ in u) - min(a_ for a_, _ in u); busy = sum(b_ - a_ for a_, b_ in u)
        row.update(b_avg_gbps=tot / span / 1e9, b_busy_frac=busy / span, b_inburst_gbps=tot / busy / 1e9 if busy else np.nan)
        if B0 and B0["pattern"] == "burst":
            gap_thr = 0.25 * B0["idle_s"]; ons = []; cs, ce = u[0]
            for a_, b_ in u[1:]:
                if a_ - ce > gap_thr: ons.append(ce - cs); cs, ce = a_, b_
                else: ce = b_
            ons.append(ce - cs); row.update(b_on_real_mean_ms=1e3 * np.mean(ons), b_on_real_max_ms=1e3 * np.max(ons))
        # time-varying per-context max-min prediction per transfer
        if C:
            preds = []
            for _, r_ in dcl.iterrows():
                rem = float(r_["bytes"]); t = r_["t_issue"]; guard = 0
                while rem > 0 and guard < 100000:
                    guard += 1; cur = next((x for x in u if x[0] <= t < x[1]), None)
                    if cur: rate = C / (1 + kproc); dt = min(cur[1] - t, rem / rate)
                    else:
                        nxt = next((x for x in u if x[0] > t), None); rate = C; dt = rem / rate if nxt is None else min(nxt[0] - t, rem / rate)
                    rem -= dt * rate; t += dt
                preds.append((t - r_["t_issue"]) * 1e3)
            e = dcl["host_ms"].values - np.array(preds); row.update(tv_err_med=np.median(e), tv_err_p95=q(e, 95), tv_mae=np.abs(e).mean())
            avg_rate = max(C / (1 + kproc), C - (tot / span)); ea = dcl["host_ms"].values - dcl["bytes"].values / avg_rate * 1e3; row.update(avg_mae=np.abs(ea).mean(), avg_err_p95=q(ea, 95))
    rows.append(row)
R = pd.DataFrame(rows)
if not len(R): print("no nvlink_b16 runs under", d); sys.exit(0)
R.to_csv(f"{PROC}/p3_nvlink_runs.csv", index=False)
md = [f"# Phase III G — burst duration on a same-node NVLink pair (copy engines; pair rate C = {(C or np.nan)/1e9:.1f} GB/s)\n", f"References: {json.dumps({k: {kk: round(v, 2) for kk, v in vv.items()} for k, vv in refs.items()})} ms.  Competitor = k separate processes (k contexts share the path equally: lane multiplication on this substrate).\n"]
cols = ["run", "victim_MB", "k_proc", "b_pattern", "b_on_ms", "b_msg_MB", "b_on_real_mean_ms", "b_busy_frac", "b_avg_gbps", "b_inburst_gbps", "n", "ref_paced_ms", "fct_med", "fct_p95", "fct_max", "excess_med", "excess_p95", "excess_max", "frac_excess_gt2.5", "frac_excess_gt5", "frac_excess_gt10", "tv_mae", "tv_err_p95", "avg_mae", "avg_err_p95"]
md.append(R[[c for c in cols if c in R]].to_string(index=False, float_format=lambda x: f"{x:.2f}")); md.append("")
open(f"{PROC}/p3_nvlink_summary.md", "w").write("\n".join(md)); print("\n".join(md))
fig, ax = plt.subplots(figsize=(7, 4.2))
for vm, g in R[R["b_pattern"].eq("burst") & (R["k_proc"] == 4)].groupby("victim_MB"):
    g = g.sort_values("b_on_ms"); ax.plot(g["b_on_ms"], g["excess_p95"], marker="o", label=f"{vm} victim, 4 processes (p95)"); ax.plot(g["b_on_ms"], g["excess_max"], marker=".", ls=":", color=ax.lines[-1].get_color())
g1 = R[R["b_pattern"].eq("burst") & (R["k_proc"] == 1)].sort_values("b_on_ms")
if len(g1): ax.plot(g1["b_on_ms"], g1["excess_p95"], marker="s", label="2GB victim, 1 process (lane-equal, p95)")
for _, r in R[R["b_pattern"].eq("continuous")].iterrows(): ax.axhline(r["excess_p95"], color="grey", lw=.6, ls="--"); ax.annotate(f"{r['k_proc']} continuous ({r['victim_MB']})", (6, r["excess_p95"]), fontsize=6, color="grey")
ax.axhline(0, color="k", lw=.5); ax.set_xscale("log"); ax.set_xlabel("competitor window (ms on = ms off, 50 % duty)"); ax.set_ylabel("victim excess over measured paced-1/2 time (ms): p95 solid, max dotted"); ax.legend(fontsize=7)
ax.set_title(f"NVLink pair (NV4, C = {(C or np.nan)/1e9:.0f} GB/s): burst duration vs excess; k processes = lane multiplier")
fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_10_nvlink.png"); plt.close(fig); print("->", PROC, PLOTS)
