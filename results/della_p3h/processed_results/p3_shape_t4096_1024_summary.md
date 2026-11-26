# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_t4096_1024** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.109,"burst_mb":32,"chunk_max":4096,"chunk_tail":1024}; wire C = 12.219 GB/s (job 18409637, nodes della-l08g1 della-l08g2).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_t4096_1024     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_t4096_1024  97.5  87.6  53.9   0.4   0.1   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms              0     25    50    100   250   500   1000
cond                                                          
B_half_t4096_1024      0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_t4096_1024  100.0  94.2  55.8   1.2   1.2   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                            
B_half_t4096_1024       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_t4096_1024     86   4128          57.1          76.5          82.1         277.9          39.1          83.0         277.9      53.9  [43.7,63.4]        0.1  [0.0,0.3]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_t4096_1024     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.4      8.2       6.9            6.9       111.4            111.4    0.00     0.00
  B_half_t4096_1024    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00      35.7           35.7         6.3              6.3    0.00     0.00
  B_half_t4096_1024    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.8     0.00     178.0          178.0        14.0             14.0    0.00     0.00
D_nicqp4_t4096_1024     512 29         23.3         68.3         73.6         67.0         81.8    0.00      2.7     53.5      29.7            6.9       112.7            111.4    0.57     0.00
D_nicqp4_t4096_1024    2048 29         34.5         46.2        277.9         34.5        273.4    0.00      2.7     0.00     113.6           35.7        13.1              6.3    0.07     0.00
D_nicqp4_t4096_1024    8192 28         65.6         83.6         90.6         68.7         90.6    0.00      2.7     0.00     452.5          178.0        13.0             14.0    0.99     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_t4096_1024     512 29 313.0      313.0       111.4    182.3      15.6          16.2          8.2              9.3       6.9     11.4         10.2         78.9
  B_half_t4096_1024    2048 29 204.7      204.7         6.3    163.1      23.5          32.3          0.0              0.0      35.7      8.5          8.4        305.2
  B_half_t4096_1024    8192 28 810.7      810.7        14.0    746.9      21.5          21.8          0.0              0.0     178.0      6.8          6.8       1211.4
D_nicqp4_t4096_1024     512 29 381.2      313.0       112.7    182.7      83.2          88.0         53.5             58.3      29.7      2.7          2.6         78.9
D_nicqp4_t4096_1024    2048 29 246.7      204.7        13.1    162.9      60.1          67.4          0.0              0.0     113.6      2.7          2.6        305.2
D_nicqp4_t4096_1024    8192 28 867.0      810.7        13.0    748.4      90.2          93.4          0.0              0.0     452.5      2.7          2.7       1211.4

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_t4096_1024 default           6.11        32            6.81            6.77            6.81            11.44              6.89           178.01             0.59           11.54              46.01                       2.03                       4.64                6.14                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
D_nicqp4_t4096_1024 default           0.00        32            2.68            2.66            2.69             2.65             29.73           452.53             1.00            2.68            1345.12                      10.70                      12.34               12.41                       0.00                        11.06                     0.00                      11.07           10.76              1302.00 1 flow 1GB continuous, 4 QPs
