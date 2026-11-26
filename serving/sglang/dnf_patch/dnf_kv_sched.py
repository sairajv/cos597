"""dnf_kv_sched.py — Phase II instrumentation, pacing and request-level scheduling for SGLang's Mooncake KV sender.

Loaded by sitecustomize.py (this directory on PYTHONPATH) into EVERY Python process of the SGLang stack when the
environment variable DNF_KV_SCHED=1 is set; it installs an import hook and patches two modules once they are imported:

  sglang.srt.disaggregation.mooncake.conn   (MooncakeKVManager, the prefill-side KV sender)
  sglang.srt.disaggregation.prefill          (SchedulerDisaggregationPrefillMixin._send_kv_chunk: per-request metadata)

What it does (all optional, driven by a JSON control file DNF_KV_CTL that is re-read whenever its mtime changes, so one
running stack can be switched between conditions without a relaunch):

  instrumentation  every transfer request is logged with enqueue, dequeue/start, per-sub-batch submit/complete and
                   end timestamps (DNF_KV_LOG, one CSV row per event, both perf_counter and wall clock).  The request's
                   rid, prompt length, bootstrap/waiting-queue/forward-entry times are logged from the scheduler side so
                   the whole request timeline (arrival -> prefill queue -> forward -> KV queue -> KV wire -> done) is
                   reconstructible per request (RQ5).
  pacing           an aggregate token bucket over ALL of this process's KV transfers ("tenant" = one engine process):
                   rate_gbps (1e9 B/s), burst_mb.  Transfers are issued in sub-batches of chunk_mb so that pacing works at
                   that granularity; no barrier is introduced: the worker thread that would have issued one big
                   batch_transfer_sync now issues several, and prefill compute on the GPU is untouched.  rate_gbps = 0
                   disables pacing (instrumented but unrestricted engine).  Used for the MEASURED fair-share baseline
                   (RQ1): the tenant alone, restricted to C/N of the measured wire capacity.
  scheduling       policy in {default, fifo, rr, srtf, edf, slack}.  'default' keeps SGLang's own order (one FIFO worker,
                   whole request per batch).  The others route every transfer through one dispatcher thread that
                   interleaves the ACTIVE requests at sub-batch granularity: fifo = by KV-queue entry time, rr = round
                   robin, srtf = least remaining bytes, edf = earliest first-token deadline, slack = least remaining slack
                   (deadline - now - remaining_bytes/rate - t_decode).  Deadline = arrival + Tiso(prompt_len), with
                   Tiso(L) = tiso_a_ms + tiso_b_ms_per_tok * L fitted to the uncontended run.  Several requests can only
                   be active at once if they are dequeued by different worker threads, so spread=1 shards the KV queues
                   by room (SGLang shards by destination, i.e. everything to one decode goes through ONE worker).

Nothing here touches the decode side, the engine, or the RDMA configuration.  Without DNF_KV_SCHED the stack is
byte-for-byte the pinned SGLang 0.5.23.
"""
import importlib, importlib.abc, importlib.util, json, os, sys, threading, time, traceback
from collections import deque

import socket as _socket
LOG_PATH = os.environ.get("DNF_KV_LOG", "").replace("%h", _socket.gethostname().split(".")[0])   # one log per node (prefill / decode)
CTL_PATH = os.environ.get("DNF_KV_CTL", "")
DEFAULT_CFG = dict(policy="default", rate_gbps=0.0, burst_mb=32.0, chunk_mb=32.0, spread=0, tiso_a_ms=12.0, tiso_b_ms_per_tok=0.096,
                   tdec_ms=15.0, delta_ms=0.0, log_sub=1)
_lock = threading.Lock()
_logf = None
_tls = threading.local()
ROOM_META = {}


_buf = deque()
_flusher = None

def _flush_loop():
    global _logf
    while True:
        time.sleep(0.25)
        _flush()

def _flush():
    global _logf
    try:
        items = []
        with _lock:
            while _buf: items.append(_buf.popleft())
        if not items: return
        if _logf is None:
            new = not os.path.exists(LOG_PATH)
            _logf = open(LOG_PATH, "a")
            if new: _logf.write("kind,t_mono,t_wall,pid,room,data\n")
        _logf.write("".join(items)); _logf.flush()
    except Exception:
        pass

def _log(kind, **kv):
    """Buffered: the event is formatted on the calling thread (microseconds) and written to GPFS by a background thread every
    0.25 s, so the KV worker thread never waits on the file system.  Timestamps are taken before buffering."""
    global _flusher
    if not LOG_PATH: return
    try:
        line = f"{kind},{time.perf_counter():.6f},{time.time():.6f},{os.getpid()},{kv.pop('room', '')},{json.dumps(kv, separators=(',', ':'))}\n"
        with _lock:
            _buf.append(line)
            if _flusher is None:
                _flusher = threading.Thread(target=_flush_loop, name="dnf-kv-log", daemon=True); _flusher.start()
    except Exception:
        pass
import atexit; atexit.register(_flush)


class Control:
    """JSON control file, re-read when its mtime changes (checked at most every 50 ms)."""
    def __init__(self, path):
        self.path = path; self.cfg = dict(DEFAULT_CFG); self._mtime = None; self._last = 0.0; self._l = threading.Lock(); self.refresh(force=True)
    def refresh(self, force=False):
        now = time.perf_counter()
        if not force and now - self._last < 0.05: return self.cfg
        self._last = now
        if not self.path: return self.cfg
        try:
            mt = os.stat(self.path).st_mtime
        except FileNotFoundError:
            return self.cfg
        if mt != self._mtime:
            try:
                cfg = dict(DEFAULT_CFG); cfg.update(json.load(open(self.path)))
                with self._l:
                    self.cfg = cfg; self._mtime = mt
                _log("cfg", **cfg)
            except Exception as e:
                _log("cfg_error", error=str(e))
        return self.cfg

CTL = Control(CTL_PATH)


class Pacer:
    """Virtual-clock leaky bucket over all sub-batches issued by this process: a sub-batch of n bytes may start at
    t >= max(vclock - burst/rate, now) and advances vclock by n/rate.  Average rate <= rate; bursts <= burst bytes
    beyond the chunk itself.  rate <= 0: no pacing."""
    def __init__(self): self.vclock = 0.0; self.l = threading.Lock()
    def wait(self, nbytes, rate_bps, burst_bytes):
        if rate_bps <= 0: return 0.0
        with self.l:
            now = time.perf_counter()
            # the bucket may be at most `burst_bytes` ahead of real time; an idle period refills it (vclock falls behind now)
            start = max(self.vclock - burst_bytes / rate_bps, now)
            self.vclock = max(self.vclock, now) + nbytes / rate_bps if self.vclock > now - burst_bytes / rate_bps else now + nbytes / rate_bps
        d = start - time.perf_counter()
        if d > 0:
            if d > 0.0015: time.sleep(d - 0.001)
            while time.perf_counter() < start: pass
        return max(d, 0.0)

PACER = Pacer()


def split_blocks(blocks, chunk_bytes):
    """Group (src, dst, len) blocks into sub-batches of at most chunk_bytes, splitting single blocks that are larger."""
    out, cur, cur_b = [], [], 0
    for s, d, n in blocks:
        off = 0
        while off < n:
            take = min(n - off, chunk_bytes - cur_b) if cur_b else min(n - off, chunk_bytes)
            cur.append((s + off, d + off, take)); cur_b += take; off += take
            if cur_b >= chunk_bytes: out.append(cur); cur, cur_b = [], 0
    if cur: out.append(cur)
    return out


class Entry:
    __slots__ = ("room", "session", "subs", "next", "remaining", "total", "t_enq", "t_start", "ret", "done", "meta", "deadline", "nsub", "issued", "_mgr", "_orig")
    def __init__(self, room, session, subs, total, t_enq, meta, deadline):
        self.room, self.session, self.subs, self.next, self.remaining, self.total = room, session, subs, 0, total, total
        self.t_enq, self.t_start, self.ret, self.done, self.meta, self.deadline = t_enq, None, 0, threading.Event(), meta, deadline
        self.nsub = len(subs); self.issued = 0


class Dispatcher:
    """One thread issues all sub-batches of all active entries in policy order, through the pacer."""
    def __init__(self):
        self.active = []; self.cv = threading.Condition(); self.thread = None; self.rr_next = 0; self.rate_ema = 0.0
    def start(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self.loop, name="dnf-kv-dispatcher", daemon=True); self.thread.start()
    def submit(self, mgr, orig, session, blocks, room, cfg):
        total = sum(n for _, _, n in blocks); chunk = max(1, int(cfg["chunk_mb"] * 1e6))
        subs = split_blocks(blocks, chunk)
        meta = ROOM_META.get(room, {}); t_arr = meta.get("t_arrival") or time.perf_counter()
        plen = meta.get("prompt_len", 0)
        deadline = t_arr + (cfg["tiso_a_ms"] + cfg["tiso_b_ms_per_tok"] * plen + cfg["delta_ms"]) / 1e3
        e = Entry(room, session, subs, total, time.perf_counter(), meta, deadline)
        self.start()
        with self.cv:
            e._mgr = mgr; e._orig = orig
            self.active.append(e); self.cv.notify()
        e.done.wait()
        return e.ret
    def pick(self, cfg):
        pol = cfg["policy"]; cands = [e for e in self.active if e.next < e.nsub]
        if not cands: return None
        if pol == "rr":
            self.rr_next = (self.rr_next + 1) % len(cands); return cands[self.rr_next]
        if pol == "srtf": key = lambda e: (e.remaining, e.t_enq)
        elif pol == "edf": key = lambda e: (e.deadline, e.t_enq)
        elif pol == "slack":
            rate = cfg["rate_gbps"] * 1e9 if cfg["rate_gbps"] > 0 else (self.rate_ema or 10e9); now = time.perf_counter()
            key = lambda e: (e.deadline - now - e.remaining / rate - cfg["tdec_ms"] / 1e3, e.t_enq)
        else: key = lambda e: e.t_enq   # fifo
        return min(cands, key=key)
    def loop(self):
        while True:
            cfg = CTL.refresh()
            with self.cv:
                e = self.pick(cfg)
                if e is None:
                    self.cv.wait(timeout=0.002); continue
                sub = e.subs[e.next]; e.next += 1; idx = e.next - 1
                if e.t_start is None:
                    e.t_start = time.perf_counter()
                    _log("start", room=e.room, total=e.total, nsub=e.nsub, wait_ms=round((e.t_start - e.t_enq) * 1e3, 3), policy=cfg["policy"], rate_gbps=cfg["rate_gbps"], chunk_mb=cfg["chunk_mb"], deadline=round(e.deadline, 6))
            nb = sum(n for _, _, n in sub)
            waited = PACER.wait(nb, cfg["rate_gbps"] * 1e9, cfg["burst_mb"] * 1e6)
            t0 = time.perf_counter()
            try:
                ret = e._orig(e._mgr, e.session, sub)
            except Exception as ex:
                ret = -1; _log("sub_error", room=e.room, error=repr(ex))
            t1 = time.perf_counter()
            if t1 > t0: self.rate_ema = 0.9 * self.rate_ema + 0.1 * (nb / (t1 - t0)) if self.rate_ema else nb / (t1 - t0)
            if cfg.get("log_sub", 1): _log("sub", room=e.room, i=idx, bytes=nb, t_submit=round(t0, 6), t_done=round(t1, 6), paced_ms=round(waited * 1e3, 3), active=len(self.active))
            with self.cv:
                e.remaining -= nb
                if ret != 0 and e.ret == 0: e.ret = ret; e.next = e.nsub   # fail fast: skip the rest
                if e.next >= e.nsub and e.remaining <= 0 or e.ret != 0:
                    self.active.remove(e)
                    _log("end", room=e.room, ret=e.ret, total=e.total, nsub=e.nsub, ms=round((time.perf_counter() - e.t_start) * 1e3, 3), wait_ms=round((e.t_start - e.t_enq) * 1e3, 3))
                    e.done.set()

DISPATCH = Dispatcher()


def patch_conn(mod):
    M = mod.MooncakeKVManager
    orig_transfer = M._transfer_data
    orig_add = M.add_transfer_request
    FastQueue = mod.FastQueue
    TransferKVChunk = mod.TransferKVChunk
    TraceNullContext = getattr(mod, "TraceNullContext", None)
    orig_get = FastQueue.get
    def get(self):
        item = orig_get(self)
        _tls.chunk = item
        if item is not None:
            try: _log("deq", room=item.room, tokens=len(item.prefill_kv_indices), last=int(bool(item.is_last_chunk)))
            except Exception: pass
        return item
    FastQueue.get = get

    def _transfer_data(self, mooncake_session_id, transfer_blocks):
        if not transfer_blocks: return 0
        cfg = CTL.refresh()
        chunk = getattr(_tls, "chunk", None); room = getattr(chunk, "room", "") if chunk is not None else ""
        total = sum(n for _, _, n in transfer_blocks)
        if cfg["policy"] == "default" and cfg["rate_gbps"] <= 0:
            t0 = time.perf_counter(); ret = orig_transfer(self, mooncake_session_id, transfer_blocks); t1 = time.perf_counter()
            _log("xfer", room=room, bytes=total, nblocks=len(transfer_blocks), t_submit=round(t0, 6), t_done=round(t1, 6), ms=round((t1 - t0) * 1e3, 3), policy="default")
            return ret
        if cfg["policy"] == "default":   # paced, SGLang order: sub-batches issued inline by the worker thread itself
            subs = split_blocks(transfer_blocks, max(1, int(cfg["chunk_mb"] * 1e6))); ts = time.perf_counter()
            _log("start", room=room, total=total, nsub=len(subs), wait_ms=0.0, policy="default_paced", rate_gbps=cfg["rate_gbps"], chunk_mb=cfg["chunk_mb"])
            ret = 0
            for i, sub in enumerate(subs):
                nb = sum(n for _, _, n in sub); waited = PACER.wait(nb, cfg["rate_gbps"] * 1e9, cfg["burst_mb"] * 1e6)
                t0 = time.perf_counter(); r = orig_transfer(self, mooncake_session_id, sub); t1 = time.perf_counter()
                if cfg.get("log_sub", 1): _log("sub", room=room, i=i, bytes=nb, t_submit=round(t0, 6), t_done=round(t1, 6), paced_ms=round(waited * 1e3, 3), active=1)
                if r != 0: ret = r; break
            _log("end", room=room, ret=ret, total=total, nsub=len(subs), ms=round((time.perf_counter() - ts) * 1e3, 3), wait_ms=0.0)
            return ret
        DISPATCH.start()
        return DISPATCH.submit(self, orig_transfer, mooncake_session_id, transfer_blocks, room, cfg)
    M._transfer_data = _transfer_data

    def add_transfer_request(self, bootstrap_room, kv_indices, index_slice, is_last_chunk, aux_index=None, state_indices=None, num_kv_tokens=None, *, wait_event=None, indices_event=None, trace_ctx=None):
        cfg = CTL.refresh()
        try: ntok = len(kv_indices)
        except Exception: ntok = -1
        _log("enq", room=bootstrap_room, tokens=ntok, last=int(bool(is_last_chunk)), qsize=sum(len(q._buf) for q in self.transfer_queues))
        if not cfg.get("spread"):
            return orig_add(self, bootstrap_room, kv_indices, index_slice, is_last_chunk, aux_index=aux_index, state_indices=state_indices, num_kv_tokens=num_kv_tokens, wait_event=wait_event, indices_event=indices_event, trace_ctx=trace_ctx)
        # spread=1: shard by room so that several requests can be in flight through different worker threads (the
        # dispatcher then orders their sub-batches); SGLang shards by destination session, i.e. one worker per decode.
        from sglang.srt.disaggregation.base import KVPoll
        if bootstrap_room not in self.request_status or self.check_status(bootstrap_room) == KVPoll.Failed: return
        if bootstrap_room not in self.transfer_infos: return
        shard_idx = hash(bootstrap_room) % len(self.transfer_queues)
        if trace_ctx is None and TraceNullContext is not None: trace_ctx = TraceNullContext()
        self.transfer_queues[shard_idx].put(TransferKVChunk(room=bootstrap_room, prefill_kv_indices=kv_indices, index_slice=index_slice, is_last_chunk=is_last_chunk, prefill_aux_index=aux_index, state_indices=state_indices, num_kv_tokens=num_kv_tokens, trace_ctx=trace_ctx, wait_event=wait_event, indices_event=indices_event))
    M.add_transfer_request = add_transfer_request
    _log("patched", module=mod.__name__, ctl=CTL_PATH, cfg=CTL.cfg)


def patch_prefill(mod):
    Mix = mod.SchedulerDisaggregationPrefillMixin
    orig = Mix._send_kv_chunk
    def _send_kv_chunk(self, req, last_chunk=False, end_idx=None):
        try:
            room = req.disagg_kv_sender.bootstrap_room; ts = req.time_stats
            if room not in ROOM_META:
                arr = getattr(ts, "prefill_bootstrap_queue_entry_time", 0.0) or getattr(ts, "wait_queue_entry_time", 0.0) or time.perf_counter()
                ROOM_META[room] = dict(rid=req.rid, prompt_len=len(req.origin_input_ids), t_arrival=arr,
                                       t_bootstrap_q=getattr(ts, "prefill_bootstrap_queue_entry_time", 0.0), t_bootstrap_done=getattr(ts, "bootstrap_done_time", 0.0),
                                       t_wait_q=getattr(ts, "wait_queue_entry_time", 0.0), t_forward_entry=getattr(ts, "forward_entry_time", 0.0))
                _log("meta", room=room, **ROOM_META[room])
                if len(ROOM_META) > 5000:
                    for k in list(ROOM_META)[:2500]: ROOM_META.pop(k, None)
            _log("send_chunk", room=room, last=int(bool(last_chunk)), end_idx=end_idx if end_idx is not None else -1, start_send_idx=getattr(req, "start_send_idx", -1), t_prefill_finished=getattr(ts, "prefill_finished_time", 0.0))
        except Exception as e:
            _log("meta_error", error=repr(e))
        return orig(self, req, last_chunk=last_chunk, end_idx=end_idx)
    Mix._send_kv_chunk = _send_kv_chunk
    _log("patched", module=mod.__name__)


def patch_scheduler(mod):
    """Phase III H (2026-11-26): tail-shaped prefill chunking.  The exposed communication of a request is its LAST chunk's KV minus the
    compute that follows it (PHASE3_REPORT §6), so instead of uniformly small chunks (compute cost) the schedule keeps large early chunks
    and makes the final chunk small: for the request at the head of the prefill (the in-progress chunked request, else the first waiting
    request) with R tokens remaining, the next chunk is R if R <= tail, else min(max, R - tail) so that exactly `tail` tokens remain for the
    last chunk.  Controlled through the JSON control file: chunk_tail (tokens, 0 = off), chunk_max (tokens, default 8192); the stack's
    --chunked-prefill-size must be >= chunk_max.  Implemented by setting scheduler.chunked_prefill_size before each batch is planned."""
    Sch = mod.Scheduler; orig = Sch.get_new_batch_prefill
    def get_new_batch_prefill(self, *a, **kw):
        cfg = CTL.refresh(); tail = int(cfg.get("chunk_tail", 0) or 0); cmax = int(cfg.get("chunk_max", 8192) or 8192); ratio = float(cfg.get("chunk_ratio", 0) or 0)
        base = getattr(self, "_dnf_base_chunk", None)
        if base is None: self._dnf_base_chunk = base = self.chunked_prefill_size
        if tail > 0:
            req = self.chunked_req if getattr(self, "chunked_req", None) is not None else (self.waiting_queue[0] if getattr(self, "waiting_queue", None) else None)
            size = base
            if req is not None:
                try:
                    R = len(req.origin_input_ids) - int(getattr(req, "prefix_len", 0) or 0)
                    # tail schedule: chunks of cmax, last chunk = tail.  geometric schedule (chunk_ratio > 0): each chunk a fixed fraction of what
                    # remains, never below tail -> successive halving at ratio 0.5, so that every chunk's KV fits under the next chunk's compute
                    if ratio > 0: size = R if R <= tail else min(cmax, max(tail, int(R * ratio)))
                    else: size = R if R <= tail else min(cmax, R - tail)
                    size = max(int(getattr(self, "page_size", 1) or 1), size)
                except Exception as e:
                    _log("chunk_sched_error", error=repr(e))
            if size != self.chunked_prefill_size:
                self.chunked_prefill_size = size; _log("chunk_sched", size=size, room=getattr(getattr(req, "disagg_kv_sender", None), "bootstrap_room", "") if req is not None else "")
        elif self.chunked_prefill_size != base:
            self.chunked_prefill_size = base
        return orig(self, *a, **kw)
    Sch.get_new_batch_prefill = get_new_batch_prefill
    _log("patched", module=mod.__name__)


TARGETS = {"sglang.srt.disaggregation.mooncake.conn": patch_conn, "sglang.srt.disaggregation.prefill": patch_prefill, "sglang.srt.managers.scheduler": patch_scheduler}


class _Hook(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name not in TARGETS: return None
        sys.meta_path.remove(self)
        try:
            spec = importlib.util.find_spec(name)
        finally:
            sys.meta_path.insert(0, self)
        if spec is None or spec.loader is None: return None
        loader = spec.loader; orig_exec = loader.exec_module; fn = TARGETS[name]
        def exec_module(module, _orig=orig_exec, _fn=fn):
            _orig(module)
            try: _fn(module)
            except Exception:
                _log("patch_error", module=module.__name__, tb=traceback.format_exc()[-1500:])
                print("[dnf_kv_sched] patch failed:", traceback.format_exc(), file=sys.stderr)
        loader.exec_module = exec_module
        return spec


def install():
    for name, fn in TARGETS.items():
        if name in sys.modules: fn(sys.modules[name])
    sys.meta_path.insert(0, _Hook())
    _log("installed", argv=" ".join(sys.argv)[:200], ctl=CTL_PATH)
