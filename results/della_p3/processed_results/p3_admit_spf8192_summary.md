# Phase II per-token delta-fairness — plan p3_admit (/home/sv4318/cos597/results/della_p3/raw_results/p3_admit)

Baseline (measured isolated fair share): **B_half_spf8192** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.119,"burst_mb":32}; wire C = 12.238 GB/s (job 18404266, nodes della-l09g3 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms          0     25    50    100   250   500   1000
cond                                                      
A_full_spf8192     6.3   0.0   0.0   0.0   0.0   0.0   0.0
B_half_spf8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_spf8192  97.3  88.9  87.3  62.6  43.9   0.8   0.0
H_half_spf8192    60.3   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms          0     25    50    100   250   500   1000
cond                                                      
A_full_spf8192    17.4   0.0   0.0   0.0   0.0   0.0   0.0
B_half_spf8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_spf8192  97.7  91.9  90.7  65.1  46.5   2.3   0.0
H_half_spf8192    70.9   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                  n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                           
A_full_spf8192       86   4128         -28.8           1.0           3.9           6.3         -22.1           1.6           5.7       0.0    [0.0,0.0]        0.0    [0.0,0.0]
B_half_spf8192       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4_spf8192     86   4128         241.1         303.4         446.0         676.7         224.6         308.5         676.7      87.3  [80.5,92.9]       43.9  [34.5,53.5]
H_half_spf8192       86   4128           0.4          13.7          15.9          19.4           0.5           7.6          15.2       0.0    [0.0,0.0]        0.0    [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

            cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  A_full_spf8192     512 29         -2.4         0.62          5.7        -13.0          6.3    0.00     11.9      8.3       6.6            6.9        75.9             91.5    0.00     0.00
  A_full_spf8192    2048 29        -21.2        -0.22          3.9        -22.2          3.9    0.00     12.1      2.3      25.2           43.3         8.2              8.1    0.00     0.00
  A_full_spf8192    8192 28        -89.5         0.11          3.8        -89.8          3.8    0.00     11.9     0.00     101.1          190.3        14.6             14.4    0.00     0.00
  B_half_spf8192     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.4      8.0       6.9            6.9        91.5             91.5    0.00     0.00
  B_half_spf8192    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0      7.1      43.3           43.3         8.1              8.1    0.00     0.00
  B_half_spf8192    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     190.3          190.3        14.4             14.4    0.00     0.00
D_nicqp4_spf8192     512 29        243.6        283.0        676.7        243.8        676.6    0.00      2.7    238.4      29.6            6.9        78.2             91.5    0.80     0.48
D_nicqp4_spf8192    2048 29         65.9        303.3        322.0         67.1        324.2    0.00      2.7      4.1     112.3           43.3         7.2              8.1    0.84     0.20
D_nicqp4_spf8192    8192 28        248.3        259.4        676.4        253.3        676.5    0.00      2.7     0.00     444.0          190.3        15.6             14.4    0.99     0.65
  H_half_spf8192     512 29         0.92          6.3         14.7         0.53         19.0    0.00     11.3      8.4       7.0            6.9        80.5             91.5    0.00     0.00
  H_half_spf8192    2048 29         0.40          5.5         11.8         0.47         19.2    0.00      7.0      3.7      43.3           43.3         9.8              8.1    0.00     0.00
  H_half_spf8192    8192 28         0.33          6.9         15.2         0.40         19.4    0.00      6.3     0.00     190.3          190.3        13.6             14.4    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

            cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  A_full_spf8192     512 29  299.3      395.9        75.9     81.1      14.9          35.6          8.3             29.0       6.6     11.9         11.8         78.9
  A_full_spf8192    2048 29  200.3      220.5         8.2    150.5      28.3          39.1          2.3             13.8      25.2     12.1         11.9        305.2
  A_full_spf8192    8192 28  813.7      909.9        14.6    714.4      65.7          66.4          0.0              0.0     101.1     11.9         11.9       1208.0
  B_half_spf8192     512 29  395.9      395.9        91.5     81.0      14.9         126.5          8.0            115.5       6.9     11.4          6.9         78.9
  B_half_spf8192    2048 29  220.5      220.5         8.1    150.9      50.4          62.6          7.1             14.6      43.3      7.0          6.4        305.2
  B_half_spf8192    8192 28  909.9      909.9        14.4    714.1     156.6         157.0          0.0              0.0     190.3      6.3          6.3       1208.0
D_nicqp4_spf8192     512 29  677.2      395.9        78.2     80.8     266.9         406.6        238.4            377.4      29.6      2.7          2.6         78.9
D_nicqp4_spf8192    2048 29  285.8      220.5         7.2    150.3     116.2         369.3          4.1            256.6     112.3      2.7          2.7        305.2
D_nicqp4_spf8192    8192 28 1147.9      909.9        15.6    714.0     410.1         412.4          0.0              0.0     444.0      2.7          2.7       1208.0
  H_half_spf8192     512 29  390.6      395.9        80.5     80.9      15.3         126.6          8.4            115.7       7.0     11.3          7.1         78.9
  H_half_spf8192    2048 29  219.2      220.5         9.8    150.8      47.1          62.7          3.7             14.7      43.3      7.0          6.4        305.2
  H_half_spf8192    8192 28  900.6      909.9        13.6    714.2     156.7         157.0          0.0              0.0     190.3      6.3          6.3       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
   A_full_spf8192 default           0.00        32           11.95           11.90           11.98            11.94              6.60           101.10             1.00           11.95              45.88                       3.11                      10.37               12.19                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
   B_half_spf8192 default           6.12        32            6.35            6.34            6.35            11.36              6.95           190.34             0.54           11.70              45.88                       3.25                       6.25                6.50                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
 D_nicqp4_spf8192 default           0.00        32            2.72            2.71            2.74             2.66             29.61           443.96             1.00            2.72            1387.67                      11.20                      12.25               12.39                       0.00                        11.41                     0.01                      11.41           10.90              1319.00 1 flow 1GB continuous, 4 QPs
   H_half_spf8192 default           6.12        32            6.35            6.34            6.35            11.33              6.96           190.35             0.54           11.69              45.88                       3.11                       6.25                6.50                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
S_default_spf8192 default           0.00        32           11.96           11.85           11.98            11.93              6.67           101.02             1.00           11.96              14.94                       3.58                      10.71               11.91                       0.01                         0.37                     0.01                       0.37             NaN                  NaN                          NaN
