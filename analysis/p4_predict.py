"""p4_predict.py — Phase IV: PROSPECTIVE predictions for the multi-tenant replay (written before the held-out outputs are read).

Setting (slurm/p4_multi.sbatch): tenant A = standard mix (512 / 2 k / 8 k cycling, Poisson 1 req/s, seed 41, 90 s) on its own stack; competitors
B1..B3 = independent Qwen3-8B stacks, 8 k prompts (uniform 8192 chunk -> one 1.15 GB transfer per request after a ~0.7 s prefill), 44 arrivals
each: NATURAL = uniform order statistics per seed (101..103), ALIGNED = A's 8 k arrival times plus every second 2 k arrival.  All KV flows share
N0's sending HCA; receiver = N1 (one source node -> per-QP max-min on the sender is the service law; each engine one lane, A's lane weight 1.3
as fitted in Phase II against NCCL lanes -- here both sides are Mooncake engines, so w = 1 is the prior and 1.3 the alternative).
Model: competitor k's requests run FCFS through its own prefill (Model C profile, chunk 8192) and release S_B = 8219 x 144 KiB at the forward's
end; active competitor sends share the wire equally with each other (ignoring A's small effect on them); A's available rate while n competitor
sends are active is C w / (w + n).  A's isolated reference is C/2 (one competitor) or C/4 (three) throughout.  Schedules: uniform 2048,
uniform 1024, geometric 8192 -> 1024 (ratio 0.5).  Outputs per (competitor set, schedule): predicted first-token excess over the paced
reference (8 k / 2 k / 512 medians, tokens beyond 50 ms), predicted ABSOLUTE first-token p50 / p95 (A unpaced in the shared run vs the paced
reference), and the predicted overlap = fraction of A's transfer time during which >= 1 competitor send is active.  -> processed_results/p4_pred.{csv,md}
"""
import os, sys, json, glob, random, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import PROC
import p3_models as M
from p3_shape import plan_tail, load_profiles
from p3_allowance import PiecewiseService
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = float(os.environ.get("DNF_P4_C_GBPS", "12.2")) * 1e9; DUR = 90.0; KV = M.KV_PER_TOKEN; S_B = (8192 + 27) * KV

def trace_A(seed=41, rate=1.0, dur=DUR, lens=(512, 2048, 8192)):
    rng = random.Random(seed); t = 0.0; out = []; i = 0
    while True:
        t += rng.expovariate(rate)
        if t > dur: break
        out.append(dict(t_arr=t, prompt_len=lens[i % 3] + 27, bucket=lens[i % 3])); i += 1
    return out

def comp_arrivals(A):
    arr = [r["t_arr"] for r in A]; eight = arr[2::3]; two = arr[1::3]; ali = sorted(eight + two[::2]); n = len(ali)
    nat = {}
    for s in (101, 102, 103):
        r = random.Random(s); nat[s] = sorted(r.uniform(0.5, DUR) for _ in range(n))   # one generator per seed (as in p4_multi.sbatch)
    return nat, ali

def comp_sends(arrivals, prof):
    """FCFS prefill of 8 k requests on one competitor stack -> list of (t_ready) KV release times"""
    busy = -1e9; out = []
    fwd = sum(M.fwd_ms(prof, n, x) for n, x in zip(M.chunk_plan(8219, 8192), np.cumsum([0] + M.chunk_plan(8219, 8192)[:-1]))) / 1e3
    for t in arrivals:
        s = max(t, busy); busy = s + fwd; out.append(busy)
    return out

def service_for_A(release_lists, w):
    """competitor sends: each releases S_B at t_ready; active sends share the wire equally (processor sharing); returns A's piecewise rate intervals
    [(t0, t1, rate_A)] with rate_A = C w / (w + n_active)"""
    ev = sorted((t, S_B) for L in release_lists for t in L)
    # simulate processor sharing among competitor transfers to get their active intervals
    t = 0.0; active = []; segs = []; i = 0; guard = 0
    while (i < len(ev) or active) and guard < 200000:
        guard += 1
        t_next_arr = ev[i][0] if i < len(ev) else float("inf")
        if not active: t = t_next_arr; active.append([ev[i][1]]); i += 1; continue
        n = len(active); rate = C / n; rem_min = min(a[0] for a in active); t_fin = t + rem_min / rate
        t_end = min(t_fin, t_next_arr)
        segs.append((t, t_end, C * w / (w + n)))
        for a in active: a[0] -= (t_end - t) * rate
        active = [a for a in active if a[0] > 1.0]; t = t_end   # bytes remaining
        if t_next_arr <= t_fin + 1e-9 and i < len(ev): active.append([ev[i][1]]); i += 1
    return segs

def main():
    prof = load_profiles()[8192]; A = trace_A(); nat, ali = comp_arrivals(A)
    rows = []
    for w in (1.0, 1.3):
        for label, comps, share in (("nat1", [nat[101]], 0.5), ("nat3", [nat[101], nat[102], nat[103]], 0.25), ("ali3", [ali, ali, ali], 0.25)):
            rel = [comp_sends(a, prof) for a in comps]; segs = service_for_A(rel, w); sv = PiecewiseService(segs, C)
            for kind, cmax, tail, ratio in (("uniform", 2048, 0, 0), ("uniform", 1024, 0, 0), ("geo", 8192, 1024, 0.5)):
                orig = M.chunk_plan
                M.chunk_plan = (lambda L, chunk, _cm=cmax, _t=tail, _r=ratio: plan_tail(L, _cm, _t, _r)) if kind != "uniform" else orig
                iso = M.simulate_trace(A, cmax, prof, M.Service(C * share, 0.0, [(0.0, 1.0, C * share)]), collapsed=False)
                mt = M.simulate_trace(A, cmax, prof, sv, collapsed=False)
                alone = M.simulate_trace(A, cmax, prof, M.Service(C, 0.0, [(0.0, 1.0, C)]), collapsed=False)
                M.chunk_plan = orig
                d = np.array([(m_["first"] - i_["first"]) * 1e3 for m_, i_ in zip(mt, iso)]); b = np.array([r["bucket"] for r in A])
                ttft_mt = np.array([m_["first"] - r["t_arr"] for m_, r in zip(mt, A)]) * 1e3; ttft_iso = np.array([i_["first"] - r["t_arr"] for i_, r in zip(iso, A)]) * 1e3; ttft_alone = np.array([x["first"] - r["t_arr"] for x, r in zip(alone, A)]) * 1e3
                # overlap: fraction of A's KV transfer time (per request: kv start -> first) during which a competitor send is active
                ov = []
                for m_ in mt:
                    t0, t1 = m_.get("kv_start", m_["first"]), m_["first"]
                    if t1 <= t0: continue
                    busy = sum(max(0.0, min(t1, s1) - max(t0, s0)) for s0, s1, r in segs); ov.append(busy / (t1 - t0))
                name = f"{kind}-{cmax}" + (f"-tail{tail}" if tail else "")
                rows.append(dict(w=w, comps=label, share=share, schedule=name, excess_8k_med=np.median(d[b == 8192]), excess_2k_med=np.median(d[b == 2048]), excess_512_med=np.median(d[b == 512]),
                                 excess_p90=np.percentile(d, 90), frac_req_gt50=float((d > 50).mean()), frac_req_gt100=float((d > 100).mean()),
                                 ttft_p50_shared=np.median(ttft_mt), ttft_p95_shared=np.percentile(ttft_mt, 95), ttft_p50_ref=np.median(ttft_iso), ttft_p95_ref=np.percentile(ttft_iso, 95), ttft_p50_alone=np.median(ttft_alone),
                                 overlap_mean=np.mean(ov) if ov else np.nan, comp_busy_frac=sum(s1 - s0 for s0, s1, r in segs) / DUR))
    R = pd.DataFrame(rows); R.to_csv(f"{PROC}/p4_pred.csv", index=False)
    md = [f"# Phase IV prospective predictions (Model C; C = {C/1e9:.1f} GB/s; A seed 41; competitors 44 x 8 k each; written before the data)\n",
          "comps: nat1 = one natural competitor (A's share C/2), nat3 = three natural (C/4), ali3 = three aligned to A's 8 k arrivals (C/4).  excess = first token vs the paced reference; frac_req_gt50 = requests beyond 50 ms (token fractions in the serving data are ~ this); ttft in ms; overlap_mean = fraction of A's transfer time with >= 1 competitor send active; comp_busy_frac = fraction of the run with any competitor send active.\n",
          R.to_string(index=False, float_format=lambda x: f"{x:.3f}"), ""]
    open(f"{PROC}/p4_pred.md", "w").write("\n".join(md)); print("\n".join(md))

if __name__ == "__main__":
    main()
