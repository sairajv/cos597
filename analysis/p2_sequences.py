"""p2_sequences.py — RQ5 controlled sequences (plan sched / chunk, conditions S_*): one request per 'tenant' at an exact time.

Scenarios (tenant names): s0S short alone; s1L long alone; s2 short 0.10 s into the long's prefill; s3 at 0.60 s; s4 at 0.84 s
(during the long's KV transfer); s5 at 0.90 s; s6 three shorts at 0.82/0.85/0.88 s; s7 short 0.30 s + 2 k 0.50 s; s8 short then
long 50 ms later; s9 two longs then a short at 0.95 s; s10 long + shorts at 0.40 / 0.95 s.  For every request: first-token
time, prefill scheduling wait, forward, KV stage (decode start - prefill finished), KV-sender queue wait and on-wire time
(from the sender log), and the excess over the alone reference of its length (s0S / s1L).  Compared across the transfer-order
policies (default / fifo / rr / srtf / edf / slack) and across stacks (chunked_prefill_size 8192 vs 2048).
Output: processed_results/p2_<plan>_sequences.csv, _sequences_summary.md
"""
import os, sys, glob, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS
from p2_common import load_condition
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
PLAN = os.environ.get("DNF_P2_PLAN", "sched"); D = os.environ.get("DNF_P2_DIR") or f"{RAW}/p2_{PLAN}"; TAG = os.environ.get("DNF_P2_TAG", f"p2_{PLAN}")
WIRE = json.load(open(f"{D}/wire.json")) if os.path.exists(f"{D}/wire.json") else {}
conds = sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{D}/S*.csv") if not p.endswith(".tokens.csv"))
rows = []
for cond in conds:
    df = load_condition(cond, D, WIRE)
    if df is None or not len(df): continue
    ref = {"S": df[df["tenant"] == "s0S"], "L": df[df["tenant"] == "s1L"]}
    for _, r in df.iterrows():
        kind = "L" if r["prompt_tokens"] > 5000 else ("M" if r["prompt_tokens"] > 1000 else "S")
        rf = ref.get(kind); base = rf.iloc[0] if rf is not None and len(rf) else None
        rows.append(dict(cond=cond, policy=json.loads(r["ctl"]).get("policy", "") if r["ctl"] else "", scenario=r["tenant"][:3].rstrip("SLM") if r["tenant"][:3] != "s10" else "s10", tenant=r["tenant"], kind=kind, prompt_tokens=r["prompt_tokens"], t_sched=r["t_sched"], late_ms=r["late_ms"],
                         ttft_ms=r["ttft_ms"], ttft_excess_ms=r["ttft_ms"] - base["ttft_ms"] if base is not None else np.nan,
                         wait_sched_ms=r.get("wait_sched_ms", np.nan), forward_ms=r.get("forward_ms", np.nan), kv_stage_ms=r.get("kv_stage_ms", np.nan), kv_wait_est_ms=r.get("kv_wait_est_ms", np.nan), kv_total_ms=r.get("kv_total_ms", np.nan), kv_rate_gbps=r.get("kv_rate_gbps", np.nan),
                         x_wait_sched=r.get("wait_sched_ms", np.nan) - (base.get("wait_sched_ms", np.nan) if base is not None else np.nan), x_forward=r.get("forward_ms", np.nan) - (base.get("forward_ms", np.nan) if base is not None else np.nan), x_kv=r.get("kv_stage_ms", np.nan) - (base.get("kv_stage_ms", np.nan) if base is not None else np.nan),
                         itl_p50_ms=r["itl_p50_ms"], itl_max_ms=r["itl_max_ms"]))
R = pd.DataFrame(rows)
if len(R):
    R.to_csv(f"{PROC}/{TAG}_sequences.csv", index=False)
    md = [f"# RQ5 controlled sequences — plan {PLAN}\n", "Excess = this request minus the same length alone (s0S / s1L) in the same condition; stages in ms (wait_sched: received -> forward entry; forward; kv_stage: prefill finished -> decode start; kv_wait_est = kv_stage - on-wire time; kv_total: sender log).\n"]
    for cond, g in R.groupby("cond"):
        md.append(f"## {cond} (policy {g['policy'].iloc[0]})\n")
        md.append(g[["tenant", "kind", "t_sched", "ttft_ms", "ttft_excess_ms", "wait_sched_ms", "forward_ms", "kv_stage_ms", "kv_wait_est_ms", "kv_total_ms", "kv_rate_gbps", "late_ms"]].to_string(index=False, float_format=lambda x: f"{x:.1f}")); md.append("")
    piv = R[R["kind"] != "L"].pivot_table(index="tenant", columns="cond", values="ttft_excess_ms")
    md.append("## Short / medium requests: first-token excess over alone (ms), by condition\n"); md.append(piv.to_string(float_format=lambda x: f"{x:.0f}")); md.append("")
    pivL = R[R["kind"] == "L"].pivot_table(index="tenant", columns="cond", values="ttft_excess_ms")
    md.append("## Long requests: first-token excess over alone (ms) — the cost of each policy to the long request\n"); md.append(pivL.to_string(float_format=lambda x: f"{x:.0f}")); md.append("")
    open(f"{PROC}/{TAG}_sequences_summary.md", "w").write("\n".join(md)); print("\n".join(md))
    fig, ax = plt.subplots(figsize=(11, 4)); piv.plot(kind="bar", ax=ax); ax.set_ylabel("first-token excess over alone (ms)"); ax.set_title(f"{PLAN}: short requests arriving around a long request, by transfer-order policy"); ax.legend(ncol=4, fontsize=7)
    fig.tight_layout(); fig.savefig(f"{PLOTS}/{TAG}_sequences.png", dpi=150)
else:
    print("no S_* conditions in", D)
