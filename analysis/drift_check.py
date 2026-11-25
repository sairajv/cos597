"""Drift check: are the 'alone' baselines stable across blocks, repeats and the whole night (shared node, other users' GPUs on the same root complexes)?
Also summarises GPU temperature/clock state recorded before every run (manifest.csv)."""
import sys, os, glob, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analysis_common import *
rows = []
for f in sorted(glob.glob(f"{RAW}/*/*alone*_A.csv")) + sorted(glob.glob(f"{RAW}/rq5/A256MB_alone_100ms_r0_A.csv")):
    rq = f.split("/")[-2]; name = os.path.basename(f)[:-6]
    d = pd.read_csv(f); m = meta(rq, name)
    if m is None or "late_ms" not in d or len(d) < 5: continue   # cross-node runs keep their meta as *_meta.A.json
    dc, _ = clean_arrivals(d) if "arrivals" in json.dumps(m["config"]) else (d, 0)
    if len(dc) < 5: continue
    rows.append({"rq": rq, "run": name, "wall_start": m["wall_start"], "bytes": int(d.bytes.iloc[0]), "n": len(dc), "median_ms": float(np.median(dc.host_ms)), "p99_ms": q(dc.host_ms, 99), "max_ms": dc.host_ms.max(), "gbps_median": int(d.bytes.iloc[0]) / float(np.median(dc.host_ms)) / 1e6})
t = pd.DataFrame(rows).sort_values("wall_start"); t["t_rel_min"] = (t.wall_start - t.wall_start.min()) / 60
t.to_csv(f"{PROC}/drift_baselines.csv", index=False)
pd.set_option("display.width", 220)
print(t[["rq", "run", "t_rel_min", "bytes", "n", "median_ms", "p99_ms", "max_ms", "gbps_median"]].round(3).to_string(index=False))
for b, g in t.groupby("bytes"):
    if len(g) > 1: print(f"bytes={human_bytes(b):>6s}: {len(g)} baselines over {g.t_rel_min.max()-g.t_rel_min.min():.0f} min; median range {g.median_ms.min():.3f}–{g.median_ms.max():.3f} ms ({100*(g.median_ms.max()/g.median_ms.min()-1):.2f}% spread); p99 max {g.p99_ms.max():.3f} ms")
man = pd.read_csv(f"{PROC_RUNTIME}/manifest.csv")
def parse(s):
    out = {}
    for part in str(s).split("|"):
        f = [x.strip() for x in part.split(",")]
        if len(f) >= 6:
            import re
            num = lambda x: float(re.sub(r"[^0-9.]", "", x)) if re.search(r"[0-9]", x) else float("nan")
            try: out[f"gpu{f[0]}_temp"] = num(f[1]); out[f"gpu{f[0]}_sm_mhz"] = num(f[2]); out[f"gpu{f[0]}_mem_mhz"] = num(f[3]); out[f"gpu{f[0]}_W"] = num(f[4])
            except Exception: pass
    return out
g = pd.DataFrame([parse(s) for s in man.gpu_state_before])
print("\nGPU state before each run (min/max over the sweep):"); print(g.describe().loc[["min", "max"]].round(0).to_string())
json.dump({"n_runs": int(len(man)), "failed_runs": int((man.rc != 0).sum()), "gpu_state_minmax": g.describe().loc[["min", "max"]].round(1).to_dict()}, open(f"{PROC}/drift_gpu_state.json", "w"), indent=1)
