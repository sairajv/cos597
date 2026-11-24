"""nccl_tenants.py — multi-tenant GPU-to-GPU transfers over NCCL (torch.distributed), one 2-rank process group per tenant.

Why: cudaMemcpyPeerAsync uses copy engines.  NCCL's intra-node P2P transport uses SM kernels writing peer memory; its SHM
transport stages through host memory; and with P2P and SHM disabled it falls back to the NET transport — on this node the
InfiniBand NIC mlx5_0 in loopback, i.e. REAL RDMA queue pairs.  (Correction 2026-11-24: this docstring said "host-staged, no GPUDirect"; the Adroit run's
NCCL logs show "via NET/IB/0/GDRDMA", i.e. GPUDirect RDMA through dma-buf was used.)  NOTE: both ranks of a tenant are
spawned on ONE node and rendezvous through a node-local file store (/tmp), so this script cannot run across nodes as is.
Each tenant = separate processes + separate NCCL communicator (=> separate QPs on the NET path).

Patterns: arrivals (rank1 posts irecv 20 ms before the scheduled arrival; rank0 isends at the arrival; FCT measured on rank0),
continuous (back-to-back send/recv of `bytes`).  Transport is selected by the run's "_env" (NCCL_* variables).
"""
import sys, os, csv, json, time, random, argparse, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp

def sleep_until(t):
    while True:
        d = t - time.perf_counter()
        if d <= 0: return
        if d > 0.002: time.sleep(d - 0.0015)

def arrival_schedule(cfg, t0):
    rng = random.Random(cfg.get("seed", 7)); warm = cfg.get("warm_s", 1.0); period = cfg["period_s"]; jit = cfg.get("jitter_s", 0.0)
    return [t0 + warm + i * period + (rng.uniform(0, jit) if jit else 0.0) for i in range(cfg["n"])]

def run_rank(name, cfg, rank, t0, stop_at, store_dir, port, out_path, q):
    import torch, torch.distributed as dist
    src, dst = cfg["src"], cfg["dst"]
    dev = src if rank == 0 else dst            # rank 0 = sender, rank 1 = receiver
    torch.cuda.set_device(dev)
    os.environ["MASTER_ADDR"] = "127.0.0.1"; os.environ["MASTER_PORT"] = str(port)
    dist.init_process_group("nccl", rank=rank, world_size=2, init_method=f"file://{store_dir}/{name}.store")
    nbytes = int(cfg["bytes"]); buf = torch.full((nbytes,), 0xA5 if rank == 0 else 0, dtype=torch.uint8, device=f"cuda:{dev}")
    torch.cuda.synchronize(dev)
    def xfer(n=None):
        n = nbytes if n is None else n; v = buf[:n]
        w = dist.isend(v, 1) if rank == 0 else dist.irecv(v, 0)
        return w
    # warm-up (also establishes the transport)
    for _ in range(3):
        w = xfer(min(nbytes, 64 << 20)); w.wait(); torch.cuda.synchronize(dev)
    dist.barrier(); torch.cuda.synchronize(dev)
    rows = []
    if cfg["pattern"] == "arrivals":
        sched = arrival_schedule(cfg, t0)
        for i, ta in enumerate(sched):
            sleep_until(ta - (0.020 if rank == 1 else 0.0))
            t_issue = time.perf_counter(); w = xfer(); w.wait(); torch.cuda.synchronize(dev); t_done = time.perf_counter()
            rows.append({"tenant": name, "rank": rank, "i": i, "t_sched": ta - t0, "t_issue": t_issue - t0, "t_done": t_done - t0, "late_ms": (t_issue - ta) * 1e3 if rank == 0 else 0.0, "bytes": nbytes, "host_ms": (t_done - t_issue) * 1e3})
    else:
        sleep_until(t0 + cfg.get("start_offset_s", 0.0)); k = 0
        while time.perf_counter() < stop_at:
            t_issue = time.perf_counter(); w = xfer(); w.wait(); torch.cuda.synchronize(dev); t_done = time.perf_counter()
            rows.append({"tenant": name, "rank": rank, "i": k, "t_sched": 0.0, "t_issue": t_issue - t0, "t_done": t_done - t0, "late_ms": 0.0, "bytes": nbytes, "host_ms": (t_done - t_issue) * 1e3}); k += 1
        # let the peer know we are done: one more tiny transfer with a sentinel is complex; instead both sides stop by time (same stop_at)
    ok = True
    if rank == 1 and cfg["pattern"] == "arrivals": ok = bool((buf[:min(nbytes, 1 << 20)] == 0xA5).all().item())
    dist.barrier(); dist.destroy_process_group()
    if rank == 0 or cfg["pattern"] == "arrivals":
        with open(out_path if rank == 0 else out_path.replace(".csv", "_rank1.csv"), "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["tenant"]); wr.writeheader()
            for r in rows: wr.writerow({kk: (round(v, 5) if isinstance(v, float) else v) for kk, v in r.items()})
    q.put((name, rank, len(rows), ok))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", required=True); ap.add_argument("--out", required=True); args = ap.parse_args()
    cfg = json.load(open(args.config)) if os.path.exists(args.config) else json.loads(args.config)
    duration = cfg.pop("_duration_s"); label = cfg.pop("_label", ""); env = cfg.pop("_env", {})
    for k, v in env.items(): os.environ[k] = str(v)
    os.environ.setdefault("NCCL_DEBUG", "INFO"); os.environ["NCCL_DEBUG_FILE"] = args.out + "_nccl.%h.%p.log"
    names = [k for k in cfg if not k.startswith("_")]
    store_dir = f"/tmp/nccl_store_{os.getpid()}"; os.makedirs(store_dir, exist_ok=True)
    ctx = mp.get_context("spawn"); q = ctx.Queue()
    t0 = time.perf_counter() + 15.0; stop_at = t0 + duration
    procs = []
    for ti, n in enumerate(names):
        for rank in (0, 1):
            procs.append(ctx.Process(target=run_rank, args=(n, cfg[n], rank, t0, stop_at, store_dir, 29500 + ti, f"{args.out}_{n}.csv", q)))
    wall0 = time.time()
    for p in procs: p.start()
    for p in procs: p.join()
    res = {}
    while not q.empty():
        n, r, c, ok = q.get(); res[f"{n}:{r}"] = {"rows": c, "integrity_ok": ok}
    # transport actually used, from NCCL debug logs
    import glob, re
    transports = set()
    for lf in glob.glob(args.out + "_nccl.*.log"):
        for line in open(lf, errors="ignore"):
            m = re.search(r"-> \d\[\d\] via (\S+)", line)
            if m: transports.add(m.group(1))
    meta = {"label": label, "config": cfg, "env": env, "duration_s": duration, "wall_start": wall0, "wall_end": time.time(), "results": res, "exit_codes": [p.exitcode for p in procs], "nccl_transports_seen": sorted(transports)}
    json.dump(meta, open(f"{args.out}_meta.json", "w"), indent=1)
    print(json.dumps({"out": args.out, "results": res, "transports": sorted(transports), "exit": [p.exitcode for p in procs]}))

if __name__ == "__main__":
    main()
