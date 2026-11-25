"""Phase 2: NCCL transports (P2P SM kernels / host SHM / InfiniBand loopback) — foreground slowdown and transport-confirmation table."""
import sys, os, json, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
D = f"{RAW}/phase2_nccl"; rows = []
for tr in ("p2p", "shm", "ib"):
    for an in ("256MB", "1GB"):
        base = f"{D}/{tr}_A{an}_alone_A.csv"
        if not os.path.exists(base): continue
        a0 = pd.read_csv(base); a0 = a0[(a0["i"] > 0)]; amed = float(np.median(a0.host_ms)); m0 = json.load(open(f"{D}/{tr}_A{an}_alone_meta.json"))
        for cond in ("alone", "Bcont1GB", "Breverse1GB", "B4tenants"):
            p = f"{D}/{tr}_A{an}_{cond}_A.csv" if cond != "B4tenants" else f"{D}/{tr}_A256MB_B4tenants_A.csv"
            if cond == "B4tenants" and an != "256MB": continue
            if not os.path.exists(p) or not os.path.exists(p.replace("_A.csv", "_meta.json")): continue   # run missing or aborted (Della: B4tenants timed out)
            a = pd.read_csv(p); a = a[(a["i"] > 0)]; n_late = int((a.late_ms.abs() >= LATE_MS).sum()); x = a.host_ms.values; s = summ(x); meta = json.load(open(p.replace("_A.csv", "_meta.json")))
            # NOTE: all trials kept (FCT is measured from the actual issue time); n_late = arrivals issued >5 ms after schedule because the previous transfer was still in flight
            bbw = 0.0
            for bf in glob.glob(p.replace("_A.csv", "_B*.csv")):
                if bf.endswith("_rank1.csv"): continue
                b = pd.read_csv(bf); bbw += b.bytes.sum() / (b.t_done.max() - b.t_issue.min()) / 1e9
            seen = set()
            for lf in glob.glob(p.replace("_A.csv", "_nccl.*.log")):
                for line in open(lf, errors="ignore"):
                    m = re.search(r"\d\[\d\] (?:\[\w+\] )?via (\S+)", line)
                    if m: seen.add(m.group(1))
            meta["nccl_transports_seen"] = sorted(seen)
            rows.append({"transport": tr, "A_size": an, "cond": cond, "n": s["n"], "n_late": n_late, "alone_median_ms": amed, "fct_median_ms": s["median"], "fct_p99_ms": s["p99"], "fct_max_ms": s["max"], "delta_median_ms": s["median"] - amed, "delta_p99_ms": s["p99"] - amed,
                         "slowdown_median": s["median"] / amed, "slowdown_p99": s["p99"] / amed, "A_alone_GBps": int(a.bytes.iloc[0]) / amed / 1e6, "B_GBps": bbw, "nccl_transports_seen": ";".join(meta.get("nccl_transports_seen", []))})
tab = pd.DataFrame(rows); tab.to_csv(f"{PROC}/phase2_nccl_summary.csv", index=False)
pd.set_option("display.width", 250); print(tab.round(3).to_string(index=False)) if len(tab) else print("no phase2 data")
if len(tab):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2)); conds = ["alone", "Bcont1GB", "Breverse1GB", "B4tenants"]; labs = ["alone", "B same dir.", "B reverse", "B = 4 tenants"]
    for p, an in enumerate(("256MB", "1GB")):
        ax = axes[p]; w = 0.26
        for j, tr in enumerate(("p2p", "shm", "ib")):
            g = tab[(tab.transport == tr) & (tab.A_size == an)].set_index("cond").reindex(conds)
            ax.bar(np.arange(len(conds)) + (j - 1) * w, g.slowdown_median, w, color=PS.SERIES[j], label=f"NCCL {tr} (alone: {g.A_alone_GBps.dropna().iloc[0]:.1f} GB/s)" if g.A_alone_GBps.notna().any() else f"NCCL {tr}")
            ax.scatter(np.arange(len(conds)) + (j - 1) * w, g.slowdown_p99, color=PS.INK, s=12, marker="_", zorder=3)
        ax.axhline(1, color=PS.AXIS, lw=0.8); ax.axhline(2, color=PS.MUTED, lw=0.8, ls="--"); ax.set_xticks(range(len(conds))); ax.set_xticklabels(labs); ax.set_ylabel("A slowdown (bar: median, tick: p99)"); ax.set_title(f"({'ab'[p]}) A = {an} over NCCL"); ax.legend(fontsize=7.5)
    fig.suptitle("Phase 2 — Same experiment over NCCL: SM-kernel P2P (PCIe+UPI), host shared memory, InfiniBand loopback (real RDMA QPs, GPUDirect RDMA)", fontsize=9.5)
    PS.finish(fig, f"{PLOTS}/fig_phase2_nccl_transports", caption="Each tenant = its own 2-rank NCCL communicator (separate processes). A: 30 arrivals at 500 ms spacing; B: continuous 1 GB send/recv. Transport confirmed from NCCL_DEBUG logs (column nccl_transports_seen). Data: processed_results/phase2_nccl_summary.csv")
    print("phase2 figure written")
