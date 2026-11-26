"""p4_lp_cross.py — Phase IV step 4: layer-pipelined KV transfer crossed with chunk size under independent competitors (results/della_p4/raw_results/p4_lpcross_rep1).

A's stack runs on the fork branch (venv sglang-lp, no DNF patch) in four variants: chunked prefill 2048 / 8192 x layer pipelining off / on; per
variant: alone (unpaced, same engine = matched control), nat3, ali3 (the same competitor stacks and traces as the primary experiment).
Per condition: A's absolute TTFT per prompt class (p50 / p95), first-token and per-token lateness vs the same-variant alone run (paired by
request / token index), tokens/s, failures; A's post-forward transfer per request from the server time stats (transfer_total MB, speed) and the
overlap of A's post-forward transfer window [entry + bootstrap + queue + forward, + transfer_total/speed] with the competitors' KV-log transfers
(same node clock: entry_time is time.time(); competitor xfer t_submit is the monotonic clock -> mapped through the kvlog's (t_mono, t_wall) pairs);
competitor TTFT / tokens/s.  Output: processed_results/p4_lp_cross.{csv,md}.
"""
import os, sys, glob, json, re, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC
from p2_common import read_kvlog
D = f"{RAW}/p4_lpcross_rep1"
RX = re.compile(r"ReqTimeStats\(rid=(?P<rid>\w+), bootstrap_room=\d+, input_len=(?P<inlen>\d+), cached_input_len=\d+, output_len=\d+, type=prefill\): (?P<rest>.*)")

def stats(path):
    rows = []
    for line in open(path, errors="ignore"):
        m = RX.search(line)
        if not m: continue
        r = dict(rid=m["rid"], input_len=int(m["inlen"]))
        for k, v in re.findall(r"(\w+)=([0-9.]+)", m["rest"]): r[k] = float(v)
        rows.append(r)
    return pd.DataFrame(rows)

def comp_intervals_wall(cond):
    """competitor transfer intervals mapped to wall time via the kvlog's own (t_mono, t_wall) columns"""
    iv = []
    for f in glob.glob(f"{D}/{cond}_B*_della-*.kvlog.csv"):
        k = read_kvlog([f])
        if k is None or not len(k): continue
        off = float((k["t_wall"] - k["t_mono"]).median())
        for kind, d in zip(k["kind"], k["d"]):
            if kind in ("xfer", "sub") and d.get("t_submit") and d.get("t_done") and d.get("bytes", 0) >= 1 << 20: iv.append((d["t_submit"] + off, d["t_done"] + off))
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]: out[-1] = (out[-1][0], max(out[-1][1], b))
        else: out.append((a, b))
    return out

def load(cond):
    f = f"{D}/{cond}.csv"
    if not os.path.exists(f): return None, None
    c = pd.read_csv(f); c = c[c["http_status"] == 200].copy(); c["bucket"] = c["target_tokens"]
    c["tokens"] = c["token_times_ms_json"].apply(lambda s: json.loads(s) if isinstance(s, str) else [])
    st = stats(f"{D}/{cond}_prefill.log") if os.path.exists(f"{D}/{cond}_prefill.log") else pd.DataFrame()
    if len(st):   # the fork's router does not preserve the client-visible rid: join by prompt class and arrival order (both FCFS in time)
        st = st[st["input_len"] > 100].copy(); st["cls"] = pd.cut(st["input_len"], [0, 1200, 4000, 20000], labels=[512, 2048, 8192]).astype(int)
        parts = []
        for L in (512, 2048, 8192):
            cc = c[c["bucket"] == L].sort_values("t_send").reset_index(drop=True); ss = st[st["cls"] == L].sort_values("entry_time").reset_index(drop=True)
            n = min(len(cc), len(ss)); m = pd.concat([cc.iloc[:n].reset_index(drop=True), ss.iloc[:n].drop(columns=["rid", "input_len", "cls"]).reset_index(drop=True)], axis=1); parts.append(m)
        c = pd.concat(parts).sort_values("idx").reset_index(drop=True)
    return c, st

rows = []; per_req = []
for var in ("c2048_lp0", "c2048_lp1", "c8192_lp0", "c8192_lp1"):
    base, _ = load(f"alone_{var}")
    if base is None: continue
    for ctype in ("alone", "nat3", "ali3"):
        cond = f"{ctype}_{var}"; c, st = load(cond)
        if c is None: continue
        row = dict(variant=var, chunk=int(var[1:5]), lp=int(var[-1]), ctype=ctype, cond=cond, n=len(c), n_fail=int((pd.read_csv(f"{D}/{cond}.csv")["http_status"] != 200).sum()))
        for bk in (512, 2048, 8192):
            g = c[c["bucket"] == bk]
            if len(g): row[f"ttft_{bk}_p50"] = g["ttft_ms"].median(); row[f"ttft_{bk}_p95"] = g["ttft_ms"].quantile(.95)
        t_end = c["t_send"] + c["e2e_ms"] / 1e3; row["tok_per_s"] = c["n_tokens"].sum() / (t_end.max() - c["t_send"].min())
        if len(st): row["forward_8k_med"] = c[c["bucket"] == 8192]["forward_duration"].median(); row["xfer_total_8k_MB"] = c[c["bucket"] == 8192]["transfer_total"].median(); row["xfer_speed_8k"] = c[c["bucket"] == 8192]["transfer_speed"].median()
        # lateness vs the same-variant alone run, paired by request and token
        j = c.merge(base[["idx", "ttft_ms", "tokens"]], on="idx", suffixes=("", "_base"))
        d_first = j["ttft_ms"] - j["ttft_ms_base"]; tok = []
        for tm, tb in zip(j["tokens"], j["tokens_base"]):
            n = min(len(tm), len(tb)); tok += list(np.array(tm[:n]) - np.array(tb[:n]))
        tok = np.array(tok)
        row.update(excess_first_med=d_first.median(), excess_first_p90=d_first.quantile(.9), excess_8k_med=d_first[j["bucket"] == 8192].median(), tok_gt50_pct=100 * (tok > 50).mean() if len(tok) else np.nan, tok_gt25_pct=100 * (tok > 25).mean() if len(tok) else np.nan)
        # overlap of A's post-forward transfer window with competitor transfers
        if ctype != "alone" and len(st) and "entry_time" in c:
            U = comp_intervals_wall(cond); ov = []; hits = 0; n_w = 0
            for _, r in c.iterrows():
                if pd.isna(r.get("entry_time")) or pd.isna(r.get("forward_duration")): continue
                a = r["entry_time"] + (r.get("bootstrap_duration", 0) + r.get("queue_duration", 0) + r["forward_duration"]) / 1e3
                dur = (r.get("transfer_total", 0) / max(1e-6, r.get("transfer_speed", 0) * 1e3)) if r.get("transfer_speed", 0) > 0 else 0.0
                b = a + max(dur, 1e-3); n_w += 1
                o = sum(max(0.0, min(b, y) - max(a, x)) for x, y in U); ov.append(o / (b - a)); hits += any(x <= a <= y for x, y in U)
                per_req.append(dict(variant=var, ctype=ctype, idx=r["idx"], bucket=r["bucket"], ov_frac=o / (b - a), ttft_ms=r["ttft_ms"], excess_ms=float(d_first[j["idx"] == r["idx"]].iloc[0]) if (j["idx"] == r["idx"]).any() else np.nan))
            row.update(overlap_frac_time=np.mean(ov) if ov else np.nan, overlap_frac_events=hits / n_w if n_w else np.nan, comp_busy_frac=sum(y - x for x, y in U) / max(1e-9, (c["t_send"].max() - c["t_send"].min())) if U else np.nan)
        for k in (1, 2, 3):
            f = f"{D}/{cond}_B{k}.csv"
            if os.path.exists(f): b = pd.read_csv(f); b = b[b["http_status"] == 200]; row[f"B{k}_ttft_p50"] = b["ttft_ms"].median(); row[f"B{k}_n"] = len(b)
        mf = f"{D}/metrics_A_{var}.txt"
        if os.path.exists(mf):
            for line in open(mf):
                m = re.match(r"sglang:kv_transfer_layer_group_chunks_total\S*\s+([0-9.e+]+)", line.strip())
                if m: row["lp_chunks_total_end_of_variant"] = float(m.group(1))
        rows.append(row)
R = pd.DataFrame(rows)
if not len(R): print("no lpcross data under", D); sys.exit(0)
R.to_csv(f"{PROC}/p4_lp_cross.csv", index=False)
if per_req: pd.DataFrame(per_req).to_csv(f"{PROC}/p4_lp_cross_requests.csv", index=False)
cols = ["variant", "ctype", "n", "n_fail", "ttft_512_p50", "ttft_2048_p50", "ttft_8192_p50", "ttft_8192_p95", "excess_8k_med", "excess_first_p90", "tok_gt25_pct", "tok_gt50_pct", "tok_per_s", "forward_8k_med", "xfer_total_8k_MB", "xfer_speed_8k", "overlap_frac_time", "overlap_frac_events", "comp_busy_frac", "B1_ttft_p50", "lp_chunks_total_end_of_variant"]
md = ["# Layer-pipelined KV transfer x chunk size under independent competitors (A on the fork branch; same-engine alone run as the control)\n",
      "ttft per prompt class (ms); excess = first token vs the same-variant alone run (paired by request); tok_gt = % of A's tokens beyond the alone run's token + 25 / 50 ms; forward and post-forward transfer of 8 k requests from the server time stats (with LP the layer groups leave during the forward and only the finalizer remains: transfer_total ~1 MB); overlap = fraction of A's post-forward transfer window inside a competitor transfer.\n",
      R[[c for c in cols if c in R]].to_string(index=False, float_format=lambda x: f"{x:.1f}"), ""]
open(f"{PROC}/p4_lp_cross.md", "w").write("\n".join(md)); print("\n".join(md))
