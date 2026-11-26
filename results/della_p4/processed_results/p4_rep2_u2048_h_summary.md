# Phase II per-token delta-fairness — plan p4_multi_rep2 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep2)

Baseline (measured isolated fair share): **ref_half_u2048** ctl=; wire C = 12.239 GB/s (job 18448244, nodes della-l09g4 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u2048      15.7   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u2048      23.6   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
nat1_u2048         89   4272         -15.0           3.4           8.4          14.4         -10.1           7.3          14.4       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_half_u2048     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    nat1_u2048     512 30         -1.3          7.1          9.4         -1.2          9.6    0.00     11.7      2.7       6.8            7.2         7.4             12.2    0.00     0.00
    nat1_u2048    2048 30        -19.9         -5.8         14.4        -20.2         14.4    0.00     11.9      2.8      25.2           43.1         5.6              5.9    0.00     0.00
    nat1_u2048    8192 29        -15.3          2.7         13.6        -18.7          3.3    0.00     11.8     0.00     102.5          172.4        14.2             15.3    0.00     0.00
ref_half_u2048     512 30         0.00         0.00         0.00         0.00         0.00    0.00     10.9      4.8       7.2            7.2        12.2             12.2    0.00     0.00
ref_half_u2048    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      7.0      3.6      43.1           43.1         5.9              5.9    0.00     0.00
ref_half_u2048    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     172.4          172.4        15.3             15.3    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    nat1_u2048     512 30  73.4       77.1         7.4     48.2       9.8          18.3          2.7              8.7       6.8     11.7         10.4         78.9
    nat1_u2048    2048 30 198.4      218.2         5.6    151.6      28.5          38.9          2.8             12.5      25.2     11.9         11.7        301.1
    nat1_u2048    8192 29 825.7      832.0        14.2    762.6      28.0          28.5          0.0              0.0     102.5     11.8         11.7       1208.0
ref_half_u2048     512 30  77.1       77.1        12.2     48.3      14.6          16.3          4.8              7.6       7.2     10.9          7.4         78.9
ref_half_u2048    2048 30 218.2      218.2         5.9    151.9      46.7          51.8          3.6              8.8      43.1      7.0          7.0        301.1
ref_half_u2048    8192 29 832.0      832.0        15.3    762.1      46.9          47.3          0.0              0.0     172.4      7.0          7.0       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    nat1_u2048   orig              0       NaN           11.78           11.73           11.89            11.66              6.77           102.53             1.00           11.78             101.71                       3.07                       7.96               12.17                       0.62                         1.15                     0.62                       1.15
ref_half_u2048   orig              0       NaN            7.00            6.99            7.01            10.90              7.24           172.45             0.62           11.31              47.51                       2.57                       3.08                3.92                       0.01                         0.54                     0.01                       0.54
