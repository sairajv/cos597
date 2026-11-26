# Phase II per-token delta-fairness — plan fairshare2 (/home/sv4318/cos597/results/della_p2/raw_results/p2_fairshare2)

Baseline (measured isolated fair share): **B_half_f2** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.327,"burst_mb":32}; wire C = 10.655 GB/s (job 18391211, nodes della-l08g4 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
B_half_f2           0.0   0.0   0.0   0.0   0.0   0.0   0.0
H_half_f2          34.3   1.3   0.0   0.0   0.0   0.0   0.0
M2_qp4_batch4GB    53.9  42.1  36.1  21.2   3.5   3.5   3.5
M2_qp4_burst1s     60.4  48.5  43.3  28.8  13.9   0.7   0.0
M2_qp4_burst250    62.5  48.1  38.8  18.5   1.6   0.7   0.0
M2_qp4_half_rep    25.1   0.0   0.0   0.0   0.0   0.0   0.0
M2_qp4_paced_3of4  94.7  66.7  59.2  22.2   1.6   0.7   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
B_half_f2           0.0   0.0   0.0   0.0   0.0   0.0   0.0
H_half_f2          48.8   2.3   0.0   0.0   0.0   0.0   0.0
M2_qp4_batch4GB    59.3  45.3  38.4  24.4   4.7   3.5   3.5
M2_qp4_burst1s     62.8  53.5  47.7  31.4  17.4   2.3   0.0
M2_qp4_burst250    65.1  52.3  41.9  19.8   2.3   2.3   0.0
M2_qp4_half_rep    30.2   0.0   0.0   0.0   0.0   0.0   0.0
M2_qp4_paced_3of4  97.7  74.4  61.6  29.1   2.3   2.3   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%     ci250_%
cond                                                                                                                                                                           
B_half_f2             86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0   [0.0,0.0]
H_half_f2             86   4128          -1.4           9.5          25.3          49.7          -1.1           9.0          49.7       0.0    [0.0,0.0]        0.0   [0.0,0.0]
M2_qp4_batch4GB       86   4128           2.1         194.8        5311.4        5396.1           1.0         233.1        5396.1      36.1  [26.5,46.6]        3.5   [0.0,7.1]
M2_qp4_burst1s        86   4128          22.2         266.3         409.7         683.9          17.0         265.6         683.9      43.3  [33.6,53.7]       13.9  [7.2,20.9]
M2_qp4_burst250       86   4128          19.7         149.6         408.4         682.3          12.0         152.8         682.3      38.8  [28.7,48.5]        1.6   [0.0,4.0]
M2_qp4_half_rep       86   4128          -9.5           8.3          15.9          21.1          -4.9           8.3          20.4       0.0    [0.0,0.0]        0.0   [0.0,0.0]
M2_qp4_paced_3of4     86   4128          82.2         153.9         405.7         679.8          82.1         147.0         679.8      59.2  [48.6,68.7]        1.6   [0.0,4.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
        B_half_f2     512 29         0.00         0.00         0.00         0.00         0.00    0.00      6.3     13.9      12.6           12.6        79.7             79.7    0.00     0.00
        B_half_f2    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      5.9      9.6      51.5           51.5         6.5              6.5    0.00     0.00
        B_half_f2    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      5.5     0.00     220.4          220.4        15.6             15.6    0.00     0.00
        H_half_f2     512 29         -1.6          1.7          8.4         -1.5         12.0    0.00      6.3      5.9      12.6           12.6        82.5             79.7    0.00     0.00
        H_half_f2    2048 29         -1.2          4.7         25.3         -1.3         25.3    0.00      5.9     10.5      51.4           51.5         8.1              6.5    0.00     0.00
        H_half_f2    8192 28        -0.03          6.3         49.7         -1.3         36.3    0.00      5.5     0.00     219.4          220.4        14.8             15.6    0.00     0.00
  M2_qp4_batch4GB     512 29         13.5        150.6       2297.5         16.3       2307.1    0.00      6.5     39.8      12.1           12.6        76.9             79.7    0.35     0.03
  M2_qp4_batch4GB    2048 29         -3.7         79.9       5396.1        -15.9       5382.1    0.00      8.7      2.6      34.9           51.5         5.7              6.5    0.31     0.03
  M2_qp4_batch4GB    8192 28         23.7        171.6       1355.3         25.6       1364.3    0.00      5.0     0.00     239.4          220.4        15.9             15.6    0.43     0.04
   M2_qp4_burst1s     512 29         16.5        257.7        665.1         19.3        639.8    0.00      2.7     49.9      28.9           12.6        94.0             79.7    0.39     0.26
   M2_qp4_burst1s    2048 29         50.0         83.9        307.0         43.6        316.4    0.00      2.7      2.4     113.1           51.5         8.9              6.5    0.45     0.07
   M2_qp4_burst1s    8192 28          2.5        252.3        683.9         19.0        677.4    0.00      6.6     0.00     191.7          220.4        16.1             15.6    0.46     0.08
  M2_qp4_burst250     512 29         11.0        139.1        663.9         24.0        638.6    0.00      9.6     29.9       8.2           12.6        89.6             79.7    0.38     0.02
  M2_qp4_burst250    2048 29         10.9         69.5         95.5         11.0        117.1    0.00      9.0      2.7      33.8           51.5         9.2              6.5    0.34     0.00
  M2_qp4_burst250    8192 28         26.5        153.9        682.3         31.5        675.8    0.00      4.3     0.00     278.8          220.4        13.5             15.6    0.44     0.03
  M2_qp4_half_rep     512 29        -0.15          6.2         20.4         -1.5         21.1    0.00      6.1     14.2      12.9           12.6        81.1             79.7    0.00     0.00
  M2_qp4_half_rep    2048 29         -4.0          3.8         11.2         -5.7         16.2    0.00      6.0      3.6      50.9           51.5         8.3              6.5    0.00     0.00
  M2_qp4_half_rep    8192 28        -16.4         0.94          7.9        -17.5          8.5    0.00      6.0     0.00     202.3          220.4        15.7             15.6    0.00     0.00
M2_qp4_paced_3of4     512 29         90.8        126.6        661.0         90.6        635.6    0.00      4.0     97.4      19.8           12.6        84.7             79.7    0.61     0.02
M2_qp4_paced_3of4    2048 29         23.4        114.8        208.7         23.5        208.1    0.00      3.9      2.5      78.9           51.5         5.3              6.5    0.24     0.00
M2_qp4_paced_3of4    8192 28         90.3        121.9        679.8         89.1        673.3    0.00      3.9     0.00     311.7          220.4        14.1             15.6    0.94     0.03

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
        B_half_f2     512 29  424.8      424.8        79.7     80.9      27.2         160.2         13.9            147.6      12.6      6.3          5.9         78.9
        B_half_f2    2048 29  230.7      230.7         6.5    151.5      60.5          79.3          9.6             24.1      51.5      5.9          5.5        305.2
        B_half_f2    8192 28  929.2      929.2        15.6    717.9     187.1         188.8          0.0              0.0     220.4      5.5          5.4       1208.0
        H_half_f2     512 29  424.4      424.8        82.5     80.8      15.7         158.5          5.9            145.7      12.6      6.3          6.1         78.9
        H_half_f2    2048 29  229.5      230.7         8.1    151.3      61.4          78.2         10.5             23.0      51.4      5.9          5.5        305.2
        H_half_f2    8192 28  929.3      929.2        14.8    718.3     186.0         188.0          0.0              0.0     219.4      5.5          5.5       1208.0
  M2_qp4_batch4GB     512 29  490.4      424.8        76.9     80.9      47.1         310.8         39.8            302.0      12.1      6.5          2.6         78.9
  M2_qp4_batch4GB    2048 29  277.1      230.7         5.7    151.2      72.7         147.5          2.6            100.6      34.9      8.7          2.6        305.2
  M2_qp4_batch4GB    8192 28  981.5      929.2        15.9    718.4     204.6         341.8          0.0              0.0     239.4      5.0          3.2       1208.0
   M2_qp4_burst1s     512 29  633.0      424.8        94.0     81.1      57.6         414.0         49.9            384.1      28.9      2.7          2.6         78.9
   M2_qp4_burst1s    2048 29  287.9      230.7         8.9    151.6     115.7         236.8          2.4            193.8     113.1      2.7          2.7        305.2
   M2_qp4_burst1s    8192 28 1069.3      929.2        16.1    719.0     133.5         419.3          0.0              0.0     191.7      6.6          2.7       1208.0
  M2_qp4_burst250     512 29  574.5      424.8        89.6     80.5      57.0         286.8         29.9            278.9       8.2      9.6          2.6         78.9
  M2_qp4_burst250    2048 29  283.8      230.7         9.2    151.4     101.2         156.1          2.7             74.5      33.8      9.0          2.7        305.2
  M2_qp4_burst250    8192 28  981.1      929.2        13.5    718.9     228.0         323.5          0.0              0.0     278.8      4.3          3.4       1208.0
  M2_qp4_half_rep     512 29  419.1      424.8        81.1     80.9      27.5         149.8         14.2            133.1      12.9      6.1          5.5         78.9
  M2_qp4_half_rep    2048 29  230.0      230.7         8.3    151.3      56.7          74.0          3.6             20.1      50.9      6.0          5.6        305.2
  M2_qp4_half_rep    8192 28  916.9      929.2        15.7    717.9     168.3         177.7          0.0              0.0     202.3      6.0          5.7       1208.0
M2_qp4_paced_3of4     512 29  519.3      424.8        84.7     81.1     118.6         269.6         97.4            250.0      19.8      4.0          3.4         78.9
M2_qp4_paced_3of4    2048 29  255.0      230.7         5.3    151.1      85.9         213.8          2.5            135.3      78.9      3.9          3.5        305.2
M2_qp4_paced_3of4    8192 28 1022.2      929.2        14.1    717.6     277.6         291.7          0.0              0.0     311.7      3.9          3.7       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                               neighbour_label
        B_half_f2 default           5.33        32            5.48            5.45            5.52             6.29             12.57           220.44             0.56            9.82              46.00                       3.10                       5.48                5.85                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                           NaN
        H_half_f2 default           5.33        32            5.51            5.46            5.53             6.27             12.57           219.35             0.57            9.63              45.88                       3.10                       5.49                5.91                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                           NaN
  M2_qp4_batch4GB default           0.00        32            5.05            3.21           10.33             6.54             12.07           239.43             1.00            5.05             631.86                      10.64                      12.02               12.39                       0.00                         5.52                     0.00                       5.52            5.34               161.00  4 QPs synchronised 4 GB batches every 0.806 s (50 % average)
   M2_qp4_burst1s default           0.00        32            6.59            2.67            9.93             2.73             28.91           191.65             1.00            6.59             714.64                      10.61                      12.22               12.39                       0.00                         5.94                     0.00                       5.94            5.55               666.00                  4 QPs bursts 1 s on / 1 s off (50 % average)
  M2_qp4_burst250 default           0.00        32            4.33            3.38            9.91             9.63              8.19           278.82             1.00            4.33             829.69                      10.49                      11.31               12.39                       0.04                         6.99                     0.04                       7.00            6.45               778.00            4 QPs bursts 250 ms on / 250 ms off (50 % average)
  M2_qp4_half_rep default           0.00        32            5.97            5.70            6.27             6.10             12.94           202.35             1.00            5.97             700.73                       5.42                       6.17               12.26                       0.05                         5.96                     0.05                       5.96            5.41               654.00             4 QPs paced to C/2 aggregate (tenant entitlement)
M2_qp4_paced_3of4 default           0.00        32            3.87            3.71            3.99             3.99             19.78           311.75             1.00            3.87            1023.97                       8.13                       9.81               12.37                       0.06                         8.62                     0.07                       8.62            8.05               974.00 4 QPs paced to 3/4 of the wire (over its entitlement, smooth)
