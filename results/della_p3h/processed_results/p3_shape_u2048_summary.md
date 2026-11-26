# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_u2048** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.109,"burst_mb":32,"chunk_max":2048,"chunk_tail":2048}; wire C = 12.219 GB/s (job 18409637, nodes della-l08g1 della-l08g2).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms               0     25    50    100   250   500   1000
cond                                                           
B_half_u2048            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_u2048         88.0  78.3  71.2  10.2   0.0   0.0   0.0
M2_qp4_burst250_u2048  50.4  29.4  19.0   0.7   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms               0     25    50    100   250   500   1000
cond                                                           
B_half_u2048            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_u2048         88.4  80.2  72.1  22.1   0.0   0.0   0.0
M2_qp4_burst250_u2048  54.7  33.7  23.3   5.8   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                       n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                              
B_half_u2048              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_u2048            86   4128          67.5         102.7         166.5         195.1          67.7         142.5         151.7      71.2  [62.4,79.9]        0.0  [0.0,0.0]
M2_qp4_burst250_u2048     86   4128           0.5          59.6          97.9         149.3           0.3          61.5         149.3      19.0  [11.6,28.3]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

                 cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         B_half_u2048     512 29         0.00         0.00         0.00         0.00         0.00    0.00      7.5      5.1      10.5           10.5       168.1            168.1    0.00     0.00
         B_half_u2048    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0      6.6      43.1           43.1         8.7              8.7    0.00     0.00
         B_half_u2048    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     172.8          172.8        15.1             15.1    0.00     0.00
       D_nicqp4_u2048     512 29         35.3        132.2        138.8         39.4        121.9    0.00      2.6     78.1      29.9           10.5       157.1            168.1    0.48     0.00
       D_nicqp4_u2048    2048 29         65.8         73.8         85.2         64.6         85.7    0.00      2.6      2.5     113.9           43.1         8.7              8.7    0.80     0.00
       D_nicqp4_u2048    8192 28         73.7        145.4        151.7         71.6        195.1    0.00      2.6     0.00     460.9          172.8        16.2             15.1    0.86     0.00
M2_qp4_burst250_u2048     512 29          1.4         52.8        136.1          1.3        112.2    0.00     11.0      7.9       7.2           10.5       159.7            168.1    0.11     0.00
M2_qp4_burst250_u2048    2048 29         -1.5         58.7         60.9        -10.7         60.8    0.00      4.5      2.9      66.5           43.1         7.1              8.7    0.15     0.00
M2_qp4_burst250_u2048    8192 28          4.5         59.0        149.3         -6.6        137.8    0.00      5.0     0.00     240.3          172.8        14.7             15.1    0.32     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

                 cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         B_half_u2048     512 29 499.8      499.8       168.1    180.8      15.3          84.2          5.1             75.9      10.5      7.5          7.0         78.9
         B_half_u2048    2048 29 221.7      221.7         8.7    150.8      52.1          91.3          6.6             15.4      43.1      7.0          5.7        301.1
         B_half_u2048    8192 28 837.8      837.8        15.1    758.5      46.5         120.6          0.0              0.0     172.8      7.0          5.2       1208.0
       D_nicqp4_u2048     512 29 423.7      499.8       157.1    274.1     110.1         115.0         78.1             85.3      29.9      2.6          2.4         78.9
       D_nicqp4_u2048    2048 29 291.6      221.7         8.7    150.4     117.2         129.1          2.5              6.5     113.9      2.6          2.5        301.1
       D_nicqp4_u2048    8192 28 910.8      837.8        16.2    758.0     118.7         121.1          0.0              0.0     460.9      2.6          2.5       1208.0
M2_qp4_burst250_u2048     512 29 333.1      499.8       159.7    274.4      15.4          53.0          7.9             45.8       7.2     11.0          3.1         78.9
M2_qp4_burst250_u2048    2048 29 275.2      221.7         7.1    150.3      68.9         104.8          2.9              9.0      66.5      4.5          3.0        301.1
M2_qp4_burst250_u2048    8192 28 848.8      837.8        14.7    758.3      51.1         101.9          0.0              0.0     240.3      5.0          4.2       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

                 cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         B_half_u2048 default           6.11        32            6.99            5.22            7.00             7.49             10.52           172.80             0.68           10.22              47.22                       2.28                       3.10                6.18                       0.02                         0.53                     0.16                       0.67             NaN                  NaN                                                            NaN
       D_nicqp4_u2048 default           0.00        32            2.62            2.53            2.66             2.64             29.86           460.93             1.00            2.62            1336.35                      10.40                      12.25               12.38                       0.00                        10.66                     0.00                      10.65           10.38              1256.00                                   1 flow 1GB continuous, 4 QPs
M2_qp4_burst250_u2048 default           0.00        32            5.03            4.23            6.62            10.99              7.18           240.29             1.00            5.03             597.87                       8.99                      10.50               12.18                       0.04                         5.08                     0.02                       5.07            4.54              8775.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
