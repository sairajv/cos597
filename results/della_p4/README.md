# Phase IV (Della, 2026-11-26): the frozen geometric chunk schedule against independent inference jobs

Plan and frozen parameters: reports/PHASE4_PLAN.md (written before any held-out output was read).  Jobs: `.jobs_submitted.txt`.
Layout as in results/della_p3: raw_results/p4_multi_rep<k>/ per repetition (two nodes x four GPUs; stack s0 = tenant A, s1..s3 =
independent competitors; per condition <cond>.csv (A), <cond>_B<k>.csv (competitor k), *.tokens.csv, *_prefill/_decode.log,
*_<host>.kvlog.csv per stack, nicsample_*, nic_* counters, ctl_<cond>_s<k>.json, traces.json, topo.txt, versions.txt, commit.txt, wire.json).
