"""p3_models.py — Phase III D/E: three predictors of a tenant's first-token excess over its MEASURED isolated fair-share execution,
evaluated on calibration and held-out serving conditions in two modes.

Target.  Per request i of the deterministic trace, Delta_i = T^MT_first(i) - T^ISO_first(i) (ms); T^ISO from the in-stack baseline
(KV sender paced to C/2, no neighbour).  Later tokens follow the first (Phase II: within 2 points), so the fraction of requests with
Delta_i > delta predicts the token-violation fraction V(delta).

Shared service law (per-QP max-min on the shared sending HCA; Della campaign §3.6): against a k-QP neighbour demanding d B/s the tenant
gets  r = C - d  if d <= k C/(w + k), else  C w/(w + k)  (w = the tenant's lane weight; nominal 1, fitted on the calibration set).
Isolated execution: the pacer caps the tenant at r_ISO = C/2.  The tenant's KV sender is ONE FIFO (SGLang: one worker per decode peer),
so every model serves the trace's transfers in order of availability ("account for preceding queued work").

  A  average bandwidth          : the neighbour's demand is its run average (a smooth neighbour); the whole KV of a request becomes
                                  available when its prefill forward ends (no overlap with compute).  X = S / r.
  B  rate + bounded service lag : the neighbour's temporal pattern (on/off windows, in-burst amplitude) as a time-varying rate; the
                                  trace starts at a uniformly random phase -> a DISTRIBUTION of Delta and its maximum (S/r + tau).
                                  Same collapsed KV structure as A.
  C  dependency-aware           : B's service applied per prefill chunk, each chunk available when ITS compute ends (G_j from the
                                  per-chunk compute profile), F_j = max(G_j, F_prev) + X_j, chunks overlap the next chunk's compute;
                                  first token = F_last + decode admission.  Chunk size, context length and arrivals enter here.
Modes.  prospective: forward profile fitted on the calibration isolated runs, FCFS admission simulated from the trace's arrival times
(SGLang admits between batches and a chunked request holds the batch budget), configured neighbour pattern, random phase; nothing
from the predicted execution.  explanatory: the MT run's measured forward-entry times, the isolated run's measured per-chunk compute
of the same request, the MT run's measured sender occupancy by earlier transfers, and the neighbour's realized busy intervals (wall
clock) -> does the service law explain the observed excess, and how does it split into admission / sender queue / service?

Inputs: serving plan directories (results/della_p2/raw_results/p2_*, results/della_p3/raw_results/p3_*).  Outputs under
DNF_RESULTS_DIR/processed_results: p3_models_requests.csv (one row per request), p3_models_conditions.csv, p3_models_summary.md,
p3_models_profile.json; figures fig_p3_models_*.png.
Usage: DNF_P3_SETS='calib:<dir>,<dir>;heldout:<dir>' [DNF_P3_W=auto|1.3] python p3_models.py
"""
import os, sys, glob, json, re, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import PROC, PLOTS, q
from p2_common import load_condition
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 7.5, "figure.dpi": 150})
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KV_PER_TOKEN = 144 * 1024          # Qwen3-8B fp16: 36 layers x 8 KV heads x 128 x 2 B x 2
DELTAS = [25, 50, 100, 250, 500]
TAG = os.environ.get("DNF_P3_TAG", "p3_models")
NPH = int(os.environ.get("DNF_P3_PHASES", "24"))
MODELS = ("A", "B", "C")

# ------------------------------------------------------------------ condition metadata
def stack_of_conditions(D):
    out = {}
    man = os.path.join(os.path.dirname(os.path.dirname(D)), "processed_results", "slurm_manifest.csv")
    if os.path.exists(man):
        for line in open(man):
            m = re.search(r",cond_([^,]+),.*stack=(\w+)", line)
            if m: out[m.group(1)] = m.group(2)
    return out

def chunk_size_of_stack(D, stack):
    f = f"{D}/path_record_{stack}.txt"
    if os.path.exists(f):
        m = re.search(r"--chunked-prefill-size (\d+)", open(f).read())
        if m: return int(m.group(1))
    return 8192

def union_intervals(iv):
    out = []; cur = None
    for a_, c_ in sorted(iv):
        if cur is None or a_ > cur[1]:
            if cur: out.append(tuple(cur))
            cur = [a_, c_]
        else: cur[1] = max(cur[1], c_)
    if cur: out.append(tuple(cur))
    return out

def neighbour_of(D, cond, C):
    """configured + realized neighbour.  Returns dict: present, k, pattern, on_s/off_s (configured; realized_on/off from rows),
    amp_gbps (configured in-burst amplitude, 0 = line rate), pace_gbps, avg_gbps (realized), busy_frac, intervals (wall-clock busy
    intervals, union of message windows), amp_realized_gbps (bytes / busy time)."""
    f = f"{D}/bg_{cond}.json"
    n = dict(present=False, k=0, pattern="none", on_s=0.0, off_s=0.0, amp_gbps=0.0, avg_gbps=0.0, pace_gbps=0.0, busy_frac=0.0, intervals=[], realized_on_s=0.0, realized_off_s=0.0)
    if not os.path.exists(f): return n
    j = json.load(open(f)); B = j.get("B", {}); env = B.get("env", {})
    n.update(present=True, k=int(env.get("NCCL_IB_QPS_PER_CONNECTION", 1)), pattern=B.get("pattern", "continuous"), on_s=float(B.get("burst_s", 0.0)), off_s=float(B.get("idle_s", 0.0)), pace_gbps=float(B.get("pace_gbps", 0.0)), amp_gbps=float(B.get("burst_gbps", 0.0)))
    if n["pattern"] == "arrivals":   # synchronised batches: on = bytes / C, off = period - on
        n["on_s"] = B["bytes"] / C; n["off_s"] = max(0.0, B["period_s"] - n["on_s"]); n["pattern"] = "batches"
    bf = f"{D}/bg_{cond}_B.csv"; mf = f"{D}/bg_{cond}_meta.A.json"
    t0 = json.load(open(mf)).get("t0", 0.0) if os.path.exists(mf) else 0.0
    if os.path.exists(bf):
        b = pd.read_csv(bf); b = b[b["i"] > 0]
        if len(b):
            span = b["t_done"].max() - b["t_issue"].min(); n["avg_gbps"] = b["bytes"].sum() / span / 1e9
            iv = union_intervals(zip(b["t_issue"].values, b["t_done"].values)); busy = sum(c_ - a_ for a_, c_ in iv)
            n["busy_frac"] = busy / span; n["intervals"] = [(a_ + t0, c_ + t0) for a_, c_ in iv]; n["t0"] = t0
            n["amp_realized_gbps"] = b["bytes"].sum() / busy / 1e9 if busy > 0 else n["avg_gbps"]
            if n["pattern"] in ("burst", "batches") and len(iv) > 1:
                # realized on/off: cluster message windows separated by gaps larger than 1/4 of the configured idle time
                gap_thr = 0.25 * max(n["off_s"], 0.004); ons = []; offs = []; cs, ce = iv[0]
                for a_, c_ in iv[1:]:
                    if a_ - ce > gap_thr: ons.append(ce - cs); offs.append(a_ - ce); cs, ce = a_, c_
                    else: ce = c_
                ons.append(ce - cs)
                n["realized_on_s"] = float(np.mean(ons)); n["realized_off_s"] = float(np.mean(offs)) if offs else 0.0
    if n["pattern"] == "continuous":
        n["realized_on_s"] = 1.0; n["realized_off_s"] = 0.0
    if not n["avg_gbps"]:
        n["avg_gbps"] = n["pace_gbps"] if n["pace_gbps"] else (C / 1e9 * (n["on_s"] / (n["on_s"] + n["off_s"]) if (n["on_s"] + n["off_s"]) > 0 else 1.0))
    return n

# ------------------------------------------------------------------ service law and time-varying service
def tenant_rate(C, k, demand, w):
    if k <= 0 or demand <= 0: return C
    share_nb = C * k / (w + k)
    return C - demand if demand <= share_nb else C * w / (w + k)

def profile_cyclic(nb, C, w, mode, avg_only):
    """(period_s, [(from, to, tenant_rate)]) for one cycle; period 0 = constant rate."""
    if not nb["present"]: return 0.0, [(0.0, 1.0, C)]
    k = nb["k"]
    if avg_only:
        return 0.0, [(0.0, 1.0, tenant_rate(C, k, nb["avg_gbps"] * 1e9, w))]
    if nb["pattern"] == "continuous":
        d = (nb["pace_gbps"] * 1e9) if nb["pace_gbps"] else 2 * C   # saturating
        return 0.0, [(0.0, 1.0, tenant_rate(C, k, d, w))]
    on, off = nb["on_s"], nb["off_s"]
    amp = (nb["amp_gbps"] * 1e9) if nb["amp_gbps"] else 2 * C   # configured amplitude (line rate unless paced inside the window)
    if mode == "explanatory":   # realized on/off and realized in-burst amplitude
        if nb.get("realized_on_s"): on = nb["realized_on_s"]; off = nb["realized_off_s"]
        amp = nb.get("amp_realized_gbps", amp / 1e9) * 1e9
    if on <= 0: return 0.0, [(0.0, 1.0, C)]
    return on + off, [(0.0, on, tenant_rate(C, k, amp, w)), (on, on + off, C)]

class Service:
    """time-varying tenant rate: cyclic (prospective) or from realized wall-clock busy intervals (explanatory)."""
    def __init__(self, cap, period=0.0, segs=None, intervals=None, r_on=None, r_off=None):
        self.cap, self.period, self.segs, self.iv, self.r_on, self.r_off = cap, period, segs or [(0.0, 1.0, cap)], intervals, r_on, r_off
    def rate_at(self, t):
        if self.iv is not None:
            # binary search over sorted intervals
            lo, hi = 0, len(self.iv)
            while lo < hi:
                m = (lo + hi) // 2
                if self.iv[m][1] <= t: lo = m + 1
                else: hi = m
            if lo < len(self.iv) and self.iv[lo][0] <= t < self.iv[lo][1]: return self.r_on, self.iv[lo][1]
            nxt = self.iv[lo][0] if lo < len(self.iv) else float("inf")
            return self.r_off, nxt
        if self.period <= 0: return self.segs[0][2], float("inf")
        ph = t % self.period
        if ph >= self.period - 1e-9 or ph < 1e-12: ph = 0.0   # snap float residue at a cycle boundary (otherwise the integrator inches forward by 1e-18)
        for a_, b_, r_ in self.segs:
            if a_ <= ph < b_ - 1e-9: return r_, t + (b_ - ph)
            if abs(ph - b_) < 1e-9: ph = b_   # exactly at a segment end: fall through to the next segment
        return self.segs[0][2], t + (self.period - ph) + self.segs[0][1]
    def serve(self, S, t_start):
        """completion time (absolute) of S bytes starting at t_start."""
        rem = float(S); t = float(t_start); guard = 0
        if self.iv is None and self.period > 0:
            # skip whole cycles analytically (short windows would otherwise cost one loop iteration per 10 ms)
            per_cycle = sum((min(r_, self.cap) if self.cap else r_) * (b_ - a_) for a_, b_, r_ in self.segs)
            if per_cycle > 0 and rem > 2 * per_cycle:
                # align to the start of the current cycle first
                ph = t % self.period; head_t = self.period - ph
                r0, t_next = self.rate_at(t)
                # serve until the end of this cycle segment by segment (bounded by the number of segments), then skip
                served_head = 0.0; tt = t
                while tt < t + head_t - 1e-12:
                    r_, tn = self.rate_at(tt); r_ = min(r_, self.cap) if self.cap else r_; dt = min(tn, t + head_t) - tt; served_head += dt * r_; tt = min(tn, t + head_t)
                if rem > served_head + per_cycle:
                    rem -= served_head; t += head_t
                    n = int((rem - 1e-9) // per_cycle); rem -= n * per_cycle; t += n * self.period
        while rem > 0 and guard < 200000:
            guard += 1; r, t_next = self.rate_at(t); r = min(r, self.cap) if self.cap else r
            if r <= 0: t = t_next; continue
            dt = rem / r
            if t + dt <= t_next: return t + dt
            rem -= (t_next - t) * r; t = t_next
        return t

# ------------------------------------------------------------------ compute profile from the isolated runs
def chunk_plan(prompt_len, chunk):
    sizes = []; done = 0
    while done < prompt_len:
        n = min(chunk, prompt_len - done); sizes.append(n); done += n
    return sizes

def chunk_samples(df, chunk):
    """(n_new, n_ctx, duration_ms) per prefill chunk from the isolated unpaced run: chunk j's compute ends when its KV transfer
    starts (sender idle in the unpaced isolated run; checked: previous transfer ended before this start)."""
    out = []
    for _, r in df.iterrows():
        if pd.isna(r.get("p_forward_entry_time", np.nan)) or not isinstance(r.get("kv_main_json", None), str): continue
        if r.get("wait_sched_ms", 0) > 50: continue    # co-batched / queued requests: entry time is not the start of this request's compute
        m = json.loads(r["kv_main_json"]); sizes = chunk_plan(int(r["prompt_tokens"]), chunk)
        if len(m) != len(sizes) and not (len(m) == len(sizes) - 1 and sizes[-1] < 64): continue   # the tiny remainder chunk's KV may be merged
        ctx = 0; prev = r["p_forward_entry_time"]; prev_end = 0.0
        for j, x in enumerate(m):
            if j > 0 and prev_end > x["t0"] - 0.001: ctx += sizes[j]; prev, prev_end = x["t0"], x["t1"]; continue   # queued behind its own previous chunk: not a compute sample
            out.append((sizes[j], ctx, (x["t0"] - prev) * 1e3)); ctx += sizes[j]; prev, prev_end = x["t0"], x["t1"]
        if len(m) == len(sizes) - 1 and not pd.isna(r.get("p_prefill_finished_time", np.nan)):
            # the trailing remainder chunk (its KV merges into the last transfer): compute = last transfer start -> prefill finished
            out.append((sizes[-1], ctx, (r["p_prefill_finished_time"] - m[-1]["t0"]) * 1e3))
    return out

def fit_profile(samples):
    """chunk forward (ms) = a + b n_new + c n_new n_ctx + d n_ctx.  The d term is the per-chunk cost of reading the context (a 27-token
    remainder chunk takes 36 ms at 8 k and 114 ms at 32 k of context, p3_chunk timelines); without it the trailing remainder chunk's
    duration, which hides the last transfer, is under-estimated for long contexts.  Non-negative least squares by projection."""
    if len(samples) < 8: return dict(a=15.0, b=0.081, c=6e-6, d=3e-3, n=len(samples), rmse=np.nan, max_ctx=0)
    X = np.array([[1.0, s[0], s[0] * s[1], s[1]] for s in samples], float); y = np.array([s[2] for s in samples], float)
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    if (coef < 0).any():   # drop negative terms and refit on the rest
        keep = coef >= 0; c2, *_ = np.linalg.lstsq(X[:, keep], y, rcond=None); coef = np.zeros(4); coef[keep] = c2
    res = y - X @ coef
    return dict(a=float(coef[0]), b=float(coef[1]), c=float(coef[2]), d=float(coef[3]), n=len(samples), rmse=float(np.sqrt(np.mean(res ** 2))), max_ctx=int(max(s[0] + s[1] for s in samples)))

def fwd_ms(prof, n_new, n_ctx):
    return max(2.0, prof["a"] + prof["b"] * n_new + prof["c"] * n_new * n_ctx + prof.get("d", 0.0) * n_ctx)

# ------------------------------------------------------------------ the simulators
def simulate_trace(reqs, chunk, prof, service, collapsed, admission="fcfs", d_dec_ms=10.0):
    """reqs: list of dicts (t_arr [s], prompt_len, entry [optional, explanatory], g_rel [optional: measured chunk-end offsets from entry]).
    Returns per request the first-token time (s, same frame as t_arr) and its decomposition (entry, kv_start, kv_end)."""
    busy_until = -1e9; free = -1e9; out = []
    for r in reqs:
        sizes = chunk_plan(r["prompt_len"], chunk); ctx = np.cumsum([0] + sizes[:-1])
        if r.get("entry") is not None: entry = r["entry"]
        elif admission == "fcfs": entry = max(r["t_arr"], busy_until)
        else: entry = r["t_arr"]
        if r.get("g_rel") is not None and len(r["g_rel"]) == len(sizes): g = [entry + x for x in r["g_rel"]]
        else:
            t = entry; g = []
            for n_new, n_ctx in zip(sizes, ctx): t += fwd_ms(prof, n_new, n_ctx) / 1e3; g.append(t)
        busy_until = g[-1]
        if collapsed:
            chunks = [(g[-1], r["prompt_len"] * KV_PER_TOKEN)]
        else:
            chunks = list(zip(g, [s * KV_PER_TOKEN for s in sizes]))
        if r.get("sender_free") is not None: free = max(free, r["sender_free"])
        F = free; kv_start = None
        for gj, Sj in chunks:
            start = max(gj, F)
            if kv_start is None: kv_start = start
            F = service.serve(Sj, start)
        free = F
        out.append(dict(entry=entry, kv_start=kv_start, kv_end=F, first=F + d_dec_ms / 1e3))
    return out

# ------------------------------------------------------------------ per plan
def process_plan(D, split, w, profiles):
    wire = json.load(open(f"{D}/wire.json")) if os.path.exists(f"{D}/wire.json") else {}
    C = float(wire.get("wire_gbps", 12.2)) * 1e9; r_iso = C / 2.0
    stacks = stack_of_conditions(D); plan = os.path.basename(D)
    conds = sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{D}/*.csv") if not p.endswith(".tokens.csv") and not p.endswith(".kvlog.csv") and "/bg_" not in p and "/warm" not in p and "nicsample" not in p and "calib" not in p and "/kvlog_" not in p)
    frames = {}
    for c in conds:
        try: df = load_condition(c, D, wire)
        except Exception as e: print(f"  skip {c}: {type(e).__name__}", flush=True); continue
        if df is None or not len(df): continue
        df["stack"] = stacks.get(c, "instr"); df["chunk"] = chunk_size_of_stack(D, df["stack"].iloc[0])
        meta = json.load(open(f"{D}/{c}.csv.meta.json")) if os.path.exists(f"{D}/{c}.csv.meta.json") else {}
        df["t0_wall"] = meta.get("t0_wall", np.nan); frames[c] = df
    bases = {}
    for c, df in frames.items():
        ctl = json.loads(df["ctl"].iloc[0]) if df["ctl"].iloc[0] else {}
        if ctl.get("rate_gbps", 0) > 0 and ctl.get("policy", "default") == "default" and not os.path.exists(f"{D}/bg_{c}.json") and (c.startswith("B_") or c.startswith("paced_half")) and "quarter" not in c and "_c8" not in c and "c128" not in c and not re.search(r"_r[0-9.]+_", c) and c.count("_") <= 3:
            st = df["stack"].iloc[0]
            if st not in bases or (c.startswith("B_") and not bases[st].startswith("B_")): bases[st] = c
    rate_bases = {c for c in frames if re.match(r"B_half_r[0-9.]+_c\d+", c)}
    # compute profile per stack (isolated unpaced run if present, else the paced baseline's chunk starts are still compute-bound for the first chunk)
    for st in set(df["stack"].iloc[0] for df in frames.values()):
        key = (plan, st); chunk = chunk_size_of_stack(D, st)
        iso = [frames[x] for x in frames if frames[x]["stack"].iloc[0] == st and (x.startswith("A_full") or x.startswith("alone_instr") or x.startswith("L_full"))]
        if not iso and bases.get(st): iso = [frames[bases[st]]]
        samples = sum((chunk_samples(df, chunk) for df in iso), [])
        profiles[key] = dict(fit_profile(samples), chunk=chunk, plan=plan, stack=st, calib=(split == "calib"))
    rows = []
    for c, df in frames.items():
        st = df["stack"].iloc[0]; chunk = int(df["chunk"].iloc[0])
        mr = re.search(r"_r([0-9.]+)_c(\d+)", c)
        base_c = f"B_half_r{mr.group(1)}_c{mr.group(2)}" if mr else bases.get(st)
        if c.startswith("L_"): base_c = re.sub(r"^L_(qp4|full)_", "L_half_", c)   # long-prompt sequence: its own paced reference
        if base_c is None or base_c not in frames or c == base_c or c in rate_bases: continue
        ctl = json.loads(df["ctl"].iloc[0]) if df["ctl"].iloc[0] else {}
        if ctl.get("policy", "default") != "default": continue
        base = frames[base_c].set_index(["tenant", "idx"]); nb = neighbour_of(D, c, C)
        cap_mt = ctl.get("rate_gbps", 0) * 1e9 or None
        # profile: prospective uses the CALIBRATION profile of the same chunk size (never the predicted run's own); fall back to any calib profile of that chunk
        # the isolated compute profile of this chunk size with the widest context coverage (isolated runs of any plan are legitimate
        # prospective inputs; a profile fitted on <= 8 k prompts extrapolates badly to 32 k), else any profile
        cands = [p for p in profiles.values() if p["chunk"] == chunk and p["n"] >= 8]
        prof = max(cands, key=lambda p: (p.get("max_ctx", 0), p["n"])) if cands else (next((p for p in profiles.values() if p["n"] >= 8), None) or profiles[(plan, st)])
        df = df.sort_values("t_sched").reset_index(drop=True)
        reqs = []
        for _, r in df.iterrows():
            kk = (r["tenant"], r["idx"])
            if kk not in base.index or not r["tokens"] or not base.loc[kk]["tokens"]: continue
            b = base.loc[kk]
            reqs.append(dict(key=kk, t_arr=float(r["t_sched"]), prompt_len=int(r["prompt_tokens"]), bucket=int(r["bucket"]), meas=r["tokens"][0] - b["tokens"][0], r=r, b=b))
        if not reqs: continue
        # ---------------- prospective: FCFS admission + FIFO sender, isolated reference with the same structure
        res_pros = {}
        for model in MODELS + tuple(m + "R" for m in MODELS):
            period, segs = profile_cyclic(nb, C, w, "prospective" if not model.endswith("R") else "explanatory", avg_only=(model[0] == "A"))
            model_c = model[0]
            iso = simulate_trace(reqs, chunk, prof, Service(r_iso, 0.0, [(0.0, 1.0, r_iso)]), collapsed=(model_c != "C"))
            runs = []
            for ph in (np.linspace(0, period, NPH, endpoint=False) if period > 0 else [0.0]):
                segs_ph = [(a_, b_, r_) for a_, b_, r_ in segs]
                sv = Service(cap_mt, period, segs_ph)
                # phase: shift the trace start inside the cycle by serving from t + ph (the cycle is anchored at t = 0)
                shifted = [dict(x, t_arr=x["t_arr"] + ph) for x in reqs]
                mt = simulate_trace(shifted, chunk, prof, sv, collapsed=(model_c != "C"))
                runs.append([(m_["first"] - ph) - i_["first"] for m_, i_ in zip(mt, iso)])
            res_pros[model] = np.array(runs) * 1e3   # phases x requests
        # ---------------- explanatory: measured MT entries, isolated per-chunk compute, measured sender occupancy, realized neighbour intervals
        res_expl = {}; expl_parts = {}
        have_wall = frames[c]["p_forward_entry_time"].notna().any() if "p_forward_entry_time" in frames[c] else False
        if have_wall and "kv_main_json" in frames[c]:
            # sender occupancy in the MT run: every main transfer (wall) of every request
            occ = []
            for _, r in frames[c].iterrows():
                if isinstance(r.get("kv_main_json", None), str): occ += [(x["t0"], x["t1"]) for x in json.loads(r["kv_main_json"])]
            occ.sort()
            r_on = tenant_rate(C, nb["k"], nb.get("amp_realized_gbps", C / 1e9) * 1e9, w) if nb["present"] else C
            if nb["present"] and nb["pattern"] == "continuous" and not nb["pace_gbps"]: r_on = tenant_rate(C, nb["k"], 2 * C, w)
            for model in MODELS:
                if model == "A": sv = Service(cap_mt, 0.0, [(0.0, 1.0, tenant_rate(C, nb["k"], nb["avg_gbps"] * 1e9, w))])
                elif nb["present"] and nb["intervals"] and nb["pattern"] != "continuous": sv = Service(cap_mt, intervals=nb["intervals"], r_on=r_on, r_off=C)
                else: sv = Service(cap_mt, 0.0, [(0.0, 1.0, r_on if nb["present"] else C)])
                preds = []; parts = []
                for x in reqs:
                    r, b = x["r"], x["b"]
                    if pd.isna(r.get("p_forward_entry_time", np.nan)) or pd.isna(b.get("p_forward_entry_time", np.nan)) or not isinstance(b.get("kv_main_json", None), str): preds.append(np.nan); parts.append((np.nan,) * 3); continue
                    mb = json.loads(b["kv_main_json"]); sizes = chunk_plan(x["prompt_len"], chunk)
                    g_rel = [m_["t0"] - b["p_forward_entry_time"] for m_ in mb]          # isolated per-chunk compute ends (sender idle or paced: start >= compute end)
                    if len(g_rel) != len(sizes): g_rel = None
                    entry = r["p_forward_entry_time"]
                    # sender free at this request's first compute end: last end among earlier transfers of OTHER rooms
                    g0 = entry + (g_rel[0] if g_rel else fwd_ms(prof, sizes[0], 0) / 1e3)
                    free = max([t1 for (t0_, t1) in occ if t0_ < g0 and t1 <= (r["kv_t_start_wall"] if not pd.isna(r.get("kv_t_start_wall", np.nan)) else g0 + 10)] + [-1e9])
                    one = simulate_trace([dict(t_arr=entry, prompt_len=x["prompt_len"], entry=entry, g_rel=g_rel, sender_free=free)], chunk, prof, sv, collapsed=(model != "C"))[0]
                    # decode admission from the isolated run: first token wall - kv end wall
                    first_iso_wall = b["t0_wall"] + b["t_send"] + b["tokens"][0] / 1e3
                    d_dec = first_iso_wall - b["kv_t_end_wall"] if not pd.isna(b.get("kv_t_end_wall", np.nan)) else 0.010
                    pred_first = one["kv_end"] + d_dec
                    arr_mt = r["t0_wall"] + r["t_send"]; arr_iso = b["t0_wall"] + b["t_send"]   # each run's own client clock
                    preds.append(((pred_first - arr_mt) - (first_iso_wall - arr_iso)) * 1e3)
                    parts.append(((entry - b["p_forward_entry_time"]) * 1e3, (one["kv_start"] - one["entry"] - (b["kv_t_start_wall"] - b["p_forward_entry_time"])) * 1e3 if not pd.isna(b.get("kv_t_start_wall", np.nan)) else np.nan, (one["kv_end"] - one["kv_start"] - (b["kv_t_end_wall"] - b["kv_t_start_wall"])) * 1e3 if not pd.isna(b.get("kv_t_end_wall", np.nan)) else np.nan))
                res_expl[model] = np.array(preds); expl_parts[model] = parts
        # condition-level pooled quantiles over (phase x request) — the per-request mean would flatten the phase variability
        pooled = {}
        is8k = np.array([x["bucket"] >= 8192 for x in reqs])
        for model in MODELS:
            for var in ("pros", "prosR"):
                Dm = res_pros[model + ("R" if var == "prosR" else "")]
                pooled[f"cpool_{model}_{var}_p90"] = float(np.percentile(Dm, 90)); pooled[f"cpool_{model}_{var}_p50"] = float(np.percentile(Dm, 50))
                if is8k.any(): pooled[f"cpool_{model}_{var}_p90_8k"] = float(np.percentile(Dm[:, is8k], 90)); pooled[f"cpool_{model}_{var}_p50_8k"] = float(np.percentile(Dm[:, is8k], 50))
        for i_, x in enumerate(reqs):
            r, b = x["r"], x["b"]
            row = dict(plan=plan, split=split, cond=c, base=base_c, **pooled, stack=st, chunk=chunk, tenant=x["key"][0], idx=int(x["key"][1]), prompt_tokens=x["prompt_len"], bucket=x["bucket"], S_MB=x["prompt_len"] * KV_PER_TOKEN / 1e6, t_sched=x["t_arr"],
                       nb_present=nb["present"], nb_k=nb["k"], nb_pattern=nb["pattern"], nb_on_ms=1e3 * nb["on_s"], nb_off_ms=1e3 * nb["off_s"], nb_real_on_ms=1e3 * nb.get("realized_on_s", 0), nb_avg_gbps=nb["avg_gbps"], nb_amp_gbps=nb.get("amp_realized_gbps", nb["amp_gbps"]), nb_busy_frac=nb["busy_frac"], tenant_cap_gbps=(cap_mt or 0) / 1e9, wire_gbps=C / 1e9,
                       meas_delta_first_ms=x["meas"], meas_kv_total_ms=r.get("kv_total_ms", np.nan), base_kv_total_ms=b.get("kv_total_ms", np.nan), meas_kv_rate_gbps=r.get("kv_rate_gbps", np.nan), meas_wait_sched_ms=r.get("wait_sched_ms", np.nan), base_wait_sched_ms=b.get("wait_sched_ms", np.nan), meas_kv_stage_ms=r.get("kv_stage_ms", np.nan), base_kv_stage_ms=b.get("kv_stage_ms", np.nan))
            slack = np.nan
            try:
                slack = max(0.0, float(b["ttft_ms"] - (b["wait_sched_ms"] + b["forward_ms"] + b["kv_stage_ms"])))   # decode-side time in the isolated run
            except Exception: pass
            row["slack_iso_ms"] = slack
            for model in MODELS:
                for var in ("pros", "prosR"):
                    d = res_pros[model + ("R" if var == "prosR" else "")][:, i_]
                    row[f"pred_{model}_{var}_mean"] = float(d.mean()); row[f"pred_{model}_{var}_p50"] = float(np.median(d)); row[f"pred_{model}_{var}_max"] = float(d.max()); row[f"pred_{model}_{var}_min"] = float(d.min())
                    for dl in DELTAS: row[f"pviol_{model}_{var}_{dl}"] = float((d > dl).mean())
                    if model == "C" and var == "prosR" and not np.isnan(slack):
                        # C+slack: the decode stage absorbs an excess smaller than the request's isolated decode-side slack (PHASE3_REPORT §9, p3_theory (b))
                        ds = np.where(d > slack, d, np.minimum(d, 0.0))
                        row["pred_S_prosR_mean"] = float(ds.mean()); row["pred_S_prosR_p50"] = float(np.median(ds)); row["pred_S_prosR_max"] = float(ds.max()); row["pred_S_prosR_min"] = float(ds.min())
                        for dl in DELTAS: row[f"pviol_S_prosR_{dl}"] = float((ds > dl).mean())
                if model in res_expl:
                    row[f"pred_{model}_expl"] = float(res_expl[model][i_]); pa = expl_parts[model][i_]
                    row[f"expl_{model}_admission_ms"], row[f"expl_{model}_queue_ms"], row[f"expl_{model}_service_ms"] = pa
            rows.append(row)
    return rows

def evaluate(R, w, profiles):
    out = []
    for (plan, cond), g in R.groupby(["plan", "cond"]):
        meas = g["meas_delta_first_ms"].values
        row = dict(plan=plan, split=g["split"].iloc[0], cond=cond, chunk=g["chunk"].iloc[0], n_req=len(g), nb_k=g["nb_k"].iloc[0], nb_pattern=g["nb_pattern"].iloc[0], nb_on_ms=g["nb_on_ms"].iloc[0], nb_real_on_ms=g["nb_real_on_ms"].iloc[0], nb_avg_gbps=g["nb_avg_gbps"].iloc[0], nb_busy=g["nb_busy_frac"].iloc[0],
                   meas_med=np.median(meas), meas_p90=q(meas, 90), meas_max=meas.max())
        for dl in DELTAS: row[f"meas_viol{dl}"] = float((meas > dl).mean())
        for model in MODELS + ("S",):
            for mode in ("pros", "prosR", "expl"):
                col = f"pred_{model}_{mode}_mean" if mode != "expl" else f"pred_{model}_expl"
                if col not in g or g[col].isna().all(): continue
                e = g[col].values - meas; ok = ~np.isnan(e)
                row[f"{model}_{mode}_pred_med"] = np.nanmedian(g[col]); row[f"{model}_{mode}_mae"] = np.nanmean(np.abs(e)); row[f"{model}_{mode}_err_p95"] = q(np.abs(e[ok]), 95) if ok.any() else np.nan; row[f"{model}_{mode}_bias"] = np.nanmedian(e)
                g8 = g[g["bucket"] >= 8192]   # long requests: the clean test of the communication model (short requests carry the admission coin-flip, PHASE3_REPORT §5)
                if len(g8):
                    e8 = g8[col].values - g8["meas_delta_first_ms"].values
                    row[f"{model}_{mode}_mae_8k"] = np.nanmean(np.abs(e8)); row[f"{model}_{mode}_bias_8k"] = np.nanmedian(e8); row[f"{model}_{mode}_pred_p90"] = np.nanpercentile(g[col].values, 90)
                    row["meas_p90_8k"] = np.percentile(g8["meas_delta_first_ms"], 90); row["meas_p50_8k"] = np.percentile(g8["meas_delta_first_ms"], 50)
                    row[f"{model}_{mode}_pred_p90_8k"] = g[f"cpool_{model}_{mode}_p90_8k"].iloc[0] if f"cpool_{model}_{mode}_p90_8k" in g else np.nanpercentile(g8[col].values, 90)
                    row[f"{model}_{mode}_pred_p50_8k"] = g[f"cpool_{model}_{mode}_p50_8k"].iloc[0] if f"cpool_{model}_{mode}_p50_8k" in g else np.nanpercentile(g8[col].values, 50)
                if mode != "expl" and f"cpool_{model}_{mode}_p90" in g: row[f"{model}_{mode}_pred_p90"] = g[f"cpool_{model}_{mode}_p90"].iloc[0]
                if mode != "expl":
                    emax = g[f"pred_{model}_{mode}_max"].values - meas
                    row[f"{model}_{mode}_cover"] = float((emax >= -5).mean()); row[f"{model}_{mode}_slack_med"] = float(np.median(emax))
                    for dl in DELTAS: row[f"{model}_{mode}_viol{dl}"] = float(g[f"pviol_{model}_{mode}_{dl}"].mean()); row[f"{model}_{mode}_violerr{dl}"] = row[f"{model}_{mode}_viol{dl}"] - row[f"meas_viol{dl}"]
                else:
                    for dl in DELTAS: row[f"{model}_expl_viol{dl}"] = float(np.nanmean(g[col].values > dl)); row[f"{model}_expl_violerr{dl}"] = row[f"{model}_expl_viol{dl}"] - row[f"meas_viol{dl}"]
        out.append(row)
    return pd.DataFrame(out)

def main():
    sets = os.environ.get("DNF_P3_SETS", f"calib:{REPO}/results/della_p2/raw_results/p2_main,{REPO}/results/della_p2/raw_results/p2_fairshare,{REPO}/results/della_p2/raw_results/p2_fairshare2,{REPO}/results/della_p2/raw_results/p2_chunk,{REPO}/results/della_p2/raw_results/p2_validate")
    wopt = os.environ.get("DNF_P3_W", "1.3")   # 1.3 fitted on 2026-11-25 on the saturating 4/8-QP calibration conditions (grid 1.0-1.6; error 18 ms at 1.3 vs 65 at 1.15, 50 at 1.6); "auto" refits
    def run(w):
        rows = []; profiles = {}
        for part in sets.split(";"):
            split, dirs = part.split(":", 1)
            for D in dirs.split(","):
                D = D.strip()
                if os.path.isdir(D): rows += process_plan(D, split, w, profiles); print(f"processed {D} (w={w:.2f}) rows={len(rows)}", flush=True)
        return pd.DataFrame(rows), profiles
    if wopt == "auto":
        # fit the lane weight on the calibration conditions with a saturating k-QP neighbour (k >= 4): Model C prospective median vs measured median
        best = None
        for w in (1.0, 1.15, 1.3, 1.45, 1.6):
            R, profiles = run(w); Cd = evaluate(R, w, profiles)
            sel = Cd[(Cd["split"] == "calib") & (Cd["nb_k"] >= 4) & (Cd["nb_pattern"] == "continuous") & (Cd["nb_avg_gbps"] > 9)]
            err = float(np.mean(np.abs(sel["C_pros_pred_med"] - sel["meas_med"]))) if len(sel) else np.inf
            print(f"w={w:.2f}: median-excess error on saturating k-QP calibration conditions = {err:.1f} ms over {len(sel)} conditions", flush=True)
            if best is None or err < best[0]: best = (err, w, R, profiles, Cd)
        err, w, R, profiles, Cd = best
    else:
        w = float(wopt); R, profiles = run(w); Cd = evaluate(R, w, profiles)
    R.to_csv(f"{PROC}/{TAG}_requests.csv", index=False); Cd.to_csv(f"{PROC}/{TAG}_conditions.csv", index=False)
    json.dump({f"{k[0]}/{k[1]}": v for k, v in profiles.items()}, open(f"{PROC}/{TAG}_profile.json", "w"), indent=1)
    md = [f"# Phase III models A / B / C — first-token excess over the measured isolated execution (lane weight w = {w:.2f}, {NPH} phases)\n",
          "pros = prospective (calibration compute profile, FCFS admission from arrivals, CONFIGURED neighbour pattern, random phase); prosR = prospective with the neighbour's REALIZED envelope (on/off/amplitude from the neighbour's own rows; tenant-blind: nothing from the tenant's run); expl = explanatory (measured MT admission, isolated per-chunk compute of the same request, measured sender occupancy, realized neighbour intervals). mae = mean |pred - meas| per request (ms); cover = fraction of requests with meas <= phase-max prediction + 5 ms; viol<d> = fraction of requests with excess > d ms.\n",
          "## compute profile per stack (chunk forward ms = a + b n_new + c n_new n_ctx)\n", pd.DataFrame(profiles.values())[["plan", "stack", "chunk", "calib", "n", "max_ctx", "a", "b", "c", "d", "rmse"]].to_string(index=False, float_format=lambda x: f"{x:.4g}"), ""]
    for split, Gs in Cd.groupby("split"):
        md.append(f"## {split} conditions\n")
        cols = ["plan", "cond", "chunk", "n_req", "nb_k", "nb_pattern", "nb_on_ms", "nb_real_on_ms", "nb_avg_gbps", "meas_med", "meas_p90", "meas_viol50", "meas_viol250"] + [f"{m}_pros_pred_med" for m in MODELS] + [f"{m}_prosR_pred_med" for m in MODELS] + [f"{m}_expl_pred_med" for m in MODELS if f"{m}_expl_pred_med" in Gs] + [f"{m}_prosR_viol50" for m in MODELS] + [f"{m}_expl_viol50" for m in MODELS if f"{m}_expl_viol50" in Gs] + [f"{m}_prosR_viol250" for m in MODELS] + [f"{m}_prosR_cover" for m in MODELS]
        md.append(Gs[[c for c in cols if c in Gs]].to_string(index=False, float_format=lambda x: f"{x:.2f}")); md.append("")
        agg = {}
        for m in MODELS + ("S",):
            for mode in ("pros", "prosR", "expl"):
                if f"{m}_{mode}_mae" not in Gs: continue
                a = dict(mae_med=Gs[f"{m}_{mode}_mae"].median(), mae_max=Gs[f"{m}_{mode}_mae"].max(), bias_med=Gs[f"{m}_{mode}_bias"].median(), mae_8k_med=Gs[f"{m}_{mode}_mae_8k"].median() if f"{m}_{mode}_mae_8k" in Gs else np.nan, bias_8k_med=Gs[f"{m}_{mode}_bias_8k"].median() if f"{m}_{mode}_bias_8k" in Gs else np.nan, viol50_abs_err=Gs[f"{m}_{mode}_violerr50"].abs().mean(), viol100_abs_err=Gs[f"{m}_{mode}_violerr100"].abs().mean(), viol250_abs_err=Gs[f"{m}_{mode}_violerr250"].abs().mean())
                if mode != "expl": a.update(cover_mean=Gs[f"{m}_{mode}_cover"].mean(), slack_med=Gs[f"{m}_{mode}_slack_med"].median())
                agg[f"{m}_{mode}"] = a
        md.append("### aggregate over conditions\n"); md.append(pd.DataFrame(agg).T.to_string(float_format=lambda x: f"{x:.2f}")); md.append("")
    open(f"{PROC}/{TAG}_summary.md", "w").write("\n".join(md)); print("\n".join(md))
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
    for ax, dl in zip(axes[:2], (50, 250)):
        for m, mk in zip(MODELS, ("o", "s", "^")):
            for split, Gs in Cd.groupby("split"):
                ax.scatter(100 * Gs[f"meas_viol{dl}"], 100 * Gs[f"{m}_pros_viol{dl}"], marker=mk, alpha=.85 if split != "calib" else .4, label=f"model {m} ({split})")
        ax.plot([0, 100], [0, 100], "k:", lw=.7); ax.set_xlabel(f"measured: requests with excess > {dl} ms (%)"); ax.set_ylabel("predicted, prospective (%)"); ax.set_title(f"Violation rate at delta = {dl} ms"); ax.legend(fontsize=6)
    ax = axes[2]
    for m, mk in zip(MODELS, ("o", "s", "^")):
        for split, Gs in Cd.groupby("split"):
            ax.scatter(Gs["meas_med"], Gs[f"{m}_pros_pred_med"], marker=mk, alpha=.85 if split != "calib" else .4, label=f"model {m} ({split})")
    lim = max(10, Cd["meas_med"].max() * 1.1); ax.plot([-60, lim], [-60, lim], "k:", lw=.7); ax.set_xlabel("measured median first-token excess (ms)"); ax.set_ylabel("predicted, prospective (ms)"); ax.set_title("Median excess per condition"); ax.legend(fontsize=6)
    fig.suptitle("Qwen3-8B, SGLang + Mooncake over HDR100 GPUDirect; reference = measured isolated C/2 execution of the same trace; one point per condition (86 requests)", fontsize=8)
    fig.tight_layout(); fig.savefig(f"{PLOTS}/fig_p3_models_violation.png"); plt.close(fig)
    print("->", PROC, PLOTS)

if __name__ == "__main__":
    main()
