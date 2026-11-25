"""p2_rq5_timeline.py — request-level timeline of the uncontended Qwen3-8B runs: where does a short request wait?

RQ5 (Phase II) asks whether the short-request stalls seen uncontended (first token 600-920 ms instead of 63-81 ms for
512-token prompts, DELLA_REPORT §5.4) are caused by FIFO in the KV sender, by prefill scheduling/batching, or by
something else.  The frozen Della runs already carry the full server-side timeline per request (SGLang 'Finish' lines
with request_received_ts, forward_entry_time, prefill_finished_time, request_finished_ts on the prefill server; the
decode server's forward_entry_time is the decode start), so the question can be answered from them before any new
experiment: per request, split the first-token time into
    wait_sched   = prefill forward_entry - request_received     (bootstrap + waiting queue: prefill scheduling)
    forward      = prefill_finished - forward_entry             (prefill compute incl. co-batching)
    kv_stage     = request_finished(prefill) - prefill_finished (KV queue wait + wire time, as seen by the sender)
    decode_gap   = decode forward_entry - prefill request_finished (decode admission)
and compare each stage with the same request type when it arrives into an idle system.  Short requests are classified by
what the long (8 k) request ahead of them was doing when they arrived: computing its prefill, transferring its KV, or
nothing.  Inputs: any results dir with pd_fair*/<cond>.csv + <cond>_prefill.log + <cond>_decode.log (DNF_RQ5_DIRS, default:
the frozen uncontended 8B runs).  Output: processed_results/p2_rq5_timeline_requests.csv, _summary.md.
"""
import os, re, sys, glob, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import PROC, REPO
FROZEN = f"{REPO}/results/della/raw_results"
DIRS = os.environ.get("DNF_RQ5_DIRS", f"{FROZEN}/pd_fair_8b:alone2,{FROZEN}/pd_fair_8b_mech:alone,{FROZEN}/pd_fair_8b_mech:alone2,{FROZEN}/pd_fair_8b_qp4:alone,{FROZEN}/pd_fair_8b_sl1:alone,{FROZEN}/pd_fair_8b_tent:alone,{FROZEN}/pd_fair_8b_tent:alone2").split(",")
RX_STATS = re.compile(r"ReqTimeStats\(rid=(?P<rid>[^,]+), bootstrap_room=(?P<room>[^,]+), input_len=(?P<inlen>\d+), cached_input_len=(?P<cached>\d+)")
RX_FIN = re.compile(r"Finish: obj=GenerateReqInput\(rid='(?P<rid>[^']+)'.*?bootstrap_room=(?P<room>-?\d+)")
TS = ["request_received_ts", "forward_entry_time", "prefill_finished_time", "request_finished_ts", "first_token_latency", "api_server_dispatch_finish_ts"]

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

def load(d, cond):
    c = pd.read_csv(f"{d}/{cond}.csv"); c = c[c["http_status"] == 200].copy()
    P = parse_finish(f"{d}/{cond}_prefill.log").drop_duplicates("room", keep="last").set_index("room")
    Dd = parse_finish(f"{d}/{cond}_decode.log").drop_duplicates("rid", keep="last").set_index("rid")
    c["room"] = c["rid"].map(Dd["room"])
    for k in ("request_received_ts", "forward_entry_time", "prefill_finished_time", "request_finished_ts"): c["p_" + k] = c["room"].map(P[k])
    for k in ("request_received_ts", "forward_entry_time", "request_finished_ts"): c["d_" + k] = c["rid"].map(Dd[k])
    c["wait_sched_ms"] = (c["p_forward_entry_time"] - c["p_request_received_ts"]) * 1e3
    c["forward_ms"] = (c["p_prefill_finished_time"] - c["p_forward_entry_time"]) * 1e3
    # KV stage = decode start - prefill finished.  The prefill server's own request_finished_ts is only updated when its
    # event loop polls the inflight queue, i.e. after the forward pass it is in (up to ~0.8 s late behind an 8 k chunk), so
    # it overstates the KV stage; the decode server admits a request within one decode iteration (~11 ms) of the KV's
    # arrival.  Cross-node clock skew: idle-arrival median of (decode start - prefill request_finished) is -0.6 ms.
    c["kv_stage_sender_ms"] = (c["p_request_finished_ts"] - c["p_prefill_finished_time"]) * 1e3
    c["kv_stage_ms"] = (c["d_forward_entry_time"] - c["p_prefill_finished_time"]) * 1e3
    c["decode_gap_ms"] = (c["d_forward_entry_time"] - c["p_request_finished_ts"]) * 1e3
    c["server_ttft_ms"] = (c["d_forward_entry_time"] - c["p_request_received_ts"]) * 1e3
    c["run"] = f"{os.path.basename(d)}:{cond}"
    c["bucket"] = c["prompt_tokens"].map(lambda p: 512 if p < 1000 else (2048 if p < 5000 else 8192))
    # what was the previous long request doing when this one arrived?  (prefill server clock)
    c = c.sort_values("p_request_received_ts").reset_index(drop=True)
    longs = c[c["bucket"] == 8192]
    state, gap = [], []
    for _, r in c.iterrows():
        t = r["p_request_received_ts"]; prev = longs[longs["p_request_received_ts"] < t]
        if len(prev) == 0: state.append("idle"); gap.append(np.nan); continue
        L = prev.iloc[-1]
        if t < L["p_forward_entry_time"]: state.append("long_queued")
        elif t < L["p_prefill_finished_time"]: state.append("long_prefill")
        elif t < L["p_request_finished_ts"]: state.append("long_transfer")
        else: state.append("idle")
        gap.append((t - L["p_request_received_ts"]))
    c["arrival_state"], c["gap_after_long_s"] = state, gap
    return c

frames = []
for spec in DIRS:
    d, cond = spec.split(":")
    if os.path.exists(f"{d}/{cond}.csv") and os.path.exists(f"{d}/{cond}_prefill.log"): frames.append(load(d, cond))
R = pd.concat(frames, ignore_index=True)
cols = ["run", "idx", "prompt_tokens", "bucket", "arrival_state", "gap_after_long_s", "ttft_ms", "server_ttft_ms", "wait_sched_ms", "forward_ms", "kv_stage_ms", "kv_stage_sender_ms", "decode_gap_ms", "late_ms"]
R[cols].to_csv(f"{PROC}/p2_rq5_timeline_requests.csv", index=False)
md = ["# RQ5: where a request waits in the uncontended Qwen3-8B P/D stack (frozen Della runs)\n",
      f"Runs: {sorted(R['run'].unique())}; {len(R)} requests. Stages from the SGLang Finish lines (prefill: received -> forward entry -> prefill finished -> request finished = KV sent; decode: forward entry = decode start).\n"]
def agg(g):
    return pd.Series({"n": len(g), "ttft_med": g["ttft_ms"].median(), "ttft_p90": g["ttft_ms"].quantile(.9), "ttft_max": g["ttft_ms"].max(),
                      "wait_sched_med": g["wait_sched_ms"].median(), "wait_sched_p90": g["wait_sched_ms"].quantile(.9), "wait_sched_max": g["wait_sched_ms"].max(),
                      "forward_med": g["forward_ms"].median(), "forward_p90": g["forward_ms"].quantile(.9),
                      "kv_stage_med": g["kv_stage_ms"].median(), "kv_stage_p90": g["kv_stage_ms"].quantile(.9), "kv_stage_max": g["kv_stage_ms"].max(),
                      "kv_sender_view_med": g["kv_stage_sender_ms"].median(), "kv_sender_view_p90": g["kv_stage_sender_ms"].quantile(.9)})
T = R.groupby(["bucket", "arrival_state"]).apply(agg).reset_index()
md.append("## Stage decomposition by prompt length and by what the previous 8 k request was doing at arrival (ms)\n"); md.append(T.to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
# attribution for the slow short requests: excess over the idle median of each stage
S = R[(R["bucket"] == 512)]
idle = S[S["arrival_state"] == "idle"][["wait_sched_ms", "forward_ms", "kv_stage_ms", "ttft_ms"]].median()
slow = S[S["ttft_ms"] > 150].copy()
for k in ("wait_sched_ms", "forward_ms", "kv_stage_ms", "ttft_ms"): slow["x_" + k] = slow[k] - idle[k]
md.append(f"## 512-token requests with first token > 150 ms (n = {len(slow)} of {len(S)}): excess of each stage over the idle-arrival median\n")
md.append(f"idle-arrival medians (ms): " + ", ".join(f"{k} {idle[k]:.1f}" for k in idle.index) + "\n")
A = slow.groupby("arrival_state").agg(n=("idx", "size"), x_ttft_med=("x_ttft_ms", "median"), x_wait_sched_med=("x_wait_sched_ms", "median"), x_wait_sched_p90=("x_wait_sched_ms", lambda s: s.quantile(.9)), x_forward_med=("x_forward_ms", "median"), x_forward_p90=("x_forward_ms", lambda s: s.quantile(.9)), x_kv_med=("x_kv_stage_ms", "median"), x_kv_p90=("x_kv_stage_ms", lambda s: s.quantile(.9)), x_kv_max=("x_kv_stage_ms", "max")).reset_index()
md.append(A.to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
tot = slow[["x_wait_sched_ms", "x_forward_ms", "x_kv_stage_ms"]].clip(lower=0).sum()
# the same attribution for ALL requests whose first token exceeds the idle median of their length by > 100 ms
idle_b = R[R["arrival_state"] == "idle"].groupby("bucket")[["wait_sched_ms", "forward_ms", "kv_stage_ms", "ttft_ms"]].median()
X = R.join(idle_b, on="bucket", rsuffix="_idle")
for k in ("wait_sched_ms", "forward_ms", "kv_stage_ms", "ttft_ms"): X["x_" + k] = X[k] - X[k + "_idle"]
XS = X[X["x_ttft_ms"] > 100]
B = XS.groupby("bucket").agg(n=("idx", "size"), x_ttft_med=("x_ttft_ms", "median"), x_wait_sched_med=("x_wait_sched_ms", "median"), x_forward_med=("x_forward_ms", "median"), x_kv_med=("x_kv_stage_ms", "median"), x_kv_p90=("x_kv_stage_ms", lambda s: s.quantile(.9)), x_kv_max=("x_kv_stage_ms", "max"),
                            share_sched=("x_wait_sched_ms", lambda s: s.clip(lower=0).sum()), share_fwd=("x_forward_ms", lambda s: s.clip(lower=0).sum()), share_kv=("x_kv_stage_ms", lambda s: s.clip(lower=0).sum())).reset_index()
tot_b = B[["share_sched", "share_fwd", "share_kv"]].sum(axis=1)
for c_ in ("share_sched", "share_fwd", "share_kv"): B[c_] = (100 * B[c_] / tot_b).round(0)
md.append(f"## All requests more than 100 ms slower than the idle-arrival median of their length (n = {len(XS)} of {len(R)}): excess per stage and share of the summed excess (%)\n")
md.append(B.to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
md.append("Share of the summed excess over all slow 512-token requests: " + ", ".join(f"{k.replace('x_', '').replace('_ms', '')} {100 * v / tot.sum():.0f} %" for k, v in tot.items()) + "\n")
md.insert(3, "KV stage = decode-side forward entry minus prefill finished (the prefill server's own request_finished_ts lags by up to one forward pass because the inflight queue is polled between iterations; both views are in the CSV).\n")
md.append("## Reading\n")
md.append("A short request that arrives while an 8 k request's prefill chunk (8192 tokens, ~0.78 s on one A100) is in the forward pass is not admitted until that forward ends: the prefill event loop polls the bootstrap queue between iterations and chunked prefill (chunked_prefill_size = 8192, no mixed chunk) does not co-batch it into the running chunk. Its own KV send then queues behind the tail of the long request's 1.15 GB transfer in the single FIFO sender worker (the kv_stage excess). The table quantifies the two shares; the uncontended short-request bimodality reported in DELLA_REPORT §5.4 as 'FIFO in the KV sender' is therefore corrected here (see p2 report).\n")
open(f"{PROC}/p2_rq5_timeline_summary.md", "w").write("\n".join(md)); print("\n".join(md))
