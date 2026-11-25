# Phase II research memo (draft — filled as jobs complete; see PHASE2_REPORT.md for evidence)

Research question: is enforcing a tenant's fair share of communication sufficient to preserve its token-latency isolation in
P/D-disaggregated serving, or is coordination between communication and inference scheduling necessary?

1. **How inaccurate was the analytical isolation baseline?** — pending (plan `main`: `p2_main_analytical_vs_measured.csv`).
2. **Do meaningful token-latency violations remain against the measured baseline?** — pending (plan `main`).
3. **Does enforcing fair tenant bandwidth eliminate them?** — pending (plan `fairshare` M2_*, harness b12).
4. **Is average bandwidth sufficient, or does short-term predictability matter?** — pending (plan `fairshare` R4_*, M2_qp4_burst50; harness b11).
5. **What causes the short-request blocking observed in SGLang?** — *answered from frozen data* (PHASE2_REPORT §1): 76 % prefill
   scheduling (no admission while the 8192-token chunk's forward runs), 20 % longer forward, 4 % KV-sender FIFO; to be confirmed
   with the instrumented sender (plan `sched`, `chunk`).
6. **Does request-level scheduling add value beyond tenant fairness?** — pending (plan `sched` H6_*, S_*).
7. **Do the findings generalise to multiple sender nodes?** — pending (`p2_incast.sbatch`, block b13).
8. **Simplest mechanism that solves the measured problem?** — pending.
9. **What remains unsolved by Justitia, Nuska, TENT, FairInference?** — see related_work/PHASE2_MECHANISMS.md; pending the evidence.
10. **Strongest defensible contribution?** — pending.

Recommendation — pending.
