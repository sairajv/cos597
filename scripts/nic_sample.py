#!/usr/bin/env python3
"""nic_sample.py OUT.csv PERIOD_MS DURATION_S — sample the InfiniBand port counters of this node every PERIOD_MS into a CSV
(t_wall, dev, xmit_bytes, rcv_bytes; bytes = 4 x port_*_data).  Phase II: short-window bandwidth and service deficit of the
KV path during a serving condition.  Stops after DURATION_S or on SIGTERM."""
import glob, os, signal, sys, time
out, period, dur = sys.argv[1], float(sys.argv[2]) / 1e3, float(sys.argv[3])
files = {}
for p in sorted(glob.glob("/sys/class/infiniband/*/ports/*")):
    dev = p.split("/")[4] + ":" + p.split("/")[6]
    try: files[dev] = (open(os.path.join(p, "counters", "port_xmit_data"), "rb"), open(os.path.join(p, "counters", "port_rcv_data"), "rb"))
    except Exception: pass
stop = False
def _h(*a):
    global stop; stop = True
signal.signal(signal.SIGTERM, _h); signal.signal(signal.SIGINT, _h)
t_end = time.time() + dur
with open(out, "w", buffering=1) as f:   # line-buffered: the srun step may be killed without a chance to flush
    f.write("t_wall,dev,xmit_bytes,rcv_bytes\n"); nxt = time.time()
    while not stop and time.time() < t_end:
        now = time.time()
        for dev, (fx, fr) in files.items():
            fx.seek(0); fr.seek(0); f.write(f"{now:.6f},{dev},{int(fx.read()) * 4},{int(fr.read()) * 4}\n")
        nxt += period; d = nxt - time.time()
        if d > 0: time.sleep(d)
        else: nxt = time.time()
    f.flush()
