"""commlib.py — minimal, explicit GPU-to-GPU transfer harness.

Path under test: cudaMemcpyPeerAsync between two A100 80GB PCIe GPUs on different
CPU sockets (PCIe Gen4 x16 -> root complex -> UPI -> root complex -> PCIe Gen4 x16),
with CUDA peer access enabled.  Copies are executed by the copy engine (CE) of the
device that owns the stream the copy is enqueued on:
  stream on SRC device  -> SRC CE pushes (writes) into DST memory   ("write"/push)
  stream on DST device  -> DST CE pulls (reads) from SRC memory     ("read"/pull)
We call cudart directly through ctypes so that the stream/device of every copy is
explicit (PyTorch's Tensor.copy_ hides which stream/CE is used).

All timing: host wall clock (perf_counter) around issue -> event-synchronize, plus
CUDA event elapsed time on the issuing stream.  Both are saved.
"""
import ctypes, glob, os, sys, time, json, platform
import torch

# ---------------------------------------------------------------- cudart via ctypes
def _find_cudart():
    cands = []
    try:
        import nvidia.cuda_runtime
        cands += glob.glob(os.path.join(os.path.dirname(nvidia.cuda_runtime.__file__), "lib", "libcudart.so*"))
    except Exception:
        pass
    cands += glob.glob(os.path.join(os.path.dirname(torch.__file__), "lib", "libcudart*.so*"))
    cands += glob.glob("/usr/local/cuda-12.8/lib64/libcudart.so.12*")
    for c in cands:
        try:
            return ctypes.CDLL(c), c
        except OSError:
            continue
    raise RuntimeError("libcudart not found: %r" % cands)

_cudart, CUDART_PATH = _find_cudart()
_cudart.cudaMemcpyPeerAsync.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_void_p]
_cudart.cudaMemcpyPeerAsync.restype = ctypes.c_int
_cudart.cudaMemcpyAsync.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_void_p]
_cudart.cudaMemcpyAsync.restype = ctypes.c_int
_cudart.cudaDeviceEnablePeerAccess.argtypes = [ctypes.c_int, ctypes.c_uint]
_cudart.cudaDeviceEnablePeerAccess.restype = ctypes.c_int
_cudart.cudaDeviceCanAccessPeer.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int]
_cudart.cudaDeviceGetAttribute.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int]
_cudart.cudaDeviceGetP2PAttribute.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int, ctypes.c_int]
_cudart.cudaGetErrorString.restype = ctypes.c_char_p
_cudart.cudaSetDevice.argtypes = [ctypes.c_int]
_cudart.cudaGetDevice.argtypes = [ctypes.POINTER(ctypes.c_int)]

cudaErrorPeerAccessAlreadyEnabled = 704
cudaDevAttrAsyncEngineCount = 40
cudaDevP2PAttrPerformanceRank, cudaDevP2PAttrAccessSupported, cudaDevP2PAttrNativeAtomicSupported, cudaDevP2PAttrCudaArrayAccessSupported = 1, 2, 3, 4

def _chk(err, what):
    if err != 0:
        raise RuntimeError(f"{what}: cuda error {err}: {_cudart.cudaGetErrorString(err).decode()}")

def enable_peer_access(dev_a, dev_b):
    """Enable symmetric peer access (idempotent)."""
    cur = ctypes.c_int(); _cudart.cudaGetDevice(ctypes.byref(cur))
    for a, b in ((dev_a, dev_b), (dev_b, dev_a)):
        torch.cuda.set_device(a)
        err = _cudart.cudaDeviceEnablePeerAccess(b, 0)
        if err not in (0, cudaErrorPeerAccessAlreadyEnabled):
            _chk(err, f"cudaDeviceEnablePeerAccess({a}->{b})")
        _cudart.cudaGetLastError() if hasattr(_cudart, "cudaGetLastError") else None
    torch.cuda.set_device(cur.value)

def device_attrs(dev):
    v = ctypes.c_int()
    _chk(_cudart.cudaDeviceGetAttribute(ctypes.byref(v), cudaDevAttrAsyncEngineCount, dev), "asyncEngineCount")
    return {"asyncEngineCount": v.value}

def p2p_attrs(a, b):
    out = {}
    for name, attr in (("perf_rank", cudaDevP2PAttrPerformanceRank), ("access", cudaDevP2PAttrAccessSupported), ("native_atomics", cudaDevP2PAttrNativeAtomicSupported)):
        v = ctypes.c_int(); _chk(_cudart.cudaDeviceGetP2PAttribute(ctypes.byref(v), attr, a, b), name); out[name] = v.value
    return out

def memcpy_peer_async(dst: torch.Tensor, dst_dev: int, src: torch.Tensor, src_dev: int, nbytes: int, stream: torch.cuda.Stream):
    _chk(_cudart.cudaMemcpyPeerAsync(dst.data_ptr(), dst_dev, src.data_ptr(), src_dev, nbytes, ctypes.c_void_p(stream.cuda_stream)), "cudaMemcpyPeerAsync")

# ---------------------------------------------------------------- buffers
def alloc(nbytes: int, dev: int, fill: bool = True) -> torch.Tensor:
    t = torch.empty(nbytes, dtype=torch.uint8, device=f"cuda:{dev}")
    if fill:
        t.fill_(0xA5)
    torch.cuda.synchronize(dev)
    return t

# ---------------------------------------------------------------- timed transfer
class Transfer:
    """One logical tenant flow: copies `nbytes` from src_dev buffer to dst_dev buffer.
    `exec_side` = 'src' (push: stream lives on src device) or 'dst' (pull)."""
    def __init__(self, src_dev, dst_dev, nbytes, exec_side="src", stream=None, src_buf=None, dst_buf=None, priority=0):
        self.src_dev, self.dst_dev, self.nbytes, self.exec_side = src_dev, dst_dev, nbytes, exec_side
        self.exec_dev = src_dev if exec_side == "src" else dst_dev
        self.src = src_buf if src_buf is not None else alloc(nbytes, src_dev)
        self.dst = dst_buf if dst_buf is not None else alloc(nbytes, dst_dev, fill=False)
        self.stream = stream if stream is not None else torch.cuda.Stream(device=self.exec_dev, priority=priority)
        with torch.cuda.device(self.exec_dev):
            self.ev0 = torch.cuda.Event(enable_timing=True)
            self.ev1 = torch.cuda.Event(enable_timing=True)

    def issue(self, nbytes=None, offset=0):
        """Enqueue copy (non-blocking). Returns host issue timestamp."""
        n = self.nbytes if nbytes is None else nbytes
        self.ev0.record(self.stream)
        dst = self.dst if offset == 0 else self.dst[offset:]
        src = self.src if offset == 0 else self.src[offset:]
        memcpy_peer_async(dst, self.dst_dev, src, self.src_dev, n, self.stream)
        self.ev1.record(self.stream)
        return time.perf_counter()

    def wait(self):
        self.ev1.synchronize()
        return time.perf_counter()

    def timed(self, nbytes=None):
        """Blocking: issue, wait; returns (host_ms, event_ms)."""
        t0 = time.perf_counter()
        self.issue(nbytes)
        self.ev1.synchronize()
        t1 = time.perf_counter()
        return (t1 - t0) * 1e3, self.ev0.elapsed_time(self.ev1)

# ---------------------------------------------------------------- environment record
def env_record():
    d = {
        "hostname": platform.node(), "python": sys.version.split()[0], "torch": torch.__version__,
        "torch_cuda": torch.version.cuda, "nccl": ".".join(map(str, torch.cuda.nccl.version())),
        "cudart_path": CUDART_PATH, "device_count": torch.cuda.device_count(), "devices": [],
        "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"), "slurm_job": os.environ.get("SLURM_JOB_ID"),
    }
    try:
        d["driver"] = os.popen("nvidia-smi --query-gpu=driver_version --format=csv,noheader").read().split("\n")[0].strip()
    except Exception:
        pass
    for i in range(torch.cuda.device_count()):
        p = torch.cuda.get_device_properties(i)
        d["devices"].append({"index": i, "name": p.name, "total_mem_GiB": round(p.total_memory / 2**30, 2), "sms": p.multi_processor_count, **device_attrs(i)})
    if torch.cuda.device_count() >= 2:
        d["p2p_0_1"] = {"can_access": torch.cuda.can_device_access_peer(0, 1), **p2p_attrs(0, 1)}
        d["p2p_1_0"] = {"can_access": torch.cuda.can_device_access_peer(1, 0), **p2p_attrs(1, 0)}
    return d

def percentile(xs, q):
    xs = sorted(xs); k = (len(xs) - 1) * q / 100.0; f = int(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

def summarize(xs):
    import statistics
    return {"n": len(xs), "min": min(xs), "median": statistics.median(xs), "mean": statistics.fmean(xs), "p95": percentile(xs, 95), "p99": percentile(xs, 99), "max": max(xs), "stdev": statistics.pstdev(xs) if len(xs) > 1 else 0.0}

SIZES = {"1MB": 1 << 20, "16MB": 16 << 20, "64MB": 64 << 20, "256MB": 256 << 20, "1GB": 1 << 30, "2GB": 2 << 30, "4GB": 4 << 30, "8GB": 8 << 30}
