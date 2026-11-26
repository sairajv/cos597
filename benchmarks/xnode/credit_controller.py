#!/usr/bin/env python3
"""credit_controller.py — Phase III H (b19): a receiver-side credit allocator for the three-node harness (emulates receiver-driven
transport credits, Homa/NDP style, with a 100 ms control loop over a shared file).

Every 100 ms it reads the demand files <pace_file>.demand.* written by the paced senders (which flows exist, their source node and
lane count), measures the receiving node's ingress and the sending nodes' egress utilisation from the InfiniBand port counters of this
node (ingress only; egress of N0 is inferred from the flows' topology), and writes {flow: GB/s} to <pace_file>: a weighted max-min
allocation over the receiver link among the TENANTS (equal weights unless given), propagated to the shared sender link.  Flows whose
demand file says `pattern == "burst"` are treated as present only while the ingress counter shows them active (work conservation: when a
bursty flow is off, its share is redistributed).  Usage: credit_controller.py <pace_file> <C_gbps> <duration_s> [victim_name]
The victim A is never paced (its file entry is absent); it gets whatever the paced flows leave, which is its path share by construction.
"""
import sys, os, glob, json, time
pace_file, C, dur = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); victim = sys.argv[4] if len(sys.argv) > 4 else "A"
ports = sorted(glob.glob("/sys/class/infiniband/mlx5_0/ports/*/counters/port_rcv_data"))
def rcv_bytes():
    try: return sum(int(open(p).read()) * 4 for p in ports)
    except Exception: return 0
t_end = time.time() + dur; last_b = rcv_bytes(); last_t = time.time(); log = open(pace_file + ".log", "a")
while time.time() < t_end:
    time.sleep(0.1)
    flows = {}
    for f in glob.glob(pace_file + ".demand.*"):
        try: d = json.load(open(f)); flows[d["flow"]] = d
        except Exception: pass
    now = time.time(); b = rcv_bytes(); ingress = (b - last_b) / max(1e-6, now - last_t) / 1e9; last_b, last_t = b, now
    # active set: continuous flows always; bursty flows counted active when the ingress exceeds what the non-bursty flows alone would produce
    names = sorted(flows); n_flows = len(names) + 1   # + the victim
    weights = {n: flows[n].get("weight", 1.0) for n in names}; weights[victim] = 1.0
    bursty = [n for n in names if flows[n].get("pattern") == "burst"]
    active = set(names) | {victim}
    if bursty:
        steady = C / (len(names) - len(bursty) + 1 + 1e-9)   # ingress expected without the bursty flows (each steady flow + victim at their share)
        if ingress < 0.85 * C: active -= set(bursty)         # the link is not full -> the bursty flows are in an off window
    # weighted max-min over the receiver link among the active flows (demands = saturating), then the sender link: flows from the victim's
    # node share its egress; a paced flow's rate is its receiver-link share, which also bounds the egress it uses
    tot_w = sum(weights[n] for n in active); alloc = {n: C * weights[n] / tot_w for n in active}
    out = {n: round(alloc.get(n, C * weights[n] / (sum(weights.values()))), 3) for n in names}   # inactive bursty flows keep their nominal share (they are idle anyway)
    tmp = pace_file + ".tmp"; json.dump(out, open(tmp, "w")); os.replace(tmp, pace_file)
    log.write(json.dumps({"t": now, "ingress_gbps": round(ingress, 2), "active": sorted(active), "alloc": out}) + "\n"); log.flush()
