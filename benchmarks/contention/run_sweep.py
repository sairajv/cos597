"""run_sweep.py — serialized, resumable experiment queue for RQ2..RQ7 + falsification runs.
Runs ON the compute node (one srun for the whole sweep).  Each run = one tenants.py invocation.
Skips runs whose _meta.json exists.  Appends per-run manifest rows (start/end, GPU temps/clocks).
Order interleaves blocks and repeats so that slow drift on the shared node is spread across conditions.
"""
import os, sys, json, subprocess, time, csv, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))
import paths
ROOT = paths.results_root()   # site results dir: raw_results/, processed_results/, logs/
PY = paths.PYTHON
TENANTS = paths.TENANTS
MB, GB = 1 << 20, 1 << 30

def A_arr(nbytes, period, n, jitter=0.0, warm=1.0, seed=7, src=0, dst=1, side="src"):
    return {"kind": "comm", "pattern": "arrivals", "src": src, "dst": dst, "bytes": nbytes, "exec_side": side, "period_s": period, "n": n, "jitter_s": jitter, "warm_s": warm, "seed": seed}
def B_cont(nbytes, chunk=0, streams=1, src=0, dst=1, side="src", yield_to=None, start_offset=0.0):
    d = {"kind": "comm", "pattern": "continuous", "src": src, "dst": dst, "bytes": nbytes, "exec_side": side, "chunk": chunk, "streams": streams, "start_offset_s": start_offset}
    if yield_to: d["yield_to"] = yield_to
    return d
def B_single(nbytes, lead_ms, src=0, dst=1, side="src"):
    return {"kind": "comm", "pattern": "single", "src": src, "dst": dst, "bytes": nbytes, "exec_side": side, "lead_ms": lead_ms, "align_to": "A"}
def B_arr(nbytes, period, n, jitter, seed=99, src=0, dst=1):
    return {"kind": "comm", "pattern": "arrivals", "src": src, "dst": dst, "bytes": nbytes, "period_s": period, "n": n, "jitter_s": jitter, "warm_s": 1.0, "seed": seed}
def COMP(kernel, period, n, dev=1, **kw):
    return {"kind": "compute", "pattern": "arrivals", "dev": dev, "kernel": kernel, "period_s": period, "n": n, "warm_s": 1.0, **kw}
def PREFILL(mode, kv_bytes, reps, period, n, L=32, gemm_n=8192):
    return {"kind": "prefill", "pattern": "arrivals", "src": 0, "dst": 1, "layers": L, "kv_bytes": kv_bytes, "mode": mode, "gemm_n": gemm_n, "gemm_reps_per_layer": reps, "period_s": period, "n": n, "warm_s": 1.0}
def dur(a_cfg, extra=1.0):
    return a_cfg["warm_s"] + a_cfg["n"] * a_cfg["period_s"] + a_cfg.get("jitter_s", 0) + extra

def build(rep):
    runs = []  # (rq, name, cfg)
    def add(rq, name, duration, label, **tenants):
        cfg = {"_duration_s": duration, "_label": label}; cfg.update(tenants); runs.append((rq, f"{name}_r{rep}", cfg))
    # ---------------- RQ2: foreground slowdown vs background intensity (same direction 0->1)
    SZ = [("64MB", 64 * MB), ("256MB", 256 * MB), ("1GB", GB)]
    for an, ab in SZ:
        A = A_arr(ab, 0.5, 40)
        add("rq2", f"A{an}_alone", dur(A), f"A={an} alone", A=A)
        for bn, bb in [("1GB", GB), ("4GB", 4 * GB), ("8GB", 8 * GB)]:
            add("rq2", f"A{an}_Bcont{bn}", dur(A), f"A={an}, B continuous {bn} flows", A=A, B=B_cont(bb))
            add("rq2", f"A{an}_Btogether{bn}", dur(A), f"A={an}, B single {bn} starting together", A=A, B=B_single(bb, 0.0))
            add("rq2", f"A{an}_Bbefore{bn}", dur(A), f"A={an}, B single {bn} starting 20 ms before A", A=A, B=B_single(bb, 20.0))
        for duty, per in [("25", 0.188), ("50", 0.094)]:
            add("rq2", f"A{an}_Bduty{duty}", dur(A), f"A={an}, B 1GB arrivals duty~{duty}%", A=A, B=B_arr(GB, per, int(dur(A) / per), 0.05))
    # ---------------- RQ3: share vs concurrency (both saturating; A 1 stream 256MB flows)
    Acont = B_cont(256 * MB)
    add("rq3", "A_alone", 10, "A continuous 1 stream alone", A=Acont)
    for k in (1, 2, 4, 8):
        add("rq3", f"B{k}str_alone", 10, f"B alone, {k} streams", B=B_cont(256 * MB, streams=k))
        add("rq3", f"A_B{k}str", 10, f"A 1 stream vs B {k} streams", A=Acont, B=B_cont(256 * MB, streams=k))
        procs = {f"B{i}": B_cont(256 * MB) for i in range(k)}
        add("rq3", f"A_B{k}proc", 10, f"A 1 stream vs B as {k} processes x 1 stream", A=Acont, **procs)
    add("rq3", "B8proc_alone", 10, "B alone as 8 processes", **{f"B{i}": B_cont(256 * MB) for i in range(8)})
    # ---------------- RQ4: bulk vs chunked background (B 8GB flows), A random arrivals
    CH = [("bulk", 0), ("1GB", GB), ("256MB", 256 * MB), ("64MB", 64 * MB), ("16MB", 16 * MB)]
    for cn, cb in CH:
        add("rq4", f"B8GB_chunk{cn}_alone", 12, f"B alone 8GB flows chunk={cn}", B=B_cont(8 * GB, chunk=cb))
    for an, ab in [("64MB", 64 * MB), ("256MB", 256 * MB)]:
        A = A_arr(ab, 0.6, 40, jitter=0.3)
        for cn, cb in CH:
            add("rq4", f"A{an}_B8GB_chunk{cn}", dur(A), f"A={an} random arrivals, B 8GB chunk={cn}, FIFO", A=A, B=B_cont(8 * GB, chunk=cb))
            add("rq4", f"A{an}_B8GB_chunk{cn}_yield", dur(A), f"A={an} random arrivals, B 8GB chunk={cn}, B yields to A", A=A, B=B_cont(8 * GB, chunk=cb, yield_to="A"))
    if rep == 0:
        # ---------------- RQ6: compute slowdown under communication (compute on GPU1 = KV destination)
        KERN = [("gemm", {}), ("membw", {"mem_bytes": 2 * GB}), ("gemv", {"hidden": 8192, "layers": 16, "batch": 8})]
        BC = {"none": None, "B01push": B_cont(4 * GB), "B10push": B_cont(4 * GB, src=1, dst=0), "B01pull": B_cont(4 * GB, side="dst")}
        for kn, kw in KERN:
            Cc = COMP(kn, 0.05, 120, dev=1, **kw)
            for bn, b in BC.items():
                t = {"C": Cc}
                if b: t["B"] = b
                add("rq6", f"C{kn}_dev1_{bn}", dur(Cc), f"compute {kn} on GPU1, background {bn}", **t)
            add("rq6", f"C{kn}_dev1_Bbidir", dur(Cc), f"compute {kn} on GPU1, background bidirectional 4GB", C=Cc, B=B_cont(4 * GB), B2=B_cont(4 * GB, src=1, dst=0))
            Cc0 = COMP(kn, 0.05, 120, dev=0, **kw)
            add("rq6", f"C{kn}_dev0_B01push", dur(Cc0), f"compute {kn} on GPU0 (source), background 0->1 push 4GB", C=Cc0, B=B_cont(4 * GB))
            add("rq6", f"C{kn}_dev0_none", dur(Cc0), f"compute {kn} on GPU0 alone", C=Cc0)
        # RQ6b: does endpoint compute slow communication?  A 256MB arrivals while GPU1 (dst) or GPU0 (src) runs back-to-back kernels
        A = A_arr(256 * MB, 0.25, 40)
        for kn, kw in KERN:
            add("rq6", f"A256MB_Ccont{kn}_dev1", dur(A), f"A=256MB, GPU1 runs {kn} back-to-back", A=A, C=COMP(kn, 0.0005, int(dur(A) / 0.012), dev=1, **kw))
            add("rq6", f"A256MB_Ccont{kn}_dev0", dur(A), f"A=256MB, GPU0 runs {kn} back-to-back", A=A, C=COMP(kn, 0.0005, int(dur(A) / 0.012), dev=0, **kw))
        # ---------------- RQ7: directional contention
        for an, ab in [("256MB", 256 * MB), ("1GB", GB)]:
            A = A_arr(ab, 0.25, 40)
            add("rq7", f"A{an}_alone", dur(A), f"A={an} alone (0->1)", A=A)
            add("rq7", f"A{an}_Bsame", dur(A), f"A={an} 0->1, B 4GB continuous 0->1", A=A, B=B_cont(4 * GB))
            add("rq7", f"A{an}_Breverse", dur(A), f"A={an} 0->1, B 4GB continuous 1->0", A=A, B=B_cont(4 * GB, src=1, dst=0))
            add("rq7", f"A{an}_Bboth", dur(A), f"A={an} 0->1, B 4GB continuous both directions", A=A, B=B_cont(4 * GB), B2=B_cont(4 * GB, src=1, dst=0))
        # ---------------- RQ5: bulk vs layerwise prefill KV transfer (+ foreground interference)
        # scenarios: (name, kv_bytes, gemm reps/layer): 8B@32K-like (4GiB, ~90ms/layer), 8B@4K-like (512MiB, ~9ms/layer), stress (4GiB, ~4.5ms/layer => comm ~ compute)
        SC = [("32k", 4 * GB, 20, 4.0, 6), ("4k", 512 * MB, 2, 0.6, 25), ("stress", 4 * GB, 1, 0.6, 25)]
        for sn, kv, reps, per, n in SC:
            for mode in ("bulk", "layerwise"):
                P = PREFILL(mode, kv, reps, per, n)
                add("rq5", f"P{sn}_{mode}_alone", dur(P), f"prefill {sn} {mode} alone", P=P)
                A = A_arr(256 * MB, 0.1, int(dur(P) / 0.1) - 10)
                add("rq5", f"P{sn}_{mode}_A256MB", dur(P), f"prefill {sn} {mode} + foreground A 256MB every 100ms", P=P, A=A)
        A = A_arr(256 * MB, 0.1, 150)
        add("rq5", "A256MB_alone_100ms", dur(A), "A 256MB every 100 ms alone", A=A)
        # ---------------- Falsification A: maximum practical background load
        for an, ab in [("256MB", 256 * MB), ("1GB", GB)]:
            A = A_arr(ab, 0.5, 40)
            add("falsA", f"A{an}_B4proc4str", dur(A), f"A={an}, B = 4 processes x 4 streams 1GB flows", A=A, **{f"B{i}": B_cont(GB, streams=4) for i in range(4)})
            add("falsA", f"A{an}_B4proc4str_bidir", dur(A), f"A={an}, B = 2 proc x 4 str each direction", A=A, B0=B_cont(GB, streams=4), B1=B_cont(GB, streams=4), B2=B_cont(GB, streams=4, src=1, dst=0), B3=B_cont(GB, streams=4, src=1, dst=0))
    return runs

def gpu_state():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=index,temperature.gpu,clocks.sm,clocks.mem,power.draw,memory.used", "--format=csv,noheader"], capture_output=True, text=True, timeout=10).stdout.strip().replace("\n", " | ")
    except Exception as e:
        out = str(e)
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reps", type=int, default=2); ap.add_argument("--only", default=None, help="comma list of rq prefixes")
    args = ap.parse_args()
    paths.results_root(write=True)   # refuse to write into a frozen baseline
    runs = []
    for rep in range(args.reps): runs += build(rep)
    if args.only: runs = [r for r in runs if r[0] in args.only.split(",")]
    man_path = f"{ROOT}/processed_results/manifest.csv"; os.makedirs(os.path.dirname(man_path), exist_ok=True)
    new_man = not os.path.exists(man_path)
    print(f"{len(runs)} runs planned", flush=True)
    for idx, (rq, name, cfg) in enumerate(runs):
        outdir = f"{ROOT}/raw_results/{rq}"; os.makedirs(outdir, exist_ok=True)
        out = f"{outdir}/{name}"
        if os.path.exists(out + "_meta.json"):
            continue
        cfg_path = out + "_cfg.json"; json.dump(cfg, open(cfg_path, "w"), indent=1)
        gs0 = gpu_state(); t0 = time.time()
        print(f"[{idx+1}/{len(runs)}] {time.strftime('%H:%M:%S')} {rq}/{name}: {cfg['_label']}", flush=True)
        r = subprocess.run([PY, TENANTS, "--config", cfg_path, "--out", out], capture_output=True, text=True)
        t1 = time.time()
        if r.returncode != 0 or not os.path.exists(out + "_meta.json"):
            print("   FAILED rc=", r.returncode, r.stderr[-2000:], flush=True)
            open(out + "_FAILED.log", "w").write(r.stdout + "\n" + r.stderr)
        else:
            print("   ", r.stdout.strip()[-200:], f"({t1-t0:.1f}s)", flush=True)
        with open(man_path, "a", newline="") as f:
            w = csv.writer(f)
            if new_man: w.writerow(["idx", "rq", "name", "label", "wall_start", "wall_end", "elapsed_s", "rc", "gpu_state_before", "gpu_state_after"]); new_man = False
            w.writerow([idx, rq, name, cfg["_label"], t0, t1, round(t1 - t0, 1), r.returncode, gs0, gpu_state()])
    print("SWEEP DONE", time.strftime("%H:%M:%S"), flush=True)

if __name__ == "__main__":
    main()
