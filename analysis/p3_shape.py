"""p3_shape.py — Phase III H: tail-shaped prefill chunking, evaluated offline with Model C before the serving test (plan `shape`).

Schedule family: chunk sizes from the remaining tokens R: R if R <= tail, else min(max, R - tail)  -> large early chunks, a final chunk
of `tail` tokens.  Compared with uniform chunks (512 ... 8192) on: predicted first-token excess of the standard trace under a saturating
4-QP neighbour and under 250 ms bursts (Model C prospective, per-chunk profile with the context-read term), the fraction of requests
beyond delta, and the compute cost (mean prefill forward per request from the profile; per-chunk overhead a + d n_ctx counted per chunk).
Output: processed_results/p3_shape_pred.csv / .md.  The serving plan `shape` then measures uniform 8192 / 2048 / 1024 and tail schedules
(max 8192, tail 1024 / 512) under the same neighbours against each schedule's own C/2 reference.
"""
import os, sys, json, glob, warnings, itertools
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import PROC
import p3_models as M
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = float(os.environ.get("DNF_P3_C_GBPS", "12.1")) * 1e9; W = float(os.environ.get("DNF_P3_W", "1.3")); NPH = 16

def load_profiles():
    prof = {}
    for f in sorted(glob.glob(f"{PROC}/p3_models*_profile.json")) + sorted(glob.glob(f"{REPO}/results/della_p3/processed_results/p3_models*_profile.json")):
        for k, v in json.load(open(f)).items():
            if v.get("n", 0) < 8: continue
            c = int(v["chunk"])
            if c not in prof or (v.get("max_ctx", 0), v["n"]) > (prof[c].get("max_ctx", 0), prof[c]["n"]): prof[c] = v
    return prof

def plan_tail(L, cmax, tail, ratio=0.0):
    out = []; R = L
    while R > 0:
        n = (R if R <= tail else min(cmax, max(tail, int(R * ratio)))) if ratio > 0 else (R if R <= tail else min(cmax, R - tail)); out.append(n); R -= n
    return out

def main():
    profs = load_profiles(); prof = profs[8192]   # one profile: the per-chunk cost a + b n + c n ctx + d ctx applies to any chunk size (fits agree within 10 %)
    # monkey-patch Model C's chunk plan with the schedule under test
    reqs = M.trace(11, 1.0, [512, 2048, 8192]) if hasattr(M, "trace") else None
    import random
    def trace(seed=11, rate=1.0, dur=90.0, lens=(512, 2048, 8192)):
        rng = random.Random(seed); t = 0.0; out = []; i = 0
        while True:
            t += rng.expovariate(rate)
            if t > dur: break
            out.append(dict(t_arr=t, prompt_len=lens[i % len(lens)] + 27, bucket=lens[i % len(lens)])); i += 1
        return out
    reqs = trace(); r_iso = C / 2.0
    nbs = {"qp4_cont": dict(present=True, k=4, pattern="continuous", on_s=0.0, off_s=0.0, amp_gbps=0.0, pace_gbps=0.0, avg_gbps=C / 1e9, busy_frac=1.0, intervals=[], realized_on_s=1.0, realized_off_s=0.0),
           "qp4_burst250": dict(present=True, k=4, pattern="burst", on_s=0.25, off_s=0.25, amp_gbps=0.0, pace_gbps=0.0, avg_gbps=C / 2e9, busy_frac=0.5, intervals=[], realized_on_s=0.25, realized_off_s=0.25)}
    schedules = [("uniform", c, 0, 0) for c in (8192, 4096, 2048, 1024, 512)] + [("tail", 8192, t, 0) for t in (2048, 1024, 512)] + [("tail", 4096, 1024, 0), ("tail", 4096, 512, 0)] + [("geo", 8192, t, r) for t in (1024, 512) for r in (0.5, 0.35)] + [("geo", 4096, 1024, 0.5)]
    rows = []
    orig_plan = M.chunk_plan
    for kind, cmax, tail, ratio in schedules:
        M.chunk_plan = (lambda L, chunk, _cm=cmax, _t=tail, _r=ratio: plan_tail(L, _cm, _t, _r)) if kind != "uniform" else orig_plan
        chunk_arg = cmax
        fwd = np.mean([sum(M.fwd_ms(prof, n, x) for n, x in zip(M.chunk_plan(r["prompt_len"], chunk_arg), np.cumsum([0] + M.chunk_plan(r["prompt_len"], chunk_arg)[:-1]))) for r in reqs])
        iso = M.simulate_trace(reqs, chunk_arg, prof, M.Service(r_iso, 0.0, [(0.0, 1.0, r_iso)]), collapsed=False)
        row = dict(schedule=f"{kind}-{cmax}" + (f"-tail{tail}" if tail else "") + (f"-r{ratio}" if ratio else ""), kind=kind, cmax=cmax, tail=tail, ratio=ratio, chunks_8k=str(M.chunk_plan(8219, chunk_arg)), mean_forward_ms=fwd, n_chunks_8k=len(M.chunk_plan(8219, chunk_arg)), last_chunk_8k=M.chunk_plan(8219, chunk_arg)[-1], last_chunk_2k=M.chunk_plan(2075, chunk_arg)[-1])
        for name, nb in nbs.items():
            period, segs = M.profile_cyclic(nb, C, W, "prospective", avg_only=False); D = []
            for ph in (np.linspace(0, period, NPH, endpoint=False) if period > 0 else [0.0]):
                sv = M.Service(None, period, segs); mt = M.simulate_trace([dict(x, t_arr=x["t_arr"] + ph) for x in reqs], chunk_arg, prof, sv, collapsed=False)
                D.append([(m_["first"] - ph) - i_["first"] for m_, i_ in zip(mt, iso)])
            D = np.array(D) * 1e3; is8k = np.array([r["bucket"] == 8192 for r in reqs]); is2k = np.array([r["bucket"] == 2048 for r in reqs])
            row[f"{name}_8k_p50"] = np.median(D[:, is8k]); row[f"{name}_2k_p50"] = np.median(D[:, is2k]); row[f"{name}_p90"] = np.percentile(D, 90)
            for dl in (50, 100, 250): row[f"{name}_viol{dl}"] = float((D > dl).mean())
        rows.append(row)
    M.chunk_plan = orig_plan
    R = pd.DataFrame(rows); R.to_csv(f"{PROC}/p3_shape_pred.csv", index=False)
    md = [f"# Tail-shaped prefill chunking — Model C prospective evaluation (C = {C/1e9:.1f} GB/s, w = {W}; standard trace; profile a={prof['a']:.1f} b={prof['b']:.4f} c={prof['c']:.2e} d={prof.get('d',0):.2e})\n",
          "uniform-N: every chunk N tokens; tail-M-tailT: chunks of M tokens, last chunk T.  Cost = mean prefill forward per request; qp4_cont = saturating 4-QP neighbour; qp4_burst250 = 250 ms windows at 50 %.\n", R.to_string(index=False, float_format=lambda x: f"{x:.3f}"), ""]
    open(f"{PROC}/p3_shape_pred.md", "w").write("\n".join(md)); print("\n".join(md))

if __name__ == "__main__":
    main()
