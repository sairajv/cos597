"""Extra copy-engine runs (after the main sweep): directly measured 4 GB and 16 MB foregrounds, pull-side variants,
CUDA stream priority, and a 4 GB foreground under many flows.  Same runner/format as run_sweep.py (rq = 'extra')."""
import os, sys, json, subprocess, time, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_sweep import A_arr, B_cont, dur, ROOT, PY, MB, GB, gpu_state, TENANTS, paths
def build():
    runs = []
    def add(name, duration, label, **t):
        c = {"_duration_s": duration, "_label": label}; c.update(t); runs.append(("extra", name, c))
    A4 = A_arr(4 * GB, 1.0, 20)
    add("A4GB_alone", dur(A4), "A=4GB alone", A=A4)
    add("A4GB_Bcont4GB", dur(A4), "A=4GB, B continuous 4GB", A=A4, B=B_cont(4 * GB))
    add("A4GB_B8str", dur(A4), "A=4GB, B 8 streams of 256MB flows", A=A4, B=B_cont(256 * MB, streams=8))
    add("A4GB_B4proc4str", dur(A4), "A=4GB, B 4 processes x 4 streams 1GB flows", A=A4, **{f"B{i}": B_cont(GB, streams=4) for i in range(4)})
    A16 = A_arr(16 * MB, 0.1, 100)
    add("A16MB_alone", dur(A16), "A=16MB alone", A=A16)
    add("A16MB_Bcont4GB", dur(A16), "A=16MB, B continuous 4GB", A=A16, B=B_cont(4 * GB))
    add("A16MB_B4proc4str", dur(A16), "A=16MB, B 4 processes x 4 streams 1GB flows", A=A16, **{f"B{i}": B_cont(GB, streams=4) for i in range(4)})
    A = A_arr(256 * MB, 0.5, 40)
    Ap = A_arr(256 * MB, 0.5, 40, side="dst")
    add("A256MBpull_alone", dur(Ap), "A=256MB pull (dst CE) alone", A=Ap)
    add("A256MBpull_Bcont4GBpush", dur(Ap), "A=256MB pull (dst CE), B 4GB push (src CE)", A=Ap, B=B_cont(4 * GB))
    add("A256MBpull_Bcont4GBpull", dur(Ap), "A=256MB pull, B 4GB pull (both dst CE)", A=Ap, B=B_cont(4 * GB, side="dst"))
    add("A256MBpush_Bcont4GBpull", dur(A), "A=256MB push, B 4GB pull", A=A, B=B_cont(4 * GB, side="dst"))
    Ah = dict(A); Ah["stream_priority"] = -5
    add("A256MBhiprio_Bcont4GB", dur(Ah), "A=256MB on a high-priority CUDA stream, B 4GB normal priority", A=Ah, B=B_cont(4 * GB))
    Bl = B_cont(4 * GB); Bl["stream_priority"] = 0
    add("A256MBhiprio_alone", dur(Ah), "A=256MB high-priority stream alone", A=Ah)
    return runs
def main():
    paths.results_root(write=True)   # refuse to write into a frozen baseline
    runs = build(); man = f"{ROOT}/processed_results/manifest.csv"
    print(f"{len(runs)} extra runs", flush=True)
    for idx, (rq, name, cfg) in enumerate(runs):
        outdir = f"{ROOT}/raw_results/{rq}"; os.makedirs(outdir, exist_ok=True); out = f"{outdir}/{name}_r0"
        if os.path.exists(out + "_meta.json"): continue
        cp = out + "_cfg.json"; json.dump(cfg, open(cp, "w"), indent=1); gs0 = gpu_state(); t0 = time.time()
        print(f"[{idx+1}/{len(runs)}] {time.strftime('%H:%M:%S')} {name}: {cfg['_label']}", flush=True)
        r = subprocess.run([PY, TENANTS, "--config", cp, "--out", out], capture_output=True, text=True); t1 = time.time()
        if r.returncode != 0 or not os.path.exists(out + "_meta.json"):
            print("   FAILED", r.returncode, r.stderr[-1500:], flush=True); open(out + "_FAILED.log", "w").write(r.stdout + "\n" + r.stderr)
        else: print("   ", r.stdout.strip()[-200:], f"({t1-t0:.1f}s)", flush=True)
        with open(man, "a", newline="") as f: csv.writer(f).writerow([f"extra{idx}", rq, name + "_r0", cfg["_label"], t0, t1, round(t1 - t0, 1), r.returncode, gs0, gpu_state()])
    print("EXTRA DONE", flush=True)
if __name__ == "__main__": main()
