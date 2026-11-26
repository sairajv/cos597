"""p3_bottleneck.py — Phase III F: does per-resource fairness compose along a path with two shared bottlenecks (block b15, three nodes)?

Victim A: N0 GPU0 -> N2 GPU0 (256 MB random arrivals).  B2 shares A's SENDING HCA (N0 GPU1 -> N2), B1 shares only the RECEIVER's ingress
(N1 -> N2).  For every run: A's completion (median / p95), its ratio to the in-block references (alone, paced 1/2, 1/3, 1/4 of C), the
neighbours' delivered throughput, and A's measured share of the wire (bytes / completion / C) against two entitlement models:
  path max-min (equal weights per FLOW on every link, demands propagated link by link: a flow limited upstream demands less downstream);
  per-link composition as measured in Phase II: the sending HCA shares per queue pair (A at w/(w + k2) of N0's egress against a k2-QP B2),
  the receiver's ingress shares per SOURCE NODE (N0's aggregate vs N1), so A gets (its fraction of N0's egress) x (N0's share of N2's ingress).
Both are stated per run in `pred_pathmaxmin` and `pred_perlink` (fractions of C); a paced neighbour has demand = its pace.
Outputs: processed_results/p3_b15_runs.csv, p3_b15_summary.md; figure fig_p3_9_bottlenecks.png.
"""
import os, sys, glob, json, re, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, clean_arrivals, q
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
W = float(os.environ.get("DNF_P3_W", "1.3"))
BLOCK = os.environ.get("DNF_P3_BLOCK", "xnode_b15"); d = f"{RAW}/{BLOCK}"
cal = sorted(glob.glob(f"{RAW}/xnode_calib/calib_1GB_cont_gdr_job*_A.csv"))
C = None
if cal:
    c = pd.read_csv(cal[-1]); c = c[c["i"] > 0]; C = c["bytes"].sum() / (c["t_done"].max() - c["t_issue"].min())

def qps(t): return int((t.get("env") or {}).get("NCCL_IB_QPS_PER_CONNECTION", 1))
def demand(t, C):
    """neighbour demand as a fraction of C: pace if paced, duty-weighted line rate if bursty (and 1 inside a window), else saturating"""
    if t.get("pace_gbps"): return t["pace_gbps"] * 1e9 / C, t["pace_gbps"] * 1e9 / C
    if t.get("pattern") == "burst": on = t["burst_s"] / (t["burst_s"] + t["idle_s"]); return on, 1.0   # (average, inside a window)
    return 1.0, 1.0

def maxmin(demands, weights):
    """weighted max-min allocation of one unit of capacity among flows with the given demands (fractions) and weights"""
    alloc = {k: 0.0 for k in demands}; rem = 1.0; active = set(demands)
    while active and rem > 1e-12:
        tot_w = sum(weights[k] for k in active); grew = False
        for k in list(active):
            share = rem * weights[k] / tot_w
            if demands[k] - alloc[k] <= share + 1e-12:
                rem -= demands[k] - alloc[k]; alloc[k] = demands[k]; active.discard(k); grew = True
        if grew: continue
        for k in active: alloc[k] += rem * weights[k] / tot_w
        rem = 0.0
    return alloc

def predict(cfg, C, inside_window):
    """A's predicted share of C under the two models; inside_window=True evaluates bursty neighbours as ON."""
    B1 = cfg.get("B1"); B2 = cfg.get("B2"); dA = 1.0
    d1 = (demand(B1, C)[1 if inside_window else 0]) if B1 else 0.0; d2 = (demand(B2, C)[1 if inside_window else 0]) if B2 else 0.0
    # path max-min, per flow, equal weights: link 1 (N0 egress): A, B2 ; link 2 (N2 ingress): A (demand limited by link 1), B1, B2 (limited by link 1)
    a1 = maxmin({"A": dA, **({"B2": d2} if B2 else {})}, {"A": 1, "B2": 1})
    a2 = maxmin({"A": a1["A"], **({"B1": d1} if B1 else {}), **({"B2": a1.get("B2", 0)} if B2 else {})}, {"A": 1, "B1": 1, "B2": 1})
    pm = a2["A"]
    # per-link composition (Phase II reading, refined 2026-11-26 after b15): the receiver's ingress is shared per SOURCE NODE (N0's aggregate
    # vs N1's), and INSIDE N0's allotment the sending HCA shares per queue pair with max-min over demands (a paced B2 keeps its pace).
    n0_demand = min(1.0, dA + d2)
    ing = maxmin({"N0": n0_demand, **({"N1": d1} if B1 else {})}, {"N0": 1, "N1": 1})
    cap0 = ing["N0"]
    if cap0 <= 0: return pm, 0.0
    e = maxmin({"A": dA / cap0, **({"B2": d2 / cap0} if B2 else {})}, {"A": W, "B2": qps(B2) if B2 else 1})   # max-min over N0's allotment
    pl = e["A"] * cap0
    return pm, pl

def flows_of(cfg):
    """all flows of a run as {name: (src_node, dst_node, qps, weight, demand_avg, demand_on)}; A is 1 QP with the fitted lane weight W"""
    out = {}
    for k, t in cfg.items():
        if not isinstance(t, dict) or not (k == "A" or re.match(r"^B\d*$", k)): continue
        src = int(t.get("src_node", 0)); dst = int(t.get("dst_node", 2 if k != "A" or "dst_node" in t else 1))
        if k == "A": dav, don = 1.0, 1.0
        else: dav, don = demand(t, C)
        out[k] = (src, dst, qps(t) if k != "A" else 1, (W if k == "A" else qps(t)), dav, don, int(t.get("dst_gpu", 0)))
    return out

def predict_graph(cfg, inside_window, weighted=True, per_source=True, iters=60, group="src_node"):
    """Bottleneck-structure predictor for any topology: links = each node's egress and each node's ingress.  Iterate to a fixed point:
    rate_f = min(demand_f, egress share, ingress share).  weighted & per_source (per-link composition, Phase II reading): the egress
    shares per queue pair (weights: A's fitted lane weight W, k for a k-QP flow) and the ingress shares per SOURCE NODE (equal), a node's
    allotment split per QP among its flows into that destination.  Not weighted, not per_source: equal-weight per-flow path max-min."""
    F = flows_of(cfg); i_d = 5 if inside_window else 4
    rate = {f: F[f][i_d] for f in F}
    for _ in range(iters):
        new = {}
        # egress of every source node
        eg = {}
        for s in set(v[0] for v in F.values()):
            fl = [f for f in F if F[f][0] == s]
            eg.update(maxmin({f: min(F[f][i_d], rate[f] if rate[f] < F[f][i_d] else F[f][i_d]) for f in fl}, {f: (F[f][3] if weighted else 1.0) for f in fl}))
        ing = {}
        def grouped(fl, dem, key):
            """one ingress arbiter: equal shares per group (key), a group's allotment split per QP among its flows"""
            out = {}; groups = {}
            for f in fl: groups.setdefault(key(f), []).append(f)
            g_alloc = maxmin({g: min(1.0, sum(dem[f] for f in fs)) for g, fs in groups.items()}, {g: 1.0 for g in groups})
            for g, fs in groups.items():
                cap = g_alloc[g]
                if cap <= 0: out.update({f: 0.0 for f in fs}); continue
                a = maxmin({f: dem[f] / cap for f in fs}, {f: (F[f][3] if weighted else 1.0) for f in fs}); out.update({f: a[f] * cap for f in fs})
            return out
        for dnode in set(v[1] for v in F.values()):
            fl = [f for f in F if F[f][1] == dnode]
            dem = {f: min(F[f][i_d], eg[f], rate[f] if rate[f] < F[f][i_d] else F[f][i_d]) for f in fl}
            if per_source:
                ing.update(grouped(fl, dem, (lambda f: F[f][0]) if group == "src_node" else (lambda f: F[f][6])))   # ingress grouping key: source node (b15/b17) or destination GPU (b18b)
            else:
                ing.update(maxmin(dem, {f: 1.0 for f in fl}))
        for f in F: new[f] = min(F[f][i_d], eg[f], ing[f])
        if max(abs(new[f] - rate[f]) for f in F) < 1e-9: rate = new; break
        rate = new
    return rate

def predict_timeslice(cfg, inside_window):
    """Receiver processes that share a destination GPU are time-sliced by the GPU (compute mode Default; harness block b10: two processes
    on one GPU each capped at ~C/2), so at any instant only one flow per destination GPU is receiving.  Average the per-source-node
    allocation (predict_graph, group src_node) over the equal-time choice of the active process on every shared GPU; a flow's rate is 0
    while its process is descheduled.  A (the victim) is always active: the question is A's share while it transfers."""
    import itertools
    F = flows_of(cfg); gpus = {}
    for f, v in F.items():
        if f != "A": gpus.setdefault((v[1], v[6]), []).append(f)
    choices = [fs for fs in gpus.values()]
    tot = {f: 0.0 for f in F}; n = 0
    for pick in itertools.product(*choices) if choices else [()]:
        active = set(pick) | {"A"}
        sub = {k: v for k, v in cfg.items() if not (isinstance(v, dict) and re.match(r"^B\d*$", k)) or k in active}
        r = predict_graph(sub, inside_window); n += 1
        for f in F: tot[f] += r.get(f, 0.0)
    return {f: tot[f] / max(1, n) for f in F}

rows = []; refs = {}
metas = sorted(glob.glob(f"{d}/*_meta.A.json")) if os.path.isdir(d) else []
for m in metas:
    run = os.path.basename(m)[:-len("_meta.A.json")]; meta = json.load(open(m)); cfg = meta["config"]; A = cfg.get("A")
    df = pd.read_csv(f"{d}/{run}_A.csv"); dcl, nd = clean_arrivals(df)
    med = dcl["host_ms"].median()
    if not any(re.match(r"^B\d*$", k) for k in cfg):
        key = "alone" if not A.get("pace_gbps") else f"paced_{A['pace_gbps'] * 1e9 / C:.2f}"; refs[key] = med
for m in metas:
    run = os.path.basename(m)[:-len("_meta.A.json")]; meta = json.load(open(m)); cfg = meta["config"]; A = cfg.get("A")
    df = pd.read_csv(f"{d}/{run}_A.csv"); dcl, nd = clean_arrivals(df)
    row = dict(run=run, label=meta.get("label", ""), n=len(dcl), wire_gbps=C / 1e9, fct_med=dcl["host_ms"].median(), fct_p95=q(dcl["host_ms"], 95), fct_max=dcl["host_ms"].max(),
               share_med=float(dcl["bytes"].median()) / (dcl["host_ms"].median() / 1e3) / C, share_p95=float(dcl["bytes"].median()) / (q(dcl["host_ms"], 95) / 1e3) / C)
    for k, v in refs.items(): row[f"ratio_to_{k}"] = row["fct_med"] / v
    Bs = sorted(k for k in cfg if re.match(r"^B\d*$", k))
    bursty = any((cfg.get(b) or {}).get("pattern") == "burst" for b in Bs)
    if all(cfg[b].get("dst_node", 2) == 2 for b in Bs) and set(Bs) <= {"B1", "B2"}:
        pm, pl = predict(cfg, C, inside_window=False); row.update(pred_pathmaxmin=pm, pred_perlink=pl)
        _W = W; globals()["W"] = 1.0; row["pred_perlink_w1"] = predict(cfg, C, inside_window=False)[1]; globals()["W"] = _W
        if bursty:
            pm_on, pl_on = predict(cfg, C, inside_window=True); row.update(pred_pathmaxmin_on=pm_on, pred_perlink_on=pl_on)
    # general bottleneck-graph predictor (any number of sources / destinations); equals the two closed forms above on b15 / b17
    g_pl = predict_graph(cfg, False); g_pm = predict_graph(cfg, False, weighted=False, per_source=False)
    g_ts = predict_timeslice(cfg, False)
    row.update(pred_graph_perlink=g_pl["A"], pred_graph_pathmaxmin=g_pm["A"], pred_timeslice=g_ts["A"])
    for b in Bs: row[f"pred_ts_{b}"] = g_ts[b]
    if "pred_pathmaxmin" not in row: row.update(pred_pathmaxmin=g_pm["A"], pred_perlink=g_pl["A"])
    for b in Bs: row[f"pred_graph_{b}"] = g_pl[b]
    for b in Bs:
        f = f"{d}/{run}_{b}.csv"
        if os.path.exists(f):
            bb = pd.read_csv(f); bb = bb[bb["i"] > 0]
            if len(bb): row[f"{b}_gbps"] = bb["bytes"].sum() / (bb["t_done"].max() - bb["t_issue"].min()) / 1e9; row[f"{b}_qps"] = qps(cfg[b]); row[f"{b}_pace"] = cfg[b].get("pace_gbps", 0.0)
    # NIC bytes: N0 xmit (A + B2), N2 rcv (all)
    for role, col in (("N0", "xmit_bytes"), ("N2", "rcv_bytes"), ("N1", "xmit_bytes"), ("N3", "xmit_bytes")):
        nf = f"{d}/{run}_nic.{role}.csv"
        if os.path.exists(nf) and os.path.getsize(nf) > 100:
            s = pd.read_csv(nf); s = s[s["dev"].str.startswith("mlx5_0")].sort_values("t"); w0, w1 = dcl["t_issue"].min(), dcl["t_done"].max(); s = s[(s["t"] >= w0) & (s["t"] <= w1)]
            if len(s) > 2: row[f"nic_{role}_gbps"] = (s[col].iloc[-1] - s[col].iloc[0]) / (s["t"].iloc[-1] - s["t"].iloc[0]) / 1e9
    rows.append(row)
R = pd.DataFrame(rows)
if not len(R): print("no b15 runs under", d); sys.exit(0)
R["base"] = R["run"].str.replace(r"_r\d+$", "", regex=True); R["rep"] = R["run"].str.extract(r"_r(\d+)$")[0].astype(float)
R.to_csv(f"{PROC}/{BLOCK.replace('xnode_', 'p3_')}_runs.csv", index=False)
md = [f"# Phase III F/H — shared bottlenecks (block {BLOCK}; C = {C/1e9:.2f} GB/s; w = {W})\n", f"References (A alone / paced): {json.dumps({k: round(v, 1) for k, v in refs.items()})} ms.  share = A's median rate / C.  pred_pathmaxmin: equal-weight per-flow max-min propagated along the path; pred_perlink: per-QP at the sending HCA x per-source-node at the receiver (Phase II reading).\n"]
cols = ["run", "n", "fct_med", "fct_p95", "share_med", "share_p95", "pred_pathmaxmin", "pred_perlink", "pred_perlink_w1", "pred_graph_perlink", "pred_graph_pathmaxmin", "pred_timeslice", "pred_pathmaxmin_on", "pred_perlink_on", "B1_gbps", "B1_qps", "B1_pace", "B2_gbps", "B2_qps", "B2_pace", "B3_gbps", "B3_qps", "B3_pace", "pred_graph_B1", "pred_graph_B2", "pred_graph_B3", "pred_ts_B1", "pred_ts_B2", "pred_ts_B3", "nic_N0_gbps", "nic_N2_gbps"] + [c for c in R.columns if c.startswith("ratio_to_")]
md.append(R[[c for c in cols if c in R]].to_string(index=False, float_format=lambda x: f"{x:.2f}")); md.append("")
if R["rep"].notna().any() and R["rep"].max() > 0:
    A2 = R.groupby("base").agg(n_runs=("run", "size"), share_mean=("share_med", "mean"), share_min=("share_med", "min"), share_max=("share_med", "max"), share_p95_mean=("share_p95", "mean"), pred_pathmaxmin=("pred_pathmaxmin", "first"), pred_perlink=("pred_perlink", "first"), pred_perlink_w1=("pred_perlink_w1", "first")).reset_index()
    md.append("## repetitions pooled (mean / min / max of the per-run median share)\n"); md.append(A2.to_string(index=False, float_format=lambda x: f"{x:.3f}")); md.append("")
open(f"{PROC}/{BLOCK.replace('xnode_', 'p3_')}_summary.md", "w").write("\n".join(md)); print("\n".join(md))
fig, ax = plt.subplots(figsize=(11, 4.2)); S = R[R["run"].str.contains("_B")]; x = np.arange(len(S)); w = 0.27
ax.bar(x - w, S["share_med"], w, label="measured: A's median share of C"); ax.bar(x, S["pred_pathmaxmin"], w, label="path max-min (equal weights per flow)"); ax.bar(x + w, S["pred_perlink"], w, label="per-link composition (per-QP egress x per-source ingress)")
ax.set_xticks(x); ax.set_xticklabels([r.replace("_r0", "").replace("A_", "") for r in S["run"]], rotation=30, ha="right", fontsize=7); ax.set_ylabel("A's share of the wire"); ax.legend(); ax.set_title("Three nodes: shared sender (B2 on N0), shared receiver (B1 from N1), both; 256 MB victim N0 -> N2")
fig.suptitle(f"Della HDR100 GPUDirect, C = {C/1e9:.1f} GB/s, 43 transfers per run, one run per condition", fontsize=7.5); fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_9_bottlenecks.png" if BLOCK == "xnode_b15" else f"{PLOTS}/fig_p3_12_{BLOCK}.png"); plt.close(fig)
print("->", PROC, PLOTS)
