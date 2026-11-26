# Phase II research memo (draft — filled as jobs complete; see PHASE2_REPORT.md for evidence)

Research question: is enforcing a tenant's fair share of communication sufficient to preserve its token-latency isolation in
P/D-disaggregated serving, or is coordination between communication and inference scheduling necessary?

1. **How inaccurate was the analytical isolation baseline?** — For the 8 k-token request it was 39 ms (≈ 4 % of the first-token
   time, 37 % of the extra isolated delay) too optimistic: at half rate the whole 1.15 GB transfer is exposed, not only the 68 ms tail
   visible at full rate. For short requests queued behind a long one it was up to 78 ms too optimistic (p90), for idle arrivals
   7 ms too pessimistic. Consequence: the first campaign's violations against a 1-QP neighbour (14 % of 8 k first tokens > 50 ms)
   disappear against the measured baseline (0 % at δ ≥ 25 ms). (PHASE2_REPORT §2; job 18385527.)
2. **Do meaningful token-latency violations remain against the measured baseline?** — Yes, but only against a neighbour that
   multiplies lanes: a 4-QP neighbour puts 86–88 % of the tenant's tokens more than 50 ms and 18–25 % more than 250 ms beyond the
   measured isolated time (first token +213–222 ms; the 1.15 GB KV at 2.7 GB/s); an 8-QP neighbour 92 % / 74 % / 65 % at 50 / 250 /
   500 ms. A saturating single-QP neighbour produces nothing above the noise floor (1.2 % at δ = 50, the same as the repeat of the
   baseline). (PHASE2_REPORT §3; job 18385528.)
3. **Does enforcing fair tenant bandwidth eliminate them?** — pending (plan `fairshare` M2_*, harness b12).
4. **Is average bandwidth sufficient, or does short-term predictability matter?** — pending (plan `fairshare` R4_*, M2_qp4_burst50; harness b11).
5. **What causes the short-request blocking observed in SGLang?** — Prefill admission, not the KV sender: a short request arriving
   while an 8192-token chunk is in its forward pass waits for that forward (660–700 ms early in it, 130–190 ms late in it) under
   every transfer-order policy; one arriving during the long request's KV transfer is delayed 1–5 ms. The KV-sender FIFO
   contributes ≤ 50 ms uncontended (4 % of the excess in the frozen runs). The first campaign's "FIFO in the KV sender, 0.7 s"
   is corrected. (PHASE2_REPORT §1, §6; frozen runs + job 18386530.)
6. **Does request-level scheduling add value beyond tenant fairness?** — pending (plan `sched` H6_*, S_*).
7. **Do the findings generalise to multiple sender nodes?** — pending (`p2_incast.sbatch`, block b13).
8. **Simplest mechanism that solves the measured problem?** — pending.
9. **What remains unsolved by Justitia, Nuska, TENT, FairInference?** — see related_work/PHASE2_MECHANISMS.md; pending the evidence.
10. **Strongest defensible contribution?** — pending.

Recommendation — pending.
