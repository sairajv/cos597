# Phase II per-token delta-fairness — plan p3_chunk_8192_4096 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_8192_4096)

Baseline (measured isolated fair share): **B_half_c4096** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.795,"burst_mb":32}; wire C = 11.59 GB/s (job 18399938, nodes della-l09g3 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half_c4096     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c4096  98.6  86.3  78.5  48.6   0.3   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms         0     25    50    100   250   500   1000
cond                                                     
B_half_c4096      0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c4096  100.0  95.3  84.9  52.3   3.5   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                       
B_half_c4096       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_c4096     86   4128          89.3         150.7         157.6         289.4          64.8         150.1         289.4      78.5  [70.2,86.0]        0.3  [0.0,0.9]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_c4096     512 29         0.00         0.00         0.00         0.00         0.00    0.00      7.2     17.7      10.9           10.9        93.6             93.6    0.00     0.00
  B_half_c4096    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      6.6      4.0      45.9           45.9         6.9              6.9    0.00     0.00
  B_half_c4096    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     193.2          193.2        15.6             15.6    0.00     0.00
D_nicqp4_c4096     512 29         29.4        150.3        289.4         86.8        289.4    0.00      2.7     84.8      29.6           10.9        79.9             93.6    0.54     0.01
D_nicqp4_c4096    2048 29         61.3         88.8        118.6         66.7        136.8    0.00      2.7      3.5     113.1           45.9         7.6              6.9    0.89     0.00
D_nicqp4_c4096    8192 28        121.6        131.2        266.6        123.8        253.6    0.00      2.7     0.00     446.2          193.2        14.1             15.6    0.93     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_c4096     512 29 323.5      323.5        93.6     81.9      28.6          47.4         17.7             36.2      10.9      7.2          6.5         78.9
  B_half_c4096    2048 29 224.1      224.1         6.9    151.4      51.6          61.5          4.0             14.8      45.9      6.6          6.3        305.2
  B_half_c4096    8192 28 831.6      831.6        15.6    760.8      62.7          65.2          0.0              0.0     193.2      6.3          6.1       1208.0
D_nicqp4_c4096     512 29 473.7      323.5        79.9     81.7     114.2         198.0         84.8            169.2      29.6      2.7          2.6         78.9
D_nicqp4_c4096    2048 29 286.1      224.1         7.6    150.9     117.1         163.2          3.5             50.1     113.1      2.7          2.7        305.2
D_nicqp4_c4096    8192 28 947.7      831.6        14.1    758.2     185.3         190.7          0.0              0.0     446.2      2.7          2.7       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_c4096 default           5.79        32            6.25            6.10            6.27             7.23             10.91           193.16             0.68            9.15              45.89                       2.95                       5.36                6.15                       0.01                         0.52                     0.87                       1.37             NaN                  NaN                          NaN
D_nicqp4_c4096 default           0.00        32            2.71            2.69            2.73             2.67             29.58           446.19             1.00            2.71            1399.45                      11.51                      12.23               12.39                       0.00                        11.48                     0.00                      11.48           11.03              1334.00 1 flow 1GB continuous, 4 QPs
  L_full_c4096 default           0.00        32           11.69           10.96           11.71              NaN               NaN           103.29             1.00           11.69              26.80                       3.87                       6.14                6.18                       0.01                         0.32                     0.02                       0.33             NaN                  NaN                          NaN
  L_half_c4096 default           5.79        32            6.27            6.27            6.27              NaN               NaN           192.71             0.55           11.37              26.84                       3.25                       5.61                6.14                       0.01                         0.32                     0.01                       0.32             NaN                  NaN                          NaN
   L_qp4_c4096 default           0.00        32            2.72            2.72            2.73              NaN               NaN           443.77             1.00            2.72            1330.70                      10.73                      12.07               12.39                       0.00                        11.03                     0.00                      11.07           10.77              1303.00 1 flow 1GB continuous, 4 QPs
