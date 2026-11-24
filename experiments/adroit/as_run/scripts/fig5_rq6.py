"""RQ6: GPU compute / memory-bound kernel slowdown under concurrent GPU-to-GPU communication (and the reverse: comm under compute).
Hypothesis: a decode-like memory-bandwidth-bound kernel is slowed more by incoming KV traffic than a compute-bound GEMM.
Support: slowdown(membw/gemv) > slowdown(gemm) > ~1.  Weaken: all ~1.00 (CE traffic at ~22 GB/s is <2% of HBM bandwidth, so this is the expected null on PCIe).
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
KERN = [("gemm", "GEMM 8192³ fp16 (compute-bound)"), ("membw", "device copy 2 GiB (HBM-bound)"), ("gemv", "decode-like GEMV, 16 GiB weights (HBM-bound)")]
CONDS = [("none", "alone"), ("B01push", "0→1 push (into this GPU)"), ("B10push", "1→0 push (out of this GPU)"), ("B01pull", "0→1 pull (this GPU's CE reads)"), ("Bbidir", "bidirectional")]
rows = []
for kn, kl in KERN:
    for dev in (1, 0):
        base = load_run("rq6", f"C{kn}_dev{dev}_none_r0", "C")
        if base is None: continue
        base_c, _ = clean_arrivals(base); bmed = float(np.median(base_c.event_ms))
        for ck, cl in CONDS:
            d = load_run("rq6", f"C{kn}_dev{dev}_{ck}_r0", "C")
            if d is None: continue
            d_c, dropped = clean_arrivals(d); x = d_c.event_ms.values; s = summ(x)
            b = load_run("rq6", f"C{kn}_dev{dev}_{ck}_r0", "B"); bw = (b.bytes.sum() / (b.t_done.max() - b.t_issue.min()) / 1e9) if b is not None else 0.0
            b2 = load_run("rq6", f"C{kn}_dev{dev}_{ck}_r0", "B2"); bw += (b2.bytes.sum() / (b2.t_done.max() - b2.t_issue.min()) / 1e9) if b2 is not None else 0.0
            rows.append({"kernel": kn, "kernel_label": kl, "compute_dev": dev, "cond": ck, "cond_label": cl, "n": s["n"], "kernel_median_ms": s["median"], "kernel_p99_ms": s["p99"], "kernel_max_ms": s["max"], "alone_median_ms": bmed,
                         "slowdown_median": s["median"] / bmed, "slowdown_p99": s["p99"] / bmed, "B_GBps": bw, "flops": int(d.flops.iloc[0]) if "flops" in d else 0, "work_bytes": int(d.bytes.iloc[0])})
tab = pd.DataFrame(rows); tab.to_csv(f"{PROC}/rq6_compute_slowdown.csv", index=False)
pd.set_option("display.width", 250); print(tab[["kernel", "compute_dev", "cond", "n", "kernel_median_ms", "kernel_p99_ms", "slowdown_median", "slowdown_p99", "B_GBps"]].round(3).to_string(index=False))
# reverse: A 256MB FCT while a GPU runs kernels back-to-back
rrows = []
al = pooled("rq2", "A256MB_alone", "A"); al_c, _ = clean_arrivals(al); amed = float(np.median(al_c.host_ms)) if al is not None else np.nan
for kn, kl in KERN:
    for dev in (1, 0):
        a = load_run("rq6", f"A256MB_Ccont{kn}_dev{dev}_r0", "A")
        if a is None: continue
        a_c, _ = clean_arrivals(a); x = a_c.host_ms.values; s = summ(x)
        c = load_run("rq6", f"A256MB_Ccont{kn}_dev{dev}_r0", "C"); busy = (c.host_ms.sum() / 1e3) / (c.t_done.max() - c.t_issue.min()) if c is not None else np.nan
        rrows.append({"kernel": kn, "busy_dev": dev, "n": s["n"], "A_alone_median_ms": amed, "A_fct_median_ms": s["median"], "A_fct_p99_ms": s["p99"], "A_slowdown_median": s["median"] / amed, "A_slowdown_p99": s["p99"] / amed, "gpu_busy_fraction": busy})
rtab = pd.DataFrame(rrows); rtab.to_csv(f"{PROC}/rq6b_comm_under_compute.csv", index=False)
if len(rtab): print(rtab.round(3).to_string(index=False))
if len(tab):
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.0), gridspec_kw={"width_ratios": [1.6, 1, 1]})
    ax = axes[0]; g = tab[tab.compute_dev == 1]; w = 0.16
    for j, (ck, cl) in enumerate(CONDS[1:]):
        gg = g[g.cond == ck].set_index("kernel").reindex([k for k, _ in KERN])
        ax.bar(np.arange(len(KERN)) + (j - 1.5) * w, gg.slowdown_median, w, color=PS.SERIES[j], label=cl)
        ax.scatter(np.arange(len(KERN)) + (j - 1.5) * w, gg.slowdown_p99, color=PS.INK, s=12, zorder=3, marker="_")
    ax.axhline(1, color=PS.AXIS, lw=0.8); ax.set_xticks(range(len(KERN))); ax.set_xticklabels(["GEMM\n(compute)", "device copy\n(HBM)", "GEMV decode-like\n(HBM)"], fontsize=8)
    ax.set_ylabel("kernel slowdown vs alone (bar: median, tick: p99)"); ax.set_title("(a) Kernel slowdown on GPU1 (KV destination) under 4 GB flows"); ax.legend(fontsize=7.5)
    lo = min(0.98, float(g.slowdown_median.min()) - 0.01); hi = max(1.05, float(g.slowdown_p99.max()) + 0.02); ax.set_ylim(lo, hi)
    ax = axes[1]; g = tab[tab.compute_dev == 0]
    for j, (ck, cl) in enumerate([("B01push", "0→1 push (out of this GPU)")]):
        gg = g[g.cond == ck].set_index("kernel").reindex([k for k, _ in KERN])
        ax.bar(np.arange(len(KERN)), gg.slowdown_median, 0.5, color=PS.SERIES[0], label=cl); ax.scatter(np.arange(len(KERN)), gg.slowdown_p99, color=PS.INK, s=12, zorder=3, marker="_")
    ax.axhline(1, color=PS.AXIS, lw=0.8); ax.set_xticks(range(len(KERN))); ax.set_xticklabels(["GEMM", "copy", "GEMV"], fontsize=8); ax.set_title("(b) Kernel slowdown on GPU0 (KV source)"); ax.set_ylim(lo, hi); ax.legend(fontsize=7.5)
    ax = axes[2]
    if len(rtab):
        for j, dev in enumerate((1, 0)):
            gg = rtab[rtab.busy_dev == dev].set_index("kernel").reindex([k for k, _ in KERN])
            ax.bar(np.arange(len(KERN)) + (j - 0.5) * 0.35, gg.A_slowdown_median, 0.35, color=PS.SERIES[j], label=f"kernels on GPU{dev}"); ax.scatter(np.arange(len(KERN)) + (j - 0.5) * 0.35, gg.A_slowdown_p99, color=PS.INK, s=12, zorder=3, marker="_")
    ax.axhline(1, color=PS.AXIS, lw=0.8); ax.set_xticks(range(len(KERN))); ax.set_xticklabels(["GEMM", "copy", "GEMV"], fontsize=8); ax.set_title("(c) Reverse: 256 MB transfer slowdown\nwhile a GPU runs kernels back-to-back"); ax.legend(fontsize=7.5); ax.set_ylim(lo, max(hi, float(rtab.A_slowdown_p99.max()) + 0.02 if len(rtab) else hi))
    fig.suptitle("Fig. 5 — Compute- and memory-bound kernel slowdown under GPU→GPU communication (and communication under compute)", fontsize=10)
    PS.finish(fig, f"{PLOTS}/fig5_rq6_compute_slowdown", caption="Kernels: 120 launches at 50 ms spacing per condition, timed with CUDA events; communication: separate process, continuous 4 GB cudaMemcpyPeerAsync flows (≈22.5 GB/s). GPU1 = destination of 0→1 traffic. Path: PCIe Gen4 x16 + UPI. Data: processed_results/rq6_compute_slowdown.csv, rq6b_comm_under_compute.csv")
    print("fig5 written")
