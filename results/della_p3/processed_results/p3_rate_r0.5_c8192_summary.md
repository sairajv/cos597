# Phase II per-token delta-fairness — plan rate (/home/sv4318/cos597/results/della_p3/raw_results/p3_rate)

Baseline (measured isolated fair share): **B_half_r0.5_c8192** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.58,"burst_mb":32}; wire C = 11.161 GB/s (job 18399941, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r0.5_c8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r0.5_c8192  98.1  81.4  78.8  46.4  46.2   3.2   0.0

## Fraction of requests with at least one violating token

delta_ms              0     25    50    100   250   500   1000
cond                                                          
B_half_r0.5_c8192      0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r0.5_c8192  100.0  84.6  84.6  48.7  46.2   5.1   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                              
B_half_r0.5_c8192       39   1872           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4_r0.5_c8192     39   1872          86.0         321.9         759.4         886.1          86.2         376.9         886.1      78.8  [65.9,89.9]       46.2  [30.8,59.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_r0.5_c8192     512 13         0.00         0.00         0.00         0.00         0.00    0.00      6.7      7.5      11.8           11.8        11.1             11.1    0.00     0.00
  B_half_r0.5_c8192    2048 13         0.00         0.00         0.00         0.00         0.00    0.00      6.4      4.1      47.4           47.4         5.0              5.0    0.00     0.00
  B_half_r0.5_c8192    8192 13         0.00         0.00         0.00         0.00         0.00    0.00      5.8     0.00     208.6          208.6        14.2             14.2    0.00     0.00
D_nicqp4_r0.5_c8192     512 13         25.2        317.2        872.4         44.0        847.8    0.00      2.6     12.5      29.4           11.8         8.4             11.1    0.50     0.38
D_nicqp4_r0.5_c8192    2048 13         64.7         82.8         93.8         64.9        143.0    0.00      2.6      2.5     116.7           47.4         4.5              5.0    0.86     0.00
D_nicqp4_r0.5_c8192    8192 13        273.4        302.6        886.1        272.4        872.9    0.00      2.5     0.00     479.7          208.6        14.8             14.2     1.0      1.0

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_r0.5_c8192     512 13   80.3       80.3        11.1     53.1      16.3         146.0          7.5            134.0      11.8      6.7          5.9         78.9
  B_half_r0.5_c8192    2048 13  226.3      226.3         5.0    164.1      51.6          58.7          4.1             10.8      47.4      6.4          6.2        305.2
  B_half_r0.5_c8192    8192 13  920.8      920.8        14.2    724.9     175.7         176.2          0.0              0.0     208.6      5.8          5.8       1208.0
D_nicqp4_r0.5_c8192     512 13  105.5       80.3         8.4     52.3      43.2         441.6         12.5            412.6      29.4      2.6          2.3         76.5
D_nicqp4_r0.5_c8192    2048 13  292.7      226.3         4.5    164.2     119.0         137.1          2.5              7.8     116.7      2.6          2.3        302.9
D_nicqp4_r0.5_c8192    8192 13 1195.6      920.8        14.8    724.3     446.2         456.5          0.0              0.0     479.7      2.5          2.5       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_r0.5_c8192 default           5.58        32            5.79            5.78            5.79             6.69             11.79           208.57             0.55           10.44              21.15                       2.97                       5.70                5.94                       0.00                         0.23                     0.18                       0.41             NaN                  NaN                          NaN
D_nicqp4_r0.5_c8192 default           0.00        32            2.52            2.47            2.57             2.60             29.44           479.72             1.00            2.52            1200.13                      10.10                      10.68               12.24                       0.01                         9.99                     0.19                      10.18            9.76              1180.00 1 flow 1GB continuous, 4 QPs
