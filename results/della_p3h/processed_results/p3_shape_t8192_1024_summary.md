# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_t8192_1024** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.109,"burst_mb":32,"chunk_max":8192,"chunk_tail":1024}; wire C = 12.219 GB/s (job 18409637, nodes della-l08g1 della-l08g2).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms                    0     25    50    100   250   500   1000
cond                                                                
B_half_t8192_1024            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_t8192_1024         97.7  91.4  73.6  65.0  48.6   2.1   0.0
M2_qp4_burst250_t8192_1024  44.0  18.2   6.9   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms                    0     25    50    100   250   500   1000
cond                                                                
B_half_t8192_1024            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_t8192_1024         97.7  93.0  77.9  67.4  53.5   5.8   0.0
M2_qp4_burst250_t8192_1024  51.2  20.9   7.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                            n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                                     
B_half_t8192_1024              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4_t8192_1024            86   4128         248.9         437.5         611.5         749.6         220.7         564.3         749.6      73.6  [65.2,81.5]       48.6  [37.4,57.9]
M2_qp4_burst250_t8192_1024     86   4128          -1.7          62.7          95.5          95.9          -1.9          65.0          84.2       6.9   [2.2,12.5]        0.0    [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

                      cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         B_half_t8192_1024     512 29         0.00         0.00         0.00         0.00         0.00    0.00      7.2     14.5      11.0           11.0       100.5            100.5    0.00     0.00
         B_half_t8192_1024    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00      35.8           35.8         8.6              8.6    0.00     0.00
         B_half_t8192_1024    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.4     0.00     190.6          190.6        15.3             15.3    0.00     0.00
       D_nicqp4_t8192_1024     512 29        219.8        388.6        678.0        275.5        678.0    0.00      2.6    277.0      29.9           11.0        99.7            100.5    0.80     0.58
       D_nicqp4_t8192_1024    2048 29         36.5        231.1        586.8         39.6        582.3    0.00      2.7     0.00     114.2           35.8         6.4              8.6    0.41     0.03
       D_nicqp4_t8192_1024    8192 28        257.0        407.2        749.6        257.2        738.8    0.00      2.7     0.00     451.4          190.6        13.6             15.3     1.0     0.87
M2_qp4_burst250_t8192_1024     512 29          4.0         44.2         84.2          3.6         95.9    0.00     11.0      6.5       7.2           11.0       101.1            100.5    0.10     0.00
M2_qp4_burst250_t8192_1024    2048 29        -0.54         29.0         31.2         -1.2         37.5    0.00      5.5     0.00      55.0           35.8         6.4              8.6    0.00     0.00
M2_qp4_burst250_t8192_1024    8192 28        -12.4         36.7         84.0        -28.3         95.8    0.00      8.9     0.00     136.0          190.6        14.9             15.3    0.10     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

                      cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         B_half_t8192_1024     512 29  311.9      311.9       100.5    181.1      25.7          28.1         14.5             17.2      11.0      7.2          6.9         78.7
         B_half_t8192_1024    2048 29  207.8      207.8         8.6    163.3      23.8          29.6          0.0              0.0      35.8      8.5          8.1        305.1
         B_half_t8192_1024    8192 28  821.4      821.4        15.3    736.6      56.8          58.1          0.0              0.0     190.6      6.4          6.3       1211.2
       D_nicqp4_t8192_1024     512 29  592.2      311.9        99.7    180.4     308.0         317.2        277.0            287.6      29.9      2.6          2.2         78.9
       D_nicqp4_t8192_1024    2048 29  247.0      207.8         6.4    163.0      62.6         266.7          0.0            151.7     114.2      2.7          2.5        305.2
       D_nicqp4_t8192_1024    8192 28 1093.0      821.4        13.6    736.4     316.6         379.3          0.0              0.0     451.4      2.7          2.4       1211.4
M2_qp4_burst250_t8192_1024     512 29  319.3      311.9       101.1    181.4      21.5          69.6          6.5             48.1       7.2     11.0          3.0         78.6
M2_qp4_burst250_t8192_1024    2048 29  222.7      207.8         6.4    163.1      26.8          51.1          0.0              0.2      55.0      5.5          3.1        304.9
M2_qp4_burst250_t8192_1024    8192 28  819.7      821.4        14.9    736.5      25.5         115.9          0.0              0.0     136.0      8.9          4.8       1211.1

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

                      cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         B_half_t8192_1024 default           6.11        32            6.35            6.32            6.36             7.16             11.00           190.64             0.57           11.05              47.19                       2.11                       6.21                6.51                       0.02                         0.53                     0.01                       0.52             NaN                  NaN                                                            NaN
       D_nicqp4_t8192_1024 default           0.00        32            2.68            2.36            2.70             2.64             29.88           451.40             1.00            2.68            1289.46                      10.63                      12.11               12.41                       0.03                        10.68                     0.00                      10.59           10.14              1226.00                                   1 flow 1GB continuous, 4 QPs
M2_qp4_burst250_t8192_1024 default           0.00        32            8.91            4.81           11.96            10.99              7.15           135.96             1.00            8.91             623.83                       9.28                      10.75               12.41                       0.00                         5.27                     0.00                       5.27            4.76              9197.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
