"""p3_allowance.py — Phase III H candidate 1: choose the burst allowance of a tenant-level mediator from the dependency-aware model, and
predict A's isolation for each allowance of plan `tenants` BEFORE looking at the measurements (prospective; nothing from those runs).

Setting (plan tenants): A = standard trace (Poisson 1 req/s, 512 / 2 k / 8 k), 1-QP KV engine, entitlement C/2.  B = second stack, 8 k prompts
at rate_B req/s (seed 23), KV engine with 4 queue pairs, mediated by an aggregate token bucket (rate C/2, burst allowance b bytes).
Model of B's traffic (prospective): B's requests follow its own FCFS prefill (profile of the 8192 stack); each request releases S_B = 1.15 GB
when its forward ends; B's sender serves them FIFO through the bucket: with a full bucket B sends at its lane share r_on (A's view: A gets
r_A,on = C w/(w + k_eff)) until the bucket is empty (the bucket drains at r_on - C/2), then at C/2 (A gets C/2 = its entitlement); the bucket
refills at C/2 while B is idle.  k_eff: Phase II measured the 4-QP KV engine at 7.9 GB/s against a 1-QP neighbour (A at 0.36 C), i.e.
k_eff = w/0.36 - w = 2.3 lanes effectively driven by the engine's two worker threads (not 4).  A's requests then run through Model C
(per-chunk profile, FIFO sender, FCFS admission) with the time-varying service A sees: r_A,on during B's burst phases, C/2 during B's
paced phases, C while B is idle; A's isolated reference is C/2 throughout.  Random phase = B's trace shifted over its own cycle (we use
B's actual arrival sequence with 16 time offsets).
Outputs: processed_results/p3_allowance_pred.csv / .md: per allowance b (0 = unpaced, 32, 100, 200, 300, 450, 600, 1000, 1500 MB) the
predicted fraction of A's requests beyond delta in {25, 50, 100, 250} ms, A's 8 k p50 / p90 excess, B's predicted first-token cost (its
transfer time under the bucket vs alone), and the largest b meeting a 1 % target per delta = the MODEL-CHOSEN allowance.
Also the harness rule of thumb: burst window <= ~half of A's largest fair-share transfer (1.15 GB at C/2 = 190 ms -> <= 95 ms of line-share
bursting -> b <= 95 ms x (r_on - C/2)).
"""
import os, sys, json, glob, random, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import PROC
import p3_models as M
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = float(os.environ.get("DNF_P3_C_GBPS", "12.1")) * 1e9
W = float(os.environ.get("DNF_P3_W", "1.3")); K_EFF = float(os.environ.get("DNF_P3_KEFF", "2.3"))
RATE_B = float(os.environ.get("DNF_P3_B_RATE", "0.7")); LEN_B = int(os.environ.get("DNF_P3_B_LEN", "8192")); NPH = 16; DUR = 90.0
KV = M.KV_PER_TOKEN; S_B = (LEN_B + 27) * KV
r_iso = C / 2.0; r_on_B = C * K_EFF / (W + K_EFF); r_A_on = C * W / (W + K_EFF)

def load_profile(chunk=8192):
    best = None
    for f in sorted(glob.glob(f"{PROC}/p3_models*_profile.json")) + sorted(glob.glob(f"{REPO}/results/della_p3/processed_results/p3_models*_profile.json")):
        for k, v in json.load(open(f)).items():
            if int(v["chunk"]) == chunk and v.get("n", 0) >= 8 and (best is None or (v.get("max_ctx", 0), v["n"]) > (best.get("max_ctx", 0), best["n"])): best = v
    return best or dict(a=19.0, b=0.081, c=7e-6, d=3e-3)

def trace(seed, rate, lens, dur=DUR):
    rng = random.Random(seed); t = 0.0; out = []; i = 0
    while True:
        t += rng.expovariate(rate)
        if t > dur: break
        out.append(dict(t_arr=t, prompt_len=lens[i % len(lens)] + 27, bucket=lens[i % len(lens)])); i += 1
    return out

class PiecewiseService:
    """A's available rate: a sorted list of (t0, t1, rate) intervals; `base` outside them."""
    def __init__(self, iv, base, cap=None): self.iv = iv; self.base = base; self.cap = cap
    def rate_at(self, t):
        lo, hi = 0, len(self.iv)
        while lo < hi:
            m = (lo + hi) // 2
            if self.iv[m][1] <= t: lo = m + 1
            else: hi = m
        if lo < len(self.iv) and self.iv[lo][0] <= t < self.iv[lo][1]: return self.iv[lo][2], self.iv[lo][1]
        return self.base, (self.iv[lo][0] if lo < len(self.iv) else float("inf"))
    def serve(self, S, t_start):
        rem = float(S); t = float(t_start); g = 0
        while rem > 0 and g < 200000:
            g += 1; r, tn = self.rate_at(t); r = min(r, self.cap) if self.cap else r
            dt = rem / r
            if t + dt <= tn: return t + dt
            rem -= (tn - t) * r; t = tn
        return t

def b_intervals(prof_B, b_bytes, shift):
    """B's sender timeline under the bucket: returns [(t0, t1, A's rate)] for B's burst and paced phases, and B's per-request transfer times."""
    reqs = trace(23, RATE_B, [LEN_B]); busy_until = -1e9; free = 0.0; tokens = b_bytes; last_t = 0.0; iv = []; xfer = []
    for r in reqs:
        entry = max(r["t_arr"] + shift, busy_until); g = entry + sum(M.fwd_ms(prof_B, n, x) for n, x in zip(M.chunk_plan(r["prompt_len"], 8192), np.cumsum([0] + M.chunk_plan(r["prompt_len"], 8192)[:-1]))) / 1e3
        busy_until = g
        start = max(g, free); tokens = min(b_bytes, tokens + (start - last_t) * r_iso) if b_bytes > 0 else 0.0   # refill while idle (at the bucket rate)
        rem = S_B; t = start
        if b_bytes <= 0:   # unpaced: the whole transfer at B's lane share
            dt = rem / r_on_B; iv.append((t, t + dt, r_A_on)); t += dt; rem = 0.0
        else:
            # burst phase: B sends at r_on_B while the bucket (draining at r_on_B - r_iso) lasts
            drain = r_on_B - r_iso
            t_burst = tokens / drain if drain > 0 else 0.0; bytes_burst = min(rem, t_burst * r_on_B)
            if bytes_burst > 0: dt = bytes_burst / r_on_B; iv.append((t, t + dt, r_A_on)); t += dt; rem -= bytes_burst; tokens -= dt * drain
            if rem > 0: dt = rem / r_iso; iv.append((t, t + dt, r_iso)); t += dt; rem = 0.0; tokens = 0.0
        xfer.append((t - start) * 1e3); free = t; last_t = t
    return iv, xfer

def main():
    prof = load_profile(8192); reqsA = trace(11, 1.0, [512, 2048, 8192])
    iso = M.simulate_trace(reqsA, 8192, prof, M.Service(r_iso, 0.0, [(0.0, 1.0, r_iso)]), collapsed=False)
    rows = []
    for b_mb in (0, 32, 100, 200, 300, 450, 600, 1000, 1500):
        pass
    for b_mb in (0, 32, 100, 200, 300, 450, 600, 1000, 1500):
        D = []; xf = []
        for ph in np.linspace(0, 1.0 / RATE_B, NPH, endpoint=False):
            iv, xfer = b_intervals(prof, b_mb * 1e6, ph); sv = PiecewiseService(iv, C)
            mt = M.simulate_trace(reqsA, 8192, prof, sv, collapsed=False)
            D.append([(m_["first"] - i_["first"]) * 1e3 for m_, i_ in zip(mt, iso)]); xf += xfer
        D = np.array(D); is8k = np.array([r["bucket"] == 8192 for r in reqsA])
        x_alone = S_B / C * 1e3
        row = dict(burst_mb=b_mb, burst_window_ms=(b_mb * 1e6 / (r_on_B - r_iso) * 1e3 if b_mb else np.nan), A_p50=np.median(D), A_p90=np.percentile(D, 90), A8k_p50=np.median(D[:, is8k]), A8k_p90=np.percentile(D[:, is8k], 90),
                   B_xfer_med_ms=np.median(xf), B_xfer_cost_ms=np.median(xf) - x_alone)
        for dl in (25, 50, 100, 250): row[f"A_viol{dl}"] = float((D > dl).mean())
        rows.append(row)
    R = pd.DataFrame(rows)
    md = [f"# Model-chosen burst allowance for the mediator of tenant B (prospective; C = {C/1e9:.1f} GB/s, w = {W}, k_eff = {K_EFF}, B at {RATE_B} req/s x {LEN_B}-token prompts, S_B = {S_B/1e9:.2f} GB)\n",
          f"A's view: r_A,on = {r_A_on/1e9:.2f} GB/s during B's burst phases, C/2 = {r_iso/1e9:.2f} during B's paced phases, C while B is idle; B's lane share r_on = {r_on_B/1e9:.2f} GB/s.  burst_window = how long B can send at its lane share from a full bucket.\n",
          R.to_string(index=False, float_format=lambda x: f"{x:.3f}"), ""]
    for dl in (25, 50, 100, 250):
        ok = R[(R["burst_mb"] > 0) & (R[f"A_viol{dl}"] <= 0.01)]
        md.append(f"* delta = {dl} ms, target 1 %: largest allowance meeting it = {int(ok['burst_mb'].max()) if len(ok) else 'none'} MB" + (f" (window {ok['burst_window_ms'].max():.0f} ms; B's transfer cost there {ok.sort_values('burst_mb').iloc[-1]['B_xfer_cost_ms']:.0f} ms)" if len(ok) else ""))
    t8 = (8192 + 27) * KV / r_iso * 1e3   # A's largest transfer (1.15 GB) at its entitlement
    md.append(f"* harness rule of thumb: window <= half of A's largest fair-share transfer ({t8:.0f} ms) = {t8/2:.0f} ms -> b <= {t8/2/1e3*(r_on_B - r_iso)/1e6:.0f} MB")
    tag = os.environ.get("DNF_P3_TAG", "p3_allowance_pred")
    R.to_csv(f"{PROC}/{tag}.csv", index=False); open(f"{PROC}/{tag}.md", "w").write("\n".join(md)); print("\n".join(md))

if __name__ == "__main__":
    main()
