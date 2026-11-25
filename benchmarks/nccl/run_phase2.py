"""Phase 2 (after the copy-engine sweep): the same foreground/background experiment over NCCL on three transports.
  p2p : NCCL_P2P_LEVEL=SYS            -> direct P2P over PCIe+UPI using SM kernels (not copy engines)
  shm : NCCL_P2P_DISABLE=1            -> host shared-memory staging
  ib  : NCCL_P2P_DISABLE=1 NCCL_SHM_DISABLE=1 -> NET transport = InfiniBand loopback through the NIC (real RDMA QPs).  Correction 2026-11-24: NCCL logged NET/IB/0/GDRDMA, i.e. GPUDirect RDMA was used, not host staging
Also: the "many flows" concurrency test on the ib path (B = 4 tenants => 4 communicators => separate QPs).
"""
import os, sys, json, subprocess, time, csv, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))
import paths
ROOT = paths.results_root(); PY = paths.PYTHON
IB_HCA = os.environ.get("DNF_IB_HCA", "mlx5_0")   # RDMA device for the NCCL NET/IB transport (mlx5_0 on adroit-h11g1)
MB, GB = 1 << 20, 1 << 30
ENVS = {"p2p": {"NCCL_P2P_LEVEL": "SYS"}, "shm": {"NCCL_P2P_DISABLE": "1"}, "ib": {"NCCL_P2P_DISABLE": "1", "NCCL_SHM_DISABLE": "1", "NCCL_IB_HCA": IB_HCA, "NCCL_NET_GDR_LEVEL": "SYS"}}
def A_arr(nbytes, period, n): return {"pattern": "arrivals", "src": 0, "dst": 1, "bytes": nbytes, "period_s": period, "n": n, "warm_s": 1.0}
def B_cont(nbytes, src=0, dst=1, off=0.0): return {"pattern": "continuous", "src": src, "dst": dst, "bytes": nbytes, "start_offset_s": off}
def dur(a): return a["warm_s"] + a["n"] * a["period_s"] + 1.0
def build():
    runs = []
    def add(name, duration, label, env, **t):
        c = {"_duration_s": duration, "_label": label, "_env": env}; c.update(t); runs.append((name, c))
    for tr, env in ENVS.items():
        for an, ab in (("256MB", 256 * MB), ("1GB", GB)):
            A = A_arr(ab, 0.5, 30)
            add(f"{tr}_A{an}_alone", dur(A), f"NCCL/{tr}: A={an} alone", env, A=A)
            add(f"{tr}_A{an}_Bcont1GB", dur(A), f"NCCL/{tr}: A={an}, B continuous 1GB", env, A=A, B=B_cont(GB))
            add(f"{tr}_A{an}_Breverse1GB", dur(A), f"NCCL/{tr}: A={an}, B continuous 1GB reverse (1->0)", env, A=A, B=B_cont(GB, 1, 0))
        add(f"{tr}_B1GB_alone", 10, f"NCCL/{tr}: B continuous 1GB alone", env, B=B_cont(GB))
        A = A_arr(256 * MB, 0.5, 30)
        add(f"{tr}_A256MB_B4tenants", dur(A), f"NCCL/{tr}: A=256MB, B = 4 tenants (4 communicators) continuous 1GB", env, A=A, **{f"B{i}": B_cont(GB) for i in range(4)})
    return runs
def main():
    paths.results_root(write=True)   # refuse to write into a frozen baseline
    runs = build(); outdir = f"{ROOT}/raw_results/phase2_nccl"; os.makedirs(outdir, exist_ok=True)
    print(f"{len(runs)} runs", flush=True)
    for i, (name, cfg) in enumerate(runs):
        out = f"{outdir}/{name}"
        if os.path.exists(out + "_meta.json"): continue
        cp = out + "_cfg.json"; json.dump(cfg, open(cp, "w"), indent=1)
        print(f"[{i+1}/{len(runs)}] {time.strftime('%H:%M:%S')} {name}: {cfg['_label']}", flush=True); t0 = time.time()
        try:
            r = subprocess.run([PY, paths.NCCL_TENANTS, "--config", cp, "--out", out], capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired as e:   # Della job 18320009: one of five tenant processes hung in p2p_A256MB_B4tenants and the whole sweep died
            print(f"  TIMEOUT after 600 s (partial outputs kept under {out}*); killing stray tenant processes and continuing", flush=True)
            subprocess.run(["pkill", "-u", os.environ.get("USER", ""), "-f", "nccl_tenants.py"]); subprocess.run(["pkill", "-u", os.environ.get("USER", ""), "-f", "multiprocessing.spawn"])
            open(out + "_TIMEOUT.txt", "w").write(f"timed out after 600 s\n{e}\n"); continue
        if r.returncode != 0 or not os.path.exists(out + "_meta.json"):
            print("   FAILED", r.returncode, r.stderr[-1500:], flush=True); open(out + "_FAILED.log", "w").write(r.stdout + "\n" + r.stderr)
        else: print("   ", r.stdout.strip()[-300:], f"({time.time()-t0:.0f}s)", flush=True)
    print("PHASE2 DONE", flush=True)
if __name__ == "__main__": main()
