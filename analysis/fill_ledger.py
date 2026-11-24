"""Fill related_work/evidence_ledger.csv columns our_result / supports_or_weakens_project from tonight's results,
keyed on the RQ ids mentioned in corresponding_experiment_tonight.  Re-run after the final analysis."""
import csv, re, sys, os
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RELATED = os.environ.get("DNF_RELATED_DIR") or f"{REPO}/related_work"   # 2026-11-24: was ROOT/related_work on Adroit
R = {
 "RQ1": ("22.65 GB/s per direction, 16-24 us fixed cost, 0.00% asymmetry, push=pull; 8 GB = 380 ms uncontended (rq1_summary.csv)", "neutral (defines isolated transfer time)"),
 "RQ2": ("one competing context => 2.00x FCT at every size (p99 2.07x), independent of the competitor's transfer size; no HOL blocking; Delta = 2.6/12/47 ms at 64MB/256MB/1GB (rq2_summary.csv)", "supports (interference exists) and weakens (bounded at 2x, no HOL blocking)"),
 "RQ3": ("share = 1/(k+1) for k competing PROCESSES (A FCT 9.0x at k=8); unchanged (0.49) for k STREAMS in one process; throughput conserved (rq3_summary.csv)", "supports (per-context, not per-tenant fairness; QP-count analogue)"),
 "RQ4": ("FIFO chunking <=15% gain; chunk-boundary priority yield: 23.9 -> 13.0 ms at 64 MB chunks (alone 11.85) for ~1% background cost, 12.2 ms at 16 MB for ~3% (rq4_summary.csv)", "supports (mechanism works; granularity ~64 MB)"),
 "RQ5": ("layerwise: completion -5/-7/-42%, compute +<=0.4%; victim p99 1.50/1.13/2.02x vs bulk 2.04/2.06/2.07x but victims hit 12/5/47% vs 5/15/31% (rq5_*.csv)", "mixed: layerwise helps the sender; changes who is hurt"),
 "RQ6": ("GEMM +0.3-0.8%, device copy +1.6-3%, decode-like GEMV +6.0% (incoming) / +8.2% (bidir); transfer under GEMV +4.4% (rq6_*.csv)", "weak support (direction right, magnitude small on PCIe)"),
 "RQ7": ("reverse-direction background 1.10x, same 2.0x, both 2.2x (rq7_direction.csv)", "weakens (directions nearly independent)"),
 "RQ8": ("128 KiB/token (Llama-3-8B), 320 KiB/token (70B); 1 GB = 8K / 3.3K tokens; 4 GB = 32K / 13K (rq8_kv_mapping.csv)", "neutral (mapping)"),
 "RQ9": ("1 competitor: 0% of trials exceed 50 ms up to 1 GB; 8 competitors: 256 MB exceeds 50 ms in 100%; 4 competitors: 1 GB exceeds 100 ms in 100%, 250 ms in 0% (rq9_exceedance.csv)", "supports for delta<=100 ms at >=8K tokens with competitors; weakens for delta>=250 ms below 32K"),
 "RQ10": ("real SGLang 1P1D (NIXL/UCX; path actually used = host-staged TCP software emulation over ib0, cuda_ipc not selected; Qwen2.5-0.5B): one competing copy process => TTFT +11..+97 ms (1.5-4.1x), four => +104..+336 ms (4-9x); ITL unchanged; idle contexts, CPU load and reverse traffic have no effect; page-size 64 does not help; penalty 3-40x larger than KV-byte share (rq10_summary.csv)", "supports (real-system effect, directional and traffic-caused); mechanism unmeasured"),
}
path = f"{RELATED}/evidence_ledger.csv"
rows = list(csv.DictReader(open(path, newline="")))
fields = list(rows[0].keys()); n = 0
for r in rows:
    ids = sorted(set(re.findall(r"RQ ?(\d+)", r.get("corresponding_experiment_tonight", ""))), key=int)
    parts, verd = [], []
    for i in ids:
        k = f"RQ{i}"
        if k in R: parts.append(f"{k}: {R[k][0]}"); verd.append(f"{k}: {R[k][1]}")
    if parts: r["our_result"] = " | ".join(parts); r["supports_or_weakens_project"] = " | ".join(verd); n += 1
    elif not r.get("our_result"): r["our_result"] = "no corresponding experiment tonight"; r["supports_or_weakens_project"] = "n/a (prior evidence only)"
with open(path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
print(f"filled {n}/{len(rows)} rows with results")
