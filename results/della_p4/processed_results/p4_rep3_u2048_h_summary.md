# Phase II per-token delta-fairness — plan p4_multi_rep3 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep3)

Baseline (measured isolated fair share): **ref_half_u2048** ctl=; wire C = 12.243 GB/s (job 18448245, nodes della-l08g6 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u2048      11.0   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u2048      16.9   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
nat1_u2048         89   4272         -15.3           5.3          11.9          12.9          -8.7           7.7          12.1       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_half_u2048     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    nat1_u2048     512 30         -2.0          8.4         12.1         -2.0         12.9    0.00     11.9      2.5       6.6            7.0         8.8              6.3    0.00     0.00
    nat1_u2048    2048 30        -18.6         -5.3         0.05        -18.9         0.06    0.00     12.0      3.0      25.1           43.0         6.0              5.1    0.00     0.00
    nat1_u2048    8192 29        -10.4         0.49         10.4        -18.1          1.0    0.00     11.8     0.00     102.0          172.3        15.6             14.4    0.00     0.00
ref_half_u2048     512 30         0.00         0.00         0.00         0.00         0.00    0.00     11.2      5.0       7.0            7.0         6.3              6.3    0.00     0.00
ref_half_u2048    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      7.0      3.9      43.0           43.0         5.1              5.1    0.00     0.00
ref_half_u2048    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     172.3          172.3        14.4             14.4    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    nat1_u2048     512 30  76.2       74.4         8.8     48.1       9.4          15.2          2.5              8.6       6.6     11.9         10.8         78.9
    nat1_u2048    2048 30 197.2      218.2         6.0    151.0      28.2          38.7          3.0             12.7      25.1     12.0         11.9        301.1
    nat1_u2048    8192 29 823.0      828.9        15.6    760.8      27.7          28.1          0.0              0.0     102.0     11.8         10.6       1208.0
ref_half_u2048     512 30  74.4       74.4         6.3     48.2      14.6          16.2          5.0              7.7       7.0     11.2          7.6         78.9
ref_half_u2048    2048 30 218.2      218.2         5.1    151.2      46.9          52.1          3.9              9.1      43.0      7.0          7.0        301.1
ref_half_u2048    8192 29 828.9      828.9        14.4    761.2      46.8          47.2          0.0              0.0     172.3      7.0          7.0       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    nat1_u2048   orig              0       NaN           11.84           10.61           11.90            11.87              6.64           102.02             1.00           11.84             101.72                       3.07                       9.19               12.29                       0.62                         1.15                     0.62                       1.15
ref_half_u2048   orig              0       NaN            7.01            7.00            7.01            11.23              7.02           172.31             0.61           11.56              47.51                       2.45                       3.10                3.92                       0.01                         0.54                     0.01                       0.54
