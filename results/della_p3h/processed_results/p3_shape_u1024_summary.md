# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_u1024** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.109,"burst_mb":32,"chunk_max":1024,"chunk_tail":1024}; wire C = 12.219 GB/s (job 18409637, nodes della-l08g1 della-l08g2).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half_u1024     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_u1024  98.5  86.9   2.0   1.2   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half_u1024     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_u1024  98.8  93.0  15.1   1.2   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
B_half_u1024       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_u1024     86   4128          34.2          46.5         171.9         182.1          29.9          64.9         133.7       2.0  [0.5,5.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_u1024     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.4      8.7       6.9            6.9       234.4            234.4    0.00     0.00
  B_half_u1024    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00      35.4           35.4        12.0             12.0    0.00     0.00
  B_half_u1024    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      8.4     0.00     143.4          143.4        19.3             19.3    0.00     0.00
D_nicqp4_u1024     512 29         21.8         38.5         61.8         26.9         48.8    0.00      2.6     22.4      30.1            6.9       227.1            234.4    0.00     0.00
D_nicqp4_u1024    2048 29         36.2         43.2         54.8         35.5         53.5    0.00      2.6     0.00     114.7           35.4        11.5             12.0    0.00     0.00
D_nicqp4_u1024    8192 28         38.6         65.7        133.7         35.3        182.1    0.00      2.6     0.00     457.6          143.4        14.8             19.3    0.06     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_u1024     512 29 437.0      437.0       234.4    183.2      15.8          18.1          8.7             11.2       6.9     11.4         10.0         78.9
  B_half_u1024    2048 29 212.6      212.6        12.0    167.3      22.6          29.2          0.0              0.0      35.4      8.5          8.3        302.0
  B_half_u1024    8192 28 933.3      933.3        19.3    864.1      21.7          22.1          0.0              0.0     143.4      8.4          8.1       1208.0
D_nicqp4_u1024     512 29 468.8      437.0       227.1    183.5      52.9          55.1         22.4             25.3      30.1      2.6          2.5         78.9
D_nicqp4_u1024    2048 29 251.3      212.6        11.5    167.3      61.3          68.5          0.0              0.0     114.7      2.6          2.5        302.0
D_nicqp4_u1024    8192 28 960.5      933.3        14.8    864.7      58.8          60.8          0.0              0.0     457.6      2.6          2.6       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_u1024 default           6.11        32            8.43            8.08            8.52            11.41              6.91           143.37             0.78           10.83              47.20                       1.53                       2.06                3.17                       0.02                         0.53                     0.01                       0.52             NaN                  NaN                          NaN
D_nicqp4_u1024 default           0.00        32            2.64            2.59            2.67             2.62             30.09           457.65             1.00            2.64            1303.36                      10.58                      11.83               12.38                       0.00                        10.79                     0.00                      10.79           10.51              1271.00 1 flow 1GB continuous, 4 QPs
