"""queue_engine.py — RQ4b: a shared *software* transfer engine (one process, one CUDA context) serving two tenants.
Models the realistic P/D case where one transfer engine per GPU moves KV for every tenant.

B: one 8 GB flow.  A: one transfer of a_bytes arriving at a random time while B is in flight (uniform in [0.05, 0.5] of B's alone duration).
Policies (all in ONE process):
  bulk_fifo     : B issued as one cudaMemcpyPeerAsync on stream S; A issued on S when it arrives (queued behind B on the same stream).
  chunk_fifo    : B issued chunk-by-chunk on S (sync after each chunk); A issued on S after the chunk in flight (FIFO at chunk granularity == same as priority here, kept for completeness).
  chunk_prio    : like chunk_fifo but A is issued before B's next chunk as soon as it is pending (preemption at chunk granularity).
  two_streams   : B on S (bulk, no chunking); A on its own stream S2 when it arrives -> hardware sharing inside one context.
Measured: A FCT = completion - arrival (host clock); B FCT; total; B throughput.  Trials: `--trials` per (chunk, policy).
"""
import sys, os, csv, json, time, random, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))
import torch, commlib as C
MB, GB = 1 << 20, 1 << 30
ap = argparse.ArgumentParser(); ap.add_argument("--trials", type=int, default=20); ap.add_argument("--a_bytes", type=int, default=64 * MB); ap.add_argument("--out", required=True); args = ap.parse_args()
C.enable_peer_access(0, 1)
B_BYTES = 8 * GB
bsrc, bdst = C.alloc(B_BYTES, 0), C.alloc(B_BYTES, 1, fill=False); asrc, adst = C.alloc(args.a_bytes, 0), C.alloc(args.a_bytes, 1, fill=False)
S = torch.cuda.Stream(device=0); S2 = torch.cuda.Stream(device=0)
with torch.cuda.device(0):
    evA0, evA1, evB0, evB1 = [torch.cuda.Event(enable_timing=True) for _ in range(4)]
rng = random.Random(42)
# alone references
def copy(dst, src, n, stream, off=0):
    C.memcpy_peer_async(dst[off:], 1, src[off:], 0, n, stream)
for _ in range(2): copy(bdst, bsrc, B_BYTES, S); S.synchronize()
t0 = time.perf_counter(); copy(bdst, bsrc, B_BYTES, S); S.synchronize(); TB = time.perf_counter() - t0
t0 = time.perf_counter(); copy(adst, asrc, args.a_bytes, S); S.synchronize(); TA = time.perf_counter() - t0
print(f"alone: B 8GB {TB*1e3:.1f} ms, A {args.a_bytes/MB:.0f}MB {TA*1e3:.2f} ms", flush=True)
CH = [("bulk", 0), ("1GB", GB), ("256MB", 256 * MB), ("64MB", 64 * MB), ("16MB", 16 * MB), ("4MB", 4 * MB)]
rows = []
def trial(policy, chunk, arrival):
    """returns (A_fct_s, B_fct_s, total_s)"""
    torch.cuda.synchronize(0); torch.cuda.synchronize(1)
    start = time.perf_counter(); a_issued = None; a_done = None; a_arr = start + arrival
    if policy in ("bulk_fifo", "two_streams"):
        copy(bdst, bsrc, B_BYTES, S); evB1.record(S)
        # wait for A's arrival on the host, then issue A
        while time.perf_counter() < a_arr: pass
        st = S if policy == "bulk_fifo" else S2
        copy(adst, asrc, args.a_bytes, st); evA1.record(st)
        evA1.synchronize(); a_done = time.perf_counter(); evB1.synchronize(); b_done = time.perf_counter()
    else:
        n = B_BYTES // chunk; off = 0; pending = True
        for j in range(n):
            if policy == "chunk_prio" and pending and time.perf_counter() >= a_arr:
                copy(adst, asrc, args.a_bytes, S); evA1.record(S); evA1.synchronize(); a_done = time.perf_counter(); pending = False
            copy(bdst, bsrc, chunk, S, off); off += chunk; S.synchronize()
            if policy == "chunk_fifo" and pending and time.perf_counter() >= a_arr:
                copy(adst, asrc, args.a_bytes, S); evA1.record(S); evA1.synchronize(); a_done = time.perf_counter(); pending = False
        b_done = time.perf_counter()
        if pending:  # A arrived after B finished (should not happen with arrival <= 0.5 TB) -> issue now
            while time.perf_counter() < a_arr: pass
            copy(adst, asrc, args.a_bytes, S); S.synchronize(); a_done = time.perf_counter()
    return a_done - a_arr, b_done - start, max(a_done, b_done) - start
for cn, cb in CH:
    for policy in (["bulk_fifo", "two_streams"] if cb == 0 else ["chunk_fifo", "chunk_prio"]):
        for t in range(args.trials):
            arrival = rng.uniform(0.05, 0.5) * TB
            a_fct, b_fct, tot = trial(policy, cb, arrival)
            rows.append({"policy": policy, "chunk": cn, "chunk_bytes": cb, "trial": t, "arrival_s": arrival, "A_bytes": args.a_bytes, "A_alone_ms": TA * 1e3, "A_fct_ms": a_fct * 1e3, "B_alone_ms": TB * 1e3, "B_fct_ms": b_fct * 1e3, "total_ms": tot * 1e3, "B_GBps": B_BYTES / b_fct / 1e9})
        import statistics
        af = [r["A_fct_ms"] for r in rows if r["policy"] == policy and r["chunk"] == cn]; bf = [r["B_fct_ms"] for r in rows if r["policy"] == policy and r["chunk"] == cn]
        print(f"{policy:12s} chunk={cn:6s} A fct med={statistics.median(af):8.2f} max={max(af):8.2f} ms | B fct med={statistics.median(bf):7.1f} ms (alone {TB*1e3:.1f})", flush=True)
with open(args.out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); [w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()}) for r in rows]
json.dump({"TB_alone_s": TB, "TA_alone_s": TA, "a_bytes": args.a_bytes, "trials": args.trials, "env": C.env_record()}, open(args.out.replace(".csv", "_meta.json"), "w"), indent=1)
