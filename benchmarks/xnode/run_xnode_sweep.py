"""run_xnode_sweep.py — serialized, resumable queue of cross-node contention runs (Phase B of RESEARCH_PLAN.md).

Runs on the batch host of a two-node allocation; each run is one `srun --nodes=2 --ntasks=2 --ntasks-per-node=1`
step of benchmarks/xnode/xnode_tenants.py with a common start time computed here.  Skips runs whose meta file for
node A exists.  Appends a manifest row per run with NIC counter deltas (bytes on the wire per node).

Blocks (prefix --only to select):
  b1    one measured transfer (A) vs one competing continuous tenant (B), several A sizes, B sizes; + A alone; + A paced to 1/2 (measured fair-share baseline)
  b2    queue-pair multiplicity: B as k flows (k connections) and B with NCCL_IB_QPS_PER_CONNECTION=k; A alone paced to 1/(k+1)
  b3    small transfers (1-64 MB) during continuous 1-8 GB transfers
  b4    bursty vs continuous competitor at equal average offered load
  b5    chunk size of the competitor (software chunking of each 8 GB transfer), with the victim issuing arrivals
  b6    direction: competitor same direction, reverse, both
  b14v, b14, b14x  Phase III: burst-generator validation; burst-duration sweep (5 ms ... 1 s, 4 QPs, 256 MB victim); expansion (1/8 QPs,
        64 MB / 1 GB victims, amplitude vs duration).  Uses the sender-driven burst protocol of xnode_tenants.py.
  b1h, b4h  the one-competitor and bursty blocks over the HOST-STAGED transport (NCCL_NET_GDR_LEVEL=LOC), with their own
        uncontended and paced references: does the mechanism change interference independently of bandwidth?
GPU placement: A uses GPU g_A on both nodes, B uses GPU g_B (defaults 0 and 1: separate GPUs sharing one NIC).
Set DNF_XNODE_A_GPU / DNF_XNODE_B_GPU to change (e.g. both 0 to deliberately share the GPU as well).
"""
import os, sys, json, subprocess, time, csv, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))
import paths
ROOT = paths.results_root(); PY = paths.PYTHON
XT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xnode_tenants.py")
MB, GB = 1 << 20, 1 << 30
GA = int(os.environ.get("DNF_XNODE_A_GPU", "0")); GB_ = int(os.environ.get("DNF_XNODE_B_GPU", "1"))
BASE_ENV = {"NCCL_NET_GDR_LEVEL": os.environ.get("DNF_NCCL_GDR_LEVEL", "SYS"), "NCCL_P2P_DISABLE": "1", "NCCL_SHM_DISABLE": "1"}
if os.environ.get("DNF_IB_HCA"): BASE_ENV["NCCL_IB_HCA"] = os.environ["DNF_IB_HCA"]

def A_arr(nbytes, period, n, jitter=0.0, warm=1.0, pace=0.0, gpu=None, direction="ab"):
    d = {"pattern": "arrivals", "bytes": nbytes, "period_s": period, "n": n, "jitter_s": jitter, "warm_s": warm, "seed": 7, "src_gpu": GA if gpu is None else gpu, "dst_gpu": GA if gpu is None else gpu, "direction": direction}
    if pace: d["pace_gbps"] = pace
    return d
def B_cont(nbytes, chunk=0, flows=1, direction="ab", env=None, gpu=None, start_offset=0.0):
    d = {"pattern": "continuous", "bytes": nbytes, "chunk": chunk, "flows": flows, "direction": direction, "src_gpu": GB_ if gpu is None else gpu, "dst_gpu": GB_ if gpu is None else gpu, "start_offset_s": start_offset}
    if env: d["env"] = env
    return d
def B_burst(nbytes, burst_s, idle_s, **kw):
    d = B_cont(nbytes, **kw); d.update({"pattern": "burst", "burst_s": burst_s, "idle_s": idle_s}); return d
def dur(a, extra=1.5): return a["warm_s"] + a["n"] * a["period_s"] + a.get("jitter_s", 0) + extra

HOST_ENV = dict(BASE_ENV, NCCL_NET_GDR_LEVEL="LOC", NCCL_NET_GDR_READ="0")   # host-staged transport (NCCL default on these nodes)

def build(rep, link_gbps, link_gbps_host=None):
    """link_gbps: measured uncontended cross-node GB/s (1e9 B/s) with GPUDirect, used to set paced fair-share rates;
    link_gbps_host: the same for the host-staged transport (blocks *h)."""
    runs = []
    def add(block, name, duration, label, env=None, **tenants):
        cfg = {"_duration_s": duration, "_label": label, "_env": env or BASE_ENV}; cfg.update(tenants); runs.append((block, f"{name}_r{rep}", cfg))
    half = link_gbps / 2.0
    # ---- b1: one competitor
    for an, ab in [("64MB", 64 * MB), ("256MB", 256 * MB), ("1GB", GB)]:
        A = A_arr(ab, 0.5, 30)
        add("b1", f"A{an}_alone", dur(A), f"A={an} alone (uncontended, config A)", A=A)
        add("b1", f"A{an}_paced_half", dur(A), f"A={an} alone, paced to 1/2 of link = {half:.1f} GB/s (fair-share baseline, config B)", A=A_arr(ab, 0.5, 30, pace=half))
        for bn, bb in [("1GB", GB), ("8GB", 8 * GB)]:
            add("b1", f"A{an}_Bcont{bn}", dur(A), f"A={an} vs B continuous {bn} (config C)", A=A, B=B_cont(bb))
    add("b1", "B1GB_alone", 12, "B continuous 1GB alone (throughput reference)", B=B_cont(GB))
    # ---- b2: multiplicity of connections / queue pairs of ONE competing tenant
    A = A_arr(256 * MB, 0.5, 30)
    for k in (2, 4, 8):
        add("b2", f"A256MB_B{k}flows", dur(A), f"A=256MB vs B as {k} flows (connections) of 1GB", A=A, B=B_cont(GB, flows=k))
        add("b2", f"A256MB_Bqp{k}", dur(A), f"A=256MB vs B 1 flow with NCCL_IB_QPS_PER_CONNECTION={k}", A=A, B=B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": str(k)}))
        add("b2", f"A256MB_paced_1of{k+1}", dur(A), f"A=256MB alone paced to 1/{k+1} of link (fair share vs a {k}-flow tenant counted as one)", A=A_arr(256 * MB, 0.5, 30, pace=link_gbps / (k + 1)))
    add("b2", "A256MB_B4flows_alone", 12, "B as 4 flows alone", B=B_cont(GB, flows=4))
    # ---- b3: small transfers under large competing transfers
    for an, ab in [("1MB", MB), ("4MB", 4 * MB), ("16MB", 16 * MB)]:
        A = A_arr(ab, 0.2, 60)
        add("b3", f"A{an}_alone", dur(A), f"A={an} alone", A=A)
        add("b3", f"A{an}_paced_half", dur(A), f"A={an} alone paced to 1/2 link (fair-share baseline)", A=A_arr(ab, 0.2, 60, pace=half))
        add("b3", f"A{an}_Bcont8GB", dur(A), f"A={an} vs B continuous 8GB", A=A, B=B_cont(8 * GB))
        add("b3", f"A{an}_Bcont1GB", dur(A), f"A={an} vs B continuous 1GB", A=A, B=B_cont(GB))
    # ---- b4: bursty vs continuous at equal average offered load (B sends 1GB transfers; 50% duty = 0.25 s on / 0.25 s off)
    A = A_arr(256 * MB, 0.3, 40, jitter=0.2)
    add("b4", "A256MB_alone", dur(A), "A=256MB random arrivals alone", A=A)
    add("b4", "A256MB_paced_half", dur(A), "A=256MB random arrivals alone, paced to 1/2 link (fair-share baseline)", A=A_arr(256 * MB, 0.3, 40, jitter=0.2, pace=half))
    add("b4", "A256MB_Bcont1GB", dur(A), "A=256MB random arrivals vs B continuous 1GB (100% duty)", A=A, B=B_cont(GB))
    add("b4", "A256MB_Bburst50_250ms", dur(A), "A=256MB vs B bursts 250 ms on / 250 ms off (50% duty)", A=A, B=B_burst(GB, 0.25, 0.25))
    add("b4", "A256MB_Bburst50_1s", dur(A), "A=256MB vs B bursts 1 s on / 1 s off (50% duty)", A=A, B=B_burst(GB, 1.0, 1.0))
    add("b4", "A256MB_Bburst50_50ms", dur(A), "A=256MB vs B bursts 50 ms on / 50 ms off (50% duty)", A=A, B=B_burst(GB, 0.05, 0.05))
    add("b4", "A256MB_Bcont1GB_paced_half", dur(A), "A=256MB vs B continuous paced to 1/2 link (50% average load, smooth)", A=A, B=dict(B_cont(GB), pace_gbps=half))
    # ---- b5: chunk size of the competitor's 8 GB transfers
    A = A_arr(256 * MB, 0.6, 30, jitter=0.3)
    for cn, cb in [("bulk", 0), ("256MB", 256 * MB), ("64MB", 64 * MB), ("16MB", 16 * MB), ("4MB", 4 * MB)]:
        add("b5", f"A256MB_B8GB_chunk{cn}", dur(A), f"A=256MB random arrivals vs B 8GB in {cn} chunks", A=A, B=B_cont(8 * GB, chunk=cb))
    # ---- b6: direction
    A = A_arr(256 * MB, 0.5, 30)
    add("b6", "A256MB_Bsame", dur(A), "A A->B vs B continuous 4GB A->B", A=A, B=B_cont(4 * GB))
    add("b6", "A256MB_Breverse", dur(A), "A A->B vs B continuous 4GB B->A", A=A, B=B_cont(4 * GB, direction="ba"))
    add("b6", "A256MB_Bboth", dur(A), "A A->B vs B 4GB both directions", A=A, B=B_cont(4 * GB), B2=B_cont(4 * GB, direction="ba", gpu=GB_ + 1 if os.environ.get("DNF_XNODE_GPUS_PER_NODE", "2") != "2" else GB_))
    add("b6", "A256MB_alone", dur(A), "A=256MB alone (period 0.5)", A=A)
    # ---- host-staged transport (NCCL_NET_GDR_LEVEL=LOC): the same one-competitor and bursty comparisons, with their own references.
    # Asks whether the mechanism (GPU memory read by the NIC vs. a copy through host memory) changes interference at the same offered load.
    hh = (link_gbps_host or link_gbps * 0.52) / 2.0
    for an, ab in [("64MB", 64 * MB), ("256MB", 256 * MB), ("1GB", GB)]:
        A = A_arr(ab, 0.5, 30)
        add("b1h", f"A{an}_alone", dur(A), f"[host-staged] A={an} alone", env=HOST_ENV, A=A)
        add("b1h", f"A{an}_paced_half", dur(A), f"[host-staged] A={an} alone paced to 1/2 of the host-staged rate = {hh:.1f} GB/s", env=HOST_ENV, A=A_arr(ab, 0.5, 30, pace=hh))
        add("b1h", f"A{an}_Bcont1GB", dur(A), f"[host-staged] A={an} vs B continuous 1GB", env=HOST_ENV, A=A, B=B_cont(GB))
    add("b1h", "A256MB_B4flows", dur(A_arr(256 * MB, 0.5, 30)), "[host-staged] A=256MB vs B as 4 flows of 1GB", env=HOST_ENV, A=A_arr(256 * MB, 0.5, 30), B=B_cont(GB, flows=4))
    add("b1h", "B1GB_alone", 12, "[host-staged] B continuous 1GB alone", env=HOST_ENV, B=B_cont(GB))
    A = A_arr(256 * MB, 0.3, 40, jitter=0.2)
    add("b4h", "A256MB_alone", dur(A), "[host-staged] A=256MB random arrivals alone", env=HOST_ENV, A=A)
    add("b4h", "A256MB_paced_half", dur(A), "[host-staged] A=256MB random arrivals alone paced to 1/2 host-staged rate", env=HOST_ENV, A=A_arr(256 * MB, 0.3, 40, jitter=0.2, pace=hh))
    add("b4h", "A256MB_Bcont1GB", dur(A), "[host-staged] A=256MB vs B continuous 1GB", env=HOST_ENV, A=A, B=B_cont(GB))
    add("b4h", "A256MB_Bburst50_250ms", dur(A), "[host-staged] A=256MB vs B bursts 250 ms on/off", env=HOST_ENV, A=A, B=B_burst(GB, 0.25, 0.25))
    add("b4h", "A256MB_Bburst50_50ms", dur(A), "[host-staged] A=256MB vs B bursts 50 ms on/off", env=HOST_ENV, A=A, B=B_burst(GB, 0.05, 0.05))
    # ---- b7: mixed transports and remedies (victim period 0.4 s so that this block's references are its own)
    GDR_B = {"NCCL_NET_GDR_LEVEL": "SYS", "NCCL_NET_GDR_READ": "1"}; HOST_B = {"NCCL_NET_GDR_LEVEL": "LOC", "NCCL_NET_GDR_READ": "0"}; QP4 = {"NCCL_IB_QPS_PER_CONNECTION": "4"}
    A = A_arr(256 * MB, 0.4, 30)
    add("b7", "A256MB_alone", dur(A), "A=256MB alone (period 0.4)", A=A)
    add("b7", "A256MB_paced_half", dur(A), f"A=256MB alone paced to 1/2 link = {half:.1f} GB/s", A=A_arr(256 * MB, 0.4, 30, pace=half))
    add("b7", "A256MB_Bcont1GB", dur(A), "A=256MB GPUDirect vs B continuous 1GB GPUDirect (reference)", A=A, B=B_cont(GB))
    add("b7", "A256MB_Bhost1GB", dur(A), "A=256MB GPUDirect vs B continuous 1GB host-staged (mixed transports)", A=A, B=B_cont(GB, env=HOST_B))
    add("b7", "A256MB_Bsmall4MB", dur(A), "A=256MB GPUDirect vs B continuous 4MB transfers (neighbour with bounded messages)", A=A, B=B_cont(4 * MB))
    add("b7", "A256MB_Bqp4", dur(A), "A=256MB GPUDirect vs B 1 flow with 4 QPs (reference for the remedies)", A=A, B=B_cont(GB, env=QP4))
    add("b7", "A256MB_Bqp4_chunk4MB", dur(A), "A=256MB vs B 4 QPs sending 1GB in 4MB chunks (bounded messages against lane multiplication)", A=A, B=B_cont(GB, chunk=4 * MB, env=QP4))
    add("b7", "Aqp4_Bqp4", dur(A), "A=256MB with 4 QPs vs B 1 flow with 4 QPs (QP parity remedy)", A=dict(A, env=QP4), B=B_cont(GB, env=QP4))
    Aq = A_arr(256 * MB, 0.45, 30)
    add("b7", "Aqp4_alone", dur(Aq), "A=256MB with 4 QPs alone (period 0.45)", A=dict(Aq, env=QP4))
    add("b7", "hostA256MB_alone", dur(A), "[host-staged] A=256MB alone (period 0.4)", env=HOST_ENV, A=A)
    add("b7", "hostA256MB_paced_half", dur(A), f"[host-staged] A=256MB alone paced to 1/2 host-staged rate = {hh:.1f} GB/s", env=HOST_ENV, A=A_arr(256 * MB, 0.4, 30, pace=hh))
    add("b7", "hostA256MB_Bgdr1GB", dur(A), "[host-staged] A=256MB vs B continuous 1GB GPUDirect (mixed transports)", env=HOST_ENV, A=A, B=B_cont(GB, env=GDR_B))
    add("b7", "hostA256MB_Bgdr_qp4", dur(A), "[host-staged] A=256MB vs B GPUDirect 1 flow with 4 QPs", env=HOST_ENV, A=A, B=B_cont(GB, env=dict(GDR_B, **QP4)))
    # ---- b8: fabric service levels and QP parity at k = 8 (victim period 0.35 s: own references)
    QP8 = {"NCCL_IB_QPS_PER_CONNECTION": "8"}; SL1 = {"NCCL_IB_SL": "1"}; TC = {"NCCL_IB_TC": "106"}
    A = A_arr(256 * MB, 0.35, 30)
    add("b8", "A256MB_alone", dur(A), "A=256MB alone (period 0.35)", A=A)
    add("b8", "A256MB_paced_half", dur(A), f"A=256MB alone paced to 1/2 link = {half:.1f} GB/s", A=A_arr(256 * MB, 0.35, 30, pace=half))
    add("b8", "Asl1_alone", dur(A), "A=256MB alone on IB service level 1", A=dict(A, env=SL1))
    add("b8", "A256MB_Bqp4", dur(A), "A=256MB vs B 1 flow with 4 QPs (reference)", A=A, B=B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add("b8", "Asl1_Bqp4", dur(A), "A=256MB on service level 1 vs B 4 QPs on service level 0 (fabric QoS separation?)", A=dict(A, env=SL1), B=B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add("b8", "Asl1_Bcont1GB", dur(A), "A=256MB on service level 1 vs B 1 QP on service level 0", A=dict(A, env=SL1), B=B_cont(GB))
    add("b8", "Atc_Bqp4", dur(A), "A=256MB with traffic class 106 vs B 4 QPs (traffic class separation?)", A=dict(A, env=TC), B=B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add("b8", "A256MB_Bqp8", dur(A), "A=256MB vs B 1 flow with 8 QPs (reference)", A=A, B=B_cont(GB, env=QP8))
    add("b8", "Aqp8_Bqp8", dur(A), "A=256MB with 8 QPs vs B 8 QPs (QP parity at k = 8)", A=dict(A, env=QP8), B=B_cont(GB, env=QP8))
    add("b8", "Aqp2_Bqp8", dur(A), "A=256MB with 2 QPs vs B 8 QPs (partial parity: expect 2/10 of the wire)", A=dict(A, env={"NCCL_IB_QPS_PER_CONNECTION": "2"}), B=B_cont(GB, env=QP8))
    # ---- b9: two tenants inside one service-level class against a lane-multiplying third (victim period 0.3 s: own references)
    QP4 = {"NCCL_IB_QPS_PER_CONNECTION": "4"}; SL1 = {"NCCL_IB_SL": "1"}
    A = A_arr(256 * MB, 0.3, 30)
    add("b9", "A256MB_alone", dur(A), "A=256MB alone (period 0.3)", A=A)
    add("b9", "A256MB_paced_half", dur(A), f"A=256MB alone paced to 1/2 link = {half:.1f} GB/s", A=A_arr(256 * MB, 0.3, 30, pace=half))
    add("b9", "A256MB_paced_1of3", dur(A), f"A=256MB alone paced to 1/3 link = {link_gbps/3:.1f} GB/s (fair share among three tenants)", A=A_arr(256 * MB, 0.3, 30, pace=link_gbps / 3))
    add("b9", "A_A2", dur(A), "A=256MB vs A2 continuous 1GB, 1 QP each, same class (reference, N = 2)", A=A, A2=B_cont(GB))
    add("b9", "A_A2_Bqp4", dur(A), "A, A2 (1 QP each) and B with 4 QPs, all on SL 0: expect A at 1/6 of the wire", A=A, A2=B_cont(GB), B=B_cont(GB, env=QP4))
    add("b9", "Asl1_A2sl1_Bqp4", dur(A), "A and A2 (1 QP each) on SL 1, B with 4 QPs on SL 0: class half shared by two lanes, expect A at 1/4", A=dict(A, env=SL1), A2=B_cont(GB, env=SL1), B=B_cont(GB, env=QP4))
    add("b9", "Asl1_A2sl1qp4_Bqp4", dur(A), "A (1 QP) and A2 (4 QPs) on SL 1, B 4 QPs on SL 0: within-class lane multiplication, expect A at 1/10", A=dict(A, env=SL1), A2=B_cont(GB, env=dict(SL1, **QP4)), B=B_cont(GB, env=QP4))
    add("b9", "Aqp4_A2qp4_Bqp4", dur(A), "A, A2, B all with 4 QPs on SL 0 (equal lane budget): expect A at 1/3", A=dict(A, env=QP4), A2=B_cont(GB, env=QP4), B=B_cont(GB, env=QP4))
    add("b9", "Asl1_A2sl2_Bqp4", dur(A), "A on SL 1, A2 on SL 2, B 4 QPs on SL 0 (one class per tenant): expect A at 1/3 if SL 2 is its own VL", A=dict(A, env=SL1), A2=B_cont(GB, env={"NCCL_IB_SL": "2"}), B=B_cont(GB, env=QP4))
    # ---- b10: b9 repeated with the third tenant on its own GPU (needs --gres=gpu:4). In b9 A2 and B shared GPU 1 and the GPU
    # time-sliced their two processes (compute mode Default): each was capped at ~5.8 GB/s whatever its QP count or SL, which
    # compressed every three-tenant result towards 1/3 (DELLA_REPORT §3.8). Victim period 0.25 s: own references.
    A = A_arr(256 * MB, 0.25, 30); G2 = 2
    add("b10", "A256MB_alone", dur(A), "A=256MB alone (period 0.25)", A=A)
    add("b10", "A256MB_paced_half", dur(A), f"A=256MB alone paced to 1/2 link = {half:.1f} GB/s", A=A_arr(256 * MB, 0.25, 30, pace=half))
    add("b10", "A256MB_paced_1of3", dur(A), f"A=256MB alone paced to 1/3 link = {link_gbps/3:.1f} GB/s (fair share among three tenants)", A=A_arr(256 * MB, 0.25, 30, pace=link_gbps / 3))
    add("b10", "A_A2g2", dur(A), "A=256MB vs A2 continuous 1GB on GPU 2 (other socket), 1 QP each: N = 2 reference and A2's own demand", A=A, A2=B_cont(GB, gpu=G2))
    add("b10", "A_A2g2_B", dur(A), "A, A2 (GPU 2) and B (GPU 1), 1 QP each, one process per GPU: expect A at 1/3 of the wire", A=A, A2=B_cont(GB, gpu=G2), B=B_cont(GB))
    add("b10", "A_A2g1_B", dur(A), "A vs A2 and B both on GPU 1 (two processes time-sliced on one GPU), 1 QP each: the b9 layout, time-slicing check", A=A, A2=B_cont(GB), B=B_cont(GB))
    add("b10", "A_A2_Bqp4", dur(A), "A, A2 (GPU 2; 1 QP each) and B (GPU 1) with 4 QPs, all on SL 0: expect A at 1/6", A=A, A2=B_cont(GB, gpu=G2), B=B_cont(GB, env=QP4))
    add("b10", "Asl1_A2sl1_Bqp4", dur(A), "A and A2 (1 QP each) on SL 1, B 4 QPs on SL 0: class half shared by two lanes, expect A at 1/4", A=dict(A, env=SL1), A2=B_cont(GB, gpu=G2, env=SL1), B=B_cont(GB, env=QP4))
    add("b10", "Asl1_A2sl1qp4_Bqp4", dur(A), "A (1 QP) and A2 (4 QPs) on SL 1, B 4 QPs on SL 0: within-class lane multiplication, expect A at 1/10", A=dict(A, env=SL1), A2=B_cont(GB, gpu=G2, env=dict(SL1, **QP4)), B=B_cont(GB, env=QP4))
    add("b10", "Aqp4_A2qp4_Bqp4", dur(A), "A, A2, B all with 4 QPs on SL 0 (equal lane budget): expect A at 1/3", A=dict(A, env=QP4), A2=B_cont(GB, gpu=G2, env=QP4), B=B_cont(GB, env=QP4))
    add("b10", "Asl1_A2sl2_Bqp4", dur(A), "A on SL 1, A2 on SL 2, B 4 QPs on SL 0 (one class per tenant): expect A at 1/3 if SL 2 is its own VL", A=dict(A, env=SL1), A2=B_cont(GB, gpu=G2, env={"NCCL_IB_SL": "2"}), B=B_cont(GB, env=QP4))
    # ---- Phase II (2026-11-25) ----
    # b11 (RQ4): equal average offered load, different temporal behaviour, with 5 ms NIC sampling for the service-deficit
    # model L(s,t) = max(0, r (t-s) - B(s,t)).  Competitor B at 50 % of the wire on average: smooth paced; 50 ms / 250 ms /
    # 1 s on-off bursts at full rate; synchronised 2 GB batches every 0.33 s (= 50 % load); 4 GB batches every 0.66 s.
    # Victim A: 256 MB random arrivals (period 0.25 s, jitter 0.15 s, 44 arrivals), own references.
    SMP = {"_nic_sample_ms": 5}
    def add2(block, name, duration, label, env=None, **tenants):
        cfg = {"_duration_s": duration, "_label": label, "_env": env or BASE_ENV}; cfg.update(SMP); cfg.update(tenants); runs.append((block, f"{name}_r{rep}", cfg))
    A = A_arr(256 * MB, 0.25, 44, jitter=0.15)
    add2("b11", "A256MB_alone", dur(A), "[RQ4] A=256MB random arrivals alone", A=A)
    add2("b11", "A256MB_paced_half", dur(A), f"[RQ4] A alone paced to 1/2 link = {half:.1f} GB/s (measured fair share)", A=A_arr(256 * MB, 0.25, 44, jitter=0.15, pace=half))
    add2("b11", "A256MB_Bcont", dur(A), "[RQ4] A vs B continuous 1GB (100 % load, reference)", A=A, B=B_cont(GB))
    add2("b11", "A256MB_Bsmooth50", dur(A), f"[RQ4] A vs B continuous paced to 1/2 link ({half:.1f} GB/s, smooth 50 % load)", A=A, B=dict(B_cont(GB), pace_gbps=half))
    add2("b11", "A256MB_Bburst50ms", dur(A), "[RQ4] A vs B bursts 50 ms on / 50 ms off (50 % load)", A=A, B=B_burst(GB, 0.05, 0.05))
    add2("b11", "A256MB_Bburst250ms", dur(A), "[RQ4] A vs B bursts 250 ms on / 250 ms off (50 % load)", A=A, B=B_burst(GB, 0.25, 0.25))
    add2("b11", "A256MB_Bburst1s", dur(A), "[RQ4] A vs B bursts 1 s on / 1 s off (50 % load)", A=A, B=B_burst(GB, 1.0, 1.0))
    bper2 = 2 * GB / (half * 1e9); bper4 = 4 * GB / (half * 1e9)
    add2("b11", "A256MB_Bbatch2GB", dur(A), f"[RQ4] A vs B synchronised 2 GB batches every {bper2:.2f} s (50 % load)", A=A, B={"pattern": "arrivals", "bytes": 2 * GB, "period_s": round(bper2, 3), "n": int(dur(A) / bper2) + 1, "warm_s": 0.5, "seed": 3, "src_gpu": GB_, "dst_gpu": GB_})
    add2("b11", "A256MB_Bbatch4GB", dur(A), f"[RQ4] A vs B synchronised 4 GB batches every {bper4:.2f} s (50 % load)", A=A, B={"pattern": "arrivals", "bytes": 4 * GB, "period_s": round(bper4, 3), "n": int(dur(A) / bper4) + 1, "warm_s": 0.5, "seed": 3, "src_gpu": GB_, "dst_gpu": GB_})
    # b12 (RQ3, mechanism 2): aggregate pacing of a lane-multiplying competitor.  B with 4 QPs paced (in software, across all its
    # QPs) to 1/2 of the wire = its tenant entitlement: does the 1-QP victim get its share back?  Also B 4 QPs paced to 1/2 but
    # bursty (50 ms on/off at full rate, same average), and B 8 QPs paced to 1/2; victim paced too (static split, no borrowing).
    add2("b12", "A256MB_Bqp4", dur(A), "[RQ3] A vs B 4 QPs unpaced (lane multiplication reference)", A=A, B=B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add2("b12", "A256MB_Bqp4_paced_half", dur(A), f"[RQ3] A vs B 4 QPs paced to 1/2 link ({half:.1f} GB/s aggregate = tenant entitlement)", A=A, B=dict(B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}), pace_gbps=half))
    add2("b12", "A256MB_Bqp8_paced_half", dur(A), f"[RQ3] A vs B 8 QPs paced to 1/2 link ({half:.1f} GB/s aggregate)", A=A, B=dict(B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "8"}), pace_gbps=half))
    add2("b12", "A256MB_Bqp4_burst50ms", dur(A), "[RQ3] A vs B 4 QPs bursts 50 ms on / 50 ms off at full rate (50 % average, within a 1/2 entitlement on average)", A=A, B=B_burst(GB, 0.05, 0.05, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add2("b12", "A256MB_Bqp4_burst250ms", dur(A), "[RQ3] A vs B 4 QPs bursts 250 ms on / 250 ms off at full rate", A=A, B=B_burst(GB, 0.25, 0.25, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add2("b12", "Apaced_Bqp4_paced_half", dur(A), f"[RQ3] A paced to 1/2 vs B 4 QPs paced to 1/2 (static split, no borrowing)", A=A_arr(256 * MB, 0.25, 44, jitter=0.15, pace=half), B=dict(B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}), pace_gbps=half))
    add2("b12", "A256MB_Bqp4_paced_3of4", dur(A), f"[RQ3] A vs B 4 QPs paced to 3/4 link (over its entitlement, under the wire)", A=A, B=dict(B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}), pace_gbps=0.75 * link_gbps))
    # b11b: the 50 ms burst patterns re-done with 256 MB messages (a 1 GB message takes 87 ms, so the 50 ms on/off runs of b4/b4h/b11/b12
    # and the serving 'nicburst' condition were 93-99 % busy, not 50 %: found 2026-11-25 from the busy fraction of the neighbour's rows).
    add2("b11b", "A256MB_Bburst50ms_256MB", dur(A), "[RQ4] A vs B bursts 50 ms on / 50 ms off with 256 MB messages (true 50 % load)", A=A, B=B_burst(256 * MB, 0.05, 0.05))
    add2("b11b", "A256MB_Bqp4_burst50ms_256MB", dur(A), "[RQ3] A vs B 4 QPs bursts 50 ms on / 50 ms off with 256 MB messages", A=A, B=B_burst(256 * MB, 0.05, 0.05, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add2("b11b", "A256MB_Bburst20ms_64MB", dur(A), "[RQ4] A vs B bursts 20 ms on / 20 ms off with 64 MB messages", A=A, B=B_burst(64 * MB, 0.02, 0.02))
    add2("b11b", "A256MB_Bqp4_burst20ms_64MB", dur(A), "[RQ3] A vs B 4 QPs bursts 20 ms on / 20 ms off with 64 MB messages", A=A, B=B_burst(64 * MB, 0.02, 0.02, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add2("b11b", "A256MB_alone", dur(A), "[RQ4] A alone (reference for b11b)", A=A)
    add2("b11b", "A256MB_paced_half", dur(A), f"[RQ4] A alone paced to 1/2 link = {half:.1f} GB/s", A=A_arr(256 * MB, 0.25, 44, jitter=0.15, pace=half))
    # b13 (RQ7, three nodes): incast.  Victim A sends N0 -> N2; neighbour B sends N1 -> N2 (contention at the receiver N2 or in
    # the fabric, NOT at a shared sender NIC); control Bs: the same neighbour sending from N0 (shared sender NIC, as in b1-b12).
    # Needs --nodes=3; one process per GPU: A on GPU 0, B on GPU 0 of N1 (its own node) or GPU 1 of N0 (control).
    if os.environ.get("DNF_XNODE_NODES", "2") == "3":
        A3 = dict(A_arr(256 * MB, 0.25, 44, jitter=0.15), src_node=0, dst_node=2)
        def Bin(nbytes=GB, env=None, pace=None, pattern="continuous", **kw):
            d = {"pattern": pattern, "bytes": nbytes, "chunk": 0, "flows": 1, "src_gpu": 0, "dst_gpu": 1, "src_node": 1, "dst_node": 2}; d.update(kw)
            if env: d["env"] = env
            if pace: d["pace_gbps"] = pace
            return d
        QP4e = {"NCCL_IB_QPS_PER_CONNECTION": "4"}
        add2("b13", "A_alone", dur(A3), "[incast] A=256MB N0->N2 alone", A=A3)
        add2("b13", "A_paced_half", dur(A3), f"[incast] A alone paced to 1/2 link ({half:.1f} GB/s)", A=dict(A3, pace_gbps=half))
        add2("b13", "A_Bin", dur(A3), "[incast] A N0->N2 vs B continuous 1GB N1->N2 (receiver-side contention, 1 QP each)", A=A3, B=Bin())
        add2("b13", "A_Bin_qp4", dur(A3), "[incast] A vs B N1->N2 with 4 QPs", A=A3, B=Bin(env=QP4e))
        add2("b13", "A_Bin_qp4_paced_half", dur(A3), f"[incast] A vs B N1->N2 4 QPs paced to 1/2 link", A=A3, B=Bin(env=QP4e, pace=half))
        add2("b13", "A_Bin_burst50", dur(A3), "[incast] A vs B N1->N2 bursts 50 ms on/off", A=A3, B=Bin(pattern="burst", burst_s=0.05, idle_s=0.05))
        add2("b13", "A_Bin_burst250", dur(A3), "[incast] A vs B N1->N2 bursts 250 ms on/off", A=A3, B=Bin(pattern="burst", burst_s=0.25, idle_s=0.25))
        add2("b13", "A_Bin_small4MB", dur(A3), "[incast] A vs B N1->N2 continuous 4 MB transfers", A=A3, B=Bin(nbytes=4 * MB))
        add2("b13", "Asl1_Bin_qp4", dur(A3), "[incast] A on SL 1 vs B N1->N2 4 QPs on SL 0", A=dict(A3, env={"NCCL_IB_SL": "1"}), B=Bin(env=QP4e))
        add2("b13", "A_Bin_Bsend", dur(A3), "[incast+sender] A vs B N1->N2 AND B2 N0->N2 (GPU 1): receiver and sender contention, three flows into N2", A=A3, B=Bin(), B2=Bin(src_node=0, src_gpu=1, dst_gpu=2))
        add2("b13", "A_Bsend", dur(A3), "[control] A vs B N0->N2 from GPU 1 (shared sender NIC, two-node case re-measured on this trio)", A=A3, B=Bin(src_node=0, src_gpu=1))
        add2("b13", "A_Bsend_qp4", dur(A3), "[control] A vs B N0->N2 4 QPs (shared sender NIC)", A=A3, B=Bin(src_node=0, src_gpu=1, env=QP4e))
        add2("b13", "A_Bout", dur(A3), "[incast] A N0->N2 vs B N2->N1 (receiver's outgoing traffic: full duplex check)", A=A3, B=Bin(src_node=2, dst_node=1, src_gpu=1, dst_gpu=1))
        add2("b13", "A_Bin_qp8", dur(A3), "[incast] A vs B N1->N2 with 8 QPs", A=A3, B=Bin(env={"NCCL_IB_QPS_PER_CONNECTION": "8"}))
    # ---- Phase III (2026-11-25): burst-duration isolation boundary with the repaired (sender-driven) burst generator ----
    # Message size for a burst window: ~1/8 of the bytes the wire moves in one window, clamped to [4 MB, 64 MB] and rounded to a
    # power of two, so that a window of d ms is realized as >= ~8 messages and the last message cannot overrun it by much.
    def msg_for(burst_s):
        m = burst_s * link_gbps * 1e9 / 8.0; p2 = 4 * MB
        while p2 * 2 <= m and p2 < 64 * MB: p2 *= 2
        return int(p2)
    def Bb(burst_s, idle_s, qps=4, amp=0.0, msg=None):
        d = B_burst(msg or msg_for(burst_s), burst_s, idle_s)
        if qps != 1: d["env"] = {"NCCL_IB_QPS_PER_CONNECTION": str(qps)}
        if amp: d["burst_gbps"] = amp
        return d
    DUR_MS = [5, 10, 25, 50, 100, 250, 500, 1000]
    # b14v: generator validation, neighbour alone (no victim): is the realized on/off pattern the configured one?  (checked from the
    # per-message rows, the per-burst records and the 5 ms NIC samples by analysis/p3_burst.py before any victim result is read)
    for dm in (5, 10, 25, 100):
        add2("b14v", f"Bqp4_burst{dm}ms_alone", 8.0, f"[gen-validation] B alone, 4 QPs, {dm} ms on / {dm} ms off, {msg_for(dm/1e3)//MB} MB messages", B=Bb(dm / 1e3, dm / 1e3))
    add2("b14v", "Bqp4_burst250ms_amp75_alone", 8.0, f"[gen-validation] B alone, 4 QPs, 250 ms on / 125 ms off paced to 0.75 C inside the window (50 % average)", B=Bb(0.25, 0.125, amp=0.75 * link_gbps))
    # b14: the sweep.  Victim A = 256 MB random arrivals (as b11/b12, so their references apply as well); own references in-block.
    A = A_arr(256 * MB, 0.25, 44, jitter=0.15)
    add2("b14", "A256MB_alone", dur(A), "[B2] A=256MB random arrivals alone", A=A)
    add2("b14", "A256MB_paced_half", dur(A), f"[B2] A alone paced to 1/2 link = {half:.2f} GB/s (measured fair share)", A=A_arr(256 * MB, 0.25, 44, jitter=0.15, pace=half))
    add2("b14", "A256MB_Bqp4_cont", dur(A), "[B2] A vs B 4 QPs continuous (100 % load, control)", A=A, B=B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}))
    add2("b14", "A256MB_Bqp4_smooth50", dur(A), f"[B2] A vs B 4 QPs paced to 1/2 link ({half:.2f} GB/s, smooth 50 %, control)", A=A, B=dict(B_cont(GB, env={"NCCL_IB_QPS_PER_CONNECTION": "4"}), pace_gbps=half))
    for dm in DUR_MS:
        add2("b14", f"A256MB_Bqp4_burst{dm}ms", dur(A), f"[B2] A=256MB vs B 4 QPs bursts {dm} ms on / {dm} ms off (50 % average), {msg_for(dm/1e3)//MB} MB messages", A=A, B=Bb(dm / 1e3, dm / 1e3))
    # b14x: expansion around the transition — QP count, transfer size, amplitude vs duration
    for qps in (1, 8):
        for dm in (25, 100, 250, 1000):
            add2("b14x", f"A256MB_Bqp{qps}_burst{dm}ms", dur(A), f"[B2x] A=256MB vs B {qps} QP{'s' if qps > 1 else ''} bursts {dm} ms on/off (50 %)", A=A, B=Bb(dm / 1e3, dm / 1e3, qps=qps))
    A64 = A_arr(64 * MB, 0.25, 44, jitter=0.15); A1G = A_arr(GB, 0.5, 30, jitter=0.2)
    add2("b14x", "A64MB_alone", dur(A64), "[B2x] A=64MB alone", A=A64)
    add2("b14x", "A64MB_paced_half", dur(A64), f"[B2x] A=64MB alone paced to 1/2 link", A=A_arr(64 * MB, 0.25, 44, jitter=0.15, pace=half))
    add2("b14x", "A1GB_alone", dur(A1G), "[B2x] A=1GB alone", A=A1G)
    add2("b14x", "A1GB_paced_half", dur(A1G), f"[B2x] A=1GB alone paced to 1/2 link", A=A_arr(GB, 0.5, 30, jitter=0.2, pace=half))
    for dm in (25, 100, 250, 1000):
        add2("b14x", f"A64MB_Bqp4_burst{dm}ms", dur(A64), f"[B2x] A=64MB vs B 4 QPs bursts {dm} ms on/off (50 %)", A=A64, B=Bb(dm / 1e3, dm / 1e3))
        add2("b14x", f"A1GB_Bqp4_burst{dm}ms", dur(A1G), f"[B2x] A=1GB vs B 4 QPs bursts {dm} ms on/off (50 %)", A=A1G, B=Bb(dm / 1e3, dm / 1e3))
    add2("b14x", "A256MB_Bqp4_burst250ms_amp75", dur(A), f"[B2x] A vs B 4 QPs 250 ms on / 125 ms off at 0.75 C inside the window (50 % average: amplitude lowered, duration kept)", A=A, B=Bb(0.25, 0.125, amp=0.75 * link_gbps))
    add2("b14x", "A256MB_Bqp4_burst250ms_duty25", dur(A), "[B2x] A vs B 4 QPs 250 ms on / 750 ms off at full amplitude (25 % average: duty lowered, amplitude kept)", A=A, B=Bb(0.25, 0.75))
    add2("b14x", "A256MB_Bqp4_burst100ms_amp75", dur(A), f"[B2x] A vs B 4 QPs 100 ms on / 50 ms off at 0.75 C inside the window (50 % average)", A=A, B=Bb(0.10, 0.05, amp=0.75 * link_gbps))
    # b14d (2026-11-25 23:05): short windows with bounded pipelining depth 4, so that 5-50 ms windows are driven at line rate
    # (b14v showed one outstanding 4 MB message caps the in-burst rate at ~5.6 GB/s; the depth-1 points of b14 at 5-10 ms are therefore
    # low-amplitude as well as short).  Validation alone first, then the victim.
    def Bd(burst_s, idle_s, qps=4, depth=4):
        d = Bb(burst_s, idle_s, qps=qps); d["depth"] = depth; return d
    for dm in (5, 10, 25):
        add2("b14d", f"Bqp4_burst{dm}ms_d4_alone", 8.0, f"[gen-validation] B alone, 4 QPs, {dm} ms on/off, depth 4, {msg_for(dm/1e3)//MB} MB messages", B=Bd(dm / 1e3, dm / 1e3))
    for dm in (5, 10, 25, 50, 100):
        add2("b14d", f"A256MB_Bqp4_burst{dm}ms_d4", dur(A), f"[B2d] A=256MB vs B 4 QPs bursts {dm} ms on/off (50 %), depth 4", A=A, B=Bd(dm / 1e3, dm / 1e3))
    for dm in (5, 10, 25):
        add2("b14d", f"A64MB_Bqp4_burst{dm}ms_d4", dur(A64), f"[B2d] A=64MB vs B 4 QPs bursts {dm} ms on/off (50 %), depth 4", A=A64, B=Bd(dm / 1e3, dm / 1e3))
    for dm in (5, 25):
        add2("b14d", f"A256MB_Bqp8_burst{dm}ms_d4", dur(A), f"[B2d] A=256MB vs B 8 QPs bursts {dm} ms on/off (50 %), depth 4", A=A, B=Bd(dm / 1e3, dm / 1e3, qps=8))
    add2("b14d", "A256MB_alone", dur(A), "[B2d] A=256MB alone (reference)", A=A)
    add2("b14d", "A256MB_paced_half", dur(A), f"[B2d] A alone paced to 1/2 link", A=A_arr(256 * MB, 0.25, 44, jitter=0.15, pace=half))
    add2("b14d", "A64MB_alone", dur(A64), "[B2d] A=64MB alone", A=A64)
    add2("b14d", "A64MB_paced_half", dur(A64), f"[B2d] A=64MB alone paced to 1/2 link", A=A_arr(64 * MB, 0.25, 44, jitter=0.15, pace=half))
    # ---- Phase III H (2026-11-26): the mediator's burst allowance with a real token bucket (block b20, two nodes).  Neighbour B: 4 QPs,
    # intermittent demand (1 GB every 0.33 s = 50 % load, the b11 "batches" pattern), paced to C/2 with bucket capacity b in
    # {0 = unpaced, 32, 128, 256, 512, 1024, 2048 MB}; victim 256 MB random arrivals.  Prediction (§2 window law, window = b / (r_on - C/2)
    # with r_on = C x 4/5.3): b <= 128 MB (<= 35 ms) harmless, b >= 1 GB (>= 270 ms) the full per-lane loss for overlapping transfers.
    A = A_arr(256 * MB, 0.25, 44, jitter=0.15); bper = GB / (half * 1e9)
    def Bbatch(pace=None, burst_mb=0, qps=4):
        d = {"pattern": "arrivals", "bytes": GB, "period_s": round(bper, 3), "n": int(dur(A) / bper) + 1, "warm_s": 0.5, "seed": 3, "src_gpu": GB_, "dst_gpu": GB_, "env": {"NCCL_IB_QPS_PER_CONNECTION": str(qps)}}
        if pace: d["pace_gbps"] = pace; d["chunk"] = 32 * MB; d["burst_bytes"] = int(burst_mb * 1e6)
        return d
    add2("b20", "A256MB_alone", dur(A), "[H-allow] A alone", A=A)
    add2("b20", "A256MB_paced_half", dur(A), f"[H-allow] A alone paced to 1/2 link", A=A_arr(256 * MB, 0.25, 44, jitter=0.15, pace=half))
    add2("b20", "A256MB_Bbatch_qp4_unpaced", dur(A), "[H-allow] B 4 QPs, 1 GB every 0.33 s (50 % load), unpaced", A=A, B=Bbatch())
    for bm in (32, 128, 256, 512, 1024, 2048):
        add2("b20", f"A256MB_Bbatch_qp4_half_b{bm}", dur(A), f"[H-allow] B 4 QPs, 1 GB batches at 50 % load, paced to C/2 with a {bm} MB bucket", A=A, B=Bbatch(pace=half, burst_mb=bm))
    add2("b20", "A256MB_Bbatch_qp1_unpaced", dur(A), "[H-allow] B 1 QP, same batches, unpaced (lane-equal control)", A=A, B=Bbatch(qps=1))
    # b20b (2026-11-26, after b20): b20's period GB/(C/2) made B's offered load EQUAL to its pace, so the bucket never refilled (bistable:
    # <= 512 MB no bursting at all, >= 1 GB every batch at line rate).  Here B offers 1 GB every 2 x GB/(C/2) = 0.35 s (25 % of the wire,
    # 50 % of its pace): with a full bucket a batch goes at r_on = C x 4/5.3 for b/(r_on - C/2) s (window), the bucket refills between
    # batches.  Window law: window <= 21 ms (b <= 64 MB) harmless for the 256 MB victim (42 ms fair-share transfer); b >= 362 MB = the whole
    # batch at line rate (116 ms) -> the unpaced per-lane loss for overlapping transfers.
    bper2 = 2 * bper
    def Bbatch2(pace=None, burst_mb=0, qps=4):
        d = Bbatch(pace, burst_mb, qps); d["period_s"] = round(bper2, 3); d["n"] = int(dur(A) / bper2) + 1; return d
    add2("b20b", "A256MB_alone", dur(A), "[H-allow2] A alone", A=A)
    add2("b20b", "A256MB_paced_half", dur(A), f"[H-allow2] A alone paced to 1/2 link", A=A_arr(256 * MB, 0.25, 44, jitter=0.15, pace=half))
    add2("b20b", "A256MB_Bbatch_qp4_unpaced", dur(A), "[H-allow2] B 4 QPs, 1 GB every 0.35 s (25 % of the wire), unpaced", A=A, B=Bbatch2())
    for bm in (32, 64, 128, 256, 512, 1024):
        add2("b20b", f"A256MB_Bbatch_qp4_half_b{bm}", dur(A), f"[H-allow2] B 4 QPs, 1 GB every 0.35 s, paced to C/2 with a {bm} MB bucket", A=A, B=Bbatch2(pace=half, burst_mb=bm))
    add2("b20b", "A256MB_Bbatch_qp1_unpaced", dur(A), "[H-allow2] B 1 QP, same batches, unpaced (lane-equal control)", A=A, B=Bbatch2(qps=1))
    # ---- Phase III F (2026-11-26): multiple shared bottlenecks, three nodes (needs DNF_XNODE_NODES=3).  Victim A: N0 GPU 0 -> N2 GPU 0.
    # Shared SENDER = a neighbour on N0 GPU 1 -> N2 (A's egress HCA and N2's ingress); shared RECEIVER = a neighbour on N1 -> N2 (N2's ingress
    # only).  Entitlement model under test: path-level weighted max-min (equal weights: A, B1, B2 each entitled to 1/3 of any link all three
    # share) vs per-link composition (A at 1/2 of N0's egress, then that flow at 1/2 of N2's ingress per source node = 1/4).
    if os.environ.get("DNF_XNODE_NODES", "2") == "3":
        A3 = dict(A_arr(256 * MB, 0.25, 44, jitter=0.15), src_node=0, dst_node=2)
        def Bn(src_node, nbytes=GB, env=None, pace=None, pattern="continuous", src_gpu=None, dst_gpu=None, **kw):
            d = {"pattern": pattern, "bytes": nbytes, "chunk": 0, "flows": 1, "src_gpu": (1 if src_node == 0 else 0) if src_gpu is None else src_gpu, "dst_gpu": (2 if src_node == 0 else 1) if dst_gpu is None else dst_gpu, "src_node": src_node, "dst_node": 2}; d.update(kw)
            if env: d["env"] = env
            if pace: d["pace_gbps"] = pace
            return d
        QP4e = {"NCCL_IB_QPS_PER_CONNECTION": "4"}; third = link_gbps / 3.0; quarter = link_gbps / 4.0
        add2("b15", "A_alone", dur(A3), "[F] A=256MB N0->N2 alone", A=A3)
        add2("b15", "A_paced_half", dur(A3), f"[F] A alone paced to 1/2 link ({half:.2f} GB/s)", A=dict(A3, pace_gbps=half))
        add2("b15", "A_paced_third", dur(A3), f"[F] A alone paced to 1/3 link ({third:.2f} GB/s: equal-weight entitlement among three flows)", A=dict(A3, pace_gbps=third))
        add2("b15", "A_paced_quarter", dur(A3), f"[F] A alone paced to 1/4 link ({quarter:.2f} GB/s: per-link composition 1/2 x 1/2)", A=dict(A3, pace_gbps=quarter))
        add2("b15", "A_Bsend", dur(A3), "[F] shared sender only: B2 N0 GPU1 -> N2, 1 QP", A=A3, B2=Bn(0))
        add2("b15", "A_Bin", dur(A3), "[F] shared receiver only: B1 N1 -> N2, 1 QP", A=A3, B1=Bn(1))
        add2("b15", "A_Bin_Bsend", dur(A3), "[F] shared sender AND receiver: B2 N0->N2 and B1 N1->N2, 1 QP each (Phase II: A at 1/4)", A=A3, B1=Bn(1), B2=Bn(0))
        add2("b15", "A_Bin_Bsend_qp4send", dur(A3), "[F] both; B2 (shared sender) with 4 QPs: per-link composition predicts 1/5 x 1/2 = 1/10", A=A3, B1=Bn(1), B2=Bn(0, env=QP4e))
        add2("b15", "A_Bin_Bsend_qp4in", dur(A3), "[F] both; B1 (shared receiver) with 4 QPs: receiver per source node predicts 1/4 unchanged", A=A3, B1=Bn(1, env=QP4e), B2=Bn(0))
        add2("b15", "A_Bsend_paced_third", dur(A3), f"[F] shared sender only, B2 paced to 1/3 ({third:.2f}): unequal entitlement 2:1, A should keep 2/3 (max-min)", A=A3, B2=Bn(0, pace=third))
        add2("b15", "A_Bin_paced_third", dur(A3), f"[F] shared receiver only, B1 paced to 1/3: is the receiver-side arbiter max-min (A gets 2/3)?", A=A3, B1=Bn(1, pace=third))
        add2("b15", "A_Bin_Bsend_paced_quarter", dur(A3), f"[F] both, B1 and B2 each paced to 1/4 ({quarter:.2f}): path max-min predicts A at 3/4 of the egress then min(3/4, 1 - 1/4) = 3/4", A=A3, B1=Bn(1, pace=quarter), B2=Bn(0, pace=quarter))
        add2("b15", "A_Bin_Bsend_sendpaced_half", dur(A3), f"[F] both, B2 paced to 1/2 (sender-side pacing only): does sender pacing suffice when the receiver is also shared?", A=A3, B1=Bn(1), B2=Bn(0, pace=half))
        add2("b15", "A_Bin_burst250_d4", dur(A3), "[F] shared receiver, B1 250 ms on/off at line rate (depth 4)", A=A3, B1=Bn(1, nbytes=64 * MB, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4))
        add2("b15", "A_Bsend_burst250_d4", dur(A3), "[F] shared sender, B2 250 ms on/off (depth 4)", A=A3, B2=Bn(0, nbytes=64 * MB, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4))
        add2("b15", "A_Bsend_qp4_burst250_d4", dur(A3), "[F] shared sender, B2 4 QPs 250 ms on/off (depth 4): the two-node boundary case re-measured on this trio", A=A3, B2=Bn(0, nbytes=64 * MB, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4, env=QP4e))
        add2("b15", "A_Bin_Bsend_burst250_in", dur(A3), "[F] both; B1 (receiver side) bursts 250 ms, B2 continuous: does receiver-side burstiness add to the sender-side share?", A=A3, B1=Bn(1, nbytes=64 * MB, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4), B2=Bn(0))
    # ---- Phase III H (2026-11-26): path-share-aware pacing on three nodes (block b17).  Entitlement = equal-weight path max-min: A, B1, B2
    # each 1/3 of N2's ingress.  Predictions (per-link composition, PHASE3_REPORT §11): unpaced 1/4; B2 paced to its two-node share 1/2 -> A 1/4;
    # B2 alone paced to 1/3 -> A 1/6 (N0 still saturates its egress and loses half the ingress); B1 alone paced to 1/3 -> A 1/3; both paced to 1/3
    # (path-share pacing) -> A 1/3, also against a 4-QP B2.  Two repetitions (--reps 2).
    if os.environ.get("DNF_XNODE_NODES", "2") == "3":
        A3 = dict(A_arr(256 * MB, 0.25, 44, jitter=0.15), src_node=0, dst_node=2)
        def Bn(src_node, nbytes=GB, env=None, pace=None, pattern="continuous", src_gpu=None, dst_gpu=None, **kw):
            d = {"pattern": pattern, "bytes": nbytes, "chunk": 0, "flows": 1, "src_gpu": (1 if src_node == 0 else 0) if src_gpu is None else src_gpu, "dst_gpu": (2 if src_node == 0 else 1) if dst_gpu is None else dst_gpu, "src_node": src_node, "dst_node": 2}; d.update(kw)
            if env: d["env"] = env
            if pace: d["pace_gbps"] = pace; d["chunk"] = 32 * MB
            return d
        QP4e = {"NCCL_IB_QPS_PER_CONNECTION": "4"}; third = link_gbps / 3.0
        add2("b17", "A_alone", dur(A3), "[H-path] A alone", A=A3)
        add2("b17", "A_paced_third", dur(A3), f"[H-path] A alone paced to 1/3 ({third:.2f} GB/s): the path-level entitlement", A=dict(A3, pace_gbps=third))
        add2("b17", "A_paced_quarter", dur(A3), f"[H-path] A alone paced to 1/4", A=dict(A3, pace_gbps=link_gbps / 4))
        add2("b17", "A_Bin_Bsend", dur(A3), "[H-path] unpaced: B1 N1->N2, B2 N0->N2 (predicted 1/4)", A=A3, B1=Bn(1), B2=Bn(0))
        add2("b17", "A_Bin_Bsend_send_half", dur(A3), f"[H-path] sender-side pacing to the two-node entitlement: B2 -> 1/2 (predicted 1/4)", A=A3, B1=Bn(1), B2=Bn(0, pace=half))
        add2("b17", "A_Bin_Bsend_send_third", dur(A3), f"[H-path] B2 alone paced to its path share 1/3 (predicted 1/6: the sender node still saturates)", A=A3, B1=Bn(1), B2=Bn(0, pace=third))
        add2("b17", "A_Bin_Bsend_in_third", dur(A3), f"[H-path] B1 alone paced to 1/3 (predicted 1/3)", A=A3, B1=Bn(1, pace=third), B2=Bn(0))
        add2("b17", "A_Bin_Bsend_path_third", dur(A3), f"[H-path] path-share pacing: B1 -> 1/3 and B2 -> 1/3 (predicted 1/3)", A=A3, B1=Bn(1, pace=third), B2=Bn(0, pace=third))
        add2("b17", "A_Bin_Bsend_qp4send_path_third", dur(A3), f"[H-path] path-share pacing with a 4-QP B2 (predicted 1/3: pacing neutralises the lanes)", A=A3, B1=Bn(1, pace=third), B2=Bn(0, pace=third, env=QP4e))
        add2("b17", "A_Bin_Bsend_qp4send", dur(A3), "[H-path] unpaced with a 4-QP B2 (predicted 1/10)", A=A3, B1=Bn(1), B2=Bn(0, env=QP4e))
        add2("b17", "A_Bin_Bsend_qp4send_send_half", dur(A3), f"[H-path] 4-QP B2 paced to 1/2 only (predicted 1/4)", A=A3, B1=Bn(1), B2=Bn(0, pace=half, env=QP4e))
        add2("b17", "A_Bin_Bsend_in_third_burst", dur(A3), f"[H-path] B1 paced to 1/3, B2 bursting 250 ms at line rate (window law inside the node's allotment)", A=A3, B1=Bn(1, pace=third), B2=Bn(0, nbytes=64 * MB, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4))
        add2("b17", "Apaced_third_Bin_Bsend_path_third", dur(A3), f"[H-path] static partition: A, B1, B2 all paced to 1/3", A=dict(A3, pace_gbps=third), B1=Bn(1, pace=third), B2=Bn(0, pace=third))
    # ---- b19 (three nodes): receiver-driven credit allocation (credit_controller.py on N2 writes per-flow rates every 100 ms; the paced
    # neighbours re-read them) vs static path-share pacing, with continuous and bursty neighbours; work conservation = B2's throughput when B1 is off
    if os.environ.get("DNF_XNODE_NODES", "2") == "3":
        A3 = dict(A_arr(256 * MB, 0.25, 44, jitter=0.15), src_node=0, dst_node=2)
        def Bd(src_node, pattern="continuous", env=None, static=None, paced=True, **kw):
            d = {"pattern": pattern, "bytes": GB if pattern == "continuous" else 64 * MB, "chunk": 32 * MB if paced else 0, "flows": 1, "src_gpu": 1 if src_node == 0 else 0, "dst_gpu": 2 if src_node == 0 else 1, "src_node": src_node, "dst_node": 2}; d.update(kw)
            if env: d["env"] = env
            if not paced: d["pace_gbps"] = 0.0
            elif static: d["pace_gbps"] = static
            else: d["pace_gbps"] = link_gbps / 3.0; d["pace_file"] = "auto"
            return d
        third = link_gbps / 3.0; QP4e = {"NCCL_IB_QPS_PER_CONNECTION": "4"}; W19 = {"_wire_gbps": link_gbps}
        def add3(name, label, **t): cfg = {"_duration_s": dur(A3), "_label": label, "_env": BASE_ENV, "_nic_sample_ms": 5, "_wire_gbps": link_gbps}; cfg.update(t); runs.append(("b19", f"{name}_r{rep}", cfg))
        add3("A_alone", "[H-credit] A alone", A=A3)
        add3("A_paced_third", f"[H-credit] A paced to 1/3", A=dict(A3, pace_gbps=third))
        add3("A_Bin_Bsend_static", "[H-credit] static path-share pacing: B1, B2 -> 1/3", A=A3, B1=Bd(1, static=third), B2=Bd(0, static=third))
        add3("A_Bin_Bsend_credit", "[H-credit] receiver-driven credits (controller on N2, 100 ms loop): B1, B2 paced by the controller", A=A3, B1=Bd(1), B2=Bd(0))
        add3("A_Bin_Bsend_qp4send_credit", "[H-credit] credits with a 4-QP B2", A=A3, B1=Bd(1), B2=Bd(0, env=QP4e))
        add3("A_Binburst_Bsend_static", "[H-credit] B1 bursting 250 ms (depth 4, unpaced), B2 static 1/3: B2 cannot use B1's off windows", A=A3, B1=Bd(1, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4, paced=False), B2=Bd(0, static=third))
        add3("A_Binburst_Bsend_credit", "[H-credit] B1 bursting 250 ms (unpaced), B2 paced by credits: work conservation (B2 should take 1/2 when B1 is off)", A=A3, B1=Bd(1, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4, paced=False), B2=Bd(0))
        add3("A_Bin_Bsend_unpaced", "[H-credit] unpaced reference (1/4)", A=A3, B1=Bd(1, paced=False), B2=Bd(0, paced=False))
        # b19b (2026-11-26, after b19): b19's controller never knew the unpaced bursty B1 (no demand file) and allocated over the receiver link
        # only, which cannot protect A (A's loss is the per-source split on N0's half).  Here B1 registers its presence (demand_file, not paced),
        # the controller runs in "composed" mode (per source node; B2 = N0's share minus A's path entitlement), and the static protective
        # alternative (B2 -> 1/6 always) is the comparison.  Predictions: static 1/3: A p95 0.25, B2 4.1 GB/s; static 1/6: A p95 0.33, B2 2.0;
        # composed controller: B2 1/6 while B1 bursts, 1/2 while it is off -> B2 ~4.1 with A's p95 toward 0.33 (limited by the 100 ms
        # detection lag against 250 ms bursts: transfers starting in the first ~100 ms of a burst still see B2 at 1/2).
        def add3b(name, label, **t): cfg = {"_duration_s": dur(A3), "_label": label, "_env": BASE_ENV, "_nic_sample_ms": 5, "_wire_gbps": link_gbps, "_controller": "composed"}; cfg.update(t); runs.append(("b19b", f"{name}_r{rep}", cfg))
        Bburst_reg = dict(Bd(1, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4, paced=False), demand_file="auto")
        add3b("A_alone", "[H-credit2] A alone", A=A3)
        add3b("A_paced_third", "[H-credit2] A paced to 1/3", A=dict(A3, pace_gbps=third))
        add3b("A_Binburst_Bsend_static", "[H-credit2] B1 bursting 250 ms (unpaced), B2 static 1/3", A=A3, B1=Bd(1, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4, paced=False), B2=Bd(0, static=third))
        add3b("A_Binburst_Bsend_static_sixth", "[H-credit2] B1 bursting, B2 static 1/6 (protects A at the cost of B2)", A=A3, B1=Bd(1, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4, paced=False), B2=Bd(0, static=link_gbps / 6.0))
        add3b("A_Binburst_Bsend_credit2", "[H-credit2] B1 bursting (registered, unpaced), B2 by the composed controller: 1/6 in bursts, 1/2 off", A=A3, B1=Bburst_reg, B2=Bd(0))
        add3b("A_Bin_Bsend_credit2", "[H-credit2] continuous B1, B2 both by the composed controller (B1 1/2, B2 1/6: A at 1/3)", A=A3, B1=Bd(1), B2=Bd(0))
        # b19c (after b19b): the 100 ms loop detected B1's 250 ms bursts in only ~24 % of the ticks and cut B2 half a burst late -> A unprotected
        # (p95 0.25) AND B2 below static.  Loop periods 10 and 25 ms: can a software controller act within a fraction of the burst?  Prediction:
        # 10 ms -> A p95 toward 0.32 (static-1/6 level) with B2 ~3.5-4 GB/s; 25 ms partial.  Also the paced sender re-reads its pace every 100 ms
        # (`current_pace`), so the sender's reaction is bounded below by that unless shortened: _pace_reread_ms sets it.
        for per in (10, 25):
            def add3c(name, label, _p=per, **t): cfg = {"_duration_s": dur(A3), "_label": label, "_env": BASE_ENV, "_nic_sample_ms": 5, "_wire_gbps": link_gbps, "_controller": "composed", "_controller_period_ms": _p, "_pace_reread_ms": _p}; cfg.update(t); runs.append(("b19c", f"{name}_r{rep}", cfg))
            add3c(f"A_Binburst_Bsend_credit_p{per}", f"[H-credit3] composed controller at a {per} ms loop (sender re-reads every {per} ms), B1 bursting registered", A=A3, B1=Bburst_reg, B2=Bd(0))
        def add3c0(name, label, **t): cfg = {"_duration_s": dur(A3), "_label": label, "_env": BASE_ENV, "_nic_sample_ms": 5, "_wire_gbps": link_gbps}; cfg.update(t); runs.append(("b19c", f"{name}_r{rep}", cfg))
        add3c0("A_paced_third", "[H-credit3] A paced to 1/3", A=dict(A3, pace_gbps=third))
        add3c0("A_Binburst_Bsend_static", "[H-credit3] B1 bursting, B2 static 1/3", A=A3, B1=Bd(1, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4, paced=False), B2=Bd(0, static=third))
        add3c0("A_Binburst_Bsend_static_sixth", "[H-credit3] B1 bursting, B2 static 1/6", A=A3, B1=Bd(1, pattern="burst", burst_s=0.25, idle_s=0.25, depth=4, paced=False), B2=Bd(0, static=link_gbps / 6.0))
    # ---- b18 (four nodes): three sources into N2 and a second flow from A's node to a third destination
    if os.environ.get("DNF_XNODE_NODES", "2") == "4":
        A4 = dict(A_arr(256 * MB, 0.25, 44, jitter=0.15), src_node=0, dst_node=2)
        def Bm(src_node, dst_node, src_gpu, dst_gpu, nbytes=GB, env=None, pace=None):
            d = {"pattern": "continuous", "bytes": nbytes, "chunk": 0, "flows": 1, "src_gpu": src_gpu, "dst_gpu": dst_gpu, "src_node": src_node, "dst_node": dst_node}
            if env: d["env"] = env
            if pace: d["pace_gbps"] = pace; d["chunk"] = 32 * MB
            return d
        q = link_gbps / 4.0
        add2("b18", "A_alone", dur(A4), "[H-path4] A N0->N2 alone", A=A4)
        add2("b18", "A_paced_quarter", dur(A4), f"[H-path4] A paced to 1/4 (four flows into N2: path entitlement)", A=dict(A4, pace_gbps=q))
        add2("b18", "A_paced_third", dur(A4), f"[H-path4] A paced to 1/3", A=dict(A4, pace_gbps=link_gbps / 3))
        add2("b18", "A_3in", dur(A4), "[H-path4] three sources into N2: B1 N1->N2, B3 N3->N2, B2 N0 GPU1->N2 (per-link: N0 gets 1/3 of the ingress, A half of it = 1/6)", A=A4, B1=Bm(1, 2, 0, 1), B3=Bm(3, 2, 0, 2), B2=Bm(0, 2, 1, 2))
        add2("b18", "A_3in_path_quarter", dur(A4), f"[H-path4] path-share pacing: B1, B2, B3 each -> 1/4 (predicted A = 1/4)", A=A4, B1=Bm(1, 2, 0, 1, pace=q), B3=Bm(3, 2, 0, 2, pace=q), B2=Bm(0, 2, 1, 2, pace=q))
        add2("b18", "A_2in_only", dur(A4), "[H-path4] B1 and B3 from other nodes only (per source node: A 1/3)", A=A4, B1=Bm(1, 2, 0, 1), B3=Bm(3, 2, 0, 2))
        add2("b18", "A_Bsend_other_dst", dur(A4), "[H-path4] B2 from A's node to ANOTHER destination N3 (egress shared per QP, ingress not: predicted 1/2)", A=A4, B2=Bm(0, 3, 1, 1))
        # b18b (2026-11-26, after b18): in A_3in the neighbours split as B1 1/2, B2 1/4, B3 1/4 while A was idle -- B2 and B3 both land on
        # N2's GPU 2, B1 alone on GPU 1: consistent with the receiver sharing per DESTINATION GPU (or receiving process), not per source
        # node (b15 could not separate the two: its three flows had distinct destination GPUs AND N0 carried two of them).  Discriminators:
        #   A_3in_B2toGPU1 : B2 (N0) -> GPU 1 with B1, B3 alone on GPU 2 (three GPUs). per-dst-GPU: B1+B2 1/2, B3 1/2; per-source: 1/3 each.
        #   A_2in_samegpu  : B1 (N1) and B3 (N3) both -> GPU 1, no B2.     per-dst-GPU: A 1/2, B1 = B3 = 1/4; per-source: all 1/3.
        #   A_Bin_sameasA  : B1 (N1) -> GPU 0 = A's destination GPU.       per-dst-GPU: A 1/4 (shares its GPU's half); per-source: 1/2.
        #   A_3in repeated.
        add2("b18b", "A_alone", dur(A4), "[H-path4b] A N0->N2 alone", A=A4)
        add2("b18b", "A_paced_half", dur(A4), "[H-path4b] A paced to 1/2", A=dict(A4, pace_gbps=link_gbps / 2))
        add2("b18b", "A_paced_third", dur(A4), "[H-path4b] A paced to 1/3", A=dict(A4, pace_gbps=link_gbps / 3))
        add2("b18b", "A_paced_quarter", dur(A4), "[H-path4b] A paced to 1/4", A=dict(A4, pace_gbps=q))
        add2("b18b", "A_3in", dur(A4), "[H-path4b] three sources into N2 (repeat of b18 A_3in)", A=A4, B1=Bm(1, 2, 0, 1), B3=Bm(3, 2, 0, 2), B2=Bm(0, 2, 1, 2))
        add2("b18b", "A_3in_B2toGPU1", dur(A4), "[H-path4b] three sources, B2 (N0) -> GPU 1 with B1, B3 alone on GPU 2 (per-dst-GPU: B1+B2 1/2, B3 1/2; per-source: 1/3 each)", A=A4, B1=Bm(1, 2, 0, 1), B3=Bm(3, 2, 0, 2), B2=Bm(0, 2, 1, 1))
        add2("b18b", "A_2in_samegpu", dur(A4), "[H-path4b] B1 N1 and B3 N3 both into N2 GPU 1", A=A4, B1=Bm(1, 2, 0, 1), B3=Bm(3, 2, 0, 1))
        add2("b18b", "A_Bin_sameasA", dur(A4), "[H-path4b] B1 N1 -> N2 GPU 0 (A's destination GPU)", A=A4, B1=Bm(1, 2, 0, 0))
        add2("b18", "A_Bsend_other_dst_Bin", dur(A4), "[H-path4] B2 N0->N3 and B1 N1->N2 (predicted 1/2 x 1/2 = 1/4? no: B2 does not enter N2; A 1/2 at egress, then vs B1 at ingress per source: 1/2 -> 1/2)", A=A4, B2=Bm(0, 3, 1, 1), B1=Bm(1, 2, 0, 1))
    return runs

def nic_delta(meta_a, meta_b):
    out = {}
    for role, m in (("A", meta_a), ("B", meta_b)):
        if not m: continue
        for dev, c in m.get("nic_counters_after", {}).items():
            b = m.get("nic_counters_before", {}).get(dev, {})
            out[f"{role}:{dev}:xmit_MB"] = round((c.get("port_xmit_data", 0) - b.get("port_xmit_data", 0)) * 4 / 1e6, 1)   # port_*_data counts 4-byte words (octets/4)
            out[f"{role}:{dev}:rcv_MB"] = round((c.get("port_rcv_data", 0) - b.get("port_rcv_data", 0)) * 4 / 1e6, 1)
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reps", type=int, default=1); ap.add_argument("--only", default=None)
    ap.add_argument("--link_gbps", type=float, default=float(os.environ.get("DNF_XNODE_LINK_GBPS", "0")), help="uncontended cross-node GB/s for the paced baselines; 0 = calibrate in-job with a 10 s continuous 1 GB run on the victim's GPU")
    ap.add_argument("--lead_s", type=float, default=20.0, help="seconds between srun launch and the common t0 (process start + NCCL init)")
    args = ap.parse_args()
    paths.results_root(write=True)
    link_host = None
    if args.link_gbps <= 0:
        import pandas as pd
        rates = {}
        for tag, env in (("gdr", BASE_ENV), ("host", HOST_ENV)):
            cdir = f"{ROOT}/raw_results/xnode_calib"; os.makedirs(cdir, exist_ok=True); cout = f"{cdir}/calib_1GB_cont_{tag}_job{os.environ.get('SLURM_JOB_ID', 'nojob')}"
            if not os.path.exists(cout + "_meta.A.json"):
                cfg = {"_duration_s": 10, "_label": f"calibration ({tag}): A continuous 1GB alone", "_env": env, "A": dict(B_cont(GB), src_gpu=GA, dst_gpu=GA)}
                json.dump(cfg, open(cout + "_cfg.json", "w"), indent=1)
                NN = os.environ.get("DNF_XNODE_NODES", "2")
                subprocess.run(["srun", f"--nodes={NN}", f"--ntasks={NN}", "--ntasks-per-node=1", "--export=ALL", "--kill-on-bad-exit=1", PY, XT, "--config", cout + "_cfg.json", "--out", cout, "--t0", str(time.time() + args.lead_s)], timeout=300)
            if not os.path.exists(cout + "_meta.A.json") and os.path.exists(cout + "_meta.N0.json"):
                import shutil; shutil.copy(cout + "_meta.N0.json", cout + "_meta.A.json")   # three-node mode names roles N0..N2
            d = pd.read_csv(cout + "_A.csv"); d = d[d["i"] > 0]
            rates[tag] = float(d["bytes"].sum() / (d["t_done"].max() - d["t_issue"].min()) / 1e9)
            print(f"calibrated uncontended link rate [{tag}]: {rates[tag]:.2f} GB/s over {len(d)} transfers (transports {json.load(open(cout + '_meta.A.json')).get('nccl_transports_seen')})", flush=True)
        args.link_gbps = rates["gdr"]; link_host = rates["host"]
    runs = []
    for rep in range(args.reps): runs += build(rep, args.link_gbps, link_host)
    if args.only: runs = [r for r in runs if r[0] in args.only.split(",")]
    man_path = f"{ROOT}/processed_results/xnode_manifest.csv"; new_man = not os.path.exists(man_path)
    print(f"{len(runs)} runs planned (link_gbps={args.link_gbps}, A gpu {GA}, B gpu {GB_})", flush=True)
    for idx, (block, name, cfg) in enumerate(runs):
        outdir = f"{ROOT}/raw_results/xnode_{block}"; os.makedirs(outdir, exist_ok=True); out = f"{outdir}/{name}"
        if os.path.exists(out + "_meta.A.json"): continue
        cfg_path = out + "_cfg.json"; json.dump(cfg, open(cfg_path, "w"), indent=1)
        t0 = time.time() + args.lead_s; w0 = time.time()
        print(f"[{idx+1}/{len(runs)}] {time.strftime('%H:%M:%S')} {block}/{name}: {cfg['_label']}", flush=True)
        NN = os.environ.get("DNF_XNODE_NODES", "2")
        cmd = ["srun", f"--nodes={NN}", f"--ntasks={NN}", "--ntasks-per-node=1", "--export=ALL", "--kill-on-bad-exit=1", PY, XT, "--config", cfg_path, "--out", out, "--t0", str(t0)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=cfg["_duration_s"] + args.lead_s + 240)
        except subprocess.TimeoutExpired as e:   # job 18320545: a hung run (b6 Breverse) must not end the sweep
            print(f"  TIMEOUT: {block}/{name} after {cfg['_duration_s'] + args.lead_s + 240:.0f} s; partial outputs kept, stray processes killed, continuing", flush=True)
            subprocess.run(["scancel", "--signal=KILL", f"{os.environ.get('SLURM_JOB_ID', '')}.+"], capture_output=True) if os.environ.get("SLURM_JOB_ID") else None
            for node in os.popen("scontrol show hostnames $SLURM_JOB_NODELIST").read().split():
                subprocess.run(["srun", "--overlap", "-N1", "-n1", "-w", node, "pkill", "-u", os.environ.get("USER", ""), "-f", "xnode_tenants.py"], capture_output=True)
            open(out + "_TIMEOUT.txt", "w").write(f"{e}\n"); continue
        w1 = time.time()
        if not os.path.exists(out + "_meta.A.json") and os.path.exists(out + "_meta.N0.json"):
            import shutil; shutil.copy(out + "_meta.N0.json", out + "_meta.A.json")   # three-node runs: node 0's record doubles as the 'A' record for the resumable skip and the analysis
        ma = json.load(open(out + "_meta.A.json")) if os.path.exists(out + "_meta.A.json") else None
        mb = json.load(open(out + "_meta.B.json")) if os.path.exists(out + "_meta.B.json") else (json.load(open(out + "_meta.N2.json")) if os.path.exists(out + "_meta.N2.json") else None)
        if r.returncode != 0 or ma is None or mb is None:
            print("   FAILED rc=", r.returncode, (r.stderr or "")[-1500:], flush=True); open(out + "_FAILED.log", "w").write(r.stdout + "\n" + r.stderr)
        else:
            print("   ", (r.stdout.strip().splitlines() or [""])[-1][-220:], f"({w1-w0:.0f}s) transports={ma.get('nccl_transports_seen')} nic={nic_delta(ma, mb)}", flush=True)
        with open(man_path, "a", newline="") as f:
            w = csv.writer(f)
            if new_man: w.writerow(["idx", "block", "name", "label", "wall_start", "wall_end", "elapsed_s", "rc", "transports", "nic_delta"]); new_man = False
            w.writerow([idx, block, name, cfg["_label"], w0, w1, round(w1 - w0, 1), r.returncode, ";".join((ma or {}).get("nccl_transports_seen", [])), json.dumps(nic_delta(ma, mb))])
    print("XNODE SWEEP DONE", time.strftime("%H:%M:%S"), flush=True)

if __name__ == "__main__":
    main()
