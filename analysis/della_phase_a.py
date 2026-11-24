"""della_phase_a.py — summarise the Phase A validation job (slurm/a_validate.sbatch): host/GPU RDMA with UCX, NCCL
cross-node transport and bandwidth, same-node smoke test and RQ1 baseline.  Writes processed_results/phase_a_summary.md
and phase_a_ucx.csv / phase_a_nccl.csv.  Pure parsing; no GPU."""
import os, re, json, glob, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import RAW, PROC, summ
out = []
# ---- UCX
ucx_rows = []
for f in glob.glob(f"{RAW}/a3_ucx/ucx_*.csv"):
    d = pd.read_csv(f); ucx_rows.append(d)
if ucx_rows:
    U = pd.concat(ucx_rows, ignore_index=True)
    # ucx_perftest 'Final:' columns: iters, typical lat, avg lat, overall lat, avg bw MB/s, overall bw, avg mr, overall mr
    def parse_raw(s):
        try:
            f = [x for x in re.sub(r"[;,]", " ", str(s)).replace("Final:", "").split() if re.match(r"^[0-9.]+$", x)]
            return pd.Series({"lat_avg_us_p": float(f[2]) if len(f) > 2 else np.nan, "bw_avg_MBps_p": float(f[4]) if len(f) > 4 else np.nan})
        except Exception: return pd.Series({"lat_avg_us_p": np.nan, "bw_avg_MBps_p": np.nan})
    U = pd.concat([U, U["raw"].apply(parse_raw)], axis=1)
    U["bw_GBps"] = U["bw_avg_MBps_p"] / 1e3 * 1.048576 if U["bw_avg_MBps_p"].notna().any() else np.nan   # ucx reports MiB/s? recorded both; see raw
    U.to_csv(f"{PROC}/phase_a_ucx.csv", index=False)
    out.append("## UCX (ucx_perftest) between the two nodes\n")
    out.append(U[["test", "mem", "bytes", "iters", "lat_avg_us_p", "bw_avg_MBps_p"]].to_string(index=False)); out.append("")
    pr = f"{RAW}/a3_ucx/ucx_cuda_protocols.txt"
    if os.path.exists(pr): out.append("UCX protocol lines for GPU-memory transfers (from UCX_PROTO_INFO):\n```\n" + open(pr).read().strip() + "\n```\n")
# ---- NCCL cross-node
nrows = []
for m in sorted(glob.glob(f"{RAW}/a5_nccl_xnode/*_meta.rank0.json")):
    j = json.load(open(m)); run = os.path.basename(m).replace("_meta.rank0.json", "")
    for k, s in j["summary"].items():
        nrows.append({"run": run, "gdr": j["gdr_arg"], "size": k, "median_ms": s["median_ms"], "min_ms": s["min_ms"], "max_ms": s["max_ms"], "GBps_med": s["gbps_med"], "transports": ";".join(j["nccl_transports_seen"]), "integrity_ok": j["integrity_ok"], "nccl": j["nccl"], "gpu": j["gpu"]})
if nrows:
    Nd = pd.DataFrame(nrows); Nd.to_csv(f"{PROC}/phase_a_nccl.csv", index=False)
    out.append("## NCCL across the two nodes (isend/irecv, one GPU per node)\n"); out.append(Nd.to_string(index=False)); out.append("")
    for m in sorted(glob.glob(f"{RAW}/a5_nccl_xnode/*_meta.rank0.json")):
        j = json.load(open(m)); out.append(f"{os.path.basename(m)}: transports={j['nccl_transports_seen']} net_lines={j['net_lines'][:4]}")
    out.append("")
# ---- smoke and RQ1 on the same-node pair
sm = f"{RAW}/smoke_A.csv"
if os.path.exists(sm):
    d = pd.read_csv(sm); d = d[(d["i"] > 0) & (d["late_ms"].abs() < 5)]; s = summ(d["host_ms"])
    out.append(f"## Smoke test (same-node pair, A=256 MB every 100 ms vs continuous 4 GB): A median {s['median']:.2f} ms, p99 {s['p99']:.2f} ms, n={s['n']} (Adroit: 23.4–24.5 ms, alone 11.85)\n")
rq1 = f"{RAW}/rq1_baseline.csv"
if os.path.exists(rq1):
    d = pd.read_csv(rq1); g = d.groupby(["direction", "exec_side", "size_name", "bytes"])["host_ms"].median().reset_index(); g["GBps"] = g["bytes"] / g["host_ms"] / 1e6
    g = g.sort_values(["direction", "exec_side", "bytes"]); out.append("## RQ1 same-node baseline (median host ms, GB/s)\n"); out.append(g.to_string(index=False)); out.append("")
    meta = json.load(open(rq1.replace(".csv", "_meta.json"))); out.append(f"env: {json.dumps(meta['env'].get('devices'))} p2p={meta['env'].get('p2p_0_1')} driver={meta['env'].get('driver')}\n")
open(f"{PROC}/phase_a_summary.md", "w").write("\n".join(out)); print("\n".join(out))
