# Phase II per-token delta-fairness — plan p3_chunk_8192_4096 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_8192_4096)

Baseline (measured isolated fair share): **B_half_c8192** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.795,"burst_mb":32}; wire C = 11.59 GB/s (job 18399938, nodes della-l09g3 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half_c8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c8192  97.3  88.5  86.0  62.9  28.2   0.8   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half_c8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c8192  97.7  91.9  89.5  65.1  32.6   2.3   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                         
B_half_c8192       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4_c8192     86   4128         237.7         294.3         434.7         677.6         222.4         297.3         677.6      86.0  [79.1,91.9]       28.2  [20.5,36.9]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_c8192     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.4      8.1       6.9            6.9        79.2             79.2    0.00     0.00
  B_half_c8192    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      6.7      4.6      45.7           45.7         9.7              9.7    0.00     0.00
  B_half_c8192    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.0     0.00     200.9          200.9        13.8             13.8    0.00     0.00
D_nicqp4_c8192     512 29        243.5        270.2        677.6        249.5        669.4    0.00      2.7    238.6      29.5            6.9        76.6             79.2    0.76     0.48
D_nicqp4_c8192    2048 29         65.2        296.7        303.4         66.9        304.2    0.00      2.7      3.0     112.5           45.7         9.2              9.7    0.84     0.17
D_nicqp4_c8192    8192 28        238.6        256.8        677.0        241.3        677.0    0.00      2.7     0.00     443.7          200.9        15.1             13.8    0.99     0.19

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_c8192     512 29  401.7      401.7        79.2     81.6      15.0         137.0          8.1            125.5       6.9     11.4          6.7         78.9
  B_half_c8192    2048 29  221.8      221.8         9.7    151.0      50.3          73.7          4.6             23.1      45.7      6.7          6.0        305.2
  B_half_c8192    8192 28  910.1      910.1        13.8    714.4     167.6         168.1          0.0              0.0     200.9      6.0          6.0       1208.0
D_nicqp4_c8192     512 29  671.7      401.7        76.6     81.1     266.9         404.9        238.6            375.7      29.5      2.7          2.6         78.9
D_nicqp4_c8192    2048 29  287.6      221.8         9.2    150.5     117.4         370.2          3.0            258.2     112.5      2.7          2.7        305.2
D_nicqp4_c8192    8192 28 1151.2      910.1        15.1    714.2     409.5         413.7          0.0              0.0     443.7      2.7          2.7       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_c8192 default           5.79        32            6.01            6.01            6.01            11.36              6.94           200.89             0.52           11.66              46.01                       3.16                       5.93                6.26                       0.01                         0.52                     0.03                       0.53             NaN                  NaN                          NaN
D_nicqp4_c8192 default           0.00        32            2.72            2.71            2.74             2.67             29.51           443.72             1.00            2.72            1354.32                      10.92                      12.26               12.40                       0.00                        11.27                     0.00                      11.30           10.79              1306.00 1 flow 1GB continuous, 4 QPs
  L_full_c8192 default           0.00        32           10.86           10.83           11.43              NaN               NaN           111.20             1.00           10.86              26.90                       5.53                       9.91               11.41                       0.01                         0.32                     0.11                       0.43             NaN                  NaN                          NaN
  L_half_c8192 default           5.79        32            6.01            6.01            6.01              NaN               NaN           200.86             0.52           11.62              26.82                       4.85                       5.92                6.18                       0.01                         0.32                     0.12                       0.43             NaN                  NaN                          NaN
   L_qp4_c8192 default           0.00        32            2.73            2.73            2.74              NaN               NaN           442.11             1.00            2.73            1264.53                      10.72                      11.77               12.39                       0.00                        10.40                     0.13                      10.69           10.24              1239.00 1 flow 1GB continuous, 4 QPs
