# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_u2048** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.117,"burst_mb":32,"chunk_max":2048,"chunk_tail":2048,"chunk_ratio":0}; wire C = 12.233 GB/s (job 18414232, nodes della-l08g2 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms               0     25    50    100   250   500   1000
cond                                                           
B_half_u2048            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_u2048         99.7  91.1  85.0   2.0   0.0   0.0   0.0
M2_qp4_burst250_u2048  62.8  40.8  20.2   0.5   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms                0     25    50    100   250   500   1000
cond                                                            
B_half_u2048             0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_u2048         100.0  93.0  86.0  19.8   0.0   0.0   0.0
M2_qp4_burst250_u2048   69.8  44.2  25.6   8.1   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                       n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                              
B_half_u2048              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_u2048            86   4128          66.3          94.4         106.2         150.1          65.7         142.5         150.1      85.0  [78.0,91.7]        0.0  [0.0,0.0]
M2_qp4_burst250_u2048     86   4128          13.4          64.0          76.8         153.2          12.2         129.7         153.2      20.2  [12.2,28.9]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

                 cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         B_half_u2048     512 29         0.00         0.00         0.00         0.00         0.00    0.00      7.8      5.0      10.2           10.2       165.3            165.3    0.00     0.00
         B_half_u2048    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0      3.6      43.0           43.0         7.9              7.9    0.00     0.00
         B_half_u2048    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     172.5          172.5        14.5             14.5    0.00     0.00
       D_nicqp4_u2048     512 29         88.0        130.4        135.3         87.9        112.5    0.00      2.6     77.8      29.8           10.2       167.8            165.3    0.59     0.00
       D_nicqp4_u2048    2048 29         63.9         68.4         71.0         66.2         78.6    0.00      2.7      2.4     111.8           43.0         8.9              7.9    0.97     0.00
       D_nicqp4_u2048    8192 28         66.3        143.8        150.1         66.2        136.7    0.00      2.7     0.00     448.7          172.5        13.2             14.5     1.0     0.00
M2_qp4_burst250_u2048     512 29         13.1        129.4        139.3         12.6        115.4    0.00     10.7      5.6       7.4           10.2       176.1            165.3    0.22     0.00
M2_qp4_burst250_u2048    2048 29         -3.2         50.8         57.8          2.6         64.0    0.00     11.8      2.5      25.5           43.0         7.8              7.9    0.14     0.00
M2_qp4_burst250_u2048    8192 28         32.3         82.9        153.2         28.1        140.5    0.00      5.2     0.00     230.9          172.5        17.0             14.5    0.25     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

                 cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         B_half_u2048     512 29 324.7      324.7       165.3    274.2      15.1          16.3          5.0              7.8      10.2      7.8          7.5         78.9
         B_half_u2048    2048 29 220.6      220.6         7.9    150.5      46.6          52.8          3.6              9.7      43.0      7.0          7.0        301.1
         B_half_u2048    8192 28 829.9      829.9        14.5    759.5      46.8          47.1          0.0              0.0     172.5      7.0          7.0       1208.0
       D_nicqp4_u2048     512 29 412.6      324.7       167.8    274.6     107.5         110.2         77.8             80.7      29.8      2.6          2.6         78.9
       D_nicqp4_u2048    2048 29 285.9      220.6         8.9    150.1     114.1         117.4          2.4              6.2     111.8      2.7          2.7        301.1
       D_nicqp4_u2048    8192 28 901.2      829.9        13.2    759.5     114.3         115.6          0.0              0.0     448.7      2.7          2.7       1208.0
M2_qp4_burst250_u2048     512 29 362.8      324.7       176.1    274.2      26.4          80.2          5.6             54.7       7.4     10.7          3.0         78.7
M2_qp4_burst250_u2048    2048 29 260.8      220.6         7.8    150.7      36.8         103.4          2.5             11.2      25.5     11.8          3.2        301.1
M2_qp4_burst250_u2048    8192 28 872.8      829.9        17.0    759.0      75.3          99.0          0.0              0.0     230.9      5.2          4.2       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

                 cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         B_half_u2048 default           6.12        32            7.00            7.00            7.01             7.75             10.18           172.48             0.60           11.61              47.22                       2.28                       3.10                6.18                     0.01                       0.52             NaN                  NaN                                                            NaN
       D_nicqp4_u2048 default           0.00        32            2.69            2.68            2.70             2.65             29.82           448.66             1.00            2.69            1336.35                      10.40                      12.25               12.38                     0.00                      11.30           10.82              1309.00                                   1 flow 1GB continuous, 4 QPs
M2_qp4_burst250_u2048 default           0.00        32            5.24            4.16            7.02            10.68              7.38           230.85             1.00            5.24             597.87                       8.99                      10.50               12.18                     0.01                       5.35            4.83              9339.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
