# Phase III H tests (Della, 2026-11-26): the two candidate mechanisms

Separate from the frozen `results/della_p3/` (the sbatch scripts refuse to write into a frozen directory).  Every job here runs with
`DNF_RESULTS_DIR=$REPO/results/della_p3h`.  Contents: harness blocks b17 (three nodes, path-share pacing, two repetitions), b18 and b18b
(four nodes; b18b: receiver split per destination GPU vs per source node), b19 (receiver-driven credit controller vs static path-share
pacing), b20 / b20b (token-bucket burst allowance sweep; b20's neighbour load equalled its pace, b20b at half the pace); serving plan `path` (three nodes: prefill N0 -> decode N2 with shared-sender and shared-receiver neighbours, sender-side vs
path-share pacing); serving plan `tenants` (two real Qwen3-8B tenants on the shared sender NIC; tenant B's 4-QP KV engine paced by the
aggregate token bucket with a swept burst allowance); serving plan `shape` (uniform / tail / geometric prefill chunk schedules).  Layout as in
results/della_p3; job list in `.jobs_submitted.txt`; results in reports/PHASE3_REPORT.md §12.
