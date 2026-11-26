# Phase II per-token delta-fairness — plan rate (/home/sv4318/cos597/results/della_p3/raw_results/p3_rate)

Baseline (measured isolated fair share): **B_half_r0.5_c2048** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.58,"burst_mb":32}; wire C = 11.161 GB/s (job 18399941, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r0.5_c2048     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r0.5_c2048  99.7  86.2  68.4   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms              0     25    50    100   250   500   1000
cond                                                          
B_half_r0.5_c2048      0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r0.5_c2048  100.0  87.2  69.2   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                            
B_half_r0.5_c2048       39   1872           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_r0.5_c2048     39   1872          65.3          79.3          89.3          99.2          64.3          74.3          88.4      68.4  [52.5,82.1]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_r0.5_c2048     512 13         0.00         0.00         0.00         0.00         0.00    0.00     11.1      6.7       7.1            7.1         6.1              6.1    0.00     0.00
  B_half_r0.5_c2048    2048 13         0.00         0.00         0.00         0.00         0.00    0.00      6.4     0.00      47.1           47.1         4.9              4.9    0.00     0.00
  B_half_r0.5_c2048    8192 13         0.00         0.00         0.00         0.00         0.00    0.00      6.4     0.00     188.4          188.4        14.0             14.0    0.00     0.00
D_nicqp4_r0.5_c2048     512 13         28.2         73.3         88.4         31.6         99.2    0.00      2.6      8.9      29.1            7.1         9.3              6.1    0.38     0.00
D_nicqp4_r0.5_c2048    2048 13         64.4         69.3         71.4         66.8         81.0    0.00      2.7     0.00     113.2           47.1         4.7              4.9    0.98     0.00
D_nicqp4_r0.5_c2048    8192 13         64.7         70.1         79.6         65.5         80.0    0.00      2.6     0.00     457.8          188.4        13.2             14.0    0.69     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_r0.5_c2048     512 13  72.3       72.3         6.1     52.3      15.0          17.3          6.7             10.3       7.1     11.1          8.5         78.9
  B_half_r0.5_c2048    2048 13 210.4      210.4         4.9    170.4      31.1          32.3          0.0              0.0      47.1      6.4          6.4        302.0
  B_half_r0.5_c2048    8192 13 820.6      820.6        14.0    791.9      12.5          13.0          0.0              0.0     188.4      6.4          6.3       1208.0
D_nicqp4_r0.5_c2048     512 13  99.0       72.3         9.3     52.5      40.5         101.5          8.9             64.2      29.1      2.6          2.3         76.7
D_nicqp4_r0.5_c2048    2048 13 275.1      210.4         4.7    169.7      98.7         102.5          0.0              0.0     113.2      2.7          2.5        302.0
D_nicqp4_r0.5_c2048    8192 13 877.2      820.6        13.2    793.1      77.3          79.6          0.0              0.0     457.8      2.6          2.6       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_r0.5_c2048 default           5.58        32            6.41            6.28            6.41            11.14              7.08           188.42             0.58           10.96              21.17                       2.58                       3.10                3.91                       0.01                         0.24                     0.09                       0.32             NaN                  NaN                          NaN
D_nicqp4_r0.5_c2048 default           0.00        32            2.64            2.57            2.69             2.63             29.12           457.81             1.00            2.64            1282.49                      10.61                      11.78               12.31                       0.08                        10.74                     0.17                      10.83           10.43              1263.00 1 flow 1GB continuous, 4 QPs
