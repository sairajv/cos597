"""xnode_analysis.py — tables and figure for the cross-node contention sweep (benchmarks/xnode/run_xnode_sweep.py).

For every run the victim tenant A's completion times (sender side, clean arrivals) are compared with THREE references
(RESEARCH_PLAN / user instruction 2026-11-24, "correct experimental baselines"):
  config A  uncontended     : the same A alone on the full path                          (<size>_alone run)
  config B  fair-share      : A alone, software-paced to 1/N of the measured link        (<size>_paced_* run, measured)
            fair-share (model): N x median(uncontended)                                  (analytic stand-in, always reported)
  config C  multi-tenant    : the run itself
Reported per run: slowdown vs uncontended (median, p99), additional delay vs the measured fair-share run and vs the
model (ms and ratio), competitor throughput and NIC bytes.  N = 1 + number of competing TENANTS (a tenant with k
flows counts once: that is the point of block b2).
Output: processed_results/xnode_summary.csv, xnode_trials.csv; figures/xnode_slowdown.png.
"""
import os, re, json, glob, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, summ, clean_arrivals, human_bytes, boot_ci_median
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

def load(block, run, tenant="A"):
    p = f"{RAW}/{block}/{run}_{tenant}.csv"
    return pd.read_csv(p) if os.path.exists(p) else None

rows, trials = [], []
blocks = sorted(os.path.basename(d) for d in glob.glob(f"{RAW}/xnode_*") if os.path.isdir(d))
ALL = {}   # (block, run) -> meta
for block in blocks:
    for m in sorted(glob.glob(f"{RAW}/{block}/*_meta.A.json")):
        ALL[(block, os.path.basename(m)[:-len("_meta.A.json")])] = json.load(open(m))
def refkey(A, run, env):
    return (int(A["bytes"]), run.rsplit("_r", 1)[-1], A.get("period_s"), A.get("jitter_s", 0.0), env.get("NCCL_NET_GDR_LEVEL", "SYS"))
ref_alone, ref_paced = {}, {}   # references are shared across blocks: same victim schedule and transport
for (block, run), meta in ALL.items():
    cfg = meta["config"]; A = cfg.get("A")
    if A is None or A.get("pattern") != "arrivals" or [k for k in cfg if k != "A"]: continue
    (ref_paced if A.get("pace_gbps") else ref_alone).setdefault(refkey(A, run, meta.get("env", {})), []).append((block, run))
for block in blocks:
    runs = {r: m for (b, r), m in ALL.items() if b == block}
    for run, meta in runs.items():
        cfg = meta["config"]; A = cfg.get("A")
        if A is None or A.get("pattern") != "arrivals": continue
        df = load(block, run)
        if df is None: continue
        d, ndrop = clean_arrivals(df)
        s = summ(d["host_ms"])
        env = meta.get("env", {}); key = refkey(A, run, env); transport = "host-staged" if env.get("NCCL_NET_GDR_LEVEL") == "LOC" else "gdr"
        competitors = [k for k in cfg if k != "A"]; N = 1 + len(competitors)
        alone_runs = ref_alone.get(key, []); alone_exact = bool(alone_runs)
        if not alone_runs:   # no uncontended run with the identical schedule (b5 has none): fall back to the same bytes and transport, flagged
            alone_runs = [r for k2, rr in ref_alone.items() if k2[0] == key[0] and k2[4] == key[4] for r in rr]
        al = None
        if alone_runs:
            ad = pd.concat([clean_arrivals(load(b, r))[0] for b, r in alone_runs]); al = summ(ad["host_ms"])
        paced = None
        if A.get("pace_gbps"):
            paced = s
        else:
            # a measured fair-share run matching this N: pace = link/N; the run names encode it (paced_half, paced_1ofN)
            cands = [(b, r) for b, r in ref_paced.get(key, []) if (N == 2 and "half" in r) or (f"1of{N}" in r)]
            if cands:
                pdd = pd.concat([clean_arrivals(load(b, r))[0] for b, r in cands]); paced = summ(pdd["host_ms"])
        # competitor throughput: bytes completed per second over the A measurement window
        b_gbps = np.nan; b_rows = 0
        if competitors and len(d):
            t_lo, t_hi = d["t_issue"].min(), d["t_done"].max(); tot = 0
            for c in competitors:
                for f in glob.glob(f"{RAW}/{block}/{run}_{c}*.csv"):
                    if f.endswith("_rank1.csv"): continue
                    bd = pd.read_csv(f); bd = bd[(bd["t_done"] >= t_lo) & (bd["t_done"] <= t_hi)]; tot += bd["bytes"].sum(); b_rows += len(bd)
            b_gbps = tot / max(t_hi - t_lo, 1e-9) / 1e9
        nic = {}
        for role in ("A", "B"):
            mp = f"{RAW}/{block}/{run}_meta.{role}.json"
            if os.path.exists(mp):
                mm = json.load(open(mp))
                for dev, c in mm.get("nic_counters_after", {}).items():
                    b0 = mm.get("nic_counters_before", {}).get(dev, {})
                    nic[f"nic_{role}_{dev}_xmit_MB"] = (c.get("port_xmit_data", 0) - b0.get("port_xmit_data", 0)) * 4 / 1e6
        ci = boot_ci_median(d["host_ms"]) if len(d) > 1 else (np.nan, np.nan)
        r = {"block": block, "run": run, "label": meta.get("label", ""), "transport": transport, "A_bytes": int(A["bytes"]), "A_size": human_bytes(int(A["bytes"])), "A_pace_gbps": A.get("pace_gbps", 0),
             "alone_ref_exact_schedule": alone_exact, "N_tenants": N, "competitors": ";".join(f"{c}:{cfg[c].get('pattern')}x{cfg[c].get('flows', 1)}/{human_bytes(int(cfg[c]['bytes']))}" + (f"/chunk{human_bytes(int(cfg[c]['chunk']))}" if cfg[c].get("chunk") else "") + (f"/{cfg[c]['env']}" if cfg[c].get("env") else "") for c in competitors),
             "n": s.get("n", 0), "n_dropped": ndrop, "median_ms": s.get("median"), "ci_lo": ci[0], "ci_hi": ci[1], "p90_ms": s.get("p90"), "p99_ms": s.get("p99"), "max_ms": s.get("max"),
             "alone_median_ms": al["median"] if al else np.nan, "alone_p99_ms": al["p99"] if al else np.nan,
             "slowdown_vs_uncontended_med": s.get("median") / al["median"] if al else np.nan, "slowdown_vs_uncontended_p99": s.get("p99") / al["p99"] if al else np.nan,
             "fairshare_model_ms": N * al["median"] if al else np.nan, "delay_vs_fairshare_model_ms": s.get("median") - N * al["median"] if al else np.nan, "ratio_vs_fairshare_model": s.get("median") / (N * al["median"]) if al else np.nan,
             "fairshare_measured_median_ms": paced["median"] if (paced and not A.get("pace_gbps")) else np.nan, "delay_vs_fairshare_measured_ms": s.get("median") - paced["median"] if (paced and not A.get("pace_gbps")) else np.nan,
             "ratio_vs_fairshare_measured": s.get("median") / paced["median"] if (paced and not A.get("pace_gbps")) else np.nan, "p99_delay_vs_fairshare_measured_ms": s.get("p99") - paced["median"] if (paced and not A.get("pace_gbps")) else np.nan,
             "B_gbps": b_gbps, "B_rows": b_rows, "transports": ";".join(meta.get("nccl_transports_seen", [])), **nic}
        rows.append(r)
        for _, t in d.iterrows():
            trials.append({"block": block, "run": run, "i": int(t["i"]), "host_ms": t["host_ms"], "late_ms": t["late_ms"], "t_issue": t["t_issue"]})
S = pd.DataFrame(rows); S.to_csv(f"{PROC}/xnode_summary.csv", index=False)
pd.DataFrame(trials).to_csv(f"{PROC}/xnode_trials.csv", index=False)
print(f"{len(S)} runs summarised -> {PROC}/xnode_summary.csv")
if len(S):
    cols = ["block", "run", "transport", "A_size", "N_tenants", "n", "median_ms", "p99_ms", "alone_median_ms", "slowdown_vs_uncontended_med", "slowdown_vs_uncontended_p99", "fairshare_measured_median_ms", "ratio_vs_fairshare_measured", "ratio_vs_fairshare_model", "B_gbps", "transports"]
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.float_format", "{:.3g}".format):
        print(S[cols].to_string(index=False))
    # figure: per block, median and p99 slowdown vs uncontended and ratio vs measured fair share
    SS = S[(S["A_pace_gbps"] == 0) & (S["N_tenants"] > 1)].copy()
    if len(SS):
        fig, ax = plt.subplots(figsize=(max(8, 0.35 * len(SS)), 5.5))
        x = np.arange(len(SS)); w = 0.27
        ax.bar(x - w, SS["slowdown_vs_uncontended_med"], w, label="median / uncontended (config A)")
        ax.bar(x, SS["slowdown_vs_uncontended_p99"], w, label="p99 / uncontended p99")
        ax.bar(x + w, SS["ratio_vs_fairshare_measured"].fillna(SS["ratio_vs_fairshare_model"]), w, label="median / fair share (measured paced run; model N x alone where none)")
        ax.axhline(1, color="k", lw=0.8); ax.axhline(2, color="grey", lw=0.6, ls="--")
        ax.set_xticks(x); ax.set_xticklabels([f"{b.replace('xnode_', '')}:{r}" for b, r in zip(SS["block"], SS["run"])], rotation=75, ha="right", fontsize=7)
        ax.set_ylabel("ratio"); ax.set_yscale("log"); ax.legend(fontsize=8); ax.set_title("Cross-node victim completion time: slowdown vs uncontended and vs fair share")
        fig.tight_layout(); fig.savefig(f"{PLOTS}/xnode_slowdown.png", dpi=150); fig.savefig(f"{PLOTS}/xnode_slowdown.pdf"); print(f"figure -> {PLOTS}/xnode_slowdown.png")
