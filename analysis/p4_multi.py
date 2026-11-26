"""p4_multi.py — Phase IV analysis: the frozen chunk schedules against independent inference jobs (results/della_p4/raw_results/p4_multi_rep<k>).

Per repetition and schedule S in {u2048, u1024, g8192}: pairs every condition with the schedule's own isolated reference in the same job
(nat1_S against ref_half_S; nat3_S, ali3_S and the noise-floor repeat against ref_quarter_S) by (tenant, request idx, token idx) through
analysis/p2_fairness.py (tags p4_rep<k>_<S>_{h,q}), then adds: A's absolute TTFT p50 / p95 and completed output tokens per second over the
window (first send -> last token, i.e. including drain), request failures, competitor TTFT / throughput, prefill forward, KV transfer
duration, decode-side wait, and the MEASURED OVERLAP from the KV logs on the sender node (same clock for all stacks): the fraction of A's
transfer time during which at least one competitor transfer is active, and the fraction of A's KV-ready events (transfer starts) that fall
inside a competitor transfer.  Model C's prospective prediction (p4_pred.csv, w = 1) is joined by (condition type, schedule).
Outputs: processed_results/p4_multi_conditions.csv, p4_multi_summary.md (one comparison table), figures/della_p4/fig_p4_1_lateness_vs_overlap.png.
"""
import os, sys, glob, json, re, subprocess, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS
from p2_common import read_kvlog
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
PY = sys.executable; HERE = os.path.dirname(os.path.abspath(__file__))
SCHEDS = ("u2048", "u1024", "g8192"); DELTAS = (25, 50, 100)

def run_fairness(D, tag, base, conds_re):
    env = dict(os.environ, DNF_P2_PLAN=os.path.basename(D), DNF_P2_DIR=D, DNF_P2_TAG=tag, DNF_P2_BASE=base, DNF_P2_CONDS=conds_re, DNF_P2_BOOT=os.environ.get("DNF_P2_BOOT", "300"))
    if os.path.exists(f"{PROC}/{tag}_requests.csv") and os.environ.get("DNF_P4_REUSE", "1") == "1": return
    r = subprocess.run([PY, f"{HERE}/p2_fairness.py"], env=env, capture_output=True, text=True)
    if r.returncode != 0: print(f"[p2_fairness {tag}] rc={r.returncode}\n{r.stderr[-800:]}")

def xfer_intervals(paths):
    """(t0, t1) wall intervals of every KV transfer (unpaced 'xfer' records, paced 'sub' records) in the given KV-log slices"""
    k = read_kvlog(paths)
    if k is None or not len(k): return []
    iv = []
    for kind, d in zip(k["kind"], k["d"]):
        if kind in ("xfer", "sub") and d.get("t_submit") and d.get("t_done") and d.get("bytes", 0) >= 1 << 20: iv.append((float(d["t_submit"]), float(d["t_done"])))
    return sorted(iv)

def union(iv):
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]: out[-1] = (out[-1][0], max(out[-1][1], b))
        else: out.append((a, b))
    return out

def overlap(D, cond, ncomp):
    A = xfer_intervals(glob.glob(f"{D}/{cond}_della-*.kvlog.csv")); comp = []
    for k in range(1, ncomp + 1): comp += xfer_intervals(glob.glob(f"{D}/{cond}_B{k}_della-*.kvlog.csv"))
    U = union(comp); tot = sum(b - a for a, b in A); ov = 0.0; hits = 0
    for a, b in A:
        o = sum(max(0.0, min(b, y) - max(a, x)) for x, y in U); ov += o
        hits += any(x <= a <= y for x, y in U)
    busy = sum(b - a for a, b in U); span = (max(b for a, b in A) - min(a for a, b in A)) if A else np.nan
    return dict(n_A_xfers=len(A), A_xfer_time_s=tot, overlap_frac_time=ov / tot if tot > 0 else np.nan, overlap_frac_events=hits / len(A) if A else np.nan, comp_busy_frac=busy / span if span and span > 0 else np.nan, n_comp_xfers=len(comp))

def per_request_overlap(D, cond, ncomp, wire):
    """per A request: fraction of its KV transfer window [kv_t_start, kv_t_end] (sender node monotonic clock, from the KV log) that overlaps the
    union of competitor transfers; joins on (tenant, idx) with the paired table"""
    from p2_common import load_condition
    df = load_condition(cond, D, wire)
    if df is None or "kv_t_start" not in df: return None   # kv_t_start / kv_t_end: the KV log's monotonic clock, the same basis as the competitors' transfer records (same node)
    comp = []
    for k in range(1, ncomp + 1): comp += xfer_intervals(glob.glob(f"{D}/{cond}_B{k}_della-*.kvlog.csv"))
    U = union(comp); rows = []
    for _, r in df.iterrows():
        a, b = r.get("kv_t_start"), r.get("kv_t_end")
        if not (isinstance(a, float) and isinstance(b, float)) or np.isnan(a) or np.isnan(b) or b <= a: continue
        o = sum(max(0.0, min(b, y) - max(a, x)) for x, y in U)
        rows.append(dict(tenant=r["tenant"], idx=int(r["idx"]), ov_frac=o / (b - a), kv_window_ms=(b - a) * 1e3, n_comp_active_start=sum(1 for x, y in comp if x <= a <= y)))
    return pd.DataFrame(rows)

def client_metrics(f):
    if not os.path.exists(f): return {}
    c = pd.read_csv(f); ok = c[c["http_status"] == 200]
    t_end = (ok["t_send"] + ok["e2e_ms"] / 1e3)
    return dict(n=len(c), n_fail=int((c["http_status"] != 200).sum()), ttft_p50=ok["ttft_ms"].median(), ttft_p95=ok["ttft_ms"].quantile(.95), ttft_mean=ok["ttft_ms"].mean(),
                tokens=int(ok["n_tokens"].sum()), window_s=float(t_end.max() - c["t_send"].min()) if len(ok) else np.nan, tok_per_s=float(ok["n_tokens"].sum() / (t_end.max() - c["t_send"].min())) if len(ok) else np.nan,
                e2e_p50=ok["e2e_ms"].median(), late_send_p95=c["late_ms"].quantile(.95))

PER_REQ = []
def main():
    reps = sorted(glob.glob(f"{RAW}/p4_multi_rep*")); rows = []
    pred = pd.read_csv(f"{PROC}/p4_pred.csv") if os.path.exists(f"{PROC}/p4_pred.csv") else None
    for D in reps:
        rep = int(re.search(r"rep(\d+)", D).group(1)); wire = json.load(open(f"{D}/wire.json")) if os.path.exists(f"{D}/wire.json") else {}
        if not all(os.path.exists(f"{D}/{c}_{S}.csv") for S in SCHEDS for c in ("ref_half", "ref_quarter", "nat1", "nat3", "ali3")):
            print(f"[skip] {os.path.basename(D)}: incomplete (job still running?)"); continue
        conds = sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{D}/*.csv") if re.search(r"/(ref_|nat|ali)[^/]*\.csv$", p) and "_B" not in os.path.basename(p) and not p.endswith(".tokens.csv"))
        for S in SCHEDS:
            if f"ref_quarter_{S}" in conds: run_fairness(D, f"p4_rep{rep}_{S}_q", f"ref_quarter_{S}", f"^(nat3_{S}|ali3_{S}|ref_quarter_{S}_rep|ref_quarter_{S})$")
            if f"ref_half_{S}" in conds: run_fairness(D, f"p4_rep{rep}_{S}_h", f"ref_half_{S}", f"^(nat1_{S}|ref_half_{S})$")
            for tag in (f"p4_rep{rep}_{S}_q", f"p4_rep{rep}_{S}_h"):
                fv, fr = f"{PROC}/{tag}_violations.csv", f"{PROC}/{tag}_requests.csv"
                if not os.path.exists(fv): continue
                V = pd.read_csv(fv); Rq = pd.read_csv(fr); T = pd.read_csv(f"{PROC}/{tag}_tokens.csv")
                for cond in sorted(set(V["cond"])):
                    if cond.startswith("ref_") and not cond.endswith("_rep"): continue
                    ctype = "noise" if cond.endswith("_rep") else cond.split("_")[0]; ncomp = 0 if ctype == "noise" else (1 if ctype == "nat1" else 3)
                    row = dict(rep=rep, schedule=S, cond=cond, ctype=ctype, ncomp=ncomp, share=("C/2" if ncomp == 1 else "C/4"), wire_gbps=wire.get("wire_gbps", np.nan), base=("ref_half_" if ncomp == 1 else "ref_quarter_") + S)
                    for dl in DELTAS:
                        g = V[(V["cond"] == cond) & (V["bucket"] == "all") & (V["delta_ms"] == dl)]
                        if len(g): row[f"tok_gt{dl}_pct"] = 100 * g["tok_viol_frac"].iloc[0]
                    Tc = T[T["cond"] == cond]
                    if len(Tc):   # request-clustered bootstrap of the 50 ms token fraction
                        idxs = Tc["idx"].unique(); rng = np.random.default_rng(0); groups = {i: (Tc[Tc["idx"] == i]["delta_ms"] > 50).values for i in idxs}
                        bs = [np.concatenate([groups[i] for i in rng.choice(idxs, len(idxs))]).mean() for _ in range(300)]
                        row["tok_gt50_ci_lo"], row["tok_gt50_ci_hi"] = 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5)
                    g = Rq[Rq["cond"] == cond]
                    for bk in (512, 2048, 8192):
                        gg = g[g["bucket"] == bk]
                        if len(gg): row[f"excess_{bk}_med"] = gg["delta_first_ms"].median(); row[f"excess_{bk}_p90"] = gg["delta_first_ms"].quantile(.9)
                    row.update(excess_all_p90=g["delta_first_ms"].quantile(.9), forward_med=g["forward_ms"].median(), forward_8k_med=g[g["bucket"] == 8192]["forward_ms"].median(), kv_stage_8k_med=g[g["bucket"] == 8192]["kv_stage_ms"].median(),
                               kv_stage_8k_base=g[g["bucket"] == 8192]["kv_stage_base_ms"].median(), kv_rate_8k_med=g[g["bucket"] == 8192]["kv_rate_gbps"].median(),
                               decode_wait_med=(g["ttft_ms"] - g["wait_sched_ms"] - g["forward_ms"] - g["kv_stage_ms"]).median(), n_paired=len(g))
                    for bk in (512, 2048, 8192):   # user-visible absolute TTFT per prompt class (the pooled p50/p95 mixes classes)
                        gg = g[g["bucket"] == bk]
                        if len(gg): row[f"ttft_{bk}_p50"] = gg["ttft_ms"].median(); row[f"ttft_{bk}_p95"] = gg["ttft_ms"].quantile(.95); row[f"ttft_{bk}_ref_p50"] = gg["ttft_base_ms"].median(); row[f"ttft_{bk}_ref_p95"] = gg["ttft_base_ms"].quantile(.95)
                    row.update({f"A_{k}": v for k, v in client_metrics(f"{D}/{cond}.csv").items()}); row.update({f"ref_{k}": v for k, v in client_metrics(f"{D}/{row['base']}.csv").items() if k in ("ttft_p50", "ttft_p95", "tok_per_s")})
                    for k in range(1, ncomp + 1): row.update({f"B{k}_{m}": v for m, v in client_metrics(f"{D}/{cond}_B{k}.csv").items() if m in ("n", "n_fail", "ttft_p50", "ttft_p95", "tok_per_s")})
                    if ncomp:
                        row.update(overlap(D, cond, ncomp))
                        po = per_request_overlap(D, cond, ncomp, wire)
                        if po is not None and len(po):
                            j = g.merge(po, on=["tenant", "idx"], how="inner"); j["rep"] = rep; j["schedule"] = S; j["ctype"] = ctype; j["cond"] = cond
                            PER_REQ.append(j[["rep", "schedule", "ctype", "cond", "idx", "bucket", "ov_frac", "n_comp_active_start", "kv_window_ms", "delta_first_ms", "ttft_ms", "ttft_base_ms", "kv_stage_ms", "kv_rate_gbps"]])
                    if pred is not None and ncomp:
                        sname = {"u2048": "uniform-2048", "u1024": "uniform-1024", "g8192": "geo-8192-tail1024"}[S]
                        pr = pred[(pred["w"] == 1.0) & (pred["comps"] == ctype) & (pred["schedule"] == sname)]
                        if len(pr): row.update(pred_excess_8k=pr["excess_8k_med"].iloc[0], pred_req_gt50_pct=100 * pr["frac_req_gt50"].iloc[0], pred_ttft_p50=pr["ttft_p50_shared"].iloc[0], pred_ttft_p95=pr["ttft_p95_shared"].iloc[0], pred_overlap=pr["overlap_mean"].iloc[0])
                    rows.append(row)
    R = pd.DataFrame(rows)
    if not len(R): print("no Phase IV data yet"); return
    R.to_csv(f"{PROC}/p4_multi_conditions.csv", index=False)
    # the comparison table: per (ctype, schedule) over repetitions
    key = ["ctype", "schedule"]
    agg = R[R["ctype"] != "noise"].groupby(key).agg(reps=("rep", "size"), tok_gt50=("tok_gt50_pct", "mean"), tok_gt50_min=("tok_gt50_pct", "min"), tok_gt50_max=("tok_gt50_pct", "max"), pred_gt50=("pred_req_gt50_pct", "first"),
        exc8k=("excess_8192_med", "mean"), exc8k_min=("excess_8192_med", "min"), exc8k_max=("excess_8192_med", "max"), pred_exc8k=("pred_excess_8k", "first"),
        ttft_p50=("A_ttft_p50", "mean"), ttft_p95=("A_ttft_p95", "mean"), ttft_p95_min=("A_ttft_p95", "min"), ttft_p95_max=("A_ttft_p95", "max"), ref_p50=("ref_ttft_p50", "mean"), ref_p95=("ref_ttft_p95", "mean"), pred_p50=("pred_ttft_p50", "first"), pred_p95=("pred_ttft_p95", "first"),
        t512_p50=("ttft_512_p50", "mean"), t2k_p50=("ttft_2048_p50", "mean"), t8k_p50=("ttft_8192_p50", "mean"), t8k_p95=("ttft_8192_p95", "mean"), t8k_ref_p50=("ttft_8192_ref_p50", "mean"),
        tok_s=("A_tok_per_s", "mean"), ref_tok_s=("ref_tok_per_s", "mean"), fails=("A_n_fail", "sum"), fwd_8k=("forward_8k_med", "mean"), kv8k=("kv_stage_8k_med", "mean"), dec_wait=("decode_wait_med", "mean"),
        ov_time=("overlap_frac_time", "mean"), ov_events=("overlap_frac_events", "mean"), pred_ov=("pred_overlap", "first"), comp_busy=("comp_busy_frac", "mean"), B1_ttft=("B1_ttft_p50", "mean"), B1_tok_s=("B1_tok_per_s", "mean")).reset_index()
    noise = R[R["ctype"] == "noise"]
    md = [f"# Phase IV — chunk schedules against independent inference jobs ({len(reps)} repetition(s); results/della_p4)\n",
          "Per condition type and schedule, mean over repetitions (min–max): tokens of A beyond its paired isolated reference + 50 ms (%), 8 k first-token excess (ms), A's absolute TTFT p50 / p95 (ms; ref = the paced isolated reference, pred = Model C), completed output tokens/s (window incl. drain), request failures, prefill forward and KV stage of 8 k requests, decode-side wait, measured overlap (fraction of A's transfer time with a competitor transfer active; events = fraction of A's transfer starts inside a competitor transfer; pred = the model's), competitor busy fraction, competitor B1's TTFT p50 and tokens/s.\n",
          agg.to_string(index=False, float_format=lambda x: f"{x:.1f}" if abs(x) >= 10 else f"{x:.2f}"), ""]
    if len(noise): md += ["## noise floor (reference repeated against itself)\n", noise[["rep", "schedule", "tok_gt25_pct", "tok_gt50_pct", "excess_8192_med", "excess_all_p90", "A_ttft_p50", "A_ttft_p95"]].to_string(index=False, float_format=lambda x: f"{x:.2f}"), ""]
    md += ["## per run\n", R[["rep", "cond", "tok_gt50_pct", "tok_gt50_ci_lo", "tok_gt50_ci_hi", "excess_8192_med", "excess_2048_med", "excess_512_med", "A_ttft_p50", "A_ttft_p95", "A_tok_per_s", "A_n_fail", "overlap_frac_time", "overlap_frac_events", "comp_busy_frac", "pred_excess_8k", "pred_req_gt50_pct", "pred_overlap"]].to_string(index=False, float_format=lambda x: f"{x:.2f}"), ""]
    open(f"{PROC}/p4_multi_summary.md", "w").write("\n".join(md)); print("\n".join(md))
    S = R[R["ctype"] != "noise"].dropna(subset=["overlap_frac_time"])
    if len(S):
        fig, ax = plt.subplots(1, 2, figsize=(10, 4)); col = {"u2048": "C0", "u1024": "C1", "g8192": "C3"}; mk = {"nat1": "o", "nat3": "s", "ali3": "^"}
        for _, r in S.iterrows():
            ax[0].scatter(100 * r["overlap_frac_time"], r["tok_gt50_pct"], color=col[r["schedule"]], marker=mk[r["ctype"]], s=45, zorder=3)
            ax[1].scatter(100 * r["overlap_frac_time"], r["excess_8192_med"], color=col[r["schedule"]], marker=mk[r["ctype"]], s=45, zorder=3)
        ax[0].set_xlabel("measured overlap: % of A's transfer time with a competitor transfer active"); ax[0].set_ylabel("A's tokens > 50 ms behind the paired reference (%)")
        ax[1].set_xlabel("measured overlap (%)"); ax[1].set_ylabel("A's 8 k first-token excess over the reference (ms, median)"); ax[1].axhline(0, color="k", lw=.5)
        from matplotlib.lines import Line2D
        h = [Line2D([], [], marker="o", ls="", color=c, label=s) for s, c in col.items()] + [Line2D([], [], marker=m, ls="", color="grey", label=t) for t, m in mk.items()]
        ax[0].legend(handles=h, ncol=2); ax[0].grid(alpha=.3); ax[1].grid(alpha=.3)
        fig.suptitle("Phase IV: token lateness vs measured transfer overlap (Della, Qwen3-8B, A vs 1 or 3 independent competitors; one point per run)", fontsize=8.5); fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p4_1_lateness_vs_overlap.png"); plt.close(fig)
    if PER_REQ:
        Q = pd.concat(PER_REQ); Q.to_csv(f"{PROC}/p4_multi_requests_overlap.csv", index=False)
        Q["ov_bin"] = pd.cut(Q["ov_frac"], [-0.01, 0.0, 0.25, 0.5, 0.75, 1.01], labels=["0", "0-25 %", "25-50 %", "50-75 %", "75-100 %"])
        B8 = Q[Q["bucket"] == 8192].groupby(["schedule", "ov_bin"], observed=True).agg(n=("idx", "size"), excess_med=("delta_first_ms", "median"), excess_p90=("delta_first_ms", lambda x: x.quantile(.9)), ttft_med=("ttft_ms", "median"), kv_rate=("kv_rate_gbps", "median")).reset_index()
        with open(f"{PROC}/p4_multi_summary.md", "a") as f: f.write("\n## 8 k requests by measured overlap of their own KV transfer (all contended runs pooled)\n\n" + B8.to_string(index=False, float_format=lambda x: f"{x:.1f}") + "\n")
        print(B8.to_string(index=False, float_format=lambda x: f"{x:.1f}"))
        fig, ax = plt.subplots(figsize=(7, 4.2)); col = {"u2048": "C0", "u1024": "C1", "g8192": "C3"}
        for S_, c in col.items():
            q = Q[(Q["schedule"] == S_) & (Q["bucket"] == 8192)]; ax.scatter(100 * q["ov_frac"], q["delta_first_ms"], s=12, alpha=.55, color=c, label=f"{S_} (8 k requests, n={len(q)})")
        ax.axhline(0, color="k", lw=.5); ax.axhline(50, color="grey", lw=.5, ls="--"); ax.set_xlabel("overlap of the request's own KV transfer with competitor transfers (%)"); ax.set_ylabel("first-token excess over the paired paced reference (ms)")
        ax.legend(); ax.grid(alpha=.3); ax.set_title("Phase IV: per-request lateness vs measured transfer overlap (A's 8 k requests, 1 or 3 independent competitors)")
        fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p4_2_request_overlap.png"); plt.close(fig)
    print("->", PROC, PLOTS)

if __name__ == "__main__":
    main()
