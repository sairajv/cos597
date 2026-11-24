"""Figure 1 — RQ1 baseline: transfer time and bandwidth vs message size (no interference)."""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt

df = pd.read_csv(f"{RAW}/rq1_baseline.csv")
rows = []
for (d, s, sz, b), g in df.groupby(["direction", "exec_side", "size_name", "bytes"]):
    st = summ(g["host_ms"]); ev = summ(g["event_ms"])
    lo, hi = boot_ci_median(g["host_ms"])
    rows.append({"direction": d, "exec_side": s, "size": sz, "bytes": b, **{f"host_{k}": v for k, v in st.items()}, "host_median_ci_lo": lo, "host_median_ci_hi": hi,
                 "event_median_ms": ev["median"], "gbps_median": b / st["median"] / 1e6, "gbps_p99": b / st["p99"] / 1e6, "cv_pct": 100 * st["std"] / st["mean"]})
tab = pd.DataFrame(rows).sort_values(["direction", "exec_side", "bytes"]); tab.to_csv(f"{PROC}/rq1_summary.csv", index=False)

# --- consistency check: reproduce the medians the run itself printed (logs/rq1_baseline.log)
log = open(f"{ROOT}/logs/rq1_baseline.log").read()
mism = 0
for m in re.finditer(r"^(\S+) (src|dst)\s+(\S+) n=\s*(\d+) med=\s*([\d.]+)ms", log, re.M):
    d, s, sz, n, med = m.groups(); r = tab[(tab.direction == d) & (tab.exec_side == s) & (tab["size"] == sz)].iloc[0]
    if abs(r.host_median - float(med)) > 1e-3 or int(n) != r.host_n: mism += 1; print("MISMATCH", d, s, sz, med, r.host_median)
assert mism == 0, "analysis does not reproduce the run's own summary"
print("consistency check: analysis reproduces all 40 printed medians")

# fixed overhead + asymptotic BW fit: t = a + bytes/BW (fit on >=16MB for BW, small sizes give a)
fits = {}
for (d, s), g in tab.groupby(["direction", "exec_side"]):
    big = g[g.bytes >= 16 * MB]; coef = np.polyfit(big.bytes, big.host_median, 1)
    fits[f"{d} {s}"] = {"asymptotic_GBps": 1e-6 / coef[0], "intercept_ms": coef[1], "t_4KB_ms": float(g[g.bytes == 4096].host_median.iloc[0]), "t_1MB_ms": float(g[g.bytes == MB].host_median.iloc[0])}
json.dump(fits, open(f"{PROC}/rq1_fits.json", "w"), indent=1); print(json.dumps(fits, indent=1))
asym = {k: v["asymptotic_GBps"] for k, v in fits.items()}
print("direction asymmetry (0->1 vs 1->0, src side): %.2f%%" % (100 * (asym["0->1 src"] / asym["1->0 src"] - 1)))

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
styles = {("0->1", "src"): (PS.SERIES[0], "-", "GPU0→GPU1, push (src CE)"), ("0->1", "dst"): (PS.SERIES[0], "--", "GPU0→GPU1, pull (dst CE)"),
          ("1->0", "src"): (PS.SERIES[1], "-", "GPU1→GPU0, push"), ("1->0", "dst"): (PS.SERIES[1], "--", "GPU1→GPU0, pull")}
for (d, s), (c, ls, lab) in styles.items():
    g = tab[(tab.direction == d) & (tab.exec_side == s)].sort_values("bytes")
    axes[0].plot(g.bytes, g.host_median, ls, color=c, label=lab, marker="o", ms=3.5)
    axes[0].fill_between(g.bytes, g.host_p95 * 0 + g["host_min"], g.host_p99, color=c, alpha=0.12, lw=0)
    axes[1].plot(g.bytes, g.gbps_median, ls, color=c, marker="o", ms=3.5, label=lab)
    axes[1].plot(g.bytes, g.gbps_p99, ls, color=c, alpha=0.35, lw=1)
axes[0].set_xscale("log", base=2); axes[0].set_yscale("log"); axes[0].set_xlabel("message size (bytes)"); axes[0].set_ylabel("transfer time, median (ms); band = min–p99")
axes[0].set_title("Transfer time vs size"); axes[0].legend(fontsize=8, loc="upper left")
axes[1].set_xscale("log", base=2); axes[1].set_xlabel("message size (bytes)"); axes[1].set_ylabel("effective bandwidth (GB/s)"); axes[1].set_title("Bandwidth vs size (thin = at p99 time)")
axes[1].axhline(22.65, color=PS.MUTED, lw=0.8, ls=":"); axes[1].text(5e3, 23.2, "22.65 GB/s plateau", fontsize=8, color=PS.INK2)
axes[1].set_ylim(0, 26)
ticks = [4 << 10, 1 << 20, 16 << 20, 256 << 20, 1 << 30, 8 << 30]
for ax in axes: ax.set_xticks(ticks); ax.set_xticklabels(["4K", "1M", "16M", "256M", "1G", "8G"])
fig.suptitle("Fig. 1 — GPU-to-GPU cudaMemcpyPeerAsync, A100 PCIe pair, PCIe Gen4 x16 + UPI (no NVLink), no interference", fontsize=10)
PS.finish(fig, f"{PLOTS}/fig1_rq1_baseline", caption=f"n = 40 trials per point (shuffled size order, 4 series × 10 sizes = {len(df)} trials). Path: cudaMemcpyPeerAsync with CUDA P2P enabled, A100 80GB PCIe (61:00.0, NUMA0) ↔ (CA:00.0, NUMA1). Host wall-clock time from issue to event-synchronize. Underlying data: processed_results/rq1_summary.csv")
print("fig1 written")
