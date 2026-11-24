"""RQ8: communication interference vs KV-equivalent context length (Llama-3-8B / 70B), with delta budget lines.
Measured points: RQ2 A sizes (64MB, 256MB, 1GB) under 'B continuous 4GB' and the worst measured condition; RQ3/falsA 256MB & 1GB under many flows.
Extrapolation (clearly labelled MODEL): Delta(ctx) = T_alone(ctx) * (slowdown - 1) using the measured slowdown factor per condition and the RQ1 bandwidth.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
import plotstyle as PS; import matplotlib.pyplot as plt
kv = json.load(open(f"{PROC}/rq8_kv_mapping.json"))["models"]
bpt8, bpt70 = kv["Llama-3-8B"]["kv_bytes_per_token_fp16"], kv["Llama-3-70B"]["kv_bytes_per_token_fp16"]
BW = json.load(open(f"{PROC}/rq1_fits.json"))["0->1 src"]["asymptotic_GBps"]
rq2 = pd.read_csv(f"{PROC}/rq2_summary.csv")
pts = []
for _, r in rq2[rq2.cond.isin(["Bcont4GB", "Bcont8GB", "Bduty50"])].iterrows():
    pts.append({"source": "RQ2", "cond": r.cond, "A_bytes": r.A_bytes, "ctx_8B": r.A_bytes / bpt8, "ctx_70B": r.A_bytes / bpt70, "alone_ms": r.alone_median_ms, "delta_median_ms": r.delta_median_ms, "delta_p99_ms": r.delta_p99_ms, "slowdown_median": r.slowdown_median, "slowdown_p99": r.slowdown_p99})
extra_alone = {}
for pat in ("A4GB_alone_r0", "A16MB_alone_r0"):
    a = load_run("extra", pat, "A")
    if a is not None:
        ac, _ = clean_arrivals(a); extra_alone[int(a.bytes.iloc[0])] = float(np.median(ac.host_ms))
for src, pat, label in (("rq3", "A_B8str_r0", "RQ3 B=8 streams"), ("rq3", "A_B8proc_r0", "RQ3 B=8 processes"), ("falsA", "A256MB_B4proc4str_r0", "falsA 16 flows"), ("falsA", "A1GB_B4proc4str_r0", "falsA 16 flows"),
                        ("extra", "A4GB_Bcont4GB_r0", "Bcont4GB"), ("extra", "A4GB_B8str_r0", "RQ3 B=8 streams"), ("extra", "A4GB_B4proc4str_r0", "falsA 16 flows"), ("extra", "A16MB_Bcont4GB_r0", "Bcont4GB"), ("extra", "A16MB_B4proc4str_r0", "falsA 16 flows")):
    a = load_run(src, pat, "A")
    if a is None: continue
    nb = int(a.bytes.iloc[0]); al = rq2[(rq2.A_bytes == nb) & (rq2.cond == "alone")]
    if len(al): amed = float(al.alone_median_ms.iloc[0])
    elif nb in extra_alone: amed = extra_alone[nb]
    else: continue
    ac, _ = clean_arrivals(a) if src in ("falsA", "extra") else (a, 0); x = ac.host_ms.values
    pts.append({"source": label, "cond": label, "A_bytes": nb, "ctx_8B": nb / bpt8, "ctx_70B": nb / bpt70, "alone_ms": amed, "delta_median_ms": float(np.median(x)) - amed, "delta_p99_ms": q(x, 99) - amed, "slowdown_median": float(np.median(x)) / amed, "slowdown_p99": q(x, 99) / amed})
P = pd.DataFrame(pts); P.to_csv(f"{PROC}/rq8_interference_vs_context.csv", index=False)
print(P.round(2).to_string(index=False))
ctx = np.array([128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072])
fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
for p, (model, bpt) in enumerate((("Llama-3-8B (128 KiB/token)", bpt8), ("Llama-3-70B (320 KiB/token)", bpt70))):
    ax = axes[p]; t_alone = ctx * bpt / (BW * 1e9) * 1e3
    ax.plot(ctx, t_alone, color=PS.MUTED, lw=1.4, label=f"transfer time alone (RQ1: {BW:.1f} GB/s)")
    for j, (cond, lab) in enumerate((("Bcont4GB", "1 background process (RQ2)"), ("RQ3 B=8 processes", "8 background processes (RQ3)"), ("falsA 16 flows", "4 background processes × 4 streams (falsA)"))):
        g = P[P.cond == cond].sort_values("A_bytes")
        if not len(g): continue
        cx = g.A_bytes / bpt
        ax.scatter(cx, g.delta_median_ms, color=PS.SERIES[j], s=36, zorder=4, label=f"{lab}: median Δ"); ax.scatter(cx, g.delta_p99_ms, color=PS.SERIES[j], s=36, zorder=4, marker="^", label=f"{lab}: p99 Δ")
        sf = float(g.slowdown_p99.mean()) - 1; ax.plot(ctx, t_alone * sf, color=PS.SERIES[j], lw=1, ls="--", alpha=0.7, label=f"  extrapolation: Δp99 = {sf:.2f} × T_alone")
    for d in (50, 100, 250, 500, 1000):
        ax.axhline(d, color=PS.GRID, lw=0.8); ax.text(ctx[-1], d * 1.08, f"δ = {d} ms", fontsize=7, color=PS.INK2, ha="right")
    ax.set_xscale("log", base=2); ax.set_yscale("log"); ax.set_xticks(ctx); ax.set_xticklabels([f"{c//1024}K" if c >= 1024 else str(c) for c in ctx], fontsize=8); ax.set_xlabel("context length (tokens) whose fp16 KV equals the transfer size"); ax.set_ylabel("Δ_comm (ms)"); ax.set_title(f"({'ab'[p]}) {model}"); ax.legend(fontsize=6.5, loc="lower right"); ax.set_ylim(0.5, 5000); ax.set_xlim(ctx[0] * 0.8 if p == 0 else 128, ctx[-1] * 1.2)
fig.suptitle("Fig. 6 — Communication interference vs KV-equivalent context length (points: measured; dashed: extrapolation from measured slowdown factor)", fontsize=9.5)
PS.finish(fig, f"{PLOTS}/fig6_rq8_context_length", caption="KV bytes/token = 2·layers·kv_heads·head_dim·2 B. Measured Δ from RQ2 (A alone vs A with background), RQ3 and falsification-A runs on the PCIe Gen4 x16 + UPI path; extrapolation assumes the slowdown factor is size-independent (RQ2 tests this at 64 MB–1 GB). Data: processed_results/rq8_interference_vs_context.csv, rq8_kv_mapping.csv")
print("fig6 written")
