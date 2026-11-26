"""run_p3_nvlink.py — Phase III G: the decisive burst-duration experiment on a same-node NVLink pair (copy-engine transfers), with
transfer sizes normalised to the fabric's capacity so that the scheduling timescale, not the byte count, is matched to the
InfiniBand harness (b14): 256 MB on HDR100 (~21 ms alone, 43 ms at C/2) corresponds to ~2 GB on an NV4 pair (~94 GB/s, 21 ms alone).

Victim A: GPU 0 -> GPU 1, `arrivals` (period 0.25 s +- 0.15, 44 arrivals).  Competitor: k = 4 separate processes (the same-node
lane multiplier: k contexts -> victim at 1/(k+1), Adroit/Della RQ3) on the same pair, either continuous (1 GB messages) or
bursting with windows of 5 ... 1000 ms at 50 % duty (all four processes share the window schedule from the common t0), message
size 1/8 of the window's bytes at 94 GB/s (clamped 16 MB - 1 GB).  References: alone, paced to 1/2 of the measured pair rate (the
measured fair-share reference; `pace_gbps` in tenants.py), one continuous competitor (fair share = 2x), four continuous (1/5).
Also the equal-BYTES comparison: a 256 MB victim (2.7 ms on NVLink) against the same bursts.
Runs through benchmarks/common/tenants.py (one process per tenant); results under $DNF_RESULTS_DIR/raw_results/nvlink_b16/.
Usage (inside a one-node job with an NVLink-connected pair as CUDA devices 0 and 1):  python run_p3_nvlink.py [--rate_gbps <measured>]
"""
import os, sys, json, subprocess, time, csv, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))
import paths
ROOT = paths.results_root(write=True); PY = paths.PYTHON; TENANTS = paths.TENANTS
MB, GB = 1 << 20, 1 << 30

def A_arr(nbytes, period=0.25, n=44, jitter=0.15, pace=0.0):
    d = {"kind": "comm", "pattern": "arrivals", "src": 0, "dst": 1, "bytes": nbytes, "period_s": period, "n": n, "jitter_s": jitter, "warm_s": 1.0, "seed": 7}
    if pace: d["pace_gbps"] = pace; d["chunk"] = 64 * MB
    return d
def B_cont(nbytes=GB): return {"kind": "comm", "pattern": "continuous", "src": 0, "dst": 1, "bytes": nbytes, "chunk": 0}
def B_burst(msg, on, off): return {"kind": "comm", "pattern": "burst", "src": 0, "dst": 1, "bytes": msg, "burst_s": on, "idle_s": off}
def dur(a, extra=1.5): return a["warm_s"] + a["n"] * a["period_s"] + a.get("jitter_s", 0) + extra

def build(rate_gbps):
    runs = []
    def add(name, duration, label, **tenants):
        cfg = {"_duration_s": duration, "_label": label}; cfg.update(tenants); runs.append(("nvlink_b16", f"{name}_r0", cfg))
    def msg_for(burst_s):
        m = burst_s * rate_gbps * 1e9 / 8.0; p2 = 16 * MB
        while p2 * 2 <= m and p2 < GB: p2 *= 2
        return int(p2)
    half = rate_gbps / 2.0
    for vn, vb in (("2GB", 2 * GB), ("256MB", 256 * MB)):
        A = A_arr(vb)
        add(f"A{vn}_alone", dur(A), f"[G] A={vn} alone (NVLink pair)", A=A)
        add(f"A{vn}_paced_half", dur(A), f"[G] A={vn} alone paced to 1/2 of the pair rate ({half:.1f} GB/s)", A=A_arr(vb, pace=half))
        add(f"A{vn}_B1cont", dur(A), f"[G] A={vn} vs one continuous 1 GB competitor process (fair share 2x)", A=A, B0=B_cont())
        add(f"A{vn}_B4cont", dur(A), f"[G] A={vn} vs four continuous competitor processes (lane multiplication: 1/5)", A=A, **{f"B{i}": B_cont() for i in range(4)})
        wins = (5, 10, 25, 50, 100, 250, 1000) if vn == "2GB" else (5, 25, 100, 1000)
        for dm in wins:
            add(f"A{vn}_B4burst{dm}ms", dur(A), f"[G] A={vn} vs four processes bursting {dm} ms on / {dm} ms off (50 %), {msg_for(dm/1e3)//MB} MB messages", A=A, **{f"B{i}": B_burst(msg_for(dm / 1e3), dm / 1e3, dm / 1e3) for i in range(4)})
    add("A2GB_B1burst100ms", dur(A_arr(2 * GB)), "[G] A=2GB vs ONE process bursting 100 ms on/off (lane-equal bursts)", A=A_arr(2 * GB), B0=B_burst(msg_for(0.1), 0.1, 0.1))
    add("A2GB_B1burst1000ms", dur(A_arr(2 * GB)), "[G] A=2GB vs ONE process bursting 1 s on/off", A=A_arr(2 * GB), B0=B_burst(msg_for(1.0), 1.0, 1.0))
    return runs

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--rate_gbps", type=float, default=0.0, help="measured uncontended pair rate (GB/s); 0 = calibrate with a 6 s continuous run"); args = ap.parse_args()
    rate = args.rate_gbps
    outdir = f"{ROOT}/raw_results/nvlink_b16"; os.makedirs(outdir, exist_ok=True)
    if rate <= 0:
        cfg = {"_duration_s": 6, "_label": "calibration: one continuous 1 GB flow GPU0->GPU1", "A": B_cont()}
        cp = f"{outdir}/calib_cfg.json"; json.dump(cfg, open(cp, "w"), indent=1)
        subprocess.run([PY, TENANTS, "--config", cp, "--out", f"{outdir}/calib"], capture_output=True, text=True)
        import pandas as pd
        d = pd.read_csv(f"{outdir}/calib_A.csv"); d = d[d["i"] > 0]; rate = float(d["bytes"].sum() / (d["t_done"].max() - d["t_issue"].min()) / 1e9)
        print(f"calibrated NVLink pair rate: {rate:.1f} GB/s", flush=True)
    runs = build(rate); man_path = f"{ROOT}/processed_results/nvlink_manifest.csv"; new_man = not os.path.exists(man_path)
    print(f"{len(runs)} runs planned (rate {rate:.1f} GB/s)", flush=True)
    for idx, (blk, name, cfg) in enumerate(runs):
        out = f"{outdir}/{name}"
        if os.path.exists(out + "_meta.json"): continue
        cfg["_rate_gbps"] = rate; cp = out + "_cfg.json"; json.dump(cfg, open(cp, "w"), indent=1)
        t0 = time.time(); print(f"[{idx+1}/{len(runs)}] {time.strftime('%H:%M:%S')} {name}: {cfg['_label']}", flush=True)
        r = subprocess.run([PY, TENANTS, "--config", cp, "--out", out], capture_output=True, text=True); t1 = time.time()
        if r.returncode != 0 or not os.path.exists(out + "_meta.json"): print("   FAILED rc=", r.returncode, r.stderr[-1500:], flush=True); open(out + "_FAILED.log", "w").write(r.stdout + "\n" + r.stderr)
        else: print("   ", r.stdout.strip()[-160:], f"({t1-t0:.1f}s)", flush=True)
        with open(man_path, "a", newline="") as f:
            w = csv.writer(f)
            if new_man: w.writerow(["idx", "block", "name", "label", "wall_start", "wall_end", "elapsed_s", "rc"]); new_man = False
            w.writerow([idx, blk, name, cfg["_label"], t0, t1, round(t1 - t0, 1), r.returncode])
    print("NVLINK SWEEP DONE", time.strftime("%H:%M:%S"), flush=True)

if __name__ == "__main__":
    main()
