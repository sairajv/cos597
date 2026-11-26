"""p3_optimize.py — Phase III H1: offline configuration search with Model C (no runtime changes).

For a workload (the standard trace: Poisson 1 req/s, 512 / 2 k / 8 k prompts, or a trace given by --trace), a competing tenant
described by (k QPs, average load, burst window) and a token-latency target delta, evaluate every configuration in a grid
  prefill chunk size            {512, 1024, 2048, 4096, 8192}         (compute profile per chunk from p3_models_*_profile.json)
  competing burst allowance     {smooth, 10, 25, 50, 100, 250, 500, 1000 ms}  (the mediator's token-bucket burst size; the neighbour
                                                                       is held to its entitlement on average and may burst up to this)
  tenant entitlement            {1/2 (equal), 2/3}                     (pacing of the neighbour to 1/2 or 1/3 of the wire)
and report, from Model C prospective: predicted token-violation fraction at delta, predicted first-token excess (median, p90), the
prefill throughput cost of the chunk size (mean forward time per request from the profile; a proxy for GPU occupancy), the
communication utilisation (tenant KV bytes + neighbour average over the wire), and whether the configuration satisfies the target
(predicted violation fraction <= --target_frac).  Then: the best FIXED configuration (one chunk size / one allowance that satisfies
the target for every neighbour pattern of the set, at the smallest compute cost) versus the best configuration PER pattern (what a
model-driven selector could choose), and the headroom between them.  Everything here is a model prediction; validated predictions
are those compared with measurements in p3_models (held-out).  Outputs: processed_results/p3_optimize_grid.csv, p3_optimize_summary.md.
"""
import os, sys, json, glob, re, warnings, itertools
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import PROC, PLOTS
import p3_models as M
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = float(os.environ.get("DNF_P3_C_GBPS", "12.0")) * 1e9
W = float(os.environ.get("DNF_P3_W", "1.3"))
NPH = int(os.environ.get("DNF_P3_PHASES", "16"))
DELTAS = [50, 100, 250]
TARGET = float(os.environ.get("DNF_P3_TARGET_FRAC", "0.01"))

def load_profiles():
    """per chunk size: the calibration profile (a, b, c); missing sizes fall back to the nearest measured one"""
    prof = {}
    for f in sorted(glob.glob(f"{PROC}/p3_models*_profile.json")):
        for k, v in json.load(open(f)).items():
            if v.get("n", 0) < 8: continue
            c = int(v["chunk"])   # isolated-run profiles of any plan; prefer the widest context coverage, then more samples
            if c not in prof or (v.get("max_ctx", 0), v["n"]) > (prof[c].get("max_ctx", 0), prof[c]["n"]): prof[c] = v
    return prof

def trace(seed=11, rate=1.0, dur=90.0, lens=(512, 2048, 8192)):
    import random
    rng = random.Random(seed); t = 0.0; out = []; i = 0
    while True:
        t += rng.expovariate(rate)
        if t > dur: break
        out.append(dict(t_arr=t, prompt_len=lens[i % len(lens)] + 27, bucket=lens[i % len(lens)])); i += 1
    return out

def run_model(reqs, chunk, prof, nb, cap_mt=None):
    """Model C prospective: returns array (phases x requests) of first-token excess (ms) and the ISO first-token times"""
    period, segs = M.profile_cyclic(nb, C, W, "prospective", avg_only=False)
    r_iso = C / 2.0
    iso = M.simulate_trace(reqs, chunk, prof, M.Service(r_iso, 0.0, [(0.0, 1.0, r_iso)]), collapsed=False)
    runs = []
    for ph in (np.linspace(0, period, NPH, endpoint=False) if period > 0 else [0.0]):
        sv = M.Service(cap_mt, period, segs); shifted = [dict(x, t_arr=x["t_arr"] + ph) for x in reqs]
        mt = M.simulate_trace(shifted, chunk, prof, sv, collapsed=False)
        runs.append([(m_["first"] - ph) - i_["first"] for m_, i_ in zip(mt, iso)])
    return np.array(runs) * 1e3, iso

def main():
    profs = load_profiles()
    if not profs: print("no calibration profiles under", PROC); return
    chunks = [c for c in (512, 1024, 2048, 4096, 8192)]
    def prof_for(c):
        if c in profs: return profs[c], c
        near = min(profs, key=lambda k: abs(np.log(k / c))); return profs[near], near
    reqs = trace(); KV = M.KV_PER_TOKEN
    kv_bytes = sum(r["prompt_len"] * KV for r in reqs); dur = reqs[-1]["t_arr"]
    patterns = [("smooth", dict(present=True, k=4, pattern="continuous", on_s=0.0, off_s=0.0, amp_gbps=0.0, pace_gbps=C / 2e9, avg_gbps=C / 2e9, busy_frac=1.0, intervals=[], realized_on_s=1.0, realized_off_s=0.0))]
    for wm in (10, 25, 50, 100, 250, 500, 1000):
        patterns.append((f"burst{wm}", dict(present=True, k=4, pattern="burst", on_s=wm / 1e3, off_s=wm / 1e3, amp_gbps=0.0, pace_gbps=0.0, avg_gbps=C / 2e9, busy_frac=0.5, intervals=[], realized_on_s=wm / 1e3, realized_off_s=wm / 1e3)))
    rows = []
    for (pname, nb), c in itertools.product(patterns, chunks):
        prof, used = prof_for(c)
        D, iso = run_model(reqs, c, prof, nb)
        fwd = np.mean([sum(M.fwd_ms(prof, n, x) for n, x in zip(M.chunk_plan(r["prompt_len"], c), np.cumsum([0] + M.chunk_plan(r["prompt_len"], c)[:-1]))) for r in reqs])
        row = dict(pattern=pname, window_ms=(0 if pname == "smooth" else int(pname[5:])), chunk=c, profile_chunk=used, mean_forward_ms=fwd, prefill_busy_frac=fwd * len(reqs) / 1e3 / dur,
                   comm_util=(kv_bytes / dur + nb["avg_gbps"] * 1e9) / C, excess_med=float(np.median(D)), excess_p90=float(np.percentile(D, 90)), excess_max=float(D.max()))
        for dl in DELTAS: row[f"viol{dl}"] = float((D > dl).mean())
        rows.append(row)
    G = pd.DataFrame(rows); G.to_csv(f"{PROC}/p3_optimize_grid.csv", index=False)
    md = [f"# Phase III H1 — offline configuration search with Model C (prospective; C = {C/1e9:.1f} GB/s, w = {W}, {NPH} phases; standard trace, {len(reqs)} requests)\n",
          f"Target: predicted fraction of requests with first-token excess > delta <= {TARGET:.0%}.  Compute cost = mean prefill forward time per request from the per-chunk profile (profiles available for chunk sizes {sorted(profs)}; others use the nearest).  Nothing here is measured; see p3_models for the validated error of the predictions.\n",
          "## grid\n", G.to_string(index=False, float_format=lambda x: f"{x:.3f}"), ""]
    for dl in DELTAS:
        ok = G[G[f"viol{dl}"] <= TARGET]
        md.append(f"## delta = {dl} ms\n")
        # best fixed: a chunk size that satisfies the target for ALL patterns up to a window W_max -> report per W_max the cheapest chunk
        lines = ["| largest competing window allowed (ms) | cheapest chunk size satisfying the target for every window <= that | mean forward (ms) | per-pattern best chunk at that window (model-selected) | mean forward (ms) | headroom (ms) |", "|---|---|---|---|---|---|"]
        for wm in (0, 10, 25, 50, 100, 250, 500, 1000):
            pats = [p for p, _ in patterns if (p == "smooth" or int(p[5:]) <= wm)]
            fixed = None
            for c in sorted(chunks, key=lambda c: G[(G["chunk"] == c)]["mean_forward_ms"].iloc[0]):
                if all(len(ok[(ok["chunk"] == c) & (ok["pattern"] == p)]) for p in pats): fixed = c; break
            sel = ok[ok["pattern"] == (pats[-1])].sort_values("mean_forward_ms")
            sel_c = int(sel["chunk"].iloc[0]) if len(sel) else None
            f_fixed = G[(G["chunk"] == fixed)]["mean_forward_ms"].iloc[0] if fixed else np.nan; f_sel = G[(G["chunk"] == sel_c)]["mean_forward_ms"].iloc[0] if sel_c else np.nan
            lines.append(f"| {wm} | {fixed} | {f_fixed:.0f} | {sel_c} | {f_sel:.0f} | {f_fixed - f_sel:.0f} |")
        md += lines + [""]
    open(f"{PROC}/p3_optimize_summary.md", "w").write("\n".join(md)); print("\n".join(md))

if __name__ == "__main__":
    main()
