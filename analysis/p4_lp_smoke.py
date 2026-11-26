"""p4_lp_smoke.py — Phase IV step 4: did layer-pipelined KV transfer (SGLang fork branch, venv sglang-lp) engage, and did it change outputs?

Inputs: results/della_p4/raw_results/p4_lp_smoke/{lp0_c8192,lp1_c8192,lp1_c2048,lp0_c2048}.csv (client), texts_<tag>.json (greedy outputs for
the equality check), metrics_<tag>_{before,after}.txt (prefill /metrics: sglang:kv_transfer_layer_group_chunks_total is > 0 only when LP shipped
layer groups), <tag>_prefill.log (ReqTimeStats: forward and transfer durations).  Output: processed_results/p4_lp_smoke.md.
"""
import os, sys, glob, json, re, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC
D = f"{RAW}/p4_lp_smoke"; md = ["# Layer-pipelined KV transfer smoke test (fork branch clarkliucs/feature/disagg-layer-pipeline-pr @ 2c88fb2; venv sglang-lp)\n"]
if os.path.exists(f"{D}/versions.txt"): md.append("```\n" + open(f"{D}/versions.txt").read().strip() + "\n```\n")
rows = []; texts = {}
for tag in ("lp0_c8192", "lp1_c8192", "lp1_c2048", "lp0_c2048"):
    f = f"{D}/{tag}.csv"
    if not os.path.exists(f): rows.append(dict(stack=tag, launched=False)); continue
    c = pd.read_csv(f); ok = c[c["http_status"] == 200]
    row = dict(stack=tag, launched=True, n=len(c), n_ok=len(ok))
    for L in (8192, 2048):
        g = ok[ok["target_tokens"] == L]
        if len(g): row[f"ttft_{L}_med"] = g["ttft_ms"].median(); row[f"ttft_{L}_min"] = g["ttft_ms"].min()
    m = {}
    mf = f"{D}/metrics_{tag}_after.txt"
    if os.path.exists(mf):
        for line in open(mf):
            mm = re.match(r"(sglang:kv_transfer_layer_group_chunks_total|sglang:kv_transfer_layer_group_ms_count)\S*\s+([0-9.e+]+)", line.strip())
            if mm: m[mm.group(1).split(":")[1]] = float(mm.group(2))
    row.update(lp_chunks_total=m.get("kv_transfer_layer_group_chunks_total", np.nan), lp_groups_count=m.get("kv_transfer_layer_group_ms_count", np.nan))
    # server time stats: forward and KV transfer per request if present
    pl = f"{D}/{tag}_prefill.log"
    if os.path.exists(pl):
        fw, tr = [], []
        for line in open(pl, errors="ignore"):
            a = re.search(r"forward[_ ](?:duration|time)[^0-9]*([0-9.]+)", line); b = re.search(r"transfer[_ ](?:duration|time|latency)[^0-9]*([0-9.]+)", line)
            if a: fw.append(float(a.group(1)))
            if b: tr.append(float(b.group(1)))
        if fw: row["forward_med_s"] = float(np.median(fw))
        if tr: row["transfer_med_s"] = float(np.median(tr))
        row["lp_log_lines"] = sum(1 for line in open(pl, errors="ignore") if re.search(r"layer.?pipeline|layer_group|LP ", line, re.I))
    tf = f"{D}/texts_{tag}.json"
    if os.path.exists(tf): texts[tag] = json.load(open(tf))
    rows.append(row)
R = pd.DataFrame(rows); md += ["## per stack\n", R.to_string(index=False, float_format=lambda x: f"{x:.1f}"), ""]
for a, b in (("lp0_c8192", "lp1_c8192"), ("lp0_c2048", "lp1_c2048")):
    if a in texts and b in texts:
        eq = {L: texts[a].get(L) == texts[b].get(L) for L in texts[a]}
        md.append(f"* greedy outputs {a} vs {b}: identical for prompt lengths {[L for L, v in eq.items() if v]}; DIFFERENT for {[L for L, v in eq.items() if not v]}")
md.append("")
md.append("Verdict rule: LP engaged iff kv_transfer_layer_group_chunks_total > 0 on the LP stacks and 0 on the others; LP is correct iff greedy outputs are identical; the layer-wise comparison in the main experiment is possible only if LP engages with chunked prefill 2048 as well.")
open(f"{PROC}/p4_lp_smoke.md", "w").write("\n".join(md)); print("\n".join(md))
