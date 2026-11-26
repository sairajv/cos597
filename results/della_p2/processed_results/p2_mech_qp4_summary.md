# Phase II per-token delta-fairness — plan mech (/home/sv4318/cos597/results/della_p2/raw_results/p2_mech)

Baseline (measured isolated fair share): **B_half_qp4** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.228,"burst_mb":32}; wire C = 10.455 GB/s (job 18386529, nodes della-l07g3 della-l07g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms      0     25    50    100   250   500   1000
cond                                                  
A_full_qp4     2.3   0.0   0.0   0.0   0.0   0.0   0.0
B_half_qp4     0.0   0.0   0.0   0.0   0.0   0.0   0.0
G1_nic1_qp4    4.9   0.0   0.0   0.0   0.0   0.0   0.0
G_nicqp4_qp4  96.8  63.7  53.2   2.4   1.6   0.7   0.0

## Fraction of requests with at least one violating token

delta_ms      0     25    50    100   250   500   1000
cond                                                  
A_full_qp4     8.1   0.0   0.0   0.0   0.0   0.0   0.0
B_half_qp4     0.0   0.0   0.0   0.0   0.0   0.0   0.0
G1_nic1_qp4   12.8   0.0   0.0   0.0   0.0   0.0   0.0
G_nicqp4_qp4  97.7  68.6  55.8   4.7   2.3   2.3   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

              n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
A_full_qp4       86   4128         -45.6          -2.1          10.7          10.7         -27.4           0.5          10.7       0.0    [0.0,0.0]        0.0  [0.0,0.0]
B_half_qp4       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
G1_nic1_qp4      86   4128         -34.6          -0.1           3.7           7.7         -17.1           0.9           5.8       0.0    [0.0,0.0]        0.0  [0.0,0.0]
G_nicqp4_qp4     86   4128          53.8          81.9         416.1         684.8          51.0          88.1         684.8      53.2  [42.9,62.7]        1.6  [0.0,4.1]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

        cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  A_full_qp4     512 29        -10.8         0.31          7.0        -15.5          1.5    0.00     10.5      8.0       7.5           12.2        77.4             96.4    0.00     0.00
  A_full_qp4    2048 29        -24.2         -8.6         10.7        -27.9         10.7    0.00     10.0      3.7      30.4           50.9         8.8              6.8    0.00     0.00
  A_full_qp4    8192 28       -108.2         -7.7          2.5       -112.8         -2.1    0.00     10.1     0.00     119.6          222.9        16.2             16.9    0.00     0.00
  B_half_qp4     512 29         0.00         0.00         0.00         0.00         0.00    0.00      6.5     11.5      12.2           12.2        96.4             96.4    0.00     0.00
  B_half_qp4    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      6.0     10.6      50.9           50.9         6.8              6.8    0.00     0.00
  B_half_qp4    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      5.4     0.00     222.9          222.9        16.9             16.9    0.00     0.00
 G1_nic1_qp4     512 29         -6.1          2.7          5.8        -15.3          7.7    0.00      7.9     10.0      10.0           12.2        96.6             96.4    0.00     0.00
 G1_nic1_qp4    2048 29        -15.7         -4.7         0.85        -17.1         0.87    0.00      7.8      2.7      39.1           50.9        10.3              6.8    0.00     0.00
 G1_nic1_qp4    8192 28        -73.2         -5.2        -0.30        -75.0         -1.9    0.00      7.9     0.00     153.5          222.9        15.6             16.9    0.00     0.00
G_nicqp4_qp4     512 29         59.7         77.4        671.4         62.8        650.0    0.00      4.1     78.0      19.2           12.2        77.5             96.4    0.54     0.02
G_nicqp4_qp4    2048 29         16.7         71.5         87.1         17.2         95.2    0.00      4.2      3.6      72.7           50.9         9.8              6.8    0.21     0.00
G_nicqp4_qp4    8192 28         58.6         71.0        684.8         58.7        674.8    0.00      4.2     0.00     287.7          222.9        19.6             16.9    0.86     0.03

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

        cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  A_full_qp4     512 29 311.8      426.3        77.4     80.6      15.7          65.5          8.0             57.8       7.5     10.5          8.3         78.9
  A_full_qp4    2048 29 206.9      232.8         8.8    150.7      38.0          48.1          3.7             17.3      30.4     10.0          9.2        305.2
  A_full_qp4    8192 28 835.9      932.8        16.2    713.5      83.3          95.6          0.0              0.0     119.6     10.1          9.2       1208.0
  B_half_qp4     512 29 426.3      426.3        96.4     80.3      23.4         162.7         11.5            150.4      12.2      6.5          5.8         78.9
  B_half_qp4    2048 29 232.8      232.8         6.8    151.7      61.9          85.9         10.6             30.0      50.9      6.0          5.4        305.2
  B_half_qp4    8192 28 932.8      932.8        16.9    714.7     190.0         191.7          0.0              0.0     222.9      5.4          5.4       1208.0
 G1_nic1_qp4     512 29 352.9      426.3        96.6     80.5      19.6          91.8         10.0             81.3      10.0      7.9          6.8         78.9
 G1_nic1_qp4    2048 29 217.5      232.8        10.3    150.4      42.2          58.5          2.7             19.8      39.1      7.8          7.5        305.2
 G1_nic1_qp4    8192 28 863.9      932.8        15.6    713.3     118.3         124.5          0.0              0.0     153.5      7.9          7.6       1208.0
G_nicqp4_qp4     512 29 501.0      426.3        77.5     80.5      97.4         240.2         78.0            221.2      19.2      4.1          4.0         78.9
G_nicqp4_qp4    2048 29 250.8      232.8         9.8    150.8      77.9         170.2          3.6             96.8      72.7      4.2          4.1        305.2
G_nicqp4_qp4    8192 28 994.6      932.8        19.6    713.7     254.1         259.8          0.0              0.0     287.7      4.2          4.1       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

        cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  A_full_qp4 default           0.00        32           10.10            9.18           10.83            10.53              7.49           119.59             1.00           10.10              45.95                       3.11                       9.10               11.15                       0.01                         0.52                     0.25                       0.76             NaN                  NaN                          NaN
  B_half_qp4 default           5.23        32            5.42            5.40            5.43             6.48             12.16           222.90             0.59            9.20              45.97                       3.11                       5.38                5.53                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
 G1_nic1_qp4 default           0.00        32            7.87            7.61            8.08             7.85             10.04           153.45             1.00            7.87            1258.85                      10.28                      10.63               12.22                       0.00                        10.34                     0.44                      10.80            9.85              1191.00  1 flow 1GB continuous, 1 QP
G_nicqp4_qp4 default           0.00        32            4.20            4.15            4.28             4.11             19.19           287.72             1.00            4.20            1246.02                       9.98                      10.70               12.32                       0.01                        10.12                     0.46                      10.57            9.60              1163.00 1 flow 1GB continuous, 4 QPs
