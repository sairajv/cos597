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
victim_src = int(sys.argv[5]) if len(sys.argv) > 5 else 0
mode = sys.argv[6] if len(sys.argv) > 6 else "receiver"   # "receiver": equal max-min over the receiver link (b19); "composed": per-link composition
period = float(sys.argv[7]) / 1e3 if len(sys.argv) > 7 else 0.1   # control-loop period in s (b19c: 10 / 25 ms against 250 ms bursts; b19/b19b 100 ms)
# (b19b, 2026-11-26): the receiver shares per SOURCE NODE (PHASE3_REPORT §11/§12.2), so each active source node gets C / n_sources; on the
# victim's node the paced flows get the node's share minus the victim's path entitlement C / (n_active_flows + 1); other nodes' flows split
# their node's share.  Flows whose demand file says register_only are presence-only (an unpaced bursty neighbour): never written, detected
# through the ingress counter like any bursty flow.
ports = sorted(glob.glob("/sys/class/infiniband/mlx5_0/ports/*/counters/port_rcv_data"))
def rcv_bytes():
    try: return sum(int(open(p).read()) * 4 for p in ports)
    except Exception: return 0
t_end = time.time() + dur; last_b = rcv_bytes(); last_t = time.time(); log = open(pace_file + ".log", "a")
while time.time() < t_end:
    time.sleep(period)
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
    if mode == "composed":
        srcs = {victim_src} | {int(flows[n].get("src_node", 1)) for n in active if n != victim}
        s_node = C / len(srcs); n_act = len([n for n in active if n != victim]); a_target = C / (n_act + 1)
        alloc = {}
        for n in active:
            if n == victim: continue
            sn = int(flows[n].get("src_node", 1)); peers = [m for m in active if m != victim and int(flows[m].get("src_node", 1)) == sn]
            alloc[n] = max(0.3, (s_node - a_target) / len(peers)) if sn == victim_src else s_node / len(peers)
    else:
        tot_w = sum(weights[n] for n in active); alloc = {n: C * weights[n] / tot_w for n in active}
    paced = [n for n in names if not flows[n].get("register_only")]
    out = {n: round(alloc.get(n, C * weights[n] / (sum(weights.values()))), 3) for n in paced}   # inactive bursty flows keep their nominal share (they are idle anyway)
    tmp = pace_file + ".tmp"; json.dump(out, open(tmp, "w")); os.replace(tmp, pace_file)
    log.write(json.dumps({"t": now, "ingress_gbps": round(ingress, 2), "active": sorted(active), "alloc": out}) + "\n"); log.flush()
