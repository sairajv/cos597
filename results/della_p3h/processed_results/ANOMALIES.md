# Anomalies (results/della_p3h)

Recorded as found; conditions listed here are excluded from claims where stated.

## p3_tenants A_full (job 18410048, della-l08g4 -> della-l09g6, non-exclusive): foreign inbound stream on the prefill node

Requests idx 18–30 (t = 21–28 s of the condition) have first tokens 2.7–6.9 s late with KV stages of 3–5.7 s at 0.4–1.1 GB/s.  The
prefill node's NIC *receive* counter (A's protocol receives nothing there) shows 2.1–2.6 GB/s of foreign inbound traffic (peaks 7.5–8.1
GB/s) from t = 24 s to t = 60 s; the same signature as the Phase III ANOMALY in results/della_p3.  A_full is the unpaced-alone control,
not the reference (A_iso), so no claim depends on it; its violation row (20.9 % at every delta) is this stall and is excluded.
