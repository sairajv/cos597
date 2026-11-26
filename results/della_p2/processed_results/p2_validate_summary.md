# Phase II per-token delta-fairness — plan validate (/home/sv4318/cos597/results/della_p2/raw_results/p2_validate)

Baseline (measured isolated fair share): **paced_half** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.586,"burst_mb":32}; wire C = 11.172 GB/s (job 18385527, nodes della-l08g2 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms         0     25    50    100   250   500   1000
cond                                                     
alone_instr       6.9   0.0   0.0   0.0   0.0   0.0   0.0
alone_orig        7.4   0.0   0.0   0.0   0.0   0.0   0.0
nic1_instr       18.9   0.0   0.0   0.0   0.0   0.0   0.0
paced_half        0.0   0.0   0.0   0.0   0.0   0.0   0.0
paced_half_c128  11.4   0.0   0.0   0.0   0.0   0.0   0.0
paced_half_c8    84.8   0.0   0.0   0.0   0.0   0.0   0.0
paced_half_rep   46.5   0.0   0.0   0.0   0.0   0.0   0.0
paced_quarter    98.4  87.0  71.6  62.3   7.6   0.7   0.0

## Fraction of requests with at least one violating token

delta_ms         0     25    50    100   250   500   1000
cond                                                     
alone_instr      12.8   0.0   0.0   0.0   0.0   0.0   0.0
alone_orig       22.1   0.0   0.0   0.0   0.0   0.0   0.0
nic1_instr       24.4   0.0   0.0   0.0   0.0   0.0   0.0
paced_half        0.0   0.0   0.0   0.0   0.0   0.0   0.0
paced_half_c128  33.7   0.0   0.0   0.0   0.0   0.0   0.0
paced_half_c8    84.9   2.3   0.0   0.0   0.0   0.0   0.0
paced_half_rep   66.3   0.0   0.0   0.0   0.0   0.0   0.0
paced_quarter    98.8  90.7  83.7  64.0  11.6   2.3   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                 n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%     ci250_%
cond                                                                                                                                                                         
alone_instr         86   4128         -33.1           1.7           8.8          16.4         -23.9           5.9          16.4       0.0    [0.0,0.0]        0.0   [0.0,0.0]
alone_orig          86   4128         -33.7           2.2          14.4          14.7         -23.3           4.0          14.7       0.0    [0.0,0.0]        0.0   [0.0,0.0]
nic1_instr          86   4128          -9.5           5.2           9.1           9.7          -3.5           5.1           9.3       0.0    [0.0,0.0]        0.0   [0.0,0.0]
paced_half          86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0   [0.0,0.0]
paced_half_c128     86   4128         -12.7           2.4           3.5           6.2         -11.3           3.9           6.2       0.0    [0.0,0.0]        0.0   [0.0,0.0]
paced_half_c8       86   4128           5.4          15.0          24.7          25.0           4.1          15.0          24.9       0.0    [0.0,0.0]        0.0   [0.0,0.0]
paced_half_rep      86   4128          -0.1           9.1          14.3          19.0          -0.1           8.5          17.9       0.0    [0.0,0.0]        0.0   [0.0,0.0]
paced_quarter       86   4128         201.9         270.7         428.3         676.3         196.9         275.4         676.3      71.6  [62.3,80.2]        7.6  [2.4,13.1]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

           cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    alone_instr     512 29         -5.7        -0.13         10.1        -15.9         11.4    0.00     11.7      8.4       6.7            7.4        72.8             78.3    0.00     0.00
    alone_instr    2048 29        -22.8        -0.75          8.6        -23.4          8.6    0.00     11.9      2.9      25.7           47.4         6.9              7.4    0.00     0.00
    alone_instr    8192 28       -106.3         -1.8         16.4       -108.0         13.9    0.00     11.8     0.00     102.6          208.4        15.7             15.3    0.00     0.00
     alone_orig     512 29         -5.5          1.5          4.5        -16.2          5.6    0.00      NaN      NaN       NaN            7.4        87.9             78.3    0.00     0.00
     alone_orig    2048 29        -23.0          2.7         14.7        -22.6         14.7    0.00      NaN      NaN       NaN           47.4         9.1              7.4    0.00     0.00
     alone_orig    8192 28       -103.9          1.5          4.4       -105.5          4.4    0.00      NaN      NaN       NaN          208.4        15.7             15.3    0.00     0.00
     nic1_instr     512 29         -1.2          4.8          9.3         -6.5          9.7    0.00      6.3     13.8      12.5            7.4        81.3             78.3    0.00     0.00
     nic1_instr    2048 29         -2.0          2.8          8.7         -3.5          9.2    0.00      6.4      5.0      47.8           47.4         6.7              7.4    0.00     0.00
     nic1_instr    8192 28        -22.0         -2.3          2.6        -23.3         0.09    0.00      6.4     0.00     189.2          208.4        13.1             15.3    0.00     0.00
     paced_half     512 29         0.00         0.00         0.00         0.00         0.00    0.00     10.7     11.9       7.4            7.4        78.3             78.3    0.00     0.00
     paced_half    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      6.4      4.2      47.4           47.4         7.4              7.4    0.00     0.00
     paced_half    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      5.8     0.00     208.4          208.4        15.3             15.3    0.00     0.00
paced_half_c128     512 29         -1.5          3.3          4.9         -3.9          5.9    0.00     11.8      9.0       6.7            7.4        85.4             78.3    0.00     0.00
paced_half_c128    2048 29        -12.3          2.5          4.0        -13.1          4.0    0.00     11.2     10.4      27.2           47.4         7.3              7.4    0.00     0.00
paced_half_c128    8192 28        -14.3          3.7          6.2        -14.9          3.7    0.00      6.4     0.00     188.1          208.4        15.7             15.3    0.00     0.00
  paced_half_c8     512 29          3.6          9.5         24.9          4.5         25.0    0.00      6.5     11.2      12.1            7.4        89.2             78.3    0.00     0.00
  paced_half_c8    2048 29          5.1         13.8         24.6          5.6         25.0    0.00      5.7      2.9      53.2           47.4         7.7              7.4    0.00     0.00
  paced_half_c8    8192 28          3.8          9.4         20.1          6.4         24.8    0.00      5.6     0.00     214.1          208.4        15.8             15.3    0.00     0.00
 paced_half_rep     512 29         0.04          5.7         12.6        -0.10         15.1    0.00     10.7     12.1       7.3            7.4        91.1             78.3    0.00     0.00
 paced_half_rep    2048 29        -0.14          8.0         17.9         0.20         19.0    0.00      6.4      4.7      47.4           47.4         5.2              7.4    0.00     0.00
 paced_half_rep    8192 28        -0.32          5.5         12.0        -0.17         12.8    0.00      5.8     0.00     208.3          208.4        13.9             15.3    0.00     0.00
  paced_quarter     512 29        206.9        242.6        676.3        212.3        662.6    0.00      3.4    219.1      23.5            7.4        77.4             78.3    0.66     0.02
  paced_quarter    2048 29         49.6        272.1        278.1         49.9        280.3    0.00      3.3      7.4      93.4           47.4         9.0              7.4    0.51     0.17
  paced_quarter    8192 28        211.0        233.6        675.9        212.9        675.9    0.00      2.9     0.00     414.6          208.4        19.2             15.3    0.99     0.03

## RQ1: analytical isolated baseline (T^alone_instr + 1 x exposed KV tail) versus the measured half-capacity baseline (paced_half); per request, first token (ms)

 bucket  n  ttft_full  tail_full  ttft_analytical  ttft_measured_half  meas_minus_an_med  meas_minus_an_p10  meas_minus_an_p90  later_med  kv_full  kv_half
    512 29      304.3       15.3            341.3               405.5               -6.8              -23.8               77.8        0.8      6.7      7.4
   2048 29      200.4       30.8            228.1               220.2               -8.7              -35.5                1.7       -6.8     25.7     47.4
   8192 28      811.9       67.5            880.1               916.8               39.3              -67.6               54.3       41.0    102.6    208.4

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

           cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    alone_instr     512 29  304.3      405.5        72.8     80.5      15.3          39.5          8.4             32.8       6.7     11.7         11.6         78.9
    alone_instr    2048 29  200.4      220.2         6.9    149.5      30.8          39.4          2.9             14.0      25.7     11.9         11.6        305.2
    alone_instr    8192 28  811.9      916.8        15.7    710.7      67.5          69.7          0.0              0.0     102.6     11.8         11.6       1208.0
     alone_orig     512 29  302.2      405.5        87.9     81.1      15.6          38.7          NaN              NaN       NaN      NaN          NaN          NaN
     alone_orig    2048 29  200.5      220.2         9.1    149.4      28.3          36.6          NaN              NaN       NaN      NaN          NaN          NaN
     alone_orig    8192 28  815.6      916.8        15.7    710.4      67.5          68.8          NaN              NaN       NaN      NaN          NaN          NaN
     nic1_instr     512 29  384.6      405.5        81.3     80.4      26.3         124.6         13.8            112.0      12.5      6.3          6.2         78.9
     nic1_instr    2048 29  221.4      220.2         6.7    149.5      52.6          63.3          5.0             15.7      47.8      6.4          6.3        305.2
     nic1_instr    8192 28  891.2      916.8        13.1    710.8     154.2         156.9          0.0              0.0     189.2      6.4          6.3       1208.0
     paced_half     512 29  405.5      405.5        78.3     80.7      19.0         145.1         11.9            133.3       7.4     10.7          6.5         78.9
     paced_half    2048 29  220.2      220.2         7.4    149.5      51.6          70.0          4.2             17.4      47.4      6.4          5.8        305.2
     paced_half    8192 28  916.8      916.8        15.3    710.8     175.2         175.9          0.0              0.0     208.4      5.8          5.8       1208.0
paced_half_c128     512 29  388.3      405.5        85.4     80.7      15.6         127.9          9.0            121.2       6.7     11.8         11.4         78.9
paced_half_c128    2048 29  209.1      220.2         7.3    149.5      38.0          52.3         10.4             18.8      27.2     11.2          9.1        305.2
paced_half_c128    8192 28  899.9      916.8        15.7    710.7     157.9         158.5          0.0              0.0     188.1      6.4          6.4       1208.0
  paced_half_c8     512 29  410.3      405.5        89.2     80.4      23.3         150.3         11.2            137.6      12.1      6.5          6.1         78.9
  paced_half_c8    2048 29  228.5      220.2         7.7    150.0      56.5          74.2          2.9             20.3      53.2      5.7          5.7        305.2
  paced_half_c8    8192 28  916.3      916.8        15.8    711.4     179.5         180.1          0.0              0.0     214.1      5.6          5.6       1208.0
 paced_half_rep     512 29  407.7      405.5        91.1     80.7      19.2         145.4         12.1            133.2       7.3     10.7          6.4         78.9
 paced_half_rep    2048 29  223.7      220.2         5.2    150.4      52.2          69.3          4.7             17.2      47.4      6.4          5.8        305.2
 paced_half_rep    8192 28  910.8      916.8        13.9    711.1     175.2         175.6          0.0              0.0     208.3      5.8          5.8       1208.0
  paced_quarter     512 29  647.7      405.5        77.4     80.8     242.7         381.1        219.1            357.3      23.5      3.4          3.3         78.9
  paced_quarter    2048 29  276.5      220.2         9.0    149.4     100.6         344.3          7.4            240.2      93.4      3.3          2.9        305.2
  paced_quarter    8192 28 1125.9      916.8        19.2    710.7     386.5         387.0          0.0              0.0     414.6      2.9          2.9       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

           cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  neighbour_gbps  neighbour_transfers             neighbour_label  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    alone_instr default           0.00     32.00           11.77           11.55           11.92            11.72              6.73           102.62             1.00           11.77                NaN                        NaN                        NaN                 NaN             NaN                  NaN                         NaN                        NaN                          NaN                      NaN                        NaN
     alone_orig    orig           0.00       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN                NaN                        NaN                        NaN                 NaN             NaN                  NaN                         NaN                        NaN                          NaN                      NaN                        NaN
     nic1_instr default           0.00     32.00            6.38            6.31            6.46             6.29             12.54           189.21             1.00            6.38            1359.38                      10.87                      12.19               12.39           10.81              1308.00 1 flow 1GB continuous, 1 QP                       0.00                        11.28                     0.00                      11.32
     paced_half default           5.59     32.00            5.80            5.79            5.80            10.71              7.37           208.36             0.51           11.38              46.16                       3.16                       6.24                7.40             NaN                  NaN                         NaN                        NaN                          NaN                      NaN                        NaN
paced_half_c128 default           5.59    128.00            6.42            6.42            6.42            11.79              6.69           188.10             0.55           11.76              46.16                       3.16                       6.24                7.40             NaN                  NaN                         NaN                       0.01                         0.52                     0.05                       0.55
  paced_half_c8 default           5.59      8.00            5.64            5.64            5.64             6.50             12.12           214.13             0.51           11.04              47.06                       3.10                       5.68                6.89             NaN                  NaN                         NaN                       0.02                         0.53                     0.05                       0.55
 paced_half_rep default           5.59     32.00            5.80            5.80            5.80            10.74              7.35           208.29             0.50           11.54              46.27                       3.10                       5.75                6.02             NaN                  NaN                         NaN                       0.01                         0.52                     0.05                       0.55
  paced_quarter default           2.79     32.00            2.91            2.91            2.91             3.35             23.54           414.63             0.26           11.14                NaN                        NaN                        NaN                 NaN             NaN                  NaN                         NaN                        NaN                          NaN                      NaN                        NaN
