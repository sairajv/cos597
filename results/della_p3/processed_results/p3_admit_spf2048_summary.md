# Phase II per-token delta-fairness — plan p3_admit (/home/sv4318/cos597/results/della_p3/raw_results/p3_admit)

Baseline (measured isolated fair share): **B_half_spf2048** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.119,"burst_mb":32}; wire C = 12.238 GB/s (job 18404266, nodes della-l09g3 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms          0     25    50    100   250   500   1000
cond                                                      
A_full_spf2048    19.5   1.2   1.2   1.2   0.0   0.0   0.0
B_half_spf2048     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_spf2048  98.4  89.1  68.3   0.5   0.0   0.0   0.0
H_half_spf2048    44.4   0.2   0.1   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
A_full_spf2048     39.5   1.2   1.2   1.2   0.0   0.0   0.0
B_half_spf2048      0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_spf2048  100.0  95.3  75.6   5.8   0.0   0.0   0.0
H_half_spf2048     66.3   1.2   1.2   1.2   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                  n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                         
A_full_spf2048       86   4128          -8.6           4.3         164.1         222.5          -2.7           7.9         222.5       1.2    [0.0,3.5]        0.0  [0.0,0.0]
B_half_spf2048       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_spf2048     86   4128          64.1          82.2          98.3         144.5          53.9         115.3         144.5      68.3  [60.0,77.0]        0.0  [0.0,0.0]
H_half_spf2048       86   4128          -0.2           8.1          19.9         125.8           0.1           8.1         125.8       0.1    [0.0,0.6]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

            cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  A_full_spf2048     512 29        -0.13          4.5        222.5         -4.7        222.5    0.00     11.8      8.4       6.7            7.1        57.8             12.9    0.03     0.00
  A_full_spf2048    2048 29        -18.1          4.2         15.7        -18.3         17.1    0.00     11.4     0.00      26.5           43.1         6.7              8.1    0.00     0.00
  A_full_spf2048    8192 28         -2.2          4.7          7.9         -8.1          5.0    0.00     11.9     0.00     101.7          172.3        13.5             14.7    0.00     0.00
  B_half_spf2048     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.2     10.4       7.1            7.1        12.9             12.9    0.00     0.00
  B_half_spf2048    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00      43.1           43.1         8.1              8.1    0.00     0.00
  B_half_spf2048    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     172.3          172.3        14.7             14.7    0.00     0.00
D_nicqp4_spf2048     512 29         20.4         63.6        144.5         62.0        144.5    0.00      2.7     44.2      29.6            7.1        52.3             12.9    0.50     0.00
D_nicqp4_spf2048    2048 29         67.9         81.0        126.1         68.4        121.6    0.00      2.7     0.00     111.7           43.1         9.6              8.1    0.94     0.00
D_nicqp4_spf2048    8192 28         55.7         76.7        121.5         59.0         98.6    0.00      2.7     0.00     446.7          172.3        13.5             14.7    0.61     0.00
  H_half_spf2048     512 29         0.09          5.9          8.7        -0.65         11.4    0.00     11.0     10.1       7.1            7.1        53.0             12.9    0.00     0.00
  H_half_spf2048    2048 29        -0.12          2.5         20.3        -0.35         21.2    0.00      7.0     0.00      43.1           43.1         6.9              8.1    0.00     0.00
  H_half_spf2048    8192 28          1.3          8.1        125.8         0.13        102.6    0.00      7.0     0.00     172.4          172.3        14.6             14.7    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

            cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  A_full_spf2048     512 29 325.3      324.2        57.8     81.8      15.1          32.2          8.4             25.5       6.7     11.8         11.7         78.7
  A_full_spf2048    2048 29 186.8      208.5         6.7    157.1      10.9          21.0          0.0              0.0      26.5     11.4         11.3        302.0
  A_full_spf2048    8192 28 824.3      825.5        13.5    792.2       5.9          18.9          0.0              0.0     101.7     11.9         11.8       1208.0
  B_half_spf2048     512 29 324.2      324.2        12.9    279.7      17.2          46.9         10.4             33.9       7.1     11.2          5.7         78.9
  B_half_spf2048    2048 29 208.5      208.5         8.1    157.5      27.5          37.2          0.0              0.0      43.1      7.0          7.0        302.0
  B_half_spf2048    8192 28 825.5      825.5        14.7    790.6      10.0          37.9          0.0              0.0     172.3      7.0          7.0       1208.0
D_nicqp4_spf2048     512 29 386.3      324.2        52.3     81.9      73.8         116.8         44.2             89.0      29.6      2.7          2.6         78.9
D_nicqp4_spf2048    2048 29 276.6      208.5         9.6    157.0      96.9         104.3          0.0              0.0     111.7      2.7          2.7        302.0
D_nicqp4_spf2048    8192 28 871.0      825.5        13.5    789.9      76.2          92.1          0.0              0.0     446.7      2.7          2.7       1208.0
  H_half_spf2048     512 29 330.9      324.2        53.0     81.9      17.1          46.6         10.1             32.8       7.1     11.0          5.7         78.9
  H_half_spf2048    2048 29 206.6      208.5         6.9    157.2      27.2          35.4          0.0              0.0      43.1      7.0          7.0        302.0
  H_half_spf2048    8192 28 827.1      825.5        14.6    789.8      10.3          37.2          0.0              0.0     172.4      7.0          7.0       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
   A_full_spf2048 default           0.00        32           11.89           11.83           11.95            11.76              6.69           101.73             1.00           11.89              45.86                       3.07                       3.10                3.74                       0.01                         0.52                     0.02                       0.53             NaN                  NaN                          NaN
   B_half_spf2048 default           6.12        32            7.01            7.01            7.33            11.16              7.07           172.29             0.60           11.67              45.88                       2.36                       3.10                3.83                       0.01                         0.52                     0.02                       0.53             NaN                  NaN                          NaN
 D_nicqp4_spf2048 default           0.00        32            2.71            2.70            2.73             2.66             29.61           446.75             1.00            2.71            1359.36                      11.19                      12.18               12.39                       0.02                        11.38                     0.02                      11.38           10.86              1314.00 1 flow 1GB continuous, 4 QPs
   H_half_spf2048 default           6.12        32            7.01            7.00            7.32            11.04              7.14           172.38             0.62           11.41              45.88                       2.36                       3.10                3.94                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
S_default_spf2048 default           0.00        32           12.00           11.96           12.08            11.87              6.71           100.71             1.00           12.00              14.94                       3.07                       3.07                3.12                       0.01                         0.37                     0.01                       0.36             NaN                  NaN                          NaN
