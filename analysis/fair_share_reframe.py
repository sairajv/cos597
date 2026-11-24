#!/usr/bin/env python3
"""fair_share_reframe.py — POST HOC (2026-11-24): restate the Adroit slowdowns against a fair-share baseline.

Every slowdown in the Adroit analysis is relative to the victim transfer running ALONE (uncontended).  FairInference's
guarantee is relative to an ISOLATED FAIR-SHARE execution, in which a tenant among N receives 1/N of each resource.
If the transfer path is treated as such a resource (OUR assumption; FairInference does not model the path), the
isolated fair-share completion time of a transfer is N x T_alone.  This script derives, from the saved processed
tables only (no new measurement):

    fair_share_fct  = N_tenants * alone_median
    excess          = measured_median - fair_share_fct        (> 0: the victim got LESS than its fair share)
    ratio           = measured_median / fair_share_fct

The isolated fair-share run itself was NOT executed on Adroit; N x T_alone is an arithmetic stand-in that ignores any
efficiency loss of a real 1/N rate limiter.  Output: reports/derived/<site>_fair_share_reframe.csv (+ Markdown on stdout).
Reads results/<site>/processed_results; writes nothing into the results directory.
"""
import os, sys
import pandas as pd
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.environ.get("DNF_SITE", "adroit")
PROC = os.path.join(os.environ.get("DNF_RESULTS_DIR") or os.path.join(REPO, "results", SITE), "processed_results")
OUT = os.path.join(REPO, "reports", "derived", f"{SITE}_fair_share_reframe.csv")
rows = []
def add(exp, victim, competitor, n_tenants, alone, med, p99, src):
    fair = n_tenants * alone
    rows.append({"experiment": exp, "victim_transfer": victim, "competitor": competitor, "tenants_N": n_tenants,
                 "alone_median_ms": round(alone, 3), "measured_median_ms": round(med, 3), "measured_p99_ms": round(p99, 3),
                 "slowdown_vs_uncontended": round(med / alone, 2), "fair_share_fct_ms": round(fair, 3),
                 "excess_over_fair_share_ms": round(med - fair, 3), "ratio_to_fair_share": round(med / fair, 2),
                 "p99_ratio_to_fair_share": round(p99 / fair, 2), "source_table": src})

rq2 = pd.read_csv(f"{PROC}/rq2_summary.csv"); alone = {r.A_size: r.alone_median_ms for _, r in rq2[rq2.cond == "alone"].iterrows()}
for _, r in rq2[rq2.cond == "Bcont4GB"].iterrows():
    add("RQ2", r.A_size, "1 process, 1 stream, continuous 4 GB flows", 2, r.alone_median_ms, r.fct_median_ms, r.fct_p99_ms, "rq2_summary.csv")
rq3 = pd.read_csv(f"{PROC}/rq3_summary.csv"); a3 = float(rq3[rq3.variant == "alone"].A_fct_median_ms.iloc[0])
for _, r in rq3[rq3.variant.isin(["str", "proc"])].sort_values(["variant", "k"]).iterrows():
    unit = "CUDA streams in 1 process" if r.variant == "str" else "processes x 1 stream"
    add("RQ3", "256MB (continuous flows)", f"1 tenant exposing {int(r.k)} {unit}", 2, a3, r.A_fct_median_ms, r.A_fct_p99_ms, "rq3_summary.csv")
rq9 = pd.read_csv(f"{PROC}/rq9_exceedance.csv")
for _, r in rq9[(rq9.group == "FALSA") & (rq9.cond == "16 flows")].iterrows():
    add("falsification A", r.A_size, "1 tenant = 4 processes x 4 streams, 1 GB flows", 2, alone[r.A_size], alone[r.A_size] + r.delta_median_ms, alone[r.A_size] + r.delta_p99_ms, "rq9_exceedance.csv")
ex = pd.read_csv(f"{PROC}/extra_summary.csv")
for run, comp in (("A4GB_Bcont4GB", "1 process, continuous 4 GB flows"), ("A4GB_B8str", "1 process, 8 streams"), ("A4GB_B4proc4str", "1 tenant = 4 processes x 4 streams")):
    r = ex[ex.run == run].iloc[0]; add("extra", "4GB", comp, 2, r.alone_median_ms, r.fct_median_ms, r.fct_p99_ms, "extra_summary.csv")
q = pd.read_csv(f"{PROC}/rq4b_queue_summary.csv")
for _, r in q[q.policy.isin(["bulk_fifo", "two_streams"]) | ((q.policy == "chunk_prio") & q.chunk.isin(["1GB", "64MB", "16MB"]))].sort_values(["A_size", "policy", "chunk_order"]).iterrows():
    desc = {"bulk_fifo": "same engine, same stream, 8 GB bulk", "two_streams": "same engine, second stream, 8 GB bulk", "chunk_prio": f"same engine, 8 GB in {r.chunk} chunks, priority at chunk boundary"}[r.policy]
    add("RQ4b", r.A_size, desc, 2, r.A_alone_ms, r.A_fct_median_ms, r.A_fct_max_ms, "rq4b_queue_summary.csv (p99 column = max of 20)")
n2 = pd.read_csv(f"{PROC}/phase2_nccl_summary.csv")
for _, r in n2[n2.cond.isin(["Bcont1GB", "B4tenants"])].iterrows():
    nt = 2 if r.cond == "Bcont1GB" else 5
    add(f"phase 2 NCCL {r.transport}", r.A_size, "1 competing NCCL tenant" if nt == 2 else "4 competing NCCL tenants", nt, r.alone_median_ms, r.fct_median_ms, r.fct_p99_ms, "phase2_nccl_summary.csv")
t = pd.DataFrame(rows); os.makedirs(os.path.dirname(OUT), exist_ok=True); t.to_csv(OUT, index=False)
cols = ["experiment", "victim_transfer", "competitor", "tenants_N", "alone_median_ms", "measured_median_ms", "fair_share_fct_ms", "excess_over_fair_share_ms", "ratio_to_fair_share", "p99_ratio_to_fair_share"]
print("| " + " | ".join(cols) + " |"); print("|" + "---|" * len(cols))
for _, r in t.iterrows(): print("| " + " | ".join(str(r[c]) for c in cols) + " |")
print(f"\nwritten {os.path.relpath(OUT, REPO)} ({len(t)} rows)")
