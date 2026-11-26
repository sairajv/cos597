# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_g8192_512** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.117,"burst_mb":32,"chunk_max":8192,"chunk_tail":512,"chunk_ratio":0.5}; wire C = 12.233 GB/s (job 18414232, nodes della-l08g2 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms            0     25    50    100   250   500   1000
cond                                                        
B_half_g8192_512     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_g8192_512  67.4   1.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms            0     25    50    100   250   500   1000
cond                                                        
B_half_g8192_512     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_g8192_512  74.4   1.2   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                    n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                         
B_half_g8192_512       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_g8192_512     86   4128           5.9          18.1          27.6          32.4           2.6          14.3          19.9       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

              cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_g8192_512     512 29         0.00         0.00         0.00         0.00         0.00    0.00     10.3     0.00       7.3            7.3       357.6            357.6    0.00     0.00
  B_half_g8192_512    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      9.6     0.00      31.7           31.7         9.9              9.9    0.00     0.00
  B_half_g8192_512    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      7.3     0.00     166.3          166.3        16.2             16.2    0.00     0.00
D_nicqp4_g8192_512     512 29          7.9         14.2         19.5         11.8         32.4    0.00      2.6     0.00      28.5            7.3       358.8            357.6    0.00     0.00
D_nicqp4_g8192_512    2048 29          6.4         12.7         19.9          6.5         23.1    0.00      2.7     0.00     113.9           31.7         8.5              9.9    0.00     0.00
D_nicqp4_g8192_512    8192 28         -2.5          5.2         19.4         -1.4          9.6    0.00      2.7     0.00     449.6          166.3        14.4             16.2    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

              cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_g8192_512     512 29 452.1      452.1       357.6     85.3       5.5          10.9          0.0              3.6       7.3     10.3         10.2         75.5
  B_half_g8192_512    2048 29 229.9      229.9         9.9    198.5       4.8          13.1          0.0              0.0      31.7      9.6          9.5        304.6
  B_half_g8192_512    8192 28 949.6      949.6        16.2    894.6       2.4           2.5          0.0              0.0     166.3      7.3          7.3       1211.1
D_nicqp4_g8192_512     512 29 465.5      452.1       358.8     85.5      18.1          30.7          0.0              1.5      28.5      2.6          2.6         75.5
D_nicqp4_g8192_512    2048 29 234.9      229.9         8.5    198.2      13.8          17.3          0.0              0.0     113.9      2.7          2.7        304.6
D_nicqp4_g8192_512    8192 28 946.9      949.6        14.4    895.1       2.3           2.3          0.0              0.0     449.6      2.7          2.7       1211.1

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

              cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_g8192_512 default           6.12        32            7.28            7.27            7.30            10.31              7.32           166.30             0.64           11.45              45.88                       1.54                       3.28                6.16                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
D_nicqp4_g8192_512 default           0.00        32            2.69            2.68            2.72             2.65             28.49           449.55             1.00            2.69            1353.69                      10.88                      12.20               12.41                       0.01                        11.30                     0.02                      11.31           10.79              1305.00 1 flow 1GB continuous, 4 QPs
