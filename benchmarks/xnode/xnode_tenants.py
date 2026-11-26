"""xnode_tenants.py — multi-tenant GPU-to-GPU transfers BETWEEN TWO NODES, one NCCL communicator per flow.

Generalises benchmarks/nccl/nccl_tenants.py (single node, file-store rendezvous) to two nodes.  It is launched once
per node by Slurm (`srun --nodes=2 --ntasks=2 --ntasks-per-node=1 xnode_tenants.py --config ... --out ... --t0 <epoch>`);
the task on node A (SLURM_PROCID 0) spawns the SENDER process of every flow, the task on node B spawns the RECEIVERS.
Each flow is a 2-rank NCCL process group rendezvoused through a TCP store on node A (port = --base_port + flow index),
so every flow owns its own NCCL connection and queue pairs.  A tenant may consist of several flows (`flows: k`):
that is the cross-node analogue of "k processes" in RQ3, i.e. one logical tenant with k connections.

Methodology kept from tenants.py: tenants are separate OS processes with separate CUDA contexts; a common start
time t0 (wall clock, given by the launcher so both nodes agree); scheduled arrivals with the first arrival and late
arrivals excluded by the analysis; one CSV row per transfer; configuration and environment saved beside the data.

Tenant configuration (JSON object per tenant; keys starting with "_" are run-level):
  pattern      arrivals   : one transfer of `bytes` at t0 + warm_s + i*period_s (+ uniform jitter), i < n
               continuous : back-to-back transfers of `bytes` until the end of the run
               burst      : messages of `bytes` during windows of burst_s seconds separated by idle_s seconds (bursty offered load).
                            Phase III protocol: the sender alone decides the windows and never starts a message that would end
                            after the window; the receiver posts receives until the sender publishes the message count through the
                            rendezvous store (no clock agreement needed, no deadlock at short windows); realized on/off durations,
                            bytes and rates are written to <out>_<tenant>_bursts.csv and to the meta record ("realized").
                            burst_gbps > 0 paces the messages inside each window (burst amplitude independent of duration).
                            Choose `bytes` (the message size) well below burst_s x link rate (e.g. 1/8 of the window).
                            depth (default 1): messages outstanding at once on both sides (bounded pipelining; 2-4 lets 4-8 MB
                            messages reach line rate inside 5-10 ms windows, which one outstanding message cannot: b14v).
  bytes        transfer size per flow
  chunk        0 = one NCCL send per transfer; else each transfer is issued as ceil(bytes/chunk) sends of `chunk` bytes
  flows        number of (sender, receiver) process pairs for this tenant [1]
  direction    "ab" (node A -> node B, the default) or "ba"
  src_node, dst_node   Phase II (>= 3 nodes, incast): indices into the job's node list; override direction.  The task with
               SLURM_PROCID == src_node spawns the sender, == dst_node the receiver; the sender's node hosts the rendezvous.
               Roles are then "N0", "N1", "N2", ...
  src_gpu, dst_gpu   local CUDA device index on the sending and receiving node [0]
  pace_gbps    > 0: software pacing of this tenant's transfers to the given rate (GB/s, 1e9 B/s); used for the
               measured fair-share baseline (B in RESEARCH_PLAN terms): the tenant alone, limited to 1/N of the path
  burst_bytes  with pace_gbps: token-bucket capacity across transfers (Phase III H allowance sweep); 0 = per-transfer virtual clock
  env          extra environment variables for this tenant's processes, e.g. {"NCCL_IB_QPS_PER_CONNECTION": "4"}
  period_s, n, jitter_s, warm_s, seed, start_offset_s, burst_s, idle_s   schedule parameters
Run-level: _duration_s, _label, _env (environment for every process; NCCL_* transport selection).

Output (prefix --out): <out>_<tenant>[_f<i>].csv (sender rows), <out>_<tenant>[_f<i>]_rank1.csv (receiver rows),
<out>_meta.<node>.json per node (config, env, NIC counters before/after, NCCL transports seen, row counts, exit codes),
<out>_nccl.<host>.<pid>.log NCCL debug logs.
"""
import sys, os, csv, json, time, random, argparse, math, socket, glob, re
import multiprocessing as mp

def sleep_until_wall(t):
    while True:
        d = t - time.time()
        if d <= 0: return
        if d > 0.002: time.sleep(d - 0.0015)

def arrival_schedule(cfg, t0):
    rng = random.Random(cfg.get("seed", 7)); warm = cfg.get("warm_s", 1.0); period = cfg["period_s"]; jit = cfg.get("jitter_s", 0.0)
    return [t0 + warm + i * period + (rng.uniform(0, jit) if jit else 0.0) for i in range(cfg["n"])]

def nic_counters():
    out = {}
    for p in glob.glob("/sys/class/infiniband/*/ports/*"):
        dev = p.split("/")[4] + ":" + p.split("/")[6]
        d = {}
        for c in ("port_xmit_data", "port_rcv_data", "port_xmit_packets", "port_rcv_packets", "port_xmit_wait", "port_rcv_errors", "port_xmit_discards"):
            f = os.path.join(p, "counters", c)
            if os.path.exists(f):
                try: d[c] = int(open(f).read().strip())
                except Exception: pass
        out[dev] = d
    return out

def nic_sampler(path, period_s, stop_evt, t0):
    """Phase II (2026-11-25): sample the HCA port counters every `period_s` seconds into a CSV (t relative to t0,
    cumulative bytes on the wire = 4 x port_*_data) so that short-window bandwidth and the service deficit
    L_i(s,t) = max(0, r_i (t-s) - B_i(s,t)) of a tenant can be computed at 5-10 ms resolution (RQ4)."""
    import threading
    ports = sorted(glob.glob("/sys/class/infiniband/*/ports/*"))
    files = {}
    for pth in ports:
        dev = pth.split("/")[4] + ":" + pth.split("/")[6]
        try: files[dev] = (open(os.path.join(pth, "counters", "port_xmit_data"), "rb"), open(os.path.join(pth, "counters", "port_rcv_data"), "rb"))
        except Exception: pass
    with open(path, "w") as f:
        f.write("t,dev,xmit_bytes,rcv_bytes\n")
        nxt = time.time()
        while not stop_evt.is_set():
            now = time.time()
            for dev, (fx, fr) in files.items():
                fx.seek(0); fr.seek(0)
                f.write(f"{now - t0:.6f},{dev},{int(fx.read()) * 4},{int(fr.read()) * 4}\n")
            nxt += period_s
            d = nxt - time.time()
            if d > 0: time.sleep(d)
            else: nxt = time.time()

def run_flow(tenant, fidx, cfg, is_sender, master, port, t0, stop_at, out_path, q):
    for k, v in cfg.get("env", {}).items(): os.environ[k] = str(v)
    import torch, torch.distributed as dist
    dev = int(cfg.get("src_gpu", 0)) if is_sender else int(cfg.get("dst_gpu", 0))
    torch.cuda.set_device(dev)
    rank = 0 if is_sender else 1
    dist.init_process_group("nccl", rank=rank, world_size=2, init_method=f"tcp://{master}:{port}", timeout=__import__("datetime").timedelta(seconds=300))
    store = dist.distributed_c10d._get_default_store()   # the rendezvous TCP store doubles as the control channel (Phase III burst protocol)
    nbytes = int(cfg["bytes"]); pace = float(cfg.get("pace_gbps", 0.0)) * 1e9
    chunk = int(cfg.get("chunk", 0)) or (min(nbytes, 4 << 20) if (pace > 0 or cfg.get("pace_file")) else nbytes)   # pacing needs chunks: 4 MB unless given
    nch = math.ceil(nbytes / chunk)
    buf = torch.full((nbytes,), 0xA5 if is_sender else 0, dtype=torch.uint8, device=f"cuda:{dev}")
    torch.cuda.synchronize(dev)
    def one_send(off, n):
        v = buf[off:off + n]
        return dist.isend(v, 1) if is_sender else dist.irecv(v, 0)
    burst_bytes = float(cfg.get("burst_bytes", 0.0)); bucket = {"tokens": burst_bytes, "t": None}   # Phase III H: a real token bucket across transfers
    # Phase III H (b19): receiver-driven credits emulated through a shared file: a controller on the receiving node writes {flow: GB/s};
    # a sender whose config names `pace_file` re-reads its rate every 100 ms (pace_gbps is the initial value).  Senders publish their
    # presence/demand in <pace_file>.demand.<name> so the controller can run max-min over the active flows.
    name = f"{tenant}_f{fidx}" if cfg.get("flows", 1) > 1 else tenant   # (defined here since 2026-11-26: the b19 run of 18409829 used it before
    pace_file = cfg.get("pace_file"); pace_state = {"t": 0.0, "pace": pace}   # its definition below -> NameError swallowed, no demand files, no pace updates)
    def current_pace():
        if not pace_file or not is_sender: return pace
        now = time.perf_counter()
        if now - pace_state["t"] > float(cfg.get("_pace_reread_ms", 100)) / 1e3:
            pace_state["t"] = now
            try:
                d = json.load(open(pace_file)); v = d.get(name, d.get(tenant))
                if v is not None: pace_state["pace"] = float(v) * 1e9
            except FileNotFoundError: pass
            except Exception as e: print(f"[pace_file] {name}: {e!r}", file=sys.stderr, flush=True)
        return pace_state["pace"]
    reg_file = cfg.get("demand_file")   # b19b: register presence with the controller without being paced by it (an unpaced bursty neighbour)
    if (pace_file or reg_file) and is_sender:
        try: open(f"{pace_file or reg_file}.demand.{name}", "w").write(json.dumps({"flow": name, "src_node": cfg.get("src_node"), "dst_node": cfg.get("dst_node"), "qps": int(cfg.get("env", {}).get("NCCL_IB_QPS_PER_CONNECTION", 1)), "weight": float(cfg.get("weight", 1.0)), "pattern": cfg.get("pattern"), "register_only": not bool(pace_file), "t": time.time()}))
        except Exception as e: print(f"[pace_file] demand file for {name} not written: {e!r}", file=sys.stderr, flush=True)
    def transfer():
        """issue the whole transfer (chunked, optionally paced); returns (t_issue, t_done) host seconds.  One message is
        outstanding at a time (w.wait() + synchronize per chunk), so outstanding work is bounded by one chunk.
        Pacing: without burst_bytes, a per-transfer virtual clock (the first chunk of every transfer is free: Phase II semantics);
        with burst_bytes > 0, a token bucket at `pace` B/s with capacity burst_bytes that persists across transfers and refills while
        the tenant is idle, so an intermittent tenant may send burst_bytes at line rate and is then held to `pace`."""
        t_issue = time.perf_counter(); sent = 0; p_now = current_pace()
        for j in range(nch):
            off = j * chunk; n = min(chunk, nbytes - off)
            if pace_file: p_now = current_pace()
            if p_now > 0 and is_sender:
                if burst_bytes > 0:
                    now = time.perf_counter()
                    if bucket["t"] is None: bucket["t"] = now
                    bucket["tokens"] = min(burst_bytes, bucket["tokens"] + (now - bucket["t"]) * p_now); bucket["t"] = now
                    if bucket["tokens"] < n:
                        tgt = now + (n - bucket["tokens"]) / p_now
                        while time.perf_counter() < tgt: pass
                        bucket["tokens"] = n; bucket["t"] = time.perf_counter()
                    bucket["tokens"] -= n
                elif j > 0:
                    # per-transfer virtual clock: the next chunk may not start before sent/pace seconds after the first issue
                    tgt = t_issue + sent / p_now
                    while time.perf_counter() < tgt: pass
            w = one_send(off, n); w.wait(); sent += n
        torch.cuda.synchronize(dev)
        return t_issue, time.perf_counter()
    for _ in range(3):
        w = one_send(0, min(nbytes, 64 << 20)); w.wait(); torch.cuda.synchronize(dev)
    dist.barrier(); torch.cuda.synchronize(dev)
    rows = []; bursts = []
    pat = cfg["pattern"]; realized = {}
    def row(i, ta, tw, ti, td, burst=-1):
        return {"tenant": name, "rank": rank, "i": i, "t_sched": (ta - t0) if ta else 0.0, "t_issue": tw - t0, "t_done": tw - t0 + (td - ti), "late_ms": (tw - ta) * 1e3 if (ta and is_sender) else 0.0, "bytes": nbytes, "host_ms": (td - ti) * 1e3, "chunk": chunk, "burst": burst}
    if pat == "arrivals":
        for i, ta in enumerate(arrival_schedule(cfg, t0)):
            sleep_until_wall(ta - (0.020 if not is_sender else 0.0))   # receiver posts 20 ms early
            tw = time.time(); ti, td = transfer()
            rows.append(row(i, ta, tw, ti, td))
    else:
        # ---- Phase III (2026-11-25) sender-driven protocol for `continuous` and `burst`.  The old pattern let sender and receiver
        # choose on/off windows from their own wall clocks; with short windows the two sides disagreed and the flow deadlocked
        # (results/della_p2/processed_results/ANOMALIES.md).  Now only the SENDER decides when a message is sent; the receiver
        # posts one receive at a time until the sender has published the total message count through the rendezvous store and
        # sent one terminal message.  The sender never starts a message that its running estimate says would end after the
        # window (so a window cannot silently become continuous), keeps one message outstanding, records every message and
        # every realized burst (on/off durations, bytes, rate), and `burst_gbps` paces the messages INSIDE a window so that
        # burst amplitude and duration can be varied independently.
        key = f"{name}_count"
        if is_sender:
            win_start = t0 + cfg.get("start_offset_s", 0.0); sleep_until_wall(win_start); k = 0
            burst = float(cfg.get("burst_s", 0)); idle = float(cfg.get("idle_s", 0)); amp = float(cfg.get("burst_gbps", 0.0)) * 1e9
            ema = None
            if pat == "continuous":
                while time.time() < stop_at:
                    tw = time.time(); ti, td = transfer(); rows.append(row(k, None, tw, ti, td)); k += 1
            elif pat == "burst":
                # bounded pipelining: up to `depth` messages outstanding (default 1).  With one outstanding message the per-message
                # NCCL launch/sync cost caps the in-burst rate of small messages (4 MB: ~6 GB/s, measured in b14v); depth 2-4 hides it
                # so that short windows can be driven at line rate.  Completion of each message is observed through a CUDA event
                # recorded after its wait(); outstanding work is bounded by depth messages.
                depth = max(1, int(cfg.get("depth", 1))); pend = []   # (issue_wall, event, nbytes_msg)
                def drain_one():
                    tw_, ev_, nb_ = pend.pop(0); ev_.synchronize(); td_ = time.time()
                    return tw_, td_, nb_
                b = 0; last_done_est = 0.0
                while True:
                    ws = win_start + b * (burst + idle); we = ws + burst
                    if ws >= stop_at: break
                    sleep_until_wall(ws)
                    sent_b = 0; nb = 0; tb0 = None; tb1 = None; busy_iv = []
                    while True:
                        now = time.time(); est = ema if ema is not None else nbytes / 8e9
                        if max(now, last_done_est) + est > we: break   # this message would end after the window
                        if amp > 0 and tb0 is not None:
                            tgt = tb0 + sent_b / amp                   # amplitude pacing within the window, anchored at the first message
                            if tgt + est > we: break                   # (2026-11-25 23:40: re-check after the pacing wait; b14x amp75 over-ran one window by 150 ms)
                            sleep_until_wall(tgt)
                        if len(pend) >= depth:
                            tw_, td_, nb_ = drain_one(); rows.append(row(k, None, tw_, 0.0, td_ - tw_, burst=b)); k += 1; busy_iv.append((tw_, td_)); tb1 = td_
                            ema = (td_ - max(tw_, prev_done)) if ema is None else 0.7 * ema + 0.3 * (td_ - max(tw_, prev_done)); prev_done = td_
                        tw = time.time()
                        for j in range(nch):
                            off = j * chunk; n = min(chunk, nbytes - off); w = one_send(off, n); w.wait()
                        ev = torch.cuda.Event(); ev.record(); pend.append((tw, ev, nbytes))
                        if tb0 is None: tb0 = tw; prev_done = tw
                        sent_b += nbytes; nb += 1; last_done_est = max(tw, last_done_est) + est
                    while pend:   # end of the window: drain everything that is outstanding (bounded by depth messages)
                        tw_, td_, nb_ = drain_one(); rows.append(row(k, None, tw_, 0.0, td_ - tw_, burst=b)); k += 1; busy_iv.append((tw_, td_)); tb1 = td_
                        ema = (td_ - max(tw_, prev_done)) if ema is None else 0.7 * ema + 0.3 * (td_ - max(tw_, prev_done)); prev_done = td_
                    last_done_est = 0.0
                    busy = 0.0; cur = None
                    for a_, c_ in sorted(busy_iv):
                        if cur is None or a_ > cur[1]:
                            if cur: busy += cur[1] - cur[0]
                            cur = [a_, c_]
                        else: cur[1] = max(cur[1], c_)
                    if cur: busy += cur[1] - cur[0]
                    bursts.append({"burst": b, "t_on_sched": ws - t0, "t_off_sched": we - t0, "t_first_issue": (tb0 - t0) if tb0 else float("nan"), "t_last_done": (tb1 - t0) if tb1 else float("nan"),
                                   "on_ms_realized": ((tb1 - tb0) * 1e3) if tb0 else 0.0, "n_msgs": nb, "bytes": sent_b, "busy_ms": busy * 1e3, "gbps_realized": (sent_b / (tb1 - tb0) / 1e9) if (tb0 and tb1 > tb0) else 0.0})
                    b += 1
            else:
                raise SystemExit(f"unknown pattern {pat}")
            store.set(key, str(k))
            for _ in range(max(1, int(cfg.get("depth", 1)))): transfer()   # terminal messages (depth of them), same chunking as every other message
            if rows:
                span = rows[-1]["t_done"] - rows[0]["t_issue"]; tot = sum(r["bytes"] for r in rows)
                act = 0.0; cur = None   # union of message intervals (messages may overlap when depth > 1)
                for a_, c_ in sorted((r["t_issue"], r["t_done"]) for r in rows):
                    if cur is None or a_ > cur[1]:
                        if cur: act += cur[1] - cur[0]
                        cur = [a_, c_]
                    else: cur[1] = max(cur[1], c_)
                if cur: act += cur[1] - cur[0]
                realized = {"n_msgs": k, "bytes": tot, "span_s": span, "gbps_avg": tot / span / 1e9 if span > 0 else 0.0, "busy_frac": act / span if span > 0 else 0.0, "msg_ms_med": sorted(r["host_ms"] for r in rows)[len(rows) // 2]}
                if bursts:
                    on = [x["on_ms_realized"] for x in bursts if x["n_msgs"]]; off = [(bursts[i + 1]["t_first_issue"] - bursts[i]["t_last_done"]) * 1e3 for i in range(len(bursts) - 1) if bursts[i]["n_msgs"] and bursts[i + 1]["n_msgs"]]
                    realized.update({"n_bursts": len(bursts), "on_ms_sched": burst * 1e3, "off_ms_sched": idle * 1e3, "on_ms_mean": sum(on) / len(on) if on else 0.0, "on_ms_max": max(on) if on else 0.0, "off_ms_mean": sum(off) / len(off) if off else 0.0, "off_ms_min": min(off) if off else 0.0,
                                     "burst_gbps_mean": sum(x["gbps_realized"] for x in bursts if x["n_msgs"]) / max(1, len(on)), "msgs_per_burst": sum(x["n_msgs"] for x in bursts) / len(bursts)})
        else:
            depth = max(1, int(cfg.get("depth", 1))); k = 0; n_total = None; pend = []; posted = 0
            while True:
                while n_total is None and len(pend) < depth or (n_total is not None and posted < n_total + depth and len(pend) < depth):
                    tw = time.time()
                    for j in range(nch):
                        off = j * chunk; n = min(chunk, nbytes - off); w = one_send(off, n); w.wait()
                    ev = torch.cuda.Event(); ev.record(); pend.append((tw, ev)); posted += 1
                if not pend: break
                tw_, ev_ = pend.pop(0); ev_.synchronize(); td_ = time.time(); rows.append(row(k, None, tw_, 0.0, td_ - tw_)); k += 1
                if n_total is None and store.check([key]): n_total = int(store.get(key))
                if n_total is not None and k >= n_total + depth and not pend: break
                if time.time() > stop_at + 180: realized = {"error": "receiver gave up waiting for the sender's count"}; break
            realized.update({"n_msgs": k - depth})
    ok = True
    if not is_sender: ok = bool((buf[:min(nbytes, 1 << 20)] == 0xA5).all().item())
    dist.barrier(); dist.destroy_process_group()
    p = out_path if is_sender else out_path.replace(".csv", "_rank1.csv")
    with open(p, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["tenant", "rank", "i", "t_sched", "t_issue", "t_done", "late_ms", "bytes", "host_ms", "chunk", "burst"]); wr.writeheader()
        for r in rows: wr.writerow({kk: (round(v, 5) if isinstance(v, float) else v) for kk, v in r.items()})
    if bursts:
        with open(out_path.replace(".csv", "_bursts.csv"), "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=list(bursts[0].keys())); wr.writeheader()
            for r in bursts: wr.writerow({kk: (round(v, 5) if isinstance(v, float) else v) for kk, v in r.items()})
    q.put((name, rank, len(rows), ok, realized))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--t0", type=float, required=True, help="common start time, Unix epoch seconds (both nodes must agree)")
    ap.add_argument("--master", default=None, help="hostname of node A (default: first host of SLURM_JOB_NODELIST)")
    ap.add_argument("--base_port", type=int, default=31000)
    ap.add_argument("--role", default=None, help="A or B; default from SLURM_PROCID (0 = A)")
    args = ap.parse_args()
    cfg = json.load(open(args.config)) if os.path.exists(args.config) else json.loads(args.config)
    duration = cfg.pop("_duration_s"); label = cfg.pop("_label", ""); env = cfg.pop("_env", {}); nic_ms = float(cfg.pop("_nic_sample_ms", 0))
    for k, v in env.items(): os.environ[k] = str(v)
    os.environ.setdefault("NCCL_DEBUG", "INFO"); os.environ["NCCL_DEBUG_FILE"] = args.out + "_nccl.%h.%p.log"
    procid = int(os.environ.get("SLURM_PROCID", "0"))
    role = args.role or ("A" if procid == 0 else "B")
    nodes = os.popen("scontrol show hostnames $SLURM_JOB_NODELIST").read().split() or [socket.gethostname()]
    multi = len(nodes) > 2 or any(("src_node" in c) for k, c in cfg.items() if not k.startswith("_"))
    if multi: role = f"N{procid}"
    master = args.master or nodes[0]
    # torch's tcp:// rendezvous is served by rank 0 (the sender), so a flow in direction "ba" must rendezvous at node B:
    # with node A as master the receiver connected to a port nobody listened on and the run hung (job 18320545, b6 Breverse).
    master_ba = nodes[1] if len(nodes) > 1 else master
    names = [k for k in cfg if not k.startswith("_")]
    host = socket.gethostname(); t0 = args.t0; stop_at = t0 + duration
    ctrl = None
    for n in names:   # Phase III H (b19): receiver-driven credits emulated by a controller on the paced flows' destination node
        for key in ("pace_file", "demand_file"):
            if cfg[n].get(key) == "auto": cfg[n][key] = args.out + "_credits.json"
        if cfg[n].get("pace_file") and "_pace_reread_ms" in cfg: cfg[n]["_pace_reread_ms"] = cfg["_pace_reread_ms"]   # run-level period -> the paced flows
    pf = next((cfg[n]["pace_file"] for n in names if cfg[n].get("pace_file")), None)
    if pf:
        dst = next((int(cfg[n].get("dst_node", 1)) for n in names if cfg[n].get("pace_file")), 1)
        if procid == dst:
            import subprocess
            json.dump({}, open(pf, "w"))
            vsrc = str(int(cfg.get("A", {}).get("src_node", 0))) if isinstance(cfg.get("A"), dict) else "0"
            ctrl = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "credit_controller.py"), pf, str(cfg.get("_wire_gbps", 12.2)), str(duration + (t0 - time.time()) + 5), "A", vsrc, str(cfg.get("_controller", "receiver")), str(cfg.get("_controller_period_ms", 100))])
    ctx = mp.get_context("spawn"); q = ctx.Queue(); procs = []; fi = 0
    cnt0 = nic_counters(); wall0 = time.time()
    sampler = None
    if nic_ms > 0:
        import threading
        stop_evt = threading.Event()
        sampler = (threading.Thread(target=nic_sampler, args=(f"{args.out}_nic.{role}.csv", nic_ms / 1e3, stop_evt, t0), daemon=True), stop_evt)
        sampler[0].start()
    for n in names:
        c = cfg[n]; direction = c.get("direction", "ab"); take_part = True
        if multi:
            src = int(c.get("src_node", 0 if direction == "ab" else 1)); dst = int(c.get("dst_node", 1 if direction == "ab" else 0))
            take_part = procid in (src, dst)   # a node that takes no part still advances the port counter (ports must agree across nodes)
            sender_here = procid == src; mhost = nodes[src]
        else:
            sender_here = (role == "A") == (direction == "ab"); mhost = master if direction == "ab" else master_ba
        for f in range(int(c.get("flows", 1))):
            port = args.base_port + fi; fi += 1
            if not take_part: continue
            procs.append(ctx.Process(target=run_flow, args=(n, f, c, sender_here, mhost, port, t0, stop_at, f"{args.out}_{n}{'_f%d' % f if c.get('flows', 1) > 1 else ''}.csv", q)))
    for p in procs: p.start()
    for p in procs: p.join()
    if ctrl is not None:
        try: ctrl.terminate(); ctrl.wait(timeout=5)
        except Exception: pass
    if sampler is not None: sampler[1].set(); sampler[0].join(timeout=5)
    res = {}
    while not q.empty():
        item = q.get(); n, r, c_, ok = item[:4]; res[f"{n}:{r}"] = {"rows": c_, "integrity_ok": ok, "realized": (item[4] if len(item) > 4 else {})}
    transports = set()
    for lf in glob.glob(args.out + "_nccl.*.log"):
        for line in open(lf, errors="ignore"):
            m = re.search(r"-> \d+\[\d+\] (?:\[\w+\] )?via (\S+)", line)
            if m: transports.add(m.group(1))
    meta = {"label": label, "role": role, "host": host, "master": master, "config": cfg, "env": env, "t0": t0, "duration_s": duration, "wall_start": wall0, "wall_end": time.time(),
            "results": res, "exit_codes": [p.exitcode for p in procs], "nccl_transports_seen": sorted(transports), "nic_counters_before": cnt0, "nic_counters_after": nic_counters(),
            "slurm_job": os.environ.get("SLURM_JOB_ID"), "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"), "nic_sample_ms": nic_ms}
    json.dump(meta, open(f"{args.out}_meta.{role}.json", "w"), indent=1)
    print(json.dumps({"out": args.out, "role": role, "host": host, "results": res, "transports": sorted(transports), "exit": [p.exitcode for p in procs]}), flush=True)

if __name__ == "__main__":
    main()
