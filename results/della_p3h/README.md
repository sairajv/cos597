# Phase III H tests (Della, 2026-11-26): the two candidate mechanisms

Separate from the frozen `results/della_p3/` (the sbatch scripts refuse to write into a frozen directory).  Every job here runs with
`DNF_RESULTS_DIR=$REPO/results/della_p3h`.  Contents: harness blocks b17 (three nodes, path-share pacing, two repetitions) and b18
(four nodes); serving plan `path` (three nodes: prefill N0 -> decode N2 with shared-sender and shared-receiver neighbours, sender-side vs
path-share pacing); serving plan `tenants` (two real Qwen3-8B tenants on the shared sender NIC; tenant B's 4-QP KV engine paced by the
aggregate token bucket with a swept burst allowance).  Layout as in results/della_p3.
