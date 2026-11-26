# Phase II per-token delta-fairness — plan mech (/home/sv4318/cos597/results/della_p2/raw_results/p2_mech)

Baseline (measured isolated fair share): **B_half_sl1** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.228,"burst_mb":32}; wire C = 10.455 GB/s (job 18386529, nodes della-l07g3 della-l07g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms      0     25    50    100   250   500   1000
cond                                                  
A_full_sl1     7.5   1.2   1.2   1.1   0.8   0.3   0.0
B_half_sl1     0.0   0.0   0.0   0.0   0.0   0.0   0.0
F1_nic1_sl1   18.7   1.2   1.2   1.1   0.8   0.2   0.0
F_nicqp4_sl1  15.4   1.2   1.2   1.1   0.8   0.2   0.0

## Fraction of requests with at least one violating token

delta_ms      0     25    50    100   250   500   1000
cond                                                  
A_full_sl1    20.9   1.2   1.2   1.2   1.2   1.2   0.0
B_half_sl1     0.0   0.0   0.0   0.0   0.0   0.0   0.0
F1_nic1_sl1   30.2   1.2   1.2   1.2   1.2   1.2   0.0
F_nicqp4_sl1  24.4   1.2   1.2   1.2   1.2   1.2   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

              n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                   
A_full_sl1       86   4128         -50.3           2.2         155.8         608.3         -27.6           4.1         608.3       1.2  [0.0,3.5]        0.8  [0.0,2.4]
B_half_sl1       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]
F1_nic1_sl1      86   4128         -15.4           4.0         152.2         604.7          -5.7           4.2         604.7       1.2  [0.0,3.5]        0.8  [0.0,2.4]
F_nicqp4_sl1     86   4128         -14.3           5.7         148.0         600.5          -6.3           5.6         600.5       1.2  [0.0,3.5]        0.8  [0.0,2.4]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

        cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  A_full_sl1     512 29         -6.3         0.36          4.1        -20.4          6.8    0.00     11.9      8.5       6.6           12.1       182.0             82.4    0.00     0.00
  A_full_sl1    2048 29        -26.5          1.4        608.3        -27.2        599.6    0.00     12.1      2.6      25.3           50.5         8.8              6.6    0.03     0.02
  A_full_sl1    8192 28       -119.2          3.6          8.5       -123.4          2.7    0.00     11.9     0.00     101.4          222.5        16.4             14.7    0.00     0.00
  B_half_sl1     512 29         0.00         0.00         0.00         0.00         0.00    0.00      6.5      9.5      12.1           12.1        82.4             82.4    0.00     0.00
  B_half_sl1    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      6.0     11.0      50.5           50.5         6.6              6.6    0.00     0.00
  B_half_sl1    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      5.4     0.00     222.5          222.5        14.7             14.7    0.00     0.00
 F1_nic1_sl1     512 29         -1.8          3.6          8.4         -3.7          9.7    0.00      6.0     10.7      13.1           12.1        85.3             82.4    0.00     0.00
 F1_nic1_sl1    2048 29         -3.2          3.2        604.7         -3.6        596.0    0.00      6.1      2.2      50.2           50.5         5.1              6.6    0.03     0.02
 F1_nic1_sl1    8192 28        -23.5         0.41          3.5        -26.0         0.92    0.00      6.1     0.00     198.6          222.5        13.2             14.7    0.00     0.00
F_nicqp4_sl1     512 29         -3.5          3.6         10.8         -5.2         12.1    0.00      6.0      7.5      13.1           12.1        86.3             82.4    0.00     0.00
F_nicqp4_sl1    2048 29         -4.1          1.8        600.5         -5.3        591.8    0.00      6.1      2.4      50.1           50.5        11.5              6.6    0.03     0.02
F_nicqp4_sl1    8192 28        -21.0        -0.88          6.3        -26.2         0.55    0.00      6.1     0.00     198.6          222.5        15.0             14.7    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

        cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  A_full_sl1     512 29 301.8      434.1       182.0     80.8      15.2          36.5          8.5             29.9       6.6     11.9         11.4         78.9
  A_full_sl1    2048 29 202.6      233.2         8.8    150.4      31.2          39.5          2.6             14.0      25.3     12.1         11.1        305.2
  A_full_sl1    8192 28 817.7      928.3        16.4    713.3      66.7          72.0          0.0              0.0     101.4     11.9         11.3       1208.0
  B_half_sl1     512 29 434.1      434.1        82.4     80.9      20.6         172.1          9.5            158.9      12.1      6.5          6.0         78.9
  B_half_sl1    2048 29 233.2      233.2         6.6    150.5      61.9          84.5         11.0             28.4      50.5      6.0          5.4        305.2
  B_half_sl1    8192 28 928.3      928.3        14.7    713.4     189.6         190.9          0.0              0.0     222.5      5.4          5.4       1208.0
 F1_nic1_sl1     512 29 396.5      434.1        85.3     80.7      23.8         134.4         10.7            121.3      13.1      6.0          6.0         78.9
 F1_nic1_sl1    2048 29 226.1      233.2         5.1    150.3      52.4          71.9          2.2             21.8      50.2      6.1          6.0        305.2
 F1_nic1_sl1    8192 28 913.2      928.3        13.2    713.2     163.9         165.3          0.0              0.0     198.6      6.1          6.1       1208.0
F_nicqp4_sl1     512 29 400.2      434.1        86.3     80.9      20.6         134.3          7.5            121.2      13.1      6.0          6.0         78.7
F_nicqp4_sl1    2048 29 226.0      233.2        11.5    150.2      52.8          71.2          2.4             21.2      50.1      6.1          6.0        305.1
F_nicqp4_sl1    8192 28 914.0      928.3        15.0    713.1     164.1         165.7          0.0              0.0     198.6      6.1          6.0       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

        cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  A_full_sl1 default           0.00        32           11.91           11.27           11.96            11.93              6.61           101.45             1.00           11.91              45.90                       3.11                       9.84               11.87                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
  B_half_sl1 default           5.23        32            5.43            5.38            5.43             6.51             12.12           222.46             0.48           11.19              45.90                       3.11                       5.40                5.53                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
 F1_nic1_sl1 default           0.00        32            6.09            6.05            6.10             6.03             13.07           198.59             1.00            6.09            1304.17                      10.76                      10.97               12.42                       0.00                        10.84                     0.00                      10.85           10.38              1256.00  1 flow 1GB continuous, 1 QP
F_nicqp4_sl1 default           0.00        32            6.08            6.03            6.09             6.03             13.06           198.61             1.00            6.08            1300.56                      10.72                      10.95               12.42                       0.00                        10.82                     0.00                      10.82           10.35              1252.00 1 flow 1GB continuous, 4 QPs
