# Phase II per-token delta-fairness — plan rate (/home/sv4318/cos597/results/della_p3/raw_results/p3_rate)

Baseline (measured isolated fair share): **B_half_r2.0_c2048** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.58,"burst_mb":32}; wire C = 11.161 GB/s (job 18399941, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r2.0_c2048     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r2.0_c2048  95.8  90.1  73.9   3.5   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r2.0_c2048     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r2.0_c2048  97.6  95.9  83.5  12.4   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                            
B_half_r2.0_c2048      170   8160           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_r2.0_c2048    170   8160          64.7          86.9         152.0         207.9          26.7         136.9         197.8      73.9  [68.6,78.6]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_r2.0_c2048     512 57         0.00         0.00         0.00         0.00         0.00    0.00      8.4     12.2       9.4            9.4       332.8            332.8    0.00     0.00
  B_half_r2.0_c2048    2048 57         0.00         0.00         0.00         0.00         0.00    0.00      6.4     0.00      47.1           47.1        36.3             36.3    0.00     0.00
  B_half_r2.0_c2048    8192 56         0.00         0.00         0.00         0.00         0.00    0.00      6.4     0.00     188.6          188.6        29.8             29.8    0.00     0.00
D_nicqp4_r2.0_c2048     512 57         32.5        122.7        197.8         70.8        207.9    0.00      2.6     60.7      30.0            9.4       332.7            332.8    0.76     0.00
D_nicqp4_r2.0_c2048    2048 57          3.8         77.8        182.4         69.7        149.2    0.00      2.6     0.00     115.2           47.1        33.9             36.3    0.89     0.00
D_nicqp4_r2.0_c2048    8192 56         33.5        133.3        175.5         53.1        165.8    0.00      2.6     0.00     462.2          188.6        28.6             29.8    0.56     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_r2.0_c2048     512 57 723.6      723.6       332.8    299.5      19.4          49.7         12.2             37.2       9.4      8.4          6.3         78.9
  B_half_r2.0_c2048    2048 57 336.4      336.4        36.3    200.0      35.3          55.4          0.0              6.8      47.1      6.4          6.3        302.0
  B_half_r2.0_c2048    8192 56 956.2      956.2        29.8    849.6      12.9          35.8          0.0              0.0     188.6      6.4          6.3       1208.0
D_nicqp4_r2.0_c2048     512 57 788.8      723.6       332.7    299.1      90.7         128.2         60.7             98.0      30.0      2.6          2.4         78.9
D_nicqp4_r2.0_c2048    2048 57 358.8      336.4        33.9    200.0     108.5         127.2          0.0             11.2     115.2      2.6          2.5        302.0
D_nicqp4_r2.0_c2048    8192 56 992.3      956.2        28.6    844.7      83.4          93.6          0.0              0.0     462.2      2.6          2.5       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_r2.0_c2048 default           5.58        32            6.40            6.32            6.49             8.43              9.35           188.60             0.59           10.88              91.78                       2.54                       3.09                5.22                       0.03                         1.02                     0.11                       1.11             NaN                  NaN                          NaN
D_nicqp4_r2.0_c2048 default           0.00        32            2.61            2.53            2.66             2.63             29.96           462.19             1.00            2.61            1296.12                      10.60                      11.89               12.39                       0.00                        10.83                     0.01                      10.93            9.92              1200.00 1 flow 1GB continuous, 4 QPs
