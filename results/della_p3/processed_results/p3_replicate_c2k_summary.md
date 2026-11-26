# Phase II per-token delta-fairness — plan p3_replicate (/home/sv4318/cos597/results/della_p3/raw_results/p3_replicate)

Baseline (measured isolated fair share): **B_half_c2k** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.029,"burst_mb":32}; wire C = 12.059 GB/s (job 18398453, nodes della-l08g1 della-l08g2).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_c2k            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c2k         99.5  89.4  72.8   0.3   0.0   0.0   0.0
H_half_c2k           56.3   0.2   0.1   0.0   0.0   0.0   0.0
M2_qp4_burst250_c2k  50.8  31.8   7.2   0.3   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms              0     25    50    100   250   500   1000
cond                                                          
B_half_c2k             0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c2k         100.0  93.0  77.9   5.8   0.0   0.0   0.0
H_half_c2k            69.8   1.2   1.2   1.2   0.0   0.0   0.0
M2_qp4_burst250_c2k   58.1  34.9  14.0   4.7   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                            
B_half_c2k              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_c2k            86   4128          60.7          77.7          83.9         131.1          59.2         102.1         131.1      72.8  [63.9,81.5]        0.0  [0.0,0.0]
H_half_c2k              86   4128           0.6           6.9           9.2         111.4           0.7           7.3         111.4       0.1    [0.0,0.4]        0.0  [0.0,0.0]
M2_qp4_burst250_c2k     86   4128           0.4          51.5          55.0         132.4           0.3          54.6         132.4       7.2   [2.4,12.6]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         B_half_c2k     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.0      9.0       7.2            7.2       173.7            173.7    0.00     0.00
         B_half_c2k    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      6.9     0.00      43.7           43.7         9.7              9.7    0.00     0.00
         B_half_c2k    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.9     0.00     175.0          175.0        17.2             17.2    0.00     0.00
       D_nicqp4_c2k     512 29         27.9         70.8        124.6         53.7        100.3    0.00      2.7     41.2      29.7            7.2       173.4            173.7    0.54     0.00
       D_nicqp4_c2k    2048 29         65.1         80.2        131.1         66.2        126.7    0.00      2.7     0.00     112.5           43.7         9.8              9.7    0.98     0.00
       D_nicqp4_c2k    8192 28         51.3         73.6        129.7         54.4        125.5    0.00      2.7     0.00     449.0          175.0        16.7             17.2    0.67     0.00
         H_half_c2k     512 29         0.30          6.9         14.5         0.35          9.5    0.00     11.4      8.4       6.9            7.2       173.3            173.7    0.00     0.00
         H_half_c2k    2048 29         0.15          4.6        111.4         0.11        103.1    0.00      6.9     0.00      43.7           43.7         9.3              9.7    0.00     0.00
         H_half_c2k    8192 28          2.2          6.1          8.2          1.4         15.5    0.00      6.9     0.00     174.9          175.0        17.3             17.2    0.00     0.00
M2_qp4_burst250_c2k     512 29          2.8         33.2        127.0         11.5        102.6    0.00      8.0      8.1       9.9            7.2       170.8            173.7    0.04     0.00
M2_qp4_burst250_c2k    2048 29         -1.0         51.2        110.5        -10.5        102.3    0.00      8.4     0.00      36.6           43.7         7.9              9.7    0.13     0.00
M2_qp4_burst250_c2k    8192 28         0.05         49.7        132.4        -0.42        127.8    0.00      5.3     0.00     227.9          175.0        14.4             17.2    0.05     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         B_half_c2k     512 29 331.1      331.1       173.7     81.8      16.2          46.3          9.0             34.7       7.2     11.0          6.8         78.9
         B_half_c2k    2048 29 206.3      206.3         9.7    156.3      28.1          37.3          0.0              0.0      43.7      6.9          6.9        302.0
         B_half_c2k    8192 28 821.4      821.4        17.2    789.8       8.6          32.4          0.0              0.0     175.0      6.9          6.9       1208.0
       D_nicqp4_c2k     512 29 386.9      331.1       173.4     81.9      71.4         113.4         41.2             86.1      29.7      2.7          2.6         78.9
       D_nicqp4_c2k    2048 29 275.8      206.3         9.8    156.3      97.1         108.5          0.0              0.0     112.5      2.7          2.6        302.0
       D_nicqp4_c2k    8192 28 865.2      821.4        16.7    791.6      76.6          84.8          0.0              0.0     449.0      2.7          2.6       1208.0
         H_half_c2k     512 29 334.4      331.1       173.3     81.7      16.3          46.4          8.4             34.8       6.9     11.4          6.8         78.9
         H_half_c2k    2048 29 207.8      206.3         9.3    156.4      28.2          36.3          0.0              0.0      43.7      6.9          6.9        302.0
         H_half_c2k    8192 28 819.7      821.4        17.3    791.7       8.9          32.6          0.0              0.0     174.9      6.9          6.8       1208.0
M2_qp4_burst250_c2k     512 29 354.6      331.1       170.8     81.7      29.7          59.7          8.1             36.9       9.9      8.0          3.1         78.9
M2_qp4_burst250_c2k    2048 29 246.0      206.3         7.9    156.3      20.9          78.8          0.0              0.0      36.6      8.4          3.2        302.0
M2_qp4_burst250_c2k    8192 28 843.5      821.4        14.4    791.9      13.5          58.8          0.0              0.0     227.9      5.3          4.3       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         B_half_c2k default           6.03        32            6.90            6.87            6.91            10.97              7.19           174.99             0.63           10.91              45.88                       2.69                       3.10                3.94                       0.01                         0.52                     0.43                       0.94             NaN                  NaN                                                            NaN
       D_nicqp4_c2k default           0.00        32            2.69            2.60            2.75             2.65             29.72           449.03             1.00            2.69            1315.24                      10.71                      11.74               12.40                       0.00                        10.95                     0.41                      11.37           10.46              1265.00                                   1 flow 1GB continuous, 4 QPs
         H_half_c2k default           6.03        32            6.91            6.83            6.91            11.35              6.95           174.94             0.63           10.94              45.88                       2.46                       3.10                3.92                       0.01                         0.52                     0.18                       0.68             NaN                  NaN                                                            NaN
M2_qp4_burst250_c2k default           0.00        32            5.30            4.30            6.54             7.96              9.90           227.92             1.00            5.30             609.91                       9.10                      10.88               12.08                       0.00                         5.18                     0.47                       5.65            4.67              9025.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
