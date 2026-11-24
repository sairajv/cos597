"""Extra copy-engine runs: directly measured 4 GB / 16 MB foregrounds, pull-side (dst CE) variants, CUDA stream priority."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
PAIRS = [  # (run, baseline run, rq of baseline, label)
    ("A4GB_Bcont4GB", "A4GB_alone", "extra", "A = 4 GB (32K tokens of 8B), 1 competing context"),
    ("A4GB_B8str", "A4GB_alone", "extra", "A = 4 GB, B = 8 streams in 1 process"),
    ("A4GB_B4proc4str", "A4GB_alone", "extra", "A = 4 GB, B = 4 processes × 4 streams"),
    ("A16MB_Bcont4GB", "A16MB_alone", "extra", "A = 16 MB, 1 competing context"),
    ("A16MB_B4proc4str", "A16MB_alone", "extra", "A = 16 MB, B = 4 processes × 4 streams"),
    ("A256MBpull_Bcont4GBpush", "A256MBpull_alone", "extra", "A = 256 MB pull (dst CE), B push (src CE)"),
    ("A256MBpull_Bcont4GBpull", "A256MBpull_alone", "extra", "A pull, B pull (both dst CE)"),
    ("A256MBpush_Bcont4GBpull", "A256MB_alone", "rq2", "A push (src CE), B pull (dst CE)"),
    ("A256MBhiprio_Bcont4GB", "A256MBhiprio_alone", "extra", "A on high-priority CUDA stream, B normal"),
]
rows = []
for run, base, brq, label in PAIRS:
    a = load_run("extra", run + "_r0", "A"); b0 = pooled(brq, base, "A", reps=(0, 1)) if brq == "rq2" else load_run("extra", base + "_r0", "A")
    if a is None or b0 is None: continue
    ac, _ = clean_arrivals(a); bc, _ = clean_arrivals(b0); amed = float(np.median(bc.host_ms)); x = ac.host_ms.values; s = summ(x)
    rows.append({"run": run, "label": label, "n": s["n"], "alone_median_ms": amed, "fct_median_ms": s["median"], "fct_p99_ms": s["p99"], "fct_max_ms": s["max"], "delta_median_ms": s["median"] - amed, "delta_p99_ms": s["p99"] - amed, "slowdown_median": s["median"] / amed, "slowdown_p99": s["p99"] / amed,
                 **{f"P_delta_gt_{d}ms": float(np.mean(x - amed > d)) for d in (50, 100, 250, 500, 1000)}})
t = pd.DataFrame(rows); t.to_csv(f"{PROC}/extra_summary.csv", index=False); pd.set_option("display.width", 250); print(t.round(3).to_string(index=False))
