"""nccl_xnode_check.py — Phase A5/A4: which transport does NCCL select BETWEEN TWO NODES, and what bandwidth does it reach?

Run as two Slurm tasks, one per node (srun --nodes=2 --ntasks=2 --ntasks-per-node=1).  Rank 0 (node A) sends,
rank 1 (node B) receives, with torch.distributed isend/irecv over NCCL, several message sizes, R rounds each.
NCCL_DEBUG=INFO goes to a per-rank log; the script parses the channel lines ("via NET/IB/0/GDRDMA" = GPUDirect
RDMA, "via NET/IB/0" = host-staged) and records them in the meta file.  Nothing here is a contention experiment.

Environment (set by the sbatch script): MASTER_ADDR, MASTER_PORT, SLURM_PROCID, DNF_IB_HCA (optional).
Output: <out>.csv (one row per trial), <out>_meta.json, <out>_nccl.<host>.<pid>.log.
"""
import os, sys, csv, json, time, socket, glob, re, argparse
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--rounds", type=int, default=10)
ap.add_argument("--sizes", default="64KB,1MB,16MB,64MB,256MB,1GB")
ap.add_argument("--gdr", default="auto", help="auto | on (NCCL_NET_GDR_LEVEL=SYS) | off (NCCL_NET_GDR_LEVEL=LOC... forces host staging)")
args = ap.parse_args()
rank = int(os.environ.get("SLURM_PROCID", os.environ.get("RANK", "0")))
world = int(os.environ.get("SLURM_NTASKS", os.environ.get("WORLD_SIZE", "2")))
os.environ.setdefault("NCCL_DEBUG", "INFO")
os.environ["NCCL_DEBUG_FILE"] = f"{args.out}_nccl.%h.%p.log"
if args.gdr == "on": os.environ["NCCL_NET_GDR_LEVEL"] = "SYS"
elif args.gdr == "off": os.environ["NCCL_NET_GDR_LEVEL"] = "LOC"; os.environ["NCCL_NET_GDR_READ"] = "0"
if os.environ.get("DNF_IB_HCA"): os.environ.setdefault("NCCL_IB_HCA", os.environ["DNF_IB_HCA"])
import torch, torch.distributed as dist
UNITS = {"KB": 1 << 10, "MB": 1 << 20, "GB": 1 << 30}
def parse_size(s):
    for u, v in UNITS.items():
        if s.endswith(u): return int(float(s[:-len(u)]) * v)
    return int(s)
sizes = [(s, parse_size(s)) for s in args.sizes.split(",")]
dev = 0; torch.cuda.set_device(dev)
dist.init_process_group("nccl", rank=rank, world_size=world)
maxn = max(n for _, n in sizes)
buf = torch.full((maxn,), 0xA5 if rank == 0 else 0, dtype=torch.uint8, device="cuda:0")
torch.cuda.synchronize()
def xfer(n):
    v = buf[:n]
    return dist.isend(v, 1) if rank == 0 else dist.irecv(v, 0)
for _, n in sizes[:3]:
    w = xfer(n); w.wait(); torch.cuda.synchronize()
dist.barrier()
rows = []
for r in range(args.rounds):
    for name, n in sizes:
        dist.barrier()
        t0 = time.perf_counter(); w = xfer(n); w.wait(); torch.cuda.synchronize(); t1 = time.perf_counter()
        rows.append({"rank": rank, "host": socket.gethostname(), "size_name": name, "bytes": n, "round": r, "host_ms": round((t1 - t0) * 1e3, 4), "gbps": round(n / (t1 - t0) / 1e9, 3)})
ok = True
if rank == 1: ok = bool((buf[:1 << 20] == 0xA5).all().item())
dist.barrier(); dist.destroy_process_group()
with open(f"{args.out}.rank{rank}.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
time.sleep(1)
transports, netlines = set(), set()
for lf in glob.glob(f"{args.out}_nccl.*.log"):
    for line in open(lf, errors="ignore"):
        m = re.search(r"-> \d+\[\d+\] (?:\[\w+\] )?via (\S+)", line)
        if m: transports.add(m.group(1))
        if ("NET/IB" in line and ("Using" in line or "GDR" in line.upper())) or "Connected all rings" in line: netlines.add(line.strip()[-160:])
import collections, statistics
g = collections.defaultdict(list)
for r_ in rows: g[r_["size_name"]].append(r_["host_ms"])
summary = {k: {"median_ms": statistics.median(v), "min_ms": min(v), "max_ms": max(v), "gbps_med": dict(sizes)[k] / statistics.median(v) / 1e6} for k, v in g.items()}
meta = {"rank": rank, "host": socket.gethostname(), "world": world, "master": os.environ.get("MASTER_ADDR"), "gdr_arg": args.gdr,
        "env": {k: v for k, v in os.environ.items() if k.startswith("NCCL_") or k in ("CUDA_VISIBLE_DEVICES", "SLURM_JOB_ID", "SLURM_JOB_NODELIST")},
        "torch": torch.__version__, "nccl": ".".join(map(str, torch.cuda.nccl.version())), "gpu": torch.cuda.get_device_name(0),
        "integrity_ok": ok, "nccl_transports_seen": sorted(transports), "net_lines": sorted(netlines), "summary": summary, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
json.dump(meta, open(f"{args.out}_meta.rank{rank}.json", "w"), indent=1)
print(f"[rank {rank} {socket.gethostname()}] transports={sorted(transports)} integrity={ok}", flush=True)
for k in summary: print(f"[rank {rank}] {k:>6s} median {summary[k]['median_ms']:9.3f} ms  {summary[k]['gbps_med']:6.2f} GB/s", flush=True)
