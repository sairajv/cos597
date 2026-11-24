"""Shared loaders/statistics for processed results.  Pure python + pandas/numpy (no GPU)."""
import os, json, glob, math
import numpy as np, pandas as pd
# --- site configuration (2026-11-24: was ROOT="/scratch/network/sv4318/pd_comm_fairness" with raw_results/, processed_results/, plots/) ---
#   DNF_SITE [adroit]      which results/<site>/ to analyse
#   DNF_RESULTS_DIR        override the site results directory (inputs: raw_results/, logs/, processed_results/manifest.csv)
#   DNF_ANALYSIS_OUT       write processed tables to <dir>/processed_results and figures to <dir>/figures instead of in place
#   DNF_FIGURES_DIR        figure directory when DNF_ANALYSIS_OUT is not set [<repo>/figures/<site>]
#   DNF_RELATED_DIR        related-work directory [<repo>/related_work]
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.environ.get("DNF_SITE", "adroit")
ROOT = os.environ.get("DNF_RESULTS_DIR") or f"{REPO}/results/{SITE}"
OUT = os.environ.get("DNF_ANALYSIS_OUT")
RAW = f"{ROOT}/raw_results"
PROC_RUNTIME = f"{ROOT}/processed_results"          # files written by the benchmark drivers at run time (manifest.csv)
PROC = f"{OUT}/processed_results" if OUT else PROC_RUNTIME
PLOTS = f"{OUT}/figures" if OUT else (os.environ.get("DNF_FIGURES_DIR") or f"{REPO}/figures/{SITE}")
RELATED = os.environ.get("DNF_RELATED_DIR") or f"{REPO}/related_work"
if not OUT and os.path.exists(f"{ROOT}/FROZEN") and os.environ.get("DNF_ALLOW_FROZEN_WRITE") != "1":
    raise SystemExit(f"{ROOT} is a frozen baseline: set DNF_ANALYSIS_OUT=<dir> to regenerate its tables and figures elsewhere "
                     "(scripts/check_repo.sh does this and compares with the baseline).")
os.makedirs(PROC, exist_ok=True); os.makedirs(PLOTS, exist_ok=True)
MB, GB = 1 << 20, 1 << 30
LATE_MS = 5.0   # arrivals issued more than this late (scheduler/host stall) are flagged and excluded from FCT stats

def load_run(rq, name, tenant):
    p = f"{RAW}/{rq}/{name}_{tenant}.csv"
    if not os.path.exists(p): return None
    df = pd.read_csv(p); df["run"] = name; df["rq"] = rq
    return df

def runs_matching(rq, pattern):
    return sorted(set(os.path.basename(p)[:-len("_meta.json")] for p in glob.glob(f"{RAW}/{rq}/{pattern}_meta.json")))

def meta(rq, name):
    p = f"{RAW}/{rq}/{name}_meta.json"
    return json.load(open(p)) if os.path.exists(p) else None

def clean_arrivals(df):
    """drop first arrival (process still settling) and late-issued arrivals; return (clean, n_dropped)"""
    if df is None: return None, 0
    d = df[(df["i"] > 0) & (df["late_ms"].abs() < LATE_MS)]
    return d, len(df) - len(d)

def q(x, p): return float(np.percentile(np.asarray(x, dtype=float), p)) if len(x) else float("nan")
def summ(x):
    x = np.asarray(x, dtype=float)
    if len(x) == 0: return {"n": 0}
    return {"n": int(len(x)), "min": float(x.min()), "median": float(np.median(x)), "mean": float(x.mean()), "p90": q(x, 90), "p95": q(x, 95), "p99": q(x, 99), "max": float(x.max()), "std": float(x.std(ddof=1)) if len(x) > 1 else 0.0}

def boot_ci_median(x, B=2000, seed=0, alpha=0.05):
    x = np.asarray(x, dtype=float); rng = np.random.default_rng(seed)
    if len(x) < 2: return (float("nan"), float("nan"))
    m = np.median(rng.choice(x, size=(B, len(x)), replace=True), axis=1)
    return (float(np.quantile(m, alpha / 2)), float(np.quantile(m, 1 - alpha / 2)))

def human_bytes(n):
    for name, v in (("GB", GB), ("MB", MB), ("KB", 1 << 10)):
        if n >= v and n % v == 0: return f"{n // v}{name}"
    return f"{n}B"

def pooled(rq, base, tenant="A", reps=(0, 1)):
    """concatenate repeats <base>_r{rep}; returns df with 'rep' column, or None"""
    parts = []
    for r in reps:
        d = load_run(rq, f"{base}_r{r}", tenant)
        if d is not None: d = d.copy(); d["rep"] = r; parts.append(d)
    return pd.concat(parts, ignore_index=True) if parts else None
