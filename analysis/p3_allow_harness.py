"""p3_allow_harness.py — Phase III H: the token-bucket burst allowance in the harness (block xnode_b20).

Victim A: 256 MB random arrivals (period 0.25 s, 1 QP), entitlement C/2.  Neighbour B: 1 GB batches every 0.175 s (50 % load) on a 4-QP
lane, unpaced or paced to C/2 by a token bucket with allowance b in {32, 128, 256, 512, 1024, 2048} MB; a lane-equal 1-QP unpaced control.
Per run: A's completion (median / p95 / max), its ratio to A paced-to-C/2 alone (the FairInference reference) and the fraction of A's
transfers beyond that reference + delta; B's delivered throughput and its per-batch completion.  Prediction (prospective, harness rule):
with a full bucket B sends at its lane share r_on = C k/(w+k) (A gets C w/(w+k)) for b/(r_on - C/2) seconds, then at C/2 (A at C/2);
a transfer of A inside such a window loses up to (window) x (1 - 2w/(w+k)) of its time budget; windows shorter than ~half of A's fair-share
transfer time (256 MB at C/2 = 42 ms) are harmless, longer ones cost up to the full per-lane loss.
Outputs: processed_results/p3_b20_runs.csv, p3_b20_summary.md; figure fig_p3_13_allowance_harness.png.
"""
import os, sys, glob, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, clean_arrivals, q
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
W = float(os.environ.get("DNF_P3_W", "1.3")); BLOCK = os.environ.get("DNF_P3_BLOCK", "xnode_b20"); d = f"{RAW}/{BLOCK}"
cal = sorted(glob.glob(f"{RAW}/xnode_calib/calib_1GB_cont_gdr_job*_A.csv")); c = pd.read_csv(cal[-1]); c = c[c["i"] > 0]
C = c["bytes"].sum() / (c["t_done"].max() - c["t_issue"].min())
runs = sorted(glob.glob(f"{d}/*_cfg.json")); rows = []; ref = {}
def load(run):
    A = pd.read_csv(f"{run}_A.csv"); A, _ = clean_arrivals(A); return A
for cf in runs:
    run = cf[:-len("_cfg.json")]; cfg = json.load(open(cf)); A = load(run); name = os.path.basename(run)
    if "B" not in cfg: ref["alone" if not cfg["A"].get("pace_gbps") else "half"] = A
for cf in runs:
    run = cf[:-len("_cfg.json")]; cfg = json.load(open(cf)); A = load(run); name = os.path.basename(run); B = cfg.get("B")
    row = dict(run=name, label=cfg.get("_label", ""), n=len(A), C_gbps=C / 1e9, fct_med=A["host_ms"].median(), fct_p95=q(A["host_ms"], 95), fct_max=A["host_ms"].max(), share_med=A["bytes"].median() / (A["host_ms"].median() / 1e3) / C)
    if "half" in ref:
        H = ref["half"]; m = min(len(A), len(H)); dlt = A["host_ms"].values[:m] - H["host_ms"].values[:m]   # same seed -> same arrival sequence; per-transfer excess
        row.update(ratio_to_half=row["fct_med"] / H["host_ms"].median(), excess_med=np.median(dlt), excess_p95=q(pd.Series(dlt), 95), excess_max=dlt.max())
        for dl in (10, 25, 50): row[f"viol{dl}"] = float((dlt > dl).mean())
    if B:
        k = int((B.get("env") or {}).get("NCCL_IB_QPS_PER_CONNECTION", 1)); b = B.get("burst_bytes", 0) or 0; pace = B.get("pace_gbps", 0) or 0
        bb = pd.read_csv(f"{run}_B.csv"); bb = bb[bb["i"] > 0]
        row.update(B_qps=k, B_pace_gbps=pace, B_burst_mb=b / 1e6, B_gbps=bb["bytes"].sum() / (bb["t_done"].max() - bb["t_issue"].min()) / 1e9, B_fct_med=bb["host_ms"].median(), B_fct_p95=q(bb["host_ms"], 95), B_late_med=bb["late_ms"].median())
        r_on = C * k / (W + k); rA_on = C * W / (W + k)
        if pace and b:
            win = b / max(1e-9, r_on - C / 2); row["pred_window_ms"] = win * 1e3
            tA = 256e6 / (C / 2)                                   # A's fair-share transfer time
            loss = min(win, tA) * ((C / 2) / rA_on - 1)            # extra completion time when A's transfer overlaps a window for min(window, transfer) seconds
            row["pred_loss_ms_if_overlap"] = loss * 1e3; row["pred_loss_ms_w1"] = min(win, tA) * ((C / 2) / (C / (1 + k)) - 1) * 1e3; row["pred_harmless"] = win <= tA / 2
        elif not pace:
            row["pred_window_ms"] = np.inf; row["pred_loss_ms_if_overlap"] = (256e6 / rA_on - 256e6 / (C / 2)) * 1e3; row["pred_loss_ms_w1"] = (256e6 / (C / (1 + k)) - 256e6 / (C / 2)) * 1e3; row["pred_harmless"] = False
    rows.append(row)
R = pd.DataFrame(rows); R.to_csv(f"{PROC}/{BLOCK.replace('xnode_', 'p3_')}_runs.csv", index=False)
md = [f"# Phase III H — token-bucket burst allowance in the harness (block {BLOCK}; C = {C/1e9:.2f} GB/s, w = {W})\n",
      "A: 256 MB arrivals (1 QP), reference = A alone paced to C/2.  B: 1 GB batches at 50 % load on k QPs, paced to C/2 with a token bucket of b MB (B_burst_mb; 0/NaN = unpaced).  excess = per-transfer completion minus the reference (same arrival sequence); viol<d> = fraction of A's transfers beyond reference + d ms.  pred_window = how long a full bucket lets B send at its lane share; pred_harmless = window <= half of A's fair-share transfer (42 ms).\n",
      R[[c for c in ["run", "n", "fct_med", "fct_p95", "fct_max", "share_med", "ratio_to_half", "excess_med", "excess_p95", "excess_max", "viol10", "viol25", "viol50", "B_qps", "B_burst_mb", "B_gbps", "B_fct_med", "B_fct_p95", "pred_window_ms", "pred_loss_ms_if_overlap", "pred_loss_ms_w1", "pred_harmless"] if c in R]].to_string(index=False, float_format=lambda x: f"{x:.2f}"), ""]
open(f"{PROC}/{BLOCK.replace('xnode_', 'p3_')}_summary.md", "w").write("\n".join(md)); print("\n".join(md))
S = R[R["run"].str.contains("qp4")].copy(); S["x"] = S["B_burst_mb"].fillna(0); S.loc[S["B_pace_gbps"].fillna(0) == 0, "x"] = 1e5; S = S.sort_values("x")
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8)); x = np.arange(len(S)); labs = [("unpaced" if v >= 1e5 else f"{int(v)} MB") for v in S["x"]]
ax[0].plot(x, S["excess_med"], "o-", label="A: median excess over paced reference (ms)"); ax[0].plot(x, S["excess_p95"], "s--", label="A: p95 excess (ms)")
ax[0].axhline(0, color="k", lw=.5); ax[0].set_xticks(x); ax[0].set_xticklabels(labs, rotation=30); ax[0].set_xlabel("B's burst allowance (bucket at rate C/2)"); ax[0].legend(); ax[0].set_title("A's completion vs allowance (256 MB victim, 4-QP neighbour)")
ax[1].plot(x, 100 * S["viol25"], "o-", label="A transfers > ref + 25 ms (%)"); ax[1].plot(x, 100 * S["viol50"], "s--", label="> ref + 50 ms (%)")
ax2 = ax[1].twinx(); ax2.plot(x, S["B_fct_med"], "^:", color="grey", label="B: median batch completion (ms)"); ax2.set_ylabel("B batch completion (ms)")
ax[1].set_xticks(x); ax[1].set_xticklabels(labs, rotation=30); ax[1].set_xlabel("B's burst allowance"); ax[1].set_ylabel("A violation fraction (%)"); ax[1].legend(loc="upper left"); ax2.legend(loc="upper right")
fig.suptitle(f"Harness token-bucket allowance sweep (Della HDR100 GPUDirect, C = {C/1e9:.1f} GB/s, one run per allowance, 44 victim transfers)", fontsize=8); fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_13_allowance_harness{'' if BLOCK == 'xnode_b20' else '_' + BLOCK[6:]}.png"); plt.close(fig)
print("->", PROC, PLOTS)
