"""p2_xnode_servicelag.py — RQ3 / RQ4 in the NCCL harness (blocks b11, b12): equal average bandwidth vs predictable service.

For every run of blocks b11/b12 (results/della_p2/raw_results/xnode_b1{1,2}/): victim A's per-transfer completion time
(sender side), the neighbour's throughput, and from the 5 ms NIC samples of node A (<run>_nic.A.csv, cumulative xmit
bytes = A + B on the shared HCA) the short-window bandwidth time series.  Per victim transfer the service it received is
reconstructed from its own (t_issue, t_done, bytes) rows, and the service deficit against its entitlement r = C/2 is
    L_i = max(0, r * (t_done - t_issue) - bytes_i)            (bytes the entitlement would have delivered but did not)
    deficit_ms = (t_done - t_issue) - bytes_i / r              (completion time beyond what a dedicated C/2 pipe gives)
Reported per run: victim completion median / p90 / p99 / max, ratio to the measured paced-half run, fraction of
transfers beyond the paced-half time by > 5 / 10 / 25 ms, deficit statistics, neighbour GB/s and its burst structure,
and the NIC-sample distribution of 20 ms-window link utilisation.  Output: processed_results/p2_xnode_servicelag.csv,
_summary.md; figures/p2_xnode_servicelag.png.
"""
import os, sys, glob, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, clean_arrivals, q
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
BLOCKS = os.environ.get("DNF_P2_XBLOCKS", "xnode_b11,xnode_b12").split(",")
rows = []
for block in BLOCKS:
    d = f"{RAW}/{block}"
    if not os.path.isdir(d): continue
    metas = sorted(glob.glob(f"{d}/*_meta.A.json"))
    # link rate from the job's calibration (same results dir)
    cal = sorted(glob.glob(f"{RAW}/xnode_calib/calib_1GB_cont_gdr_job*_A.csv"))
    C = None
    if cal:
        c = pd.read_csv(cal[-1]); c = c[c["i"] > 0]; C = c["bytes"].sum() / (c["t_done"].max() - c["t_issue"].min())
    ref = {}
    # b12 shares its references with b11 (same job, same victim schedule); fall back to that block's references
    if block == "xnode_b12" and os.path.isdir(f"{RAW}/xnode_b11"):
        for m in sorted(glob.glob(f"{RAW}/xnode_b11/*_meta.A.json")):
            run = os.path.basename(m)[:-len("_meta.A.json")]; meta = json.load(open(m)); cfg = meta["config"]; A = cfg.get("A")
            if A is None or A.get("pattern") != "arrivals" or "B" in cfg: continue
            df = pd.read_csv(f"{RAW}/xnode_b11/{run}_A.csv"); dcl, _ = clean_arrivals(df)
            if "paced" in run and A.get("pace_gbps"): ref["paced"] = dcl["host_ms"].median()
            if "alone" in run: ref["alone"] = dcl["host_ms"].median()
    for m in metas:
        run = os.path.basename(m)[:-len("_meta.A.json")]; meta = json.load(open(m)); cfg = meta["config"]; A = cfg.get("A")
        if A is None or A.get("pattern") != "arrivals": continue
        df = pd.read_csv(f"{d}/{run}_A.csv"); dcl, ndrop = clean_arrivals(df)
        if "paced" in run and A.get("pace_gbps") and "B" not in cfg: ref["paced"] = dcl["host_ms"].median()
        if "alone" in run and "B" not in cfg: ref["alone"] = dcl["host_ms"].median()
    for m in metas:
        run = os.path.basename(m)[:-len("_meta.A.json")]; meta = json.load(open(m)); cfg = meta["config"]; A = cfg.get("A")
        if A is None or A.get("pattern") != "arrivals": continue
        df = pd.read_csv(f"{d}/{run}_A.csv"); dcl, ndrop = clean_arrivals(df)
        r_ent = (C or 12.2e9) / 2
        dur_s = dcl["host_ms"] / 1e3
        deficit_ms = (dur_s - dcl["bytes"] / r_ent) * 1e3
        L = np.maximum(0, r_ent * dur_s - dcl["bytes"]) / 1e6
        row = dict(block=block, run=run, label=meta.get("label", ""), n=len(dcl), n_dropped=ndrop, wire_gbps=(C or np.nan) / 1e9,
                   fct_med=dcl["host_ms"].median(), fct_p90=dcl["host_ms"].quantile(.9), fct_p99=q(dcl["host_ms"], 99), fct_max=dcl["host_ms"].max(),
                   ratio_to_paced_half=dcl["host_ms"].median() / ref["paced"] if ref.get("paced") else np.nan, ratio_to_alone=dcl["host_ms"].median() / ref["alone"] if ref.get("alone") else np.nan,
                   frac_beyond_paced_5ms=float((dcl["host_ms"] > ref.get("paced", np.inf) + 5).mean()), frac_beyond_paced_10ms=float((dcl["host_ms"] > ref.get("paced", np.inf) + 10).mean()), frac_beyond_paced_25ms=float((dcl["host_ms"] > ref.get("paced", np.inf) + 25).mean()),
                   deficit_med_ms=deficit_ms.median(), deficit_p90_ms=deficit_ms.quantile(.9), deficit_max_ms=deficit_ms.max(), L_med_MB=np.median(L), L_p90_MB=np.quantile(L, .9), L_max_MB=L.max(), frac_L_pos=float((L > 1).mean()))
        bf = f"{d}/{run}_B.csv"
        if os.path.exists(bf):
            b = pd.read_csv(bf); b = b[b["i"] > 0]
            if len(b):
                row.update(neighbour_gbps=b["bytes"].sum() / (b["t_done"].max() - b["t_issue"].min()) / 1e9, neighbour_n=len(b), neighbour_xfer_med_ms=b["host_ms"].median())
                # burst structure: fraction of the window in which B had a transfer in flight
                iv = sorted(zip(b["t_issue"], b["t_done"])); busy = 0.0; cur = None
                for a_, c_ in iv:
                    if cur is None or a_ > cur[1]:
                        if cur: busy += cur[1] - cur[0]
                        cur = [a_, c_]
                    else: cur[1] = max(cur[1], c_)
                if cur: busy += cur[1] - cur[0]
                row["neighbour_busy_frac"] = busy / (b["t_done"].max() - b["t_issue"].min())
        # foreign traffic on the shared HCA (non-exclusive nodes: other users' jobs, mostly GPFS I/O): NIC bytes minus our tenants' bytes
        # (all competitor tenants: B, B2, A2 ... whose rows exist)
        others = []
        for of in glob.glob(f"{d}/{run}_*.csv"):
            tn = os.path.basename(of)[len(run) + 1:-4]
            if tn in ("A",) or tn.endswith("_rank1") or tn.startswith("nic.") or tn.startswith("nic_"): continue
            try:
                ob_ = pd.read_csv(of); ob_ = ob_[ob_["i"] > 0]
                if len(ob_): others.append(ob_)
            except Exception: pass
        ours = dcl["bytes"].sum() + sum(o["bytes"].sum() for o in others)
        for role, col in (("A", "xmit_bytes"), ("B", "rcv_bytes")):
            nf2 = f"{d}/{run}_nic.{role}.csv"
            if not os.path.exists(nf2): nf2 = f"{d}/{run}_nic.{'N0' if role == 'A' else 'N2'}.csv"   # three-node runs: sender N0, receiver N2
            if os.path.exists(nf2) and os.path.getsize(nf2) > 100:
                s2 = pd.read_csv(nf2); s2 = s2[s2["dev"].str.startswith("mlx5_0")].sort_values("t")
                w0, w1 = dcl["t_issue"].min(), dcl["t_done"].max(); s2 = s2[(s2["t"] >= w0) & (s2["t"] <= w1)]
                if len(s2) > 2:
                    tot = s2[col].iloc[-1] - s2[col].iloc[0]; dtw = s2["t"].iloc[-1] - s2["t"].iloc[0]
                    # our tenants' bytes inside the same window (B is continuous: scale by window fraction)
                    ob = dcl["bytes"].sum()
                    for o in others: ob += o[(o["t_issue"] >= w0) & (o["t_done"] <= w1)]["bytes"].sum()
                    row[f"foreign_{'xmit' if role == 'A' else 'rcv'}_gbps"] = max(0.0, tot - ob) / dtw / 1e9
        nf = f"{d}/{run}_nic.A.csv"
        if not os.path.exists(nf): nf = f"{d}/{run}_nic.N2.csv"   # three-node runs: the shared point is the receiver's ingress
        if os.path.exists(nf) and os.path.getsize(nf) > 100:
            s = pd.read_csv(nf); s = s[s["dev"].str.startswith("mlx5_0")].sort_values("t"); s["dx"] = s["xmit_bytes"].diff(); s["dt"] = s["t"].diff(); s = s[s["dt"] > 0]
            w = s.set_index(pd.to_timedelta(s["t"], unit="s"))["dx"].resample("20ms").sum() / 0.02 / 1e9
            w = w[(w.index.total_seconds() > A.get("warm_s", 1.0)) & (w.index.total_seconds() < A["warm_s"] + A["n"] * A["period_s"])]
            row.update(nic20ms_mean_gbps=w.mean(), nic20ms_p10_gbps=w.quantile(.1), nic20ms_p90_gbps=w.quantile(.9), nic20ms_frac_idle=float((w < 0.5).mean()), nic20ms_frac_saturated=float((w > 0.9 * (C or 12.2e9) / 1e9).mean()))
        rows.append(row)
R = pd.DataFrame(rows)
if len(R):
    R.to_csv(f"{PROC}/p2_xnode_servicelag.csv", index=False)
    md = ["# RQ3/RQ4 in the NCCL harness: equal average load, different burstiness; aggregate pacing of a multi-QP neighbour\n", f"Victim A: 256 MB random arrivals (period 0.25 s, jitter 0.15 s). Entitlement r = C/2 with C the in-job calibrated wire rate. deficit = completion time beyond bytes/r; L = service deficit in MB.\n"]
    cols = ["block", "run", "n", "fct_med", "fct_p90", "fct_p99", "fct_max", "ratio_to_paced_half", "ratio_to_alone", "frac_beyond_paced_10ms", "frac_beyond_paced_25ms", "deficit_med_ms", "deficit_p90_ms", "deficit_max_ms", "L_p90_MB", "L_max_MB", "neighbour_gbps", "neighbour_busy_frac", "nic20ms_p10_gbps", "nic20ms_p90_gbps", "nic20ms_frac_idle", "nic20ms_frac_saturated", "foreign_xmit_gbps", "foreign_rcv_gbps"]
    md.append(R[[c for c in cols if c in R]].to_string(index=False, float_format=lambda x: f"{x:.2f}")); md.append("")
    open(f"{PROC}/p2_xnode_servicelag_summary.md", "w").write("\n".join(md)); print("\n".join(md))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for block, g in R.groupby("block"):
        ax = axes[0] if block.endswith("b11") else axes[1]
        x = np.arange(len(g)); ax.bar(x - 0.2, g["fct_med"], 0.4, label="median"); ax.bar(x + 0.2, g["fct_p99"], 0.4, label="p99")
        ax.set_xticks(x); ax.set_xticklabels([r.replace("A256MB_", "").replace("_r0", "") for r in g["run"]], rotation=35, ha="right", fontsize=7); ax.set_ylabel("victim 256 MB completion (ms)"); ax.set_title(block); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(f"{PLOTS}/p2_xnode_servicelag.png", dpi=150)
else:
    print("no b11/b12 runs under", RAW)
