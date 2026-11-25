"""pd_fairness.py — per-token delta-fairness evaluation for the two-node SGLang experiments (Phase D3/D4).

Inputs (results/<site>/raw_results/pd_fair/<condition>.csv from serving/sglang/tenant_trace_client.py, and the
prefill/decode server logs of each condition with --enable-request-time-stats-logging):
  condition "alone"      : the well-behaved tenant A's trace alone                              (uncontended, config A)
  condition "<other>"    : the same trace of A while other tenants / competing transfers run   (multi-tenant, config C)
The isolated fair-share baseline (config B) is NOT a run: FairInference estimates T^ISO with a model, and the
transfer path has no rate limiter in SGLang.  Here it is constructed per request from the uncontended run as
  T^ISO_k = T^alone_k + (N - 1) x transfer_alone      for every token k (the KV transfer precedes the first token
  in SGLang P/D, so all tokens shift by the extra transfer time at a 1/N share), with N = 1 + number of competing
  tenants on the path.  GPU-side stages are left at their uncontended values (optimistic for the baseline:
  violations attributed to the GPU would appear smaller, not larger, with a true 1/N GPU share).  This is an
  analytical estimate; its limitation is stated in the report.  The transfer time per request comes from the
  decode server's ReqTimeStats line (transfer_duration) joined on rid.
For delta in DELTAS, the fraction of tokens with T^MT_k > T^ISO_k + delta is the violation rate (FairInference's
definition), reported per condition, per tenant, per prompt length, first token and later tokens separately.
Also reported: the plain slowdown of TTFT vs the uncontended run and the attribution of the TTFT increase to
transfer_duration / queue / forward from the server-side split.
Output: processed_results/pd_fair_requests.csv, pd_fair_violations.csv, pd_fair_summary.md; figures/pd_fair_*.png
"""
import os, re, json, glob, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, summ, q
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
DELTAS = [0, 25, 50, 100, 250, 500, 1000]
SUF = os.environ.get("DNF_PD_SUFFIX", "")   # e.g. "_nixl": reads raw_results/pd_fair_nixl, writes pd_fair_nixl_* outputs
D = f"{RAW}/pd_fair{SUF}"
RX = re.compile(r"ReqTimeStats\(rid=(?P<rid>[^,]+), bootstrap_room=(?P<room>[^,]+), input_len=(?P<inlen>\d+), cached_input_len=(?P<cached>\d+), output_len=(?P<outlen>\d+), attempts=(?P<att>\d+), type=(?P<type>\w+)\): (?P<rest>.*)$")

def parse_server_log(path):
    rows = []
    for line in open(path, errors="ignore"):
        m = RX.search(line)
        if not m: continue
        r = dict(rid=m["rid"], room=m["room"], input_len=int(m["inlen"]), cached=int(m["cached"]), type=m["type"])
        for k, v in re.findall(r"(\w+)=([0-9.]+)(?:ms| GB/s| MB)?", m["rest"]): r[k] = float(v)
        rows.append(r)
    return pd.DataFrame(rows)

FIN = re.compile(r"Finish: obj=GenerateReqInput\(rid='(?P<rid>[^']+)'.*?'forward_entry_time': (?P<fe>[0-9.]+).*?'prefill_finished_time': (?P<pf>[0-9.]+).*?'request_finished_ts': (?P<rf>[0-9.]+)")
def parse_prefill_finish(path):
    """prefill server 'Finish' lines: per rid, compute = prefill_finished - forward_entry, transfer = request_finished - prefill_finished
    (the prefill request finishes when the KV transfer has completed, prefill.py)."""
    rows = []
    for line in open(path, errors="ignore"):
        m = FIN.search(line)
        if m: rows.append(dict(rid=m["rid"], p_compute_ms=(float(m["pf"]) - float(m["fe"])) * 1e3, p_transfer_ms=(float(m["rf"]) - float(m["pf"])) * 1e3))
    return pd.DataFrame(rows)

def load_condition(cond):
    c = f"{D}/{cond}.csv"
    if not os.path.exists(c): return None
    df = pd.read_csv(c)
    if "http_status" not in df.columns or cond == "warm": return None   # background-flow CSVs (bg_*) and the warm-up are not conditions
    df["cond"] = cond
    df = df[df["http_status"] == 200].copy()
    df["tokens"] = df["token_times_ms_json"].apply(lambda s: json.loads(s) if isinstance(s, str) else [])
    # The router gives the prefill and the decode request different rids; bootstrap_room is shared.  Join: client rid ->
    # decode ReqTimeStats (room) -> prefill ReqTimeStats (prefill rid, compute, queue, prefix-cache state) -> prefill Finish.
    dl = f"{D}/{cond}_decode.log"; pl = f"{D}/{cond}_prefill.log"
    Sd = parse_server_log(dl) if os.path.exists(dl) else pd.DataFrame()
    if len(Sd):
        Sd = Sd.drop_duplicates("rid", keep="last").set_index("rid")
        for col in Sd.columns:
            if col in ("room", "type", "input_len", "cached"): continue
            df["d_" + col] = df["rid"].map(Sd[col])
        df["room"] = df["rid"].map(Sd["room"]); df["d_cached"] = df["rid"].map(Sd["cached"])
        Sp = parse_server_log(pl) if os.path.exists(pl) else pd.DataFrame()
        if len(Sp):
            Sp = Sp.drop_duplicates("room", keep="last").set_index("room")
            df["p_rid"] = df["room"].map(Sp["rid"]); df["p_cached"] = df["room"].map(Sp["cached"])
            df["prefix_cached"] = (df["p_cached"] + 1 >= df["prompt_tokens"]).astype(float)   # whole prompt served from the radix cache
            for col in Sp.columns:
                if col in ("rid", "type", "input_len", "cached"): continue
                df["p_" + col] = df["room"].map(Sp[col])
            F = parse_prefill_finish(pl)
            if len(F):
                F = F.drop_duplicates("rid", keep="last").set_index("rid")
                df["p_compute_ms"] = df["p_rid"].map(F["p_compute_ms"]); df["p_transfer_ms"] = df["p_rid"].map(F["p_transfer_ms"])
    return df

conds = sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{D}/*.csv") if not p.endswith(".tokens.csv"))
frames = {c: load_condition(c) for c in conds}
frames = {c: f for c, f in frames.items() if f is not None and len(f)}
BASE = os.environ.get("DNF_PD_BASELINE", "alone")   # uncontended condition used as T^alone (alone2 when the first run differs in cache state)
if BASE not in frames:
    print(f"no '{BASE}' condition found under", D); sys.exit(0)
alone = frames[BASE].set_index(["tenant", "idx"])
viol, req_rows, md = [], [], []
for cond, df in frames.items():
    # N = 1 + number of competing TENANTS on the path: the synthetic competitor (nic1/nic4, one tenant with 1 or 4 flows)
    # and tenant B each count once; alone/alone2 have N = 1.  Override with DNF_PD_N_JSON='{"cond": N, ...}'.
    NMAP = json.loads(os.environ.get("DNF_PD_N_JSON", "{}"))
    N = int(NMAP.get(cond, 1 if cond.startswith("alone") else 2))
    for _, r in df.iterrows():
        key = (r["tenant"], r["idx"])
        if key not in alone.index: continue
        a = alone.loc[key]
        ta = a["tokens"]; tm = r["tokens"]
        if not ta or not tm: continue
        transfer_alone = a.get("p_transfer_ms", np.nan)
        if pd.isna(transfer_alone): transfer_alone = a.get("d_transfer_duration", np.nan)   # fallback: decode-side window (includes prefill compute)
        extra = (N - 1) * transfer_alone if pd.notna(transfer_alone) else np.nan
        n = min(len(ta), len(tm))
        iso = np.array(ta[:n]) + (extra if pd.notna(extra) else 0.0)
        mt = np.array(tm[:n]); d = mt - iso
        req_rows.append({"cond": cond, "tenant": r["tenant"], "idx": r["idx"], "prompt_tokens": r["prompt_tokens"], "N": N, "ttft_ms": r["ttft_ms"], "ttft_alone_ms": a["ttft_ms"], "ttft_slowdown": r["ttft_ms"] / a["ttft_ms"] if a["ttft_ms"] else np.nan,
                         "transfer_ms": r.get("p_transfer_ms", r.get("d_transfer_duration", np.nan)), "transfer_alone_ms": transfer_alone, "p_compute_ms": r.get("p_compute_ms", np.nan), "d_transfer_window_ms": r.get("d_transfer_duration", np.nan), "p_forward_ms": r.get("p_forward_duration", np.nan), "p_queue_ms": r.get("p_queue_duration", np.nan), "d_queue_ms": r.get("d_queue_duration", np.nan), "d_forward_ms": r.get("d_forward_duration", np.nan),
                         "extra_fairshare_ms": extra, "delta0_first_ms": d[0], "delta_later_max_ms": d[1:].max() if n > 1 else np.nan, "delta_later_med_ms": float(np.median(d[1:])) if n > 1 else np.nan, "n_tokens": n, "late_ms": r["late_ms"], "prefix_cached": r.get("prefix_cached", np.nan), "prefix_cached_alone": a.get("prefix_cached", np.nan)})
        for delta in DELTAS:
            viol.append({"cond": cond, "tenant": r["tenant"], "prompt_tokens": r["prompt_tokens"], "delta_ms": delta, "first_violated": int(d[0] > delta), "later_violated": int((d[1:] > delta).sum()), "later_n": n - 1, "first_violated_vs_alone": int((mt[0] - ta[0]) > delta)})
R = pd.DataFrame(req_rows); R.to_csv(f"{PROC}/pd_fair{SUF}_requests.csv", index=False)
V = pd.DataFrame(viol)
if len(V):
    G = V.groupby(["cond", "tenant", "delta_ms"]).agg(n_req=("first_violated", "size"), first_viol_rate=("first_violated", "mean"), later_viol_rate=("later_violated", lambda s: s.sum() / max(V.loc[s.index, "later_n"].sum(), 1)), first_viol_rate_vs_uncontended=("first_violated_vs_alone", "mean")).reset_index()
    G.to_csv(f"{PROC}/pd_fair{SUF}_violations.csv", index=False)
    md.append("# Per-token delta-fairness (FairInference-style) in the two-node SGLang deployment\n")
    md.append(f"Baseline condition: {BASE} (set DNF_PD_BASELINE). Baseline T^ISO_k = T^alone_k + (N-1) x transfer_alone (analytical fair share of the transfer path; GPU stages at uncontended values). 'vs uncontended' uses T^alone_k directly.\n")
    md.append(G.to_string(index=False)); md.append("")
    T = R.groupby(["cond", "tenant", "prompt_tokens"]).agg(n=("ttft_ms", "size"), cached=("prefix_cached", "mean"), ttft_med=("ttft_ms", "median"), ttft_p99=("ttft_ms", lambda s: q(s, 99)), ttft_alone_med=("ttft_alone_ms", "median"), slowdown_med=("ttft_slowdown", "median"), transfer_med=("transfer_ms", "median"), transfer_alone_med=("transfer_alone_ms", "median"), p_compute_med=("p_compute_ms", "median"), p_forward_med=("p_forward_ms", "median"), p_queue_med=("p_queue_ms", "median"), p_queue_p99=("p_queue_ms", lambda s: q(s, 99)), d_queue_med=("d_queue_ms", "median"), extra_fair_med=("extra_fairshare_ms", "median"), delta0_med=("delta0_first_ms", "median"), delta0_p99=("delta0_first_ms", lambda s: q(s, 99)), later_max_med=("delta_later_max_ms", "median")).reset_index()
    md.append("## TTFT and its server-side split per condition / tenant / prompt length (ms)\n"); md.append(T.to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
    T.to_csv(f"{PROC}/pd_fair{SUF}_ttft_split.csv", index=False)
    # paired per-request comparison against the baseline request with the same idx (the trace is deterministic per seed, so
    # request idx k is the same prompt at the same arrival time in every condition and sees the same co-batching): the
    # first-token distribution of short prompts is bimodal (a short prefill whose KV send waits behind a long one of the
    # same tenant), so medians of conditions are not comparable, differences per request are.
    def bucket(p): return 512 if p < 1000 else (2048 if p < 5000 else (8192 if p < 12000 else 16384))
    R["bucket"] = R["prompt_tokens"].map(bucket)
    A0 = R[R["cond"] == BASE].set_index(["tenant", "idx"])
    prow = []
    for cond, g in R[R["cond"] != BASE].groupby("cond"):
        x = g.set_index(["tenant", "idx"]).join(A0[["ttft_ms", "transfer_ms", "p_forward_ms", "p_queue_ms"]], rsuffix="_base")
        for (ten, b), h in x.groupby(["tenant", "bucket"]):
            dT = h["ttft_ms"] - h["ttft_ms_base"]; dX = h["transfer_ms"] - h["transfer_ms_base"]; dF = h["p_forward_ms"] - h["p_forward_ms_base"]; dQ = h["p_queue_ms"] - h["p_queue_ms_base"]
            prow.append({"cond": cond, "tenant": ten, "bucket": b, "n": len(h), "d_ttft_med": dT.median(), "d_ttft_p90": dT.quantile(.9), "d_ttft_max": dT.max(),
                         "d_transfer_med": dX.median(), "d_transfer_p90": dX.quantile(.9), "d_forward_med": dF.median(), "d_forward_p90": dF.quantile(.9), "d_queue_med": dQ.median(), "d_queue_p90": dQ.quantile(.9),
                         "transfer_base_med": h["transfer_ms_base"].median(), "ttft_base_med": h["ttft_ms_base"].median()})
    P = pd.DataFrame(prow)
    if len(P):
        P.to_csv(f"{PROC}/pd_fair{SUF}_paired.csv", index=False)
        md.append(f"## Paired per-request differences to the baseline request with the same idx (ms; baseline {BASE})\n"); md.append(P.to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
    open(f"{PROC}/pd_fair{SUF}_summary.md", "w").write("\n".join(md)); print("\n".join(md))
    # figure: CDF of first-token excess over the fair-share baseline per condition
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for cond, g in R[R["tenant"] == R["tenant"].iloc[0]].groupby("cond"):
        x = np.sort(g["delta0_first_ms"].dropna()); ax.plot(x, np.arange(1, len(x) + 1) / len(x), label=f"{cond} (n={len(x)})")
    for dlt in (50, 100, 250): ax.axvline(dlt, color="grey", lw=0.6, ls="--")
    ax.set_xlabel("first-token time minus fair-share baseline (ms)"); ax.set_ylabel("CDF"); ax.set_xscale("symlog", linthresh=10); ax.legend(fontsize=8); ax.set_title("Excess first-token delay of the well-behaved tenant")
    fig.tight_layout(); fig.savefig(f"{PLOTS}/pd_fair{SUF}_first_token_cdf.png", dpi=150); print("figure ->", f"{PLOTS}/pd_fair{SUF}_first_token_cdf.png")
