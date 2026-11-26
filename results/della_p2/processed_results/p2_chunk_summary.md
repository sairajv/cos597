# Phase II per-token delta-fairness — plan chunk (/home/sv4318/cos597/results/della_p2/raw_results/p2_chunk)

Baseline (measured isolated fair share): **B_half_c2k** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.098,"burst_mb":32}; wire C = 10.195 GB/s (job 18386531, nodes della-l07g5 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
A_full_c2k           25.7   0.2   0.1   0.0   0.0   0.0   0.0
B_half_c2k            0.0   0.0   0.0   0.0   0.0   0.0   0.0
C_nic1_c2k           35.9   0.4   0.3   0.0   0.0   0.0   0.0
D_nicqp4_c2k        100.0  85.7  64.4   1.3   0.0   0.0   0.0
D_nicqp4_slack_c2k   95.4  69.6  62.5   5.9   0.0   0.0   0.0
H_half_c2k           54.3   0.2   0.1   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms             0     25    50    100   250   500   1000
cond                                                         
A_full_c2k           37.2   1.2   1.2   0.0   0.0   0.0   0.0
B_half_c2k            0.0   0.0   0.0   0.0   0.0   0.0   0.0
C_nic1_c2k           55.8   2.3   2.3   1.2   0.0   0.0   0.0
D_nicqp4_c2k        100.0  89.5  69.8   3.5   0.0   0.0   0.0
D_nicqp4_slack_c2k   96.5  82.6  67.4   9.3   0.0   0.0   0.0
H_half_c2k           64.0   1.2   1.2   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                    n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                           
A_full_c2k             86   4128         -13.8           9.6          13.8          94.2          -6.7          12.2          94.2       0.1    [0.0,0.4]        0.0  [0.0,0.0]
B_half_c2k             86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
C_nic1_c2k             86   4128          -2.8          10.6          14.5         127.3          -0.8          12.2         127.3       0.3    [0.0,0.7]        0.0  [0.0,0.0]
D_nicqp4_c2k           86   4128          56.7          76.0         178.0         220.8          52.9          82.6         168.5      64.4  [54.6,74.3]        0.0  [0.0,0.0]
D_nicqp4_slack_c2k     86   4128          61.3         103.7         123.7         129.2          58.2          93.9         129.2      62.5  [52.8,72.0]        0.0  [0.0,0.0]
H_half_c2k             86   4128           0.3           7.3          19.8          95.0           0.7           8.1          95.0       0.1    [0.0,0.4]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

              cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
        A_full_c2k     512 29        -0.16         10.9         14.0        -0.63         18.9    0.00     10.7      9.6       7.4           10.5       174.2            181.2    0.00     0.00
        A_full_c2k    2048 29        -22.1          9.3         94.2        -21.6         92.9    0.00      9.7     0.00      31.2           52.2         9.0              8.1    0.00     0.00
        A_full_c2k    8192 28         -3.5          6.2         15.3        -13.3         19.1    0.00      9.5     0.00     127.5          210.5        15.3             15.9    0.00     0.00
        B_half_c2k     512 29         0.00         0.00         0.00         0.00         0.00    0.00      7.5      8.6      10.5           10.5       181.2            181.2    0.00     0.00
        B_half_c2k    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      5.8     0.00      52.2           52.2         8.1              8.1    0.00     0.00
        B_half_c2k    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      5.7     0.00     210.5          210.5        15.9             15.9    0.00     0.00
        C_nic1_c2k     512 29          1.9         12.0        127.3         0.18        102.7    0.00      6.3      3.8      12.5           10.5       180.5            181.2    0.00     0.00
        C_nic1_c2k    2048 29         -5.0          7.5         94.3         -5.9         93.0    0.00      6.3     0.00      48.3           52.2        10.0              8.1    0.00     0.00
        C_nic1_c2k    8192 28         0.18          5.4         11.5         -1.2         13.3    0.00      6.2     0.00     194.9          210.5        13.9             15.9    0.00     0.00
      D_nicqp4_c2k     512 29         23.3         74.8        130.0         53.9        105.4    0.00      2.6     44.8      29.9           10.5       179.5            181.2    0.51     0.00
      D_nicqp4_c2k    2048 29         59.6         70.1        168.5         59.8        220.8    0.00      2.7     0.00     112.8           52.2         9.2              8.1    0.86     0.00
      D_nicqp4_c2k    8192 28         48.8         71.3        130.9         52.1        130.3    0.00      2.7     0.00     453.6          210.5        13.0             15.9    0.56     0.00
D_nicqp4_slack_c2k     512 29         18.7         41.9        128.1         17.5        103.5    0.00      2.6     15.4      30.0           10.5       135.2            181.2    0.10     0.00
D_nicqp4_slack_c2k    2048 29         62.6         71.0         94.4         63.3         93.1    0.00      2.6     0.00     115.5           52.2         6.8              8.1    0.87     0.00
D_nicqp4_slack_c2k    8192 28         67.0         93.4        129.2         75.6        128.5    0.00      2.6     0.00     461.9          210.5        15.3             15.9    0.91     0.00
        H_half_c2k     512 29         0.41          5.7         12.4         0.68          7.3    0.00      7.2      6.1      10.9           10.5       173.3            181.2    0.00     0.00
        H_half_c2k    2048 29         0.48          6.5         95.0        -0.73         93.7    0.00      5.8     0.00      52.4           52.2         6.2              8.1    0.00     0.00
        H_half_c2k    8192 28          2.0          6.5         22.1          1.7         22.0    0.00      5.7     0.00     210.3          210.5        13.7             15.9    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

              cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
        A_full_c2k     512 29 336.1      326.2       174.2     82.3      16.3          37.3          9.6             28.4       7.4     10.7          6.8         78.9
        A_full_c2k    2048 29 195.2      216.7         9.0    157.7      15.7          27.4          0.0              0.0      31.2      9.7          8.2        302.0
        A_full_c2k    8192 28 820.0      827.6        15.3    794.9       2.4          23.5          0.0              0.0     127.5      9.5          9.1       1208.0
        B_half_c2k     512 29 326.2      326.2       181.2     82.2      16.3          65.0          8.6             52.3      10.5      7.5          5.8         78.6
        B_half_c2k    2048 29 216.7      216.7         8.1    157.6      37.4          47.0          0.0              0.0      52.2      5.8          5.6        302.0
        B_half_c2k    8192 28 827.6      827.6        15.9    795.1      16.5          38.7          0.0              0.0     210.5      5.7          5.6       1208.0
        C_nic1_c2k     512 29 333.6      326.2       180.5     82.0      16.4          50.2          3.8             37.1      12.5      6.3          6.1         78.9
        C_nic1_c2k    2048 29 211.4      216.7        10.0    157.5      31.9          37.4          0.0              0.0      48.3      6.3          6.0        302.0
        C_nic1_c2k    8192 28 821.1      827.6        13.9    793.2      12.5          36.3          0.0              0.0     194.9      6.2          6.0       1208.0
      D_nicqp4_c2k     512 29 393.2      326.2       179.5     82.1      73.2         122.8         44.8             93.4      29.9      2.6          2.5         78.9
      D_nicqp4_c2k    2048 29 276.4      216.7         9.2    157.4      98.5         108.7          0.0              0.0     112.8      2.7          2.6        302.0
      D_nicqp4_c2k    8192 28 878.6      827.6        13.0    794.3      76.8          84.5          0.0              0.0     453.6      2.7          2.6       1208.0
D_nicqp4_slack_c2k     512 29 358.8      326.2       135.2    298.5      44.4          67.1         15.4             37.2      30.0      2.6          2.6         78.9
D_nicqp4_slack_c2k    2048 29 277.5      216.7         6.8    157.7     100.9         109.8          0.0              0.0     115.5      2.6          2.4        302.0
D_nicqp4_slack_c2k    8192 28 902.1      827.6        15.3    797.4      81.6         125.2          0.0              0.0     461.9      2.6          2.5       1208.0
        H_half_c2k     512 29 328.6      326.2       173.3     81.9      15.5          65.2          6.1             51.7      10.9      7.2          5.9         78.9
        H_half_c2k    2048 29 215.8      216.7         6.2    157.8      37.2          46.3          0.0              0.0      52.4      5.8          5.7        302.0
        H_half_c2k    8192 28 829.2      827.6        13.7    797.4      17.9          39.0          0.0              0.0     210.3      5.7          5.6       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

              cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
        A_full_c2k default           0.00        32            9.49            9.11            9.97            10.71              7.36           127.51             1.00            9.49              46.81                       2.93                       3.10                6.12                       0.02                         0.53                     0.21                       0.72             NaN                  NaN                          NaN
        B_half_c2k default           5.10        32            5.74            5.57            5.81             7.45             10.54           210.48             0.62            9.14              47.33                       2.30                       3.08                4.14                       0.03                         0.53                     0.21                       0.71             NaN                  NaN                          NaN
        C_nic1_c2k default           0.00        32            6.20            5.97            6.34             6.31             12.51           194.89             1.00            6.20            1256.73                      10.49                      10.99               12.30                       0.00                        10.46                     0.15                      10.64            9.98              1207.00  1 flow 1GB continuous, 1 QP
      D_nicqp4_c2k default           0.00        32            2.66            2.62            2.69             2.64             29.90           453.63             1.00            2.66            1290.05                      10.60                      11.59               12.39                       0.04                        10.78                     0.15                      10.89           10.23              1238.00 1 flow 1GB continuous, 4 QPs
D_nicqp4_slack_c2k   slack           0.00        32            2.62            2.46            2.65             2.62             30.05           461.89             1.00            2.64            1305.71                      10.70                      11.71               12.36                       0.00                        10.91                     0.12                      11.03           10.40              1258.00 1 flow 1GB continuous, 4 QPs
        H_half_c2k default           5.10        32            5.75            5.63            5.79             7.24             10.87           210.26             0.60            9.55              45.96                       2.28                       3.10                3.96                       0.01                         0.52                     0.13                       0.64             NaN                  NaN                          NaN
     S_default_c2k default           0.00        32            9.47            8.72            9.89             8.94              8.90           127.53             1.00            9.47              23.51                       2.10                       3.12                6.61                       0.16                         0.52                     0.12                       0.48             NaN                  NaN                          NaN
       S_slack_c2k   slack           0.00        32            9.79            9.36            9.99            10.97              6.99           123.43             0.99            9.86              15.41                       3.03                       3.11                3.89                       0.01                         0.37                     0.12                       0.48             NaN                  NaN                          NaN
