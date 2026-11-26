"""p3_chunk.py — Phase III C1/C3/C5: prefill chunk size x context length — compute, exposed communication, overlap, interference.

Input: plan directories results/della_p3/raw_results/p3_chunk_<suffix>/ (slurm/p3_serving.sbatch plan `chunk`): per stack c<N>
the open-loop long-prompt sequence (tenants L{rep}_{len}, len in 2048 / 8192 / 16384 / 32768, one request each, 7 s apart) as
L_full_c<N> (alone, unpaced), L_half_c<N> (alone, KV sender paced to C/2 = the isolated reference), L_qp4_c<N> (4-QP neighbour), and
the standard Poisson trace B_half_c<N> / D_nicqp4_c<N>.
Per request (from the client row, the prefill/decode Finish and ReqTimeStats lines and the KV-sender log, p2_common.load_condition):
  n_chunks, forward_ms (first forward entry -> prefill finished), per-chunk transfer windows (wall), kv_stage_ms (prefill finished ->
  decode forward entry, i.e. the EXPOSED communication on the critical path, destination-side event), hidden_ms (communication time
  that overlapped the prefill: sum of transfer windows before prefill_finished), overlap_frac = hidden / (hidden + exposed),
  sender_wait_ms (per chunk: start - max(compute end of that chunk, previous transfer end); compute end from L_full's same request),
  decode transfer_duration (decode-side ReqTimeStats), ttft, and under the neighbour Delta_first = ttft - ttft(L_half).
Outputs: processed_results/p3_chunk_long.csv (one row per request), p3_chunk_long_summary.md (per chunk x prompt length), figure
fig_p3_4_chunk.png (exposed KV vs chunk; forward vs chunk; Delta under 4 QPs vs chunk; overlap fraction) and fig_p3_6_timeline.png
(compute / communication timelines for one 32 k request at each chunk size, alone and under the neighbour).
"""
import os, sys, glob, json, re, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, PLOTS
from p2_common import load_condition
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
KV = 144 * 1024

def chunk_rows(D, cond, chunk, full=None):
    df = load_condition(cond, D)
    if df is None or not len(df): return []
    out = []
    for _, r in df.iterrows():
        if not isinstance(r.get("kv_main_json", None), str) or pd.isna(r.get("p_forward_entry_time", np.nan)): continue
        m = json.loads(r["kv_main_json"]); fe = r["p_forward_entry_time"]; pf = r["p_prefill_finished_time"]
        hidden = sum(max(0.0, min(x["t1"], pf) - x["t0"]) for x in m); exposed = r.get("kv_stage_ms", np.nan)
        comm = sum(x["t1"] - x["t0"] for x in m)
        waits = []
        if full is not None and (r["tenant"], r["idx"]) in full.index:
            fm = json.loads(full.loc[(r["tenant"], r["idx"])]["kv_main_json"]); ffe = full.loc[(r["tenant"], r["idx"])]["p_forward_entry_time"]
            if len(fm) == len(m):
                prev_end = -1e9
                for j, (x, fx) in enumerate(zip(m, fm)):
                    g = fe + (fx["t0"] - ffe)        # compute end of chunk j (from the unpaced run: transfer starts when compute ends, sender idle)
                    waits.append(max(0.0, x["t0"] - max(g, prev_end)) * 1e3); prev_end = x["t1"]
        out.append(dict(cond=cond, chunk=chunk, tenant=r["tenant"], idx=int(r["idx"]), prompt_tokens=int(r["prompt_tokens"]), bucket=int(r["bucket"]), n_chunks=len(m), ttft_ms=r["ttft_ms"], forward_ms=(pf - fe) * 1e3, wait_sched_ms=r.get("wait_sched_ms", np.nan),
                        kv_stage_ms=exposed, hidden_ms=hidden * 1e3, comm_ms=comm * 1e3, overlap_frac=hidden * 1e3 / (hidden * 1e3 + exposed) if (not pd.isna(exposed) and hidden * 1e3 + exposed > 0) else np.nan,
                        kv_rate_gbps=r.get("kv_rate_gbps", np.nan), d_transfer_ms=r.get("d_transfer_duration", np.nan), sender_wait_sum_ms=sum(waits) if waits else np.nan, sender_wait_max_ms=max(waits) if waits else np.nan, kv_bytes_MB=r.get("kv_bytes", np.nan) / 1e6 if not pd.isna(r.get("kv_bytes", np.nan)) else np.nan,
                        chunks_json=json.dumps([dict(t0=round((x["t0"] - fe) * 1e3, 1), t1=round((x["t1"] - fe) * 1e3, 1), MB=round(x["b"] / 1e6)) for x in m]), prefill_finished_ms=(pf - fe) * 1e3, decode_entry_ms=(r["d_forward_entry_time"] - fe) * 1e3 if not pd.isna(r.get("d_forward_entry_time", np.nan)) else np.nan))
    return out

rows = []
for D in sorted(glob.glob(f"{RAW}/p3_chunk*")):
    for f in sorted(glob.glob(f"{D}/L_full_c*.csv")):
        mm = re.search(r"L_full_c(\d+)\.csv$", f)
        if not mm: continue   # .tokens.csv / .kvlog.csv companions
        c = int(mm.group(1))
        full = load_condition(f"L_full_c{c}", D)
        full = full.set_index(["tenant", "idx"]) if full is not None and len(full) else None
        for cond in (f"L_full_c{c}", f"L_half_c{c}", f"L_qp4_c{c}"):
            if os.path.exists(f"{D}/{cond}.csv"): rows += chunk_rows(D, cond, c, full)
R = pd.DataFrame(rows)
if not len(R): print("no chunk plan data under", RAW); sys.exit(0)
R["kind"] = R["cond"].str.extract(r"L_(\w+?)_c")[0]
# open-loop schedule check: a request that waited > 50 ms for admission arrived while the previous (32 k) request's prefill was still
# running (7 s spacing is too short for 32 k prompts at chunk sizes <= 1024); such rows are kept but excluded from the per-cell medians
R["clean"] = R["wait_sched_ms"].fillna(0) <= 50
ANOMALY = {("L_qp4_c1024", "L2_16384")}   # processed_results/ANOMALIES.md: egress collapse with a foreign inbound stream on a shared node
R.loc[[(c_, t_) in ANOMALY for c_, t_ in zip(R["cond"], R["tenant"])], "clean"] = False
# Delta under the neighbour vs the isolated (paced) reference, same tenant
H = R[R["kind"] == "half"].set_index(["chunk", "tenant", "idx"])
R["delta_first_ms"] = [r["ttft_ms"] - H.loc[(r["chunk"], r["tenant"], r["idx"])]["ttft_ms"] if (r["chunk"], r["tenant"], r["idx"]) in H.index else np.nan for _, r in R.iterrows()]
R.to_csv(f"{PROC}/p3_chunk_long.csv", index=False)
S = R[R["clean"]].groupby(["chunk", "kind", "bucket"]).agg(n=("idx", "size"), n_chunks=("n_chunks", "median"), ttft=("ttft_ms", "median"), forward=("forward_ms", "median"), kv_stage=("kv_stage_ms", "median"), hidden=("hidden_ms", "median"), comm=("comm_ms", "median"), overlap=("overlap_frac", "median"), kv_rate=("kv_rate_gbps", "median"), sender_wait_max=("sender_wait_max_ms", "median"), d_transfer=("d_transfer_ms", "median"), delta_first=("delta_first_ms", "median"), delta_first_max=("delta_first_ms", "max")).reset_index()
md = ["# Phase III C — prefill chunk size x context length (open-loop long-prompt sequence; medians of 3 requests per cell)\n",
      f"Rows with an admission wait > 50 ms (arrived during the previous request's prefill: {int((~R['clean']).sum())} of {len(R)}) are excluded from the medians.  kind: full = alone unpaced; half = alone, KV paced to C/2 (isolated reference); qp4 = 4-QP neighbour.  kv_stage = exposed communication on the critical path (prefill finished -> decode forward entry, destination-side); hidden = communication overlapping the prefill; overlap = hidden / (hidden + exposed); sender_wait_max = largest per-chunk wait of a transfer behind the previous one (sender FIFO backlog); delta_first = first token vs the isolated reference of the same request.\n",
      S.to_string(index=False, float_format=lambda x: f"{x:.1f}"), ""]
open(f"{PROC}/p3_chunk_long_summary.md", "w").write("\n".join(md)); print("\n".join(md))
# ---- figure 4
fig, axes = plt.subplots(1, 4, figsize=(17, 4))
for bk, g in S[S["kind"] == "half"].groupby("bucket"):
    g = g.sort_values("chunk"); axes[0].plot(g["chunk"], g["kv_stage"], marker="o", label=f"{bk} tokens")
    axes[3].plot(g["chunk"], g["overlap"], marker="o", label=f"{bk} tokens")
for bk, g in S[S["kind"] == "full"].groupby("bucket"):
    g = g.sort_values("chunk"); axes[1].plot(g["chunk"], g["forward"], marker="o", label=f"{bk} tokens")
for bk, g in S[S["kind"] == "qp4"].groupby("bucket"):
    g = g.sort_values("chunk"); axes[2].plot(g["chunk"], g["delta_first"], marker="o", label=f"{bk} tokens (median)"); axes[2].plot(g["chunk"], g["delta_first_max"], marker=".", ls=":", color=axes[2].lines[-1].get_color())
for ax, yl, tt in zip(axes, ("exposed KV stage at C/2 (ms)", "prefill forward time, alone (ms)", "first-token excess under a 4-QP neighbour vs own C/2 reference (ms)", "fraction of communication hidden behind the prefill (at C/2)"), ("Exposed communication vs chunk size", "Compute cost vs chunk size", "Interference exposure vs chunk size (median solid, max dotted)", "Compute-communication overlap")):
    ax.set_xscale("log", base=2); ax.set_xlabel("prefill chunk size (tokens)"); ax.set_ylabel(yl); ax.set_title(tt); ax.legend(fontsize=7)
fig.suptitle("Qwen3-8B, SGLang + Mooncake over HDR100 GPUDirect; open-loop 2 k / 8 k / 16 k / 32 k prompts (3 each per cell); one job per chunk-size pair", fontsize=8)
fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_4_chunk.png"); plt.close(fig)
# ---- figure 6: timelines for the largest prompt, per chunk size, alone (half) and under the neighbour
T = R[(R["bucket"] == R["bucket"].max()) & (R["idx"] == 0) & R["tenant"].str.startswith("L1_")]
chunks = sorted(T["chunk"].unique())
if len(chunks):
    fig, axes = plt.subplots(len(chunks), 1, figsize=(12, 1.6 * len(chunks) + 1), sharex=True)
    axes = np.atleast_1d(axes)
    for ax, c in zip(axes, chunks):
        for k_, (kind, y, col) in enumerate((("half", 1.0, "C0"), ("qp4", 0.0, "C3"))):
            g = T[(T["chunk"] == c) & (T["kind"] == kind)]
            if not len(g): continue
            r = g.iloc[0]; ch = json.loads(r["chunks_json"])
            ax.barh(y + 0.25, r["prefill_finished_ms"], left=0, height=0.2, color="lightgrey", label="prefill compute" if k_ == 0 else None)
            for x in ch: ax.barh(y, x["t1"] - x["t0"], left=x["t0"], height=0.2, color=col, alpha=.8)
            if not pd.isna(r["decode_entry_ms"]): ax.plot([r["decode_entry_ms"]], [y - 0.2], marker="v", color=col)
            ax.text(-5, y, kind if kind != "half" else "alone, C/2", ha="right", va="center", fontsize=7)
        ax.set_yticks([]); ax.set_ylim(-0.5, 1.6); ax.set_ylabel(f"chunk {c}", fontsize=8); ax.set_xlim(left=-80)
    axes[-1].set_xlabel("time since prefill forward entry (ms); grey = prefill compute; bars = KV chunk transfers on the wire; triangle = decode admission (first token follows within ~10 ms)")
    axes[0].set_title(f"Compute / communication timelines, {int(T['bucket'].max())}-token prompt, per prefill chunk size (blue: alone at C/2; red: 4-QP neighbour)")
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_6_timeline.png"); plt.close(fig)
print("->", PROC, PLOTS)
