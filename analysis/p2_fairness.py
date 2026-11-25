"""p2_fairness.py — Phase II per-token delta-fairness against a MEASURED fair-share baseline (results/della_p2).

Inputs: one serving plan directory  <DNF_RESULTS_DIR>/raw_results/p2_<plan>/  written by slurm/p2_serving.sbatch:
  <cond>.csv, <cond>.csv.tokens.csv        client: per request / per token completion times (tenant_trace_client.py)
  <cond>_prefill.log, <cond>_decode.log    server logs with ReqTimeStats (rid <-> bootstrap_room join) and Finish lines
                                           (request_received_ts, forward_entry_time, prefill_finished_time, request_finished_ts)
  <cond>_<node>.kvlog.csv                  KV sender events from dnf_kv_sched (enq / deq / start / sub / end / meta / xfer)
  nicsample_<cond>_<node>.csv              5 ms InfiniBand port counters of both nodes
  bg_<cond>_B.csv, bg_<cond>.json          the synthetic neighbour's own transfers
  ctl_<cond>.json, wire.json               pacing / policy in force; calibrated wire capacity C
Baseline (DNF_P2_BASE, default B_half): the tenant alone with its KV sender paced to C/2 — the measured isolated fair-share
execution (config B).  For every request idx present in both runs and every token k:  Delta_k = T^MT_k - T^ISO_k,
V_k(delta) = max(0, Delta_k - delta); violation rates for delta in DELTAS, fraction of requests with >= 1 violation,
median / p95 / p99 / max excess, first vs later tokens, per prompt length; request-level (cluster) bootstrap CIs.
Also: the analytical baseline of the first campaign (T^alone + (N-1) x exposed tail) against the measured one; pacer
validation (achieved KV rate per request from the sender log and per 100 ms window from the NIC counters, overhead of the
instrumented engine); competitor throughput; stage decomposition per request (prefill wait / forward / KV / decode).
Outputs: processed_results/p2_<plan>_{requests,tokens,violations,stages,pacer,summary.md}; figures/p2_<plan>_*.png
"""
import os, re, sys, glob, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore", category=RuntimeWarning); warnings.filterwarnings("ignore", category=FutureWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS, q
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
DELTAS = [0, 25, 50, 100, 250, 500, 1000]
PLAN = os.environ.get("DNF_P2_PLAN", "main")
D = os.environ.get("DNF_P2_DIR") or f"{RAW}/p2_{PLAN}"
BASE = os.environ.get("DNF_P2_BASE", "B_half")
TAG = os.environ.get("DNF_P2_TAG", f"p2_{PLAN}")
NB = int(os.environ.get("DNF_P2_BOOT", "1000"))
RX_STATS = re.compile(r"ReqTimeStats\(rid=(?P<rid>[^,]+), bootstrap_room=(?P<room>[^,]+), input_len=(?P<inlen>\d+), cached_input_len=(?P<cached>\d+), output_len=(?P<outlen>\d+), attempts=(?P<att>\d+), type=(?P<type>\w+)\): (?P<rest>.*)$")
RX_FIN = re.compile(r"Finish: obj=GenerateReqInput\(rid='(?P<rid>[^']+)'.*?bootstrap_room=(?P<room>-?\d+)")
TS = ["request_received_ts", "forward_entry_time", "prefill_finished_time", "request_finished_ts"]
WIRE = json.load(open(f"{D}/wire.json")) if os.path.exists(f"{D}/wire.json") else {}

def parse_stats(path):
    rows = []
    for line in open(path, errors="ignore"):
        m = RX_STATS.search(line)
        if not m: continue
        r = dict(rid=m["rid"], room=m["room"], input_len=int(m["inlen"]), cached=int(m["cached"]))
        for k, v in re.findall(r"(\w+)=([0-9.]+)(?:ms| GB/s| MB)?", m["rest"]): r[k] = float(v)
        rows.append(r)
    return pd.DataFrame(rows)

def parse_finish(path):
    rows = []
    for line in open(path, errors="ignore"):
        m = RX_FIN.search(line)
        if not m: continue
        r = dict(rid=m["rid"], room=m["room"])
        for k in TS:
            mm = re.search(rf"'{k}': ([0-9.]+)", line)
            if mm: r[k] = float(mm.group(1))
        rows.append(r)
    return pd.DataFrame(rows)

def parse_kvlog(cond):
    """per room: enqueue, start, end, bytes, sub-batch count/rates, policy; from the prefill node's kvlog"""
    frames = []
    for f in glob.glob(f"{D}/{cond}_*.kvlog.csv"):
        try: k = pd.read_csv(f, dtype={"room": str})
        except Exception: continue
        if len(k): frames.append(k)
    if not frames: return None
    k = pd.concat(frames); k = k[k["kind"].isin(["enq", "deq", "start", "sub", "end", "xfer", "meta"])].copy()
    k["d"] = k["data"].map(lambda s: json.loads(s) if isinstance(s, str) and s.startswith("{") else {})
    rows = {}
    for _, r in k.iterrows():
        room = str(r["room"]); d = r["d"]; e = rows.setdefault(room, dict(room=room, kv_bytes=0.0, kv_nsub=0, kv_subs=[], kv_wait_ms=np.nan, kv_xfer_ms=np.nan, kv_policy="", kv_rate_set=np.nan))
        if r["kind"] == "enq": e.setdefault("t_enq", r["t_mono"]); e["t_enq_wall"] = r["t_wall"]
        elif r["kind"] == "deq": e.setdefault("t_deq", r["t_mono"])
        elif r["kind"] == "meta": e.update(rid_p=d.get("rid"), prompt_len=d.get("prompt_len"))
        elif r["kind"] == "xfer":
            e["kv_bytes"] += d.get("bytes", 0); e["kv_nsub"] += 1; e.setdefault("t_start", d.get("t_submit")); e["t_end"] = d.get("t_done"); e["kv_policy"] = "default"
        elif r["kind"] == "start":
            e.setdefault("t_start", r["t_mono"]); e["kv_policy"] = d.get("policy", ""); e["kv_rate_set"] = d.get("rate_gbps", np.nan); e["kv_wait_ms"] = d.get("wait_ms", np.nan)
        elif r["kind"] == "sub":
            e["kv_bytes"] += d.get("bytes", 0); e["kv_nsub"] += 1; e["kv_subs"].append((d.get("t_submit"), d.get("t_done"), d.get("bytes"))); e["t_end"] = d.get("t_done")
        elif r["kind"] == "end":
            e["t_end"] = r["t_mono"]; e["kv_xfer_ms"] = d.get("ms", np.nan)
    out = []
    for room, e in rows.items():
        if e["kv_bytes"] <= 0 or "t_start" not in e: continue
        dur = (e.get("t_end", e["t_start"]) - e["t_start"])
        e["kv_total_ms"] = dur * 1e3; e["kv_rate_gbps"] = e["kv_bytes"] / dur / 1e9 if dur > 0 else np.nan
        e["kv_queue_wait_ms"] = (e["t_start"] - e["t_enq"]) * 1e3 if "t_enq" in e else np.nan
        # on-wire fraction: time the sub-batches were actually in flight / total
        if e["kv_subs"]:
            busy = sum((b - a) for a, b, _ in e["kv_subs"] if a and b); e["kv_busy_frac"] = busy / dur if dur > 0 else np.nan
            e["kv_sub_rate_gbps"] = e["kv_bytes"] / busy / 1e9 if busy > 0 else np.nan
        e.pop("kv_subs", None); out.append(e)
    return pd.DataFrame(out).set_index("room") if out else None

def load_condition(cond):
    c = f"{D}/{cond}.csv"
    if not os.path.exists(c): return None
    df = pd.read_csv(c)
    if "http_status" not in df.columns or cond.startswith("warm") or cond.startswith("bg_"): return None
    df = df[df["http_status"] == 200].copy(); df["cond"] = cond
    df["tokens"] = df["token_times_ms_json"].apply(lambda s: json.loads(s) if isinstance(s, str) else [])
    df["bucket"] = df["prompt_tokens"].map(lambda p: 512 if p < 1000 else (2048 if p < 5000 else (8192 if p < 12000 else 16384)))
    dl, pl = f"{D}/{cond}_decode.log", f"{D}/{cond}_prefill.log"
    if os.path.exists(dl):
        Sd = parse_stats(dl)
        if len(Sd):
            Sd = Sd.drop_duplicates("rid", keep="last").set_index("rid")
            df["room"] = df["rid"].map(Sd["room"]); df["d_cached"] = df["rid"].map(Sd["cached"])
            for col in ("transfer_duration", "queue_duration", "forward_duration", "alloc_wait_duration"):
                if col in Sd: df["d_" + col] = df["rid"].map(Sd[col])
        Fd = parse_finish(dl)
        if len(Fd):
            Fd = Fd.drop_duplicates("rid", keep="last").set_index("rid")
            for k in ("request_received_ts", "forward_entry_time", "request_finished_ts"): df["d_" + k] = df["rid"].map(Fd[k])
    if os.path.exists(pl) and "room" in df:
        Sp = parse_stats(pl)
        if len(Sp):
            Sp = Sp.drop_duplicates("room", keep="last").set_index("room")
            df["p_rid"] = df["room"].map(Sp["rid"]); df["p_cached"] = df["room"].map(Sp["cached"])
            df["prefix_cached"] = (df["p_cached"] + 1 >= df["prompt_tokens"]).astype(float)
            for col in ("queue_duration", "forward_duration", "bootstrap_duration"):
                if col in Sp: df["p_" + col] = df["room"].map(Sp[col])
        Fp = parse_finish(pl)
        if len(Fp):
            Fp = Fp.drop_duplicates("room", keep="last").set_index("room")
            for k in TS: df["p_" + k] = df["room"].map(Fp[k])
            df["wait_sched_ms"] = (df["p_forward_entry_time"] - df["p_request_received_ts"]) * 1e3
            df["forward_ms"] = (df["p_prefill_finished_time"] - df["p_forward_entry_time"]) * 1e3
            if "d_forward_entry_time" in df: df["kv_stage_ms"] = (df["d_forward_entry_time"] - df["p_prefill_finished_time"]) * 1e3
            df["kv_stage_sender_ms"] = (df["p_request_finished_ts"] - df["p_prefill_finished_time"]) * 1e3
    K = parse_kvlog(cond)
    if K is not None and "room" in df:
        df["room_s"] = df["room"].astype(str)
        for col in K.columns:
            if col.startswith("kv_"): df[col] = df["room_s"].map(K[col])
    ctl = f"{D}/ctl_{cond}.json"
    df["ctl"] = json.dumps(json.load(open(ctl)), separators=(",", ":")) if os.path.exists(ctl) else ""
    return df

conds = sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{D}/*.csv") if not p.endswith(".tokens.csv") and "/bg_" not in p and "/warm" not in p and "nicsample" not in p and "calib" not in p)
frames = {c: load_condition(c) for c in conds}
frames = {c: f for c, f in frames.items() if f is not None and len(f)}
if BASE not in frames:
    cands = [c for c in frames if c.startswith("alone")]
    if not cands: print("no baseline", BASE, "and no alone* in", D); sys.exit(0)
    BASE = cands[0]; print("baseline fallback:", BASE)
base = frames[BASE].set_index(["tenant", "idx"])
md = [f"# Phase II per-token delta-fairness — plan {PLAN} ({D})\n", f"Baseline (measured isolated fair share): **{BASE}** ctl={frames[BASE]['ctl'].iloc[0]}; wire C = {WIRE.get('wire_gbps', '?')} GB/s (job {WIRE.get('job', '?')}, nodes {WIRE.get('nodes', '?')}).\n"]

# ---------------- per-token deltas against the measured baseline ----------------
tok_rows, req_rows = [], []
for cond, df in frames.items():
    for _, r in df.iterrows():
        key = (r["tenant"], r["idx"])
        if key not in base.index: continue
        b = base.loc[key]; tb, tm = b["tokens"], r["tokens"]
        if not tb or not tm: continue
        n = min(len(tb), len(tm)); d = np.array(tm[:n]) - np.array(tb[:n])
        req_rows.append(dict(cond=cond, tenant=r["tenant"], idx=r["idx"], prompt_tokens=r["prompt_tokens"], bucket=r["bucket"], t_sched=r["t_sched"], late_ms=r["late_ms"], ttft_ms=r["ttft_ms"], ttft_base_ms=b["ttft_ms"],
                             delta_first_ms=d[0], delta_later_med_ms=float(np.median(d[1:])) if n > 1 else np.nan, delta_later_max_ms=float(d[1:].max()) if n > 1 else np.nan, delta_max_ms=float(d.max()), n_tokens=n,
                             prefix_cached=r.get("prefix_cached", np.nan), prefix_cached_base=b.get("prefix_cached", np.nan),
                             wait_sched_ms=r.get("wait_sched_ms", np.nan), forward_ms=r.get("forward_ms", np.nan), kv_stage_ms=r.get("kv_stage_ms", np.nan), kv_queue_wait_ms=r.get("kv_queue_wait_ms", np.nan), kv_total_ms=r.get("kv_total_ms", np.nan), kv_rate_gbps=r.get("kv_rate_gbps", np.nan), kv_bytes=r.get("kv_bytes", np.nan), kv_policy=r.get("kv_policy", ""),
                             wait_sched_base_ms=b.get("wait_sched_ms", np.nan), forward_base_ms=b.get("forward_ms", np.nan), kv_stage_base_ms=b.get("kv_stage_ms", np.nan), kv_total_base_ms=b.get("kv_total_ms", np.nan), ctl=r["ctl"]))
        for k in range(n): tok_rows.append((cond, r["tenant"], r["idx"], r["bucket"], k, float(d[k])))
R = pd.DataFrame(req_rows); T = pd.DataFrame(tok_rows, columns=["cond", "tenant", "idx", "bucket", "k", "delta_ms"])
R.to_csv(f"{PROC}/{TAG}_requests.csv", index=False); T.to_csv(f"{PROC}/{TAG}_tokens.csv", index=False)

def boot_frac(T_c, delta, B=NB, seed=0):
    """request-level (cluster) bootstrap of the token violation fraction"""
    g = T_c.groupby(["tenant", "idx"])["delta_ms"].apply(lambda s: ((s > delta).sum(), len(s))).values
    if len(g) == 0: return (np.nan, np.nan)
    v = np.array([x[0] for x in g], float); nn = np.array([x[1] for x in g], float); rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(v), size=(B, len(v))); fr = v[idx].sum(1) / nn[idx].sum(1)
    return (float(np.quantile(fr, 0.025)), float(np.quantile(fr, 0.975)))
viol = []
for cond, Tc in T.groupby("cond"):
    for bucket, Tb in list(Tc.groupby("bucket")) + [("all", Tc)]:
        first = Tb[Tb["k"] == 0]["delta_ms"]; later = Tb[Tb["k"] > 0]["delta_ms"]; allt = Tb["delta_ms"]
        per_req_max = Tb.groupby(["tenant", "idx"])["delta_ms"].max()
        for delta in DELTAS:
            lo, hi = boot_frac(Tb, delta) if bucket == "all" else (np.nan, np.nan)
            viol.append(dict(cond=cond, bucket=bucket, delta_ms=delta, n_req=len(per_req_max), n_tok=len(allt), tok_viol_frac=float((allt > delta).mean()), tok_viol_ci_lo=lo, tok_viol_ci_hi=hi,
                             req_any_viol_frac=float((per_req_max > delta).mean()), first_viol_frac=float((first > delta).mean()), later_viol_frac=float((later > delta).mean()) if len(later) else np.nan,
                             excess_med_ms=float(np.median(np.maximum(0, allt - delta))), excess_p95_ms=q(np.maximum(0, allt - delta), 95), excess_p99_ms=q(np.maximum(0, allt - delta), 99), excess_max_ms=float(np.maximum(0, allt - delta).max()),
                             delta_med_ms=float(np.median(allt)), delta_p95_ms=q(allt, 95), delta_p99_ms=q(allt, 99), delta_max_ms=float(allt.max()), first_med_ms=float(np.median(first)), first_p95_ms=q(first, 95), first_max_ms=float(first.max())))
V = pd.DataFrame(viol); V.to_csv(f"{PROC}/{TAG}_violations.csv", index=False)
show = V[(V["bucket"] == "all")].pivot_table(index="cond", columns="delta_ms", values="tok_viol_frac")
md.append("## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition\n"); md.append((100 * show).round(1).to_string()); md.append("")
show2 = V[(V["bucket"] == "all")].pivot_table(index="cond", columns="delta_ms", values="req_any_viol_frac")
md.append("## Fraction of requests with at least one violating token\n"); md.append((100 * show2).round(1).to_string()); md.append("")
md.append("## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms\n")
E = V[(V["bucket"] == "all") & (V["delta_ms"] == 0)].set_index("cond")[["n_req", "n_tok", "delta_med_ms", "delta_p95_ms", "delta_p99_ms", "delta_max_ms", "first_med_ms", "first_p95_ms", "first_max_ms"]]
for dl in (50, 250):
    x = V[(V["bucket"] == "all") & (V["delta_ms"] == dl)].set_index("cond"); E[f"viol{dl}_%"] = (100 * x["tok_viol_frac"]).round(1); E[f"ci{dl}_%"] = x.apply(lambda r: f"[{100*r['tok_viol_ci_lo']:.1f},{100*r['tok_viol_ci_hi']:.1f}]", axis=1)
md.append(E.to_string(float_format=lambda x: f"{x:.1f}")); md.append("")
md.append("## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms\n")
Pb = R.groupby(["cond", "bucket"]).agg(n=("idx", "size"), d_first_med=("delta_first_ms", "median"), d_first_p90=("delta_first_ms", lambda s: s.quantile(.9)), d_first_max=("delta_first_ms", "max"), d_later_med=("delta_later_med_ms", "median"), d_later_max=("delta_later_max_ms", "max"),
                                       cached=("prefix_cached", "mean"), kv_rate=("kv_rate_gbps", "median"), kv_wait=("kv_queue_wait_ms", "median"), kv_total=("kv_total_ms", "median"), kv_total_base=("kv_total_base_ms", "median"), wait_sched=("wait_sched_ms", "median"), wait_sched_base=("wait_sched_base_ms", "median")).reset_index()
vb = V[V["bucket"] != "all"].copy(); vb["bucket"] = vb["bucket"].astype(int)
for dl in (50, 250):
    Pb = Pb.merge(vb[vb["delta_ms"] == dl][["cond", "bucket", "tok_viol_frac"]].rename(columns={"tok_viol_frac": f"viol{dl}"}), on=["cond", "bucket"], how="left")
md.append(Pb.to_string(index=False, float_format=lambda x: f"{x:.2f}" if abs(x) < 1 else f"{x:.1f}")); md.append("")

# ---------------- analytical vs measured isolated baseline (RQ1 / figure 1) ----------------
FULL = next((c for c in ("A_full", "alone_instr", "alone", "alone_orig") if c in frames), None)
if FULL and FULL != BASE:
    fa = frames[FULL].set_index(["tenant", "idx"]); an_rows = []
    for key, b in base.iterrows():
        if key not in fa.index: continue
        a = fa.loc[key]; tail = a.get("kv_stage_ms", np.nan)
        if pd.isna(tail): tail = a.get("kv_stage_sender_ms", np.nan)
        tb, ta = b["tokens"], a["tokens"]
        if not tb or not ta or pd.isna(tail): continue
        n = min(len(tb), len(ta)); iso_an = np.array(ta[:n]) + tail; d = np.array(tb[:n]) - iso_an   # measured minus analytical
        an_rows.append(dict(tenant=key[0], idx=key[1], bucket=b["bucket"], tail_full_ms=tail, kv_total_full_ms=a.get("kv_total_ms", np.nan), kv_total_meas_ms=b.get("kv_total_ms", np.nan), ttft_full=a["ttft_ms"], ttft_meas=b["ttft_ms"], ttft_an=a["ttft_ms"] + tail,
                            meas_minus_an_first=d[0], meas_minus_an_later_med=float(np.median(d[1:])) if n > 1 else np.nan, meas_minus_full_first=tb[0] - ta[0]))
    AN = pd.DataFrame(an_rows); AN.to_csv(f"{PROC}/{TAG}_analytical_vs_measured.csv", index=False)
    if len(AN):
        g = AN.groupby("bucket").agg(n=("idx", "size"), ttft_full=("ttft_full", "median"), tail_full=("tail_full_ms", "median"), ttft_analytical=("ttft_an", "median"), ttft_measured_half=("ttft_meas", "median"),
                                   meas_minus_an_med=("meas_minus_an_first", "median"), meas_minus_an_p10=("meas_minus_an_first", lambda s: s.quantile(.1)), meas_minus_an_p90=("meas_minus_an_first", lambda s: s.quantile(.9)), later_med=("meas_minus_an_later_med", "median"),
                                   kv_full=("kv_total_full_ms", "median"), kv_half=("kv_total_meas_ms", "median")).reset_index()
        md.append(f"## RQ1: analytical isolated baseline (T^{FULL} + 1 x exposed KV tail) versus the measured half-capacity baseline ({BASE}); per request, first token (ms)\n")
        md.append(g.to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
        fig, ax = plt.subplots(figsize=(7, 4.2))
        for bk, gg in AN.groupby("bucket"):
            x = np.sort(gg["meas_minus_an_first"]); ax.plot(x, np.arange(1, len(x) + 1) / len(x), label=f"{bk} tokens (n={len(x)})")
        ax.axvline(0, color="grey", lw=0.8); ax.set_xlabel(f"measured isolated first-token time ({BASE}) minus analytical estimate ({FULL} + exposed tail)  [ms]"); ax.set_ylabel("CDF over requests"); ax.legend(); ax.set_title("How wrong was the analytical fair-share baseline?")
        fig.tight_layout(); fig.savefig(f"{PLOTS}/{TAG}_analytical_vs_measured.png", dpi=150); plt.close(fig)

# ---------------- pacer validation and stage decomposition ----------------
st = R.groupby(["cond", "bucket"]).agg(n=("idx", "size"), ttft=("ttft_ms", "median"), ttft_base=("ttft_base_ms", "median"), wait_sched=("wait_sched_ms", "median"), forward=("forward_ms", "median"), kv_stage=("kv_stage_ms", "median"), kv_stage_p90=("kv_stage_ms", lambda s: s.quantile(.9)), kv_queue_wait=("kv_queue_wait_ms", "median"), kv_queue_wait_p90=("kv_queue_wait_ms", lambda s: s.quantile(.9)), kv_total=("kv_total_ms", "median"), kv_rate=("kv_rate_gbps", "median"), kv_rate_p10=("kv_rate_gbps", lambda s: s.quantile(.1)), kv_bytes_MB=("kv_bytes", lambda s: s.median() / 1e6)).reset_index()
st.to_csv(f"{PROC}/{TAG}_stages.csv", index=False)
md.append("## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender queue wait and on-wire time, achieved KV rate (GB/s)\n"); md.append(st.to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
pac = []
for cond, df in frames.items():
    ctl = json.loads(df["ctl"].iloc[0]) if df["ctl"].iloc[0] else {}
    rate_set = ctl.get("rate_gbps", 0)
    row = dict(cond=cond, policy=ctl.get("policy", "orig"), rate_set_gbps=rate_set, chunk_mb=ctl.get("chunk_mb", np.nan))
    if "kv_rate_gbps" in df:
        big = df[df["bucket"] == 8192]; small = df[df["bucket"] == 512]
        row.update(kv_rate_8k_med=big["kv_rate_gbps"].median(), kv_rate_8k_p10=big["kv_rate_gbps"].quantile(.1), kv_rate_8k_p90=big["kv_rate_gbps"].quantile(.9), kv_rate_512_med=small["kv_rate_gbps"].median(), kv_total_512_med=small["kv_total_ms"].median(), kv_total_8k_med=big["kv_total_ms"].median(), kv_busy_frac_8k=big["kv_busy_frac"].median() if "kv_busy_frac" in big else np.nan, kv_sub_rate_8k=big["kv_sub_rate_gbps"].median() if "kv_sub_rate_gbps" in big else np.nan)
    # NIC counters of the prefill node: 100 ms windows while the tenant's KV transfers were active (xmit bytes include the neighbour, so only for neighbour-free conditions)
    ns = sorted(glob.glob(f"{D}/nicsample_{cond}_*.csv"))
    if ns and "p_prefill_finished_time" in df:
        s = pd.read_csv(ns[0]); s = s[s["dev"].str.startswith(WIRE.get("hca", "mlx5_0"))] if "dev" in s else s
        s = s.sort_values("t_wall"); s["dx"] = s["xmit_bytes"].diff(); s["dt"] = s["t_wall"].diff(); s = s[s["dt"] > 0]
        w = s.set_index(pd.to_datetime(s["t_wall"], unit="s"))["dx"].resample("100ms").sum() / 0.1 / 1e9
        act = w[w > 0.5]
        row.update(nic_xmit_total_GB=s["dx"].sum() / 1e9, nic_100ms_active_med_gbps=act.median() if len(act) else np.nan, nic_100ms_active_p90_gbps=act.quantile(.9) if len(act) else np.nan, nic_100ms_max_gbps=w.max())
    bgf = f"{D}/bg_{cond}_B.csv"
    if os.path.exists(bgf):
        b = pd.read_csv(bgf); b = b[b["i"] > 0]
        if len(b): row.update(neighbour_gbps=b["bytes"].sum() / (b["t_done"].max() - b["t_issue"].min()) / 1e9, neighbour_transfers=len(b), neighbour_label=json.load(open(f"{D}/bg_{cond}.json")).get("_label", ""))
    pac.append(row)
PACE = pd.DataFrame(pac); PACE.to_csv(f"{PROC}/{TAG}_pacer.csv", index=False)
md.append("## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput\n"); md.append(PACE.to_string(index=False, float_format=lambda x: f"{x:.2f}")); md.append("")
open(f"{PROC}/{TAG}_summary.md", "w").write("\n".join(md)); print("\n".join(md))

# ---------------- figures: first-token excess CDF per condition; violation rate vs delta ----------------
fig, ax = plt.subplots(figsize=(7.5, 4.5))
for cond, g in T[T["k"] == 0].groupby("cond"):
    if cond == BASE: continue
    x = np.sort(g["delta_ms"]); ax.plot(x, np.arange(1, len(x) + 1) / len(x), label=f"{cond} (n={len(x)})")
for dl in (50, 100, 250): ax.axvline(dl, color="grey", lw=0.6, ls="--")
ax.set_xscale("symlog", linthresh=10); ax.set_xlabel(f"first-token time minus measured isolated fair-share baseline ({BASE}) [ms]"); ax.set_ylabel("CDF over requests"); ax.legend(fontsize=7); ax.set_title(f"{PLAN}: excess first-token delay vs the measured baseline")
fig.tight_layout(); fig.savefig(f"{PLOTS}/{TAG}_first_token_cdf.png", dpi=150); plt.close(fig)
fig, ax = plt.subplots(figsize=(7.5, 4.5))
for cond, g in V[(V["bucket"] == "all") & (V["delta_ms"] > 0)].groupby("cond"):
    if cond == BASE: continue
    ax.plot(g["delta_ms"], 100 * g["tok_viol_frac"], marker="o", label=cond)
ax.set_xscale("log"); ax.set_xlabel("delta (ms)"); ax.set_ylabel("tokens violating T^ISO + delta (%)"); ax.legend(fontsize=7); ax.set_title(f"{PLAN}: violation rate vs delta (measured baseline {BASE})")
fig.tight_layout(); fig.savefig(f"{PLOTS}/{TAG}_violation_vs_delta.png", dpi=150); plt.close(fig)
print("figures ->", PLOTS)
