"""RQ1: GPU-to-GPU transfer time/bandwidth vs message size, no interference.
Hypothesis: large transfers approach a stable asymptotic bandwidth; small transfers are dominated by fixed overhead.
Supports: time(size) ~ a + size/BW with a constant and BW plateau; weakens: no plateau / large variance / strong asymmetry.
Protocol: for each (direction, exec_side) run R rounds; in each round visit all sizes in a shuffled order
(deterministic seed) so slow drift of the shared machine hits all sizes equally.  Per trial: issue -> event sync.
Output: raw_results/rq1_baseline.csv (one row per trial) + raw_results/rq1_meta.json
"""
import sys, os, csv, json, time, random, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))
import paths
import torch, commlib as C

ap = argparse.ArgumentParser()
ap.add_argument("--rounds", type=int, default=40)
ap.add_argument("--out", default=None, help="CSV path [<results>/raw_results/rq1_baseline.csv]")
ap.add_argument("--tag", default="")
args = ap.parse_args()
if args.out is None:
    args.out = os.path.join(paths.results_root(write=True), "raw_results", "rq1_baseline.csv")

SIZES = [("4KB", 4 << 10), ("64KB", 64 << 10), ("1MB", 1 << 20), ("16MB", 16 << 20), ("64MB", 64 << 20), ("256MB", 256 << 20),
         ("1GB", 1 << 30), ("2GB", 2 << 30), ("4GB", 4 << 30), ("8GB", 8 << 30)]
C.enable_peer_access(0, 1)
rng = random.Random(1234)
meta = {"env": C.env_record(), "rounds": args.rounds, "sizes": SIZES, "start_time": time.strftime("%Y-%m-%d %H:%M:%S"), "tag": args.tag,
        "path": "cudaMemcpyPeerAsync, PCIe Gen4 x16 + UPI (nvidia-smi topo = SYS), P2P enabled"}
rows = []
# one 8 GiB src+dst buffer per direction; smaller sizes copy a prefix (same buffers -> no allocation effects)
bufs = {}
for d in (0, 1):
    bufs[d] = C.alloc(8 << 30, d)
for (src, dst) in ((0, 1), (1, 0)):
    for side in ("src", "dst"):
        tr = C.Transfer(src, dst, 8 << 30, exec_side=side, src_buf=bufs[src], dst_buf=bufs[dst])
        for _, n in SIZES: tr.timed(n)  # warm-up each size once
        for r in range(args.rounds):
            order = SIZES[:]; rng.shuffle(order)
            for name, n in order:
                h, e = tr.timed(n)
                rows.append({"direction": f"{src}->{dst}", "exec_side": side, "size_name": name, "bytes": n, "round": r,
                             "host_ms": round(h, 4), "event_ms": round(e, 4), "gbps_host": round(n / h / 1e6, 3), "t_wall": round(time.time(), 3)})
        print(f"done {src}->{dst} {side}", flush=True)
        del tr
os.makedirs(os.path.dirname(args.out), exist_ok=True)
with open(args.out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
meta["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S"); meta["n_rows"] = len(rows)
json.dump(meta, open(args.out.replace(".csv", "_meta.json"), "w"), indent=1)
# quick console summary
import collections
g = collections.defaultdict(list)
for r in rows: g[(r["direction"], r["exec_side"], r["size_name"])].append(r["host_ms"])
for k in sorted(g, key=lambda k: (k[0], k[1], dict(SIZES)[k[2]])):
    s = C.summarize(g[k]); n = dict(SIZES)[k[2]]
    print(f"{k[0]} {k[1]:3s} {k[2]:>5s} n={s['n']:3d} med={s['median']:9.3f}ms p95={s['p95']:9.3f} p99={s['p99']:9.3f} max={s['max']:9.3f}  {n/s['median']/1e6:6.2f} GB/s(med)")
