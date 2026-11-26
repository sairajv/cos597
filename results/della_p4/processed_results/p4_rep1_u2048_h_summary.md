# Phase II per-token delta-fairness — plan p4_multi_rep1 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep1)

Baseline (measured isolated fair share): **ref_half_u2048** ctl=; wire C = 12.244 GB/s (job 18448243, nodes della-l09g1 della-l09g3).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u2048      12.9   1.1   0.0   0.0   0.0   0.0   0.0
ref_half_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u2048      22.5   1.1   0.0   0.0   0.0   0.0   0.0
ref_half_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
nat1_u2048         89   4272         -15.5           7.5          27.0          27.6          -7.8           7.8          26.6       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_half_u2048     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    nat1_u2048     512 30         -2.3          7.3         11.2         -2.6          8.9    0.00     11.7      2.8       6.7            7.2         7.9              9.6    0.00     0.00
    nat1_u2048    2048 30        -18.4         -4.1         11.7        -18.5         12.4    0.00     12.0      2.6      25.2           43.1         5.0              4.9    0.00     0.00
    nat1_u2048    8192 29         -5.0          3.9         26.6        -16.9         27.6    0.00     11.8     0.00     102.3          172.3        14.2             12.9    0.00     0.00
ref_half_u2048     512 30         0.00         0.00         0.00         0.00         0.00    0.00     11.0      4.9       7.2            7.2         9.6              9.6    0.00     0.00
ref_half_u2048    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      7.0      3.3      43.1           43.1         4.9              4.9    0.00     0.00
ref_half_u2048    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     172.3          172.3        12.9             12.9    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    nat1_u2048     512 30  73.3       75.0         7.9     48.2       9.7          15.3          2.8              7.9       6.7     11.7         10.6         78.9
    nat1_u2048    2048 30 196.5      215.6         5.0    151.5      27.8          38.6          2.6             11.1      25.2     12.0         11.9        301.1
    nat1_u2048    8192 29 826.8      827.7        14.2    762.1      28.0          29.3          0.0              0.0     102.3     11.8         11.7       1208.0
ref_half_u2048     512 30  75.0       75.0         9.6     48.0      14.4          15.6          4.9              7.7       7.2     11.0          7.5         78.9
ref_half_u2048    2048 30 215.6      215.6         4.9    151.5      46.4          52.4          3.3              9.3      43.1      7.0          7.0        301.1
ref_half_u2048    8192 29 827.7      827.7        12.9    760.8      46.5          47.0          0.0              0.0     172.3      7.0          7.0       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    nat1_u2048   orig              0       NaN           11.81           11.67           11.83            11.69              6.74           102.30             1.00           11.81             101.72                       3.07                       9.27               12.26                       0.62                         1.15                     0.62                       1.15
ref_half_u2048   orig              0       NaN            7.01            7.00            7.01            11.00              7.17           172.35             0.61           11.39              47.50                       2.82                       3.10                3.93                       0.01                         0.54                     0.01                       0.54
