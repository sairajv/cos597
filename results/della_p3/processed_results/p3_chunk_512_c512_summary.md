# Phase II per-token delta-fairness — plan p3_chunk_512 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_512)

Baseline (measured isolated fair share): **B_half_c512** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.12,"burst_mb":32}; wire C = 12.239 GB/s (job 18399940, nodes della-l09g3 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms       0     25    50    100   250   500   1000
cond                                                   
B_half_c512     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c512  91.9  17.4   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms       0     25    50    100   250   500   1000
cond                                                   
B_half_c512     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c512  93.0  26.7   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

               n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                    
B_half_c512       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_c512     86   4128          14.1          29.1          31.3          35.6           7.8          25.2          35.6       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

         cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_c512     512 29         0.00         0.00         0.00         0.00         0.00    0.00     10.4      2.9       7.2            7.2       366.4            366.4    0.00     0.00
  B_half_c512    2048 29         0.00         0.00         0.00         0.00         0.00    0.00     11.1     0.00      27.3           27.3        10.2             10.2    0.00     0.00
  B_half_c512    8192 28         0.00         0.00         0.00         0.00         0.00    0.00     11.2     0.00     108.0          108.0        16.7             16.7    0.00     0.00
D_nicqp4_c512     512 29         12.9         24.2         29.7         19.2         33.0    0.00      2.6      3.1      27.7            7.2       368.5            366.4    0.00     0.00
D_nicqp4_c512    2048 29          7.8         14.8         27.7          9.7         29.9    0.00      2.7     0.00     112.8           27.3        10.0             10.2    0.00     0.00
D_nicqp4_c512    8192 28          3.5         18.1         35.6         16.6         33.2    0.00      2.7     0.00     450.4          108.0        14.6             16.7    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

         cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_c512     512 29  535.5      535.5       366.4    156.7      10.0          12.5          2.9              5.9       7.2     10.4         10.1         75.5
  B_half_c512    2048 29  209.2      209.2        10.2    190.8       8.1          12.2          0.0              0.0      27.3     11.1         11.0        302.0
  B_half_c512    8192 28 1047.5     1047.5        16.7   1010.7       8.5           8.7          0.0              0.0     108.0     11.2         11.1       1208.0
D_nicqp4_c512     512 29  559.4      535.5       368.5    156.8      29.2          34.5          3.1              7.2      27.7      2.6          2.6         75.5
D_nicqp4_c512    2048 29  221.5      209.2        10.0    191.6      17.8          29.9          0.0              0.0     112.8      2.7          2.7        302.0
D_nicqp4_c512    8192 28 1059.1     1047.5        14.6   1010.4      28.5          30.5          0.0              0.0     450.4      2.7          2.7       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

         cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_c512 default           6.12        32           11.18           11.15           11.20            10.39              7.18           108.04             0.99           11.31              45.88                       1.49                       1.70                2.31                       0.01                         0.52                     0.01                       0.51             NaN                  NaN                          NaN
D_nicqp4_c512 default           0.00        32            2.68            2.67            2.70             2.64             27.73           450.43             1.00            2.68            1371.94                      11.34                      12.12               12.36                       0.00                        11.38                     0.00                      11.38           10.92              1321.00 1 flow 1GB continuous, 4 QPs
  L_full_c512 default           0.00        32           11.65           11.64           11.66              NaN               NaN           103.68             1.00           11.65              26.78                       0.77                       1.53                2.01                       0.01                         0.31                     0.01                       0.31             NaN                  NaN                          NaN
  L_half_c512 default           6.12        32           11.15           11.14           11.19              NaN               NaN           108.37             0.99           11.27              26.78                       0.77                       1.53                2.30                       0.01                         0.31                     0.01                       0.31             NaN                  NaN                          NaN
   L_qp4_c512 default           0.00        32            2.68            2.66            2.70              NaN               NaN           450.71             1.00            2.68            1354.44                      11.09                      12.02               12.35                       0.00                        11.15                     0.00                      11.16           10.93              1322.00 1 flow 1GB continuous, 4 QPs
