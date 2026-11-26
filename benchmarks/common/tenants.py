"""tenants.py — two-tenant GPU communication/compute interference runner.

Each tenant is a SEPARATE OS PROCESS with its own CUDA context (as prefill/decode
workers of different serving tenants would be).  Tenants synchronise their start via a
shared t0 and then follow their own pattern:

  kind=comm, pattern=arrivals   : issue one transfer of `bytes` at scheduled times
                                  t0 + warm + i*period (+ optional uniform jitter), i < n;
                                  record FCT (host) and CE time (events).  [foreground "A"]
  kind=comm, pattern=continuous : back-to-back transfers of `bytes`, split into `chunk`
                                  byte chunks (chunk=0 -> single copy) on `streams` streams,
                                  until stop time; record every chunk's completion.
                                  yield_to=<name>: before issuing the next chunk, wait while
                                  that tenant has a transfer in flight (strict priority).
                                  [background "B"]
  kind=comm, pattern=single     : for each foreground arrival i issue ONE transfer of `bytes`
                                  at t_arrival_i - lead_ms (B "starts slightly before A").
  kind=compute, pattern=arrivals: run a kernel (gemm | membw | gemv) `n` times at `period`,
                                  record kernel time (events).  [RQ6]
  kind=prefill, pattern=arrivals: synthetic L-layer prefill: compute stage + per-layer KV
                                  chunk; mode=bulk (transfer all after layer L) or
                                  mode=layerwise (transfer layer l's chunk on a 2nd stream
                                  right after it is produced).  [RQ5]

Shared memory: a multiprocessing Array 'inflight' flags (one per tenant) lets a tenant
yield to another; the foreground's planned arrival schedule is deterministic so other
tenants can align to it without communication.

Output: one CSV row per completed transfer/kernel per tenant, plus a JSON meta file.
"""
import sys, os, csv, json, time, random, argparse, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp

def sleep_until(t):
    while True:
        d = t - time.perf_counter()
        if d <= 0: return
        if d > 0.002: time.sleep(d - 0.0015)
        # spin for the last ~1.5 ms for precise arrivals

def arrival_schedule(cfg, t0):
    rng = random.Random(cfg.get("seed", 7))
    warm = cfg.get("warm_s", 0.5); period = cfg["period_s"]; jit = cfg.get("jitter_s", 0.0); n = cfg["n"]
    return [t0 + warm + i * period + (rng.uniform(0, jit) if jit else 0.0) for i in range(n)]

def run_tenant(name, cfg, t0, stop_at, inflight, idx_map, out_path, meta_q):
    import torch, commlib as C
    torch.cuda.init(); C.enable_peer_access(0, 1)
    my = idx_map[name]
    rows = []
    kind, pattern = cfg["kind"], cfg["pattern"]
    pri = cfg.get("stream_priority", 0)
    if kind == "comm":
        src, dst, nbytes, side = cfg["src"], cfg["dst"], int(cfg["bytes"]), cfg.get("exec_side", "src")
        nstreams = int(cfg.get("streams", 1))
        # one buffer pair; each stream copies its own slice region [s*nbytes, (s+1)*nbytes)
        sbuf = C.alloc(nbytes * nstreams, src); dbuf = C.alloc(nbytes * nstreams, dst, fill=False)
        trs = [C.Transfer(src, dst, nbytes, exec_side=side, src_buf=sbuf[s * nbytes:(s + 1) * nbytes], dst_buf=dbuf[s * nbytes:(s + 1) * nbytes], priority=pri) for s in range(nstreams)]
        for tr in trs:
            for _ in range(2): tr.timed(min(nbytes, 64 << 20))  # warm-up (small, so no interference with others' warm-up)
        torch.cuda.synchronize(src); torch.cuda.synchronize(dst)
        if pattern == "arrivals":
            sched = arrival_schedule(cfg, t0); tr = trs[0]
            pace = float(cfg.get("pace_gbps", 0.0)) * 1e9; pchunk = int(cfg.get("chunk", 0)) or (min(nbytes, 64 << 20) if pace > 0 else nbytes)
            for i, ta in enumerate(sched):
                sleep_until(ta)
                inflight[my] = 1
                if pace > 0:   # Phase III: software-paced transfer (token bucket at chunk granularity) = the measured fair-share reference on this path
                    t_issue = time.perf_counter(); sent = 0
                    for j in range(math.ceil(nbytes / pchunk)):
                        off = j * pchunk; n = min(pchunk, nbytes - off)
                        if j > 0:
                            tgt = t_issue + sent / pace
                            while time.perf_counter() < tgt: pass
                        tr.issue(n, off); tr.ev1.synchronize(); sent += n
                    t_done = time.perf_counter()
                else:
                    t_issue = time.perf_counter(); tr.issue(); tr.ev1.synchronize(); t_done = time.perf_counter()
                inflight[my] = 0
                rows.append({"tenant": name, "i": i, "t_sched": ta - t0, "t_issue": t_issue - t0, "t_done": t_done - t0, "late_ms": (t_issue - ta) * 1e3,
                             "bytes": nbytes, "host_ms": (t_done - t_issue) * 1e3, "event_ms": tr.ev0.elapsed_time(tr.ev1), "stream": 0, "chunk_i": 0})
        elif pattern == "single":
            # align to the foreground tenant's schedule
            fg = cfg["align_to"]; sched = arrival_schedule(fg, t0); lead = cfg.get("lead_ms", 0.0) / 1e3; tr = trs[0]
            for i, ta in enumerate(sched):
                sleep_until(ta - lead)
                inflight[my] = 1
                t_issue = time.perf_counter(); tr.issue(); tr.ev1.synchronize(); t_done = time.perf_counter()
                inflight[my] = 0
                rows.append({"tenant": name, "i": i, "t_sched": ta - lead - t0, "t_issue": t_issue - t0, "t_done": t_done - t0, "late_ms": (t_issue - (ta - lead)) * 1e3,
                             "bytes": nbytes, "host_ms": (t_done - t_issue) * 1e3, "event_ms": tr.ev0.elapsed_time(tr.ev1), "stream": 0, "chunk_i": 0})
        elif pattern == "burst":
            # Phase III G (2026-11-26): on/off windows of burst_s / idle_s from the common t0; messages of `bytes`; a message is not
            # started if the running estimate says it would end after the window; realized windows recorded per message (burst index).
            burst = float(cfg["burst_s"]); idle = float(cfg["idle_s"]); start = t0 + cfg.get("start_offset_s", 0.0); tr = trs[0]
            ema = None; b = 0; k = 0
            while True:
                ws = start + b * (burst + idle); we = ws + burst
                if ws >= stop_at: break
                sleep_until(ws)
                while True:
                    now = time.perf_counter(); est = ema if ema is not None else nbytes / 50e9
                    if now + est > we: break
                    t_issue = time.perf_counter(); tr.issue(); tr.ev1.synchronize(); t_done = time.perf_counter(); dt = t_done - t_issue
                    ema = dt if ema is None else 0.7 * ema + 0.3 * dt
                    rows.append({"tenant": name, "i": k, "t_sched": ws - t0, "t_issue": t_issue - t0, "t_done": t_done - t0, "late_ms": 0.0, "bytes": nbytes, "host_ms": dt * 1e3, "event_ms": tr.ev0.elapsed_time(tr.ev1), "stream": 0, "chunk_i": b}); k += 1
                b += 1
        elif pattern == "continuous":
            chunk = int(cfg.get("chunk", 0)) or nbytes
            nchunks = math.ceil(nbytes / chunk)
            yield_to = cfg.get("yield_to"); yidx = idx_map[yield_to] if yield_to else None
            start = t0 + cfg.get("start_offset_s", 0.0)
            sleep_until(start)
            k = 0
            # round-robin across streams: each "flow" = full nbytes on one stream, issued chunk by chunk.
            # With nstreams>1 all streams run their flows concurrently (each flow is issued chunk-by-chunk, synced per chunk).
            # Implementation: issue chunk j on every stream, then wait for all; this keeps streams concurrent.
            while time.perf_counter() < stop_at:
                flow_t0 = time.perf_counter()
                for j in range(nchunks):
                    if yidx is not None:
                        while inflight[yidx]:  # strict priority: wait for foreground to finish
                            time.sleep(0.0002)
                    off = j * chunk; n = min(chunk, nbytes - off)
                    t_issue = time.perf_counter()
                    for s, tr in enumerate(trs):
                        tr.issue(n, off)
                    for s, tr in enumerate(trs):
                        tr.ev1.synchronize()
                    t_done = time.perf_counter()
                    for s, tr in enumerate(trs):
                        rows.append({"tenant": name, "i": k, "t_sched": flow_t0 - t0, "t_issue": t_issue - t0, "t_done": t_done - t0, "late_ms": 0.0,
                                     "bytes": n, "host_ms": (t_done - t_issue) * 1e3, "event_ms": tr.ev0.elapsed_time(tr.ev1), "stream": s, "chunk_i": j})
                    if time.perf_counter() >= stop_at: break
                k += 1
        del trs, sbuf, dbuf
    elif kind == "compute":
        dev = cfg["dev"]; torch.cuda.set_device(dev); kname = cfg["kernel"]
        stream = torch.cuda.Stream(device=dev, priority=pri)
        with torch.cuda.device(dev):
            ev0 = torch.cuda.Event(enable_timing=True); ev1 = torch.cuda.Event(enable_timing=True)
            if kname == "gemm":
                N = int(cfg.get("gemm_n", 8192)); a = torch.randn(N, N, device=dev, dtype=torch.float16); b = torch.randn(N, N, device=dev, dtype=torch.float16); c = torch.empty(N, N, device=dev, dtype=torch.float16)
                def kern(): torch.matmul(a, b, out=c)
                work_bytes = 0; flops = 2 * N ** 3
            elif kname == "membw":
                n = int(cfg.get("mem_bytes", 2 << 30)); x = torch.empty(n, device=dev, dtype=torch.uint8); y = torch.empty(n, device=dev, dtype=torch.uint8); x.fill_(1)
                def kern(): y.copy_(x)   # device-local copy kernel: reads n, writes n
                work_bytes = 2 * n; flops = 0
            elif kname == "gemv":
                # decode-like: batch of B tokens through a [H, 4H] + [4H, H] fp16 weight pair (memory bound at small B)
                H = int(cfg.get("hidden", 8192)); B = int(cfg.get("batch", 8)); L = int(cfg.get("layers", 32))
                w1 = [torch.randn(H, 4 * H, device=dev, dtype=torch.float16) for _ in range(L)]; w2 = [torch.randn(4 * H, H, device=dev, dtype=torch.float16) for _ in range(L)]
                x = torch.randn(B, H, device=dev, dtype=torch.float16)
                def kern():
                    h = x
                    for l in range(L): h = (h @ w1[l]) @ w2[l]
                    return h
                work_bytes = L * (H * 4 * H * 2) * 2; flops = 2 * B * L * 2 * H * 4 * H
            else:
                raise ValueError(kname)
            with torch.cuda.stream(stream):
                for _ in range(3): kern()
            torch.cuda.synchronize(dev)
            sched = arrival_schedule(cfg, t0)
            for i, ta in enumerate(sched):
                sleep_until(ta)
                inflight[my] = 1
                with torch.cuda.stream(stream):
                    t_issue = time.perf_counter(); ev0.record(stream); kern(); ev1.record(stream)
                ev1.synchronize(); t_done = time.perf_counter()
                inflight[my] = 0
                rows.append({"tenant": name, "i": i, "t_sched": ta - t0, "t_issue": t_issue - t0, "t_done": t_done - t0, "late_ms": (t_issue - ta) * 1e3,
                             "bytes": work_bytes, "host_ms": (t_done - t_issue) * 1e3, "event_ms": ev0.elapsed_time(ev1), "stream": 0, "chunk_i": 0, "kernel": kname, "flops": flops})
    elif kind == "prefill":
        # synthetic prefill on src GPU producing L KV chunks, transferred to dst GPU
        src, dst = cfg["src"], cfg["dst"]; L = int(cfg["layers"]); kv_bytes = int(cfg["kv_bytes"]); per = kv_bytes // L
        mode = cfg["mode"]  # bulk | layerwise
        N = int(cfg.get("gemm_n", 4096)); reps = int(cfg.get("gemm_reps_per_layer", 1))
        torch.cuda.set_device(src)
        cs = torch.cuda.Stream(device=src); xs = torch.cuda.Stream(device=src, priority=pri)  # compute stream, transfer stream (push from src)
        a = torch.randn(N, N, device=src, dtype=torch.float16); b = torch.randn(N, N, device=src, dtype=torch.float16); c = torch.empty(N, N, device=src, dtype=torch.float16)
        kv_src = C.alloc(kv_bytes, src); kv_dst = C.alloc(kv_bytes, dst, fill=False)
        with torch.cuda.device(src):
            evs = [torch.cuda.Event(enable_timing=True) for _ in range(L)]
            e_start = torch.cuda.Event(enable_timing=True); e_comp_end = torch.cuda.Event(enable_timing=True); e_all = torch.cuda.Event(enable_timing=True)
        def layer():
            for _ in range(reps): torch.matmul(a, b, out=c)
        with torch.cuda.stream(cs):
            for _ in range(2): layer()
        torch.cuda.synchronize(src)
        sched = arrival_schedule(cfg, t0)
        for i, ta in enumerate(sched):
            sleep_until(ta)
            inflight[my] = 1
            t_issue = time.perf_counter()
            with torch.cuda.stream(cs):
                e_start.record(cs)
                for l in range(L):
                    layer(); evs[l].record(cs)
                    if mode == "layerwise":
                        xs.wait_event(evs[l])
                        C.memcpy_peer_async(kv_dst[l * per:(l + 1) * per], dst, kv_src[l * per:(l + 1) * per], src, per, xs)
                e_comp_end.record(cs)
                if mode == "bulk":
                    xs.wait_event(e_comp_end)
                    C.memcpy_peer_async(kv_dst, dst, kv_src, src, kv_bytes, xs)
                e_all.record(xs)
            e_all.synchronize(); e_comp_end.synchronize(); t_done = time.perf_counter()
            inflight[my] = 0
            rows.append({"tenant": name, "i": i, "t_sched": ta - t0, "t_issue": t_issue - t0, "t_done": t_done - t0, "late_ms": (t_issue - ta) * 1e3,
                         "bytes": kv_bytes, "host_ms": (t_done - t_issue) * 1e3, "event_ms": e_start.elapsed_time(e_all), "stream": 0, "chunk_i": 0,
                         "compute_ms": e_start.elapsed_time(e_comp_end), "mode": mode, "layers": L})
    # write rows
    fields = ["tenant", "i", "t_sched", "t_issue", "t_done", "late_ms", "bytes", "host_ms", "event_ms", "stream", "chunk_i", "kernel", "flops", "compute_ms", "mode", "layers"]
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); w.writeheader()
        for r in rows: w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})
    meta_q.put((name, len(rows)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, help="JSON file or inline JSON: {name: tenant_cfg, ...} plus _duration_s, _out")
    ap.add_argument("--out", required=True, help="output prefix; writes <out>_<tenant>.csv and <out>_meta.json")
    args = ap.parse_args()
    cfg = json.load(open(args.config)) if os.path.exists(args.config) else json.loads(args.config)
    duration = cfg.pop("_duration_s"); cfg.pop("_out", None); label = cfg.pop("_label", "")
    names = [k for k in cfg if not k.startswith("_")]
    # resolve align_to by name
    for k in names:
        if isinstance(cfg[k].get("align_to"), str): cfg[k]["align_to"] = dict(cfg[cfg[k]["align_to"]])
    ctx = mp.get_context("spawn")
    inflight = ctx.Array("i", len(names)); idx_map = {n: i for i, n in enumerate(names)}
    meta_q = ctx.Queue()
    t0 = time.perf_counter() + 6.0   # give processes time to init CUDA + allocate; perf_counter is system-wide monotonic
    stop_at = t0 + duration
    procs = [ctx.Process(target=run_tenant, args=(n, cfg[n], t0, stop_at, inflight, idx_map, f"{args.out}_{n}.csv", meta_q)) for n in names]
    wall0 = time.time()
    for p in procs: p.start()
    for p in procs: p.join()
    counts = {}
    while not meta_q.empty():
        n, c = meta_q.get(); counts[n] = c
    import commlib as C
    meta = {"label": label, "config": cfg, "duration_s": duration, "wall_start": wall0, "wall_end": time.time(), "rows": counts, "exit_codes": [p.exitcode for p in procs],
            "env": C.env_record() if False else None}
    json.dump(meta, open(f"{args.out}_meta.json", "w"), indent=1)
    print(json.dumps({"out": args.out, "rows": counts, "exit": [p.exitcode for p in procs]}))

if __name__ == "__main__":
    main()
