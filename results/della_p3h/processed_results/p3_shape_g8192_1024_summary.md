# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_g8192_1024** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.117,"burst_mb":32,"chunk_max":8192,"chunk_tail":1024,"chunk_ratio":0.5}; wire C = 12.233 GB/s (job 18414232, nodes della-l08g2 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms                    0     25    50    100   250   500   1000
cond                                                                
B_half_g8192_1024            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_g8192_1024         95.5  43.5   0.7   0.5   0.2   0.0   0.0
M2_qp4_burst250_g8192_1024  73.8  12.9   0.7   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms                    0     25    50    100   250   500   1000
cond                                                                
B_half_g8192_1024            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_g8192_1024         98.8  55.8   3.5   1.2   1.2   0.0   0.0
M2_qp4_burst250_g8192_1024  80.2  17.4   1.2   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                            n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                                 
B_half_g8192_1024              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_g8192_1024            86   4128          21.9          37.9          45.5         310.1          19.0          44.9         310.1       0.7  [0.0,2.0]        0.2  [0.0,0.5]
M2_qp4_burst250_g8192_1024     86   4128           5.8          31.1          47.2          53.4           4.9          29.6          53.4       0.7  [0.0,2.1]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

                      cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         B_half_g8192_1024     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.2      2.9       7.0            7.0       320.9            320.9    0.00     0.00
         B_half_g8192_1024    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00      35.9           35.9         8.8              8.8    0.00     0.00
         B_half_g8192_1024    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      7.1     0.00     170.3          170.3        17.7             17.7    0.00     0.00
       D_nicqp4_g8192_1024     512 29         19.2         32.0         91.7         22.1         69.3    0.00      2.6     10.8      29.8            7.0       321.3            320.9    0.00     0.00
       D_nicqp4_g8192_1024    2048 29         33.2         43.2        310.1         32.9        307.6    0.00      2.7     0.00     112.8           35.9         9.6              8.8    0.02     0.01
       D_nicqp4_g8192_1024    8192 28          1.8         20.0         53.8         17.8         40.9    0.00      2.7     0.00     449.0          170.3        13.8             17.7    0.00     0.00
M2_qp4_burst250_g8192_1024     512 29          4.4         17.3         29.1          5.8         41.6    0.00     11.6      2.7       6.8            7.0       324.3            320.9    0.00     0.00
M2_qp4_burst250_g8192_1024    2048 29          6.9         30.6         53.4         15.4         53.0    0.00      5.0     0.00      61.4           35.9         7.9              8.8    0.02     0.00
M2_qp4_burst250_g8192_1024    8192 28          4.9         15.4         20.4          5.6         20.4    0.00      5.9     0.00     206.4          170.3        17.7             17.7    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

                      cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         B_half_g8192_1024     512 29 415.4      415.4       320.9     81.3       9.8          16.2          2.9              9.2       7.0     11.2         11.0         78.9
         B_half_g8192_1024    2048 29 208.2      208.2         8.8    190.7       4.4          11.5          0.0              0.0      35.9      8.5          8.4        304.1
         B_half_g8192_1024    8192 28 919.2      919.2        17.7    856.4       2.3           2.5          0.0              0.0     170.3      7.1          7.1       1210.9
       D_nicqp4_g8192_1024     512 29 447.0      415.4       321.3     81.3      40.6          42.7         10.8             12.9      29.8      2.6          2.6         78.9
       D_nicqp4_g8192_1024    2048 29 245.8      208.2         9.6    181.1      41.8          48.4          0.0              0.0     112.8      2.7          2.7        304.1
       D_nicqp4_g8192_1024    8192 28 920.1      919.2        13.8    856.8      21.7          22.9          0.0              0.0     449.0      2.7          2.7       1210.9
M2_qp4_burst250_g8192_1024     512 29 418.2      415.4       324.3     81.3      14.9          36.0          2.7             11.4       6.8     11.6          3.1         78.9
M2_qp4_burst250_g8192_1024    2048 29 225.4      208.2         7.9    181.5      30.3          34.7          0.0              0.0      61.4      5.0          3.2        304.1
M2_qp4_burst250_g8192_1024    8192 28 923.3      919.2        17.7    858.1       2.6          14.0          0.0              0.0     206.4      5.9          4.9       1210.9

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

                      cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         B_half_g8192_1024 default           6.12        32            7.11            7.11            7.11            11.19              7.05           170.27             0.62           11.47              45.88                       1.55                       3.56                6.16                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                            NaN
       D_nicqp4_g8192_1024 default           0.00        32            2.70            2.69            2.71             2.65             29.80           449.02             1.00            2.70            1343.75                      10.74                      12.10               12.47                       0.01                        11.19                     0.01                      11.19           10.67              1291.00                                   1 flow 1GB continuous, 4 QPs
M2_qp4_burst250_g8192_1024 default           0.00        32            5.87            4.92            7.39            11.60              6.80           206.39             1.00            5.87             631.93                       9.46                      11.02               12.39                       0.00                         5.35                     0.00                       5.35            4.85              9365.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
