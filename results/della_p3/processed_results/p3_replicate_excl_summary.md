# Phase II per-token delta-fairness — plan p3_replicate_excl (/home/sv4318/cos597/results/della_p3/raw_results/p3_replicate_excl)

Baseline (measured isolated fair share): **B_half** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.121,"burst_mb":32}; wire C = 12.242 GB/s (job 18398454, nodes della-l09g3 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms         0     25    50    100   250   500   1000
cond                                                     
A_full           12.3   0.0   0.0   0.0   0.0   0.0   0.0
B_half            0.0   0.0   0.0   0.0   0.0   0.0   0.0
C_nic1           50.4   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4         96.5  88.3  85.9  62.6  26.8   0.8   0.0
E_nicqp8         96.7  95.4  90.4  88.9  73.1  64.7   0.1
H_half_rep       61.8   0.0   0.0   0.0   0.0   0.0   0.0
M2_qp4_burst1s   49.2  33.9  25.6  17.4   0.0   0.0   0.0
M2_qp4_burst250  52.0  28.5  16.2   0.0   0.0   0.0   0.0
M2_qp4_half      86.6   2.2   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms         0     25    50    100   250   500   1000
cond                                                     
A_full           25.6   0.0   0.0   0.0   0.0   0.0   0.0
B_half            0.0   0.0   0.0   0.0   0.0   0.0   0.0
C_nic1           59.3   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4         96.5  91.9  88.4  66.3  33.7   2.3   0.0
E_nicqp8         98.8  96.5  91.9  90.7  73.3  67.4   1.2
H_half_rep       70.9   0.0   0.0   0.0   0.0   0.0   0.0
M2_qp4_burst1s   53.5  36.0  26.7  17.4   0.0   0.0   0.0
M2_qp4_burst250  57.0  32.6  19.8   0.0   0.0   0.0   0.0
M2_qp4_half      90.7   2.3   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                 n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                          
A_full              86   4128         -29.6           2.6           8.9          15.4         -19.7           7.6          14.1       0.0    [0.0,0.0]        0.0    [0.0,0.0]
B_half              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
C_nic1              86   4128           0.1          12.0          13.8          18.2           0.4          11.9          18.2       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4            86   4128         236.9         294.7         449.0         683.6         215.0         297.8         683.6      85.9  [79.0,91.9]       26.8  [17.8,35.1]
E_nicqp8            86   4128         530.9         681.8         782.5        1084.5         529.3         727.4        1084.5      90.4  [83.4,96.0]       73.1  [63.6,81.3]
H_half_rep          86   4128           0.7           7.8          14.4          19.8           0.4           7.1          14.2       0.0    [0.0,0.0]        0.0    [0.0,0.0]
M2_qp4_burst1s      86   4128          -0.8         182.5         219.5         224.4           2.1         178.1         221.5      25.6  [17.4,34.3]        0.0    [0.0,0.0]
M2_qp4_burst250     86   4128           2.4          79.7          93.4          94.2           3.9          78.7          92.7      16.2   [9.2,23.9]        0.0    [0.0,0.0]
M2_qp4_half         86   4128           8.9          19.8          34.0          35.5           7.9          20.2          34.7       0.0    [0.0,0.0]        0.0    [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

           cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         A_full     512 29         -2.3          5.1         14.1        -10.8         15.4    0.00     11.9      8.6       6.6            7.1       184.2             80.8    0.00     0.00
         A_full    2048 29        -18.7          1.9          8.3        -19.2          8.4    0.00     12.1      5.2      25.2           43.4         8.1              7.8    0.00     0.00
         A_full    8192 28        -89.3          3.4          8.7        -90.8          8.9    0.00     11.9     0.00     101.1          190.3        13.2             14.5    0.00     0.00
         B_half     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.2      7.6       7.1            7.1        80.8             80.8    0.00     0.00
         B_half    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0      7.2      43.4           43.4         7.8              7.8    0.00     0.00
         B_half    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     190.3          190.3        14.5             14.5    0.00     0.00
         C_nic1     512 29         0.75         11.7         13.8          1.1         17.8    0.00      6.3     10.9      12.6            7.1        94.0             80.8    0.00     0.00
         C_nic1    2048 29         0.94         11.4         13.7          1.1         13.9    0.00      6.4      2.7      48.0           43.4         6.2              7.8    0.00     0.00
         C_nic1    8192 28         -2.2          9.1         18.2         -1.8         18.0    0.00      6.4     0.00     189.0          190.3        13.9             14.5    0.00     0.00
       D_nicqp4     512 29        236.2        272.4        683.6        243.2        683.0    0.00      2.7    228.3      29.2            7.1        90.6             80.8    0.76     0.38
       D_nicqp4    2048 29         65.8        295.5        300.0         66.7        307.1    0.00      2.8      3.3     109.7           43.4         4.9              7.8    0.84     0.19
       D_nicqp4    8192 28        239.4        255.4        683.0        242.6        683.1    0.00      2.8     0.00     435.1          190.3        14.5             14.5    0.99     0.23
       E_nicqp8     512 29        540.9        578.2        682.1        540.5        771.3    0.00      1.7    505.4      46.6            7.1        87.7             80.8    0.85     0.72
       E_nicqp8    2048 29        148.1        776.0       1084.5        188.7       1059.7    0.00      1.7     10.1     181.6           43.4         6.4              7.8    0.86     0.48
       E_nicqp8    8192 28        529.8        563.1        681.8        531.3        746.8    0.00      1.7     0.00     719.7          190.3        16.6             14.5     1.0      1.0
     H_half_rep     512 29         0.37          5.6          9.5         0.49          9.3    0.00     11.1      7.8       7.1            7.1        90.1             80.8    0.00     0.00
     H_half_rep    2048 29         0.73          5.6          7.9         0.83         19.2    0.00      7.0      7.8      43.4           43.4         8.6              7.8    0.00     0.00
     H_half_rep    8192 28         0.25          6.2         14.2         0.88         19.8    0.00      6.3     0.00     190.3          190.3        14.3             14.5    0.00     0.00
 M2_qp4_burst1s     512 29          3.1        168.6        185.2          2.0        185.5    0.00     11.6     30.3       6.8            7.1        92.1             80.8    0.21     0.00
 M2_qp4_burst1s    2048 29         -8.9         81.7        221.5        -12.1        224.4    0.00     12.0      3.1      25.5           43.4         8.6              7.8    0.14     0.00
 M2_qp4_burst1s    8192 28          2.1        157.6        171.3        -11.0        182.7    0.00      7.1     0.00     170.9          190.3        15.1             14.5    0.43     0.00
M2_qp4_burst250     512 29          5.9         66.1         79.5          5.0         81.2    0.00     11.7     10.2       6.7            7.1       183.1             80.8    0.14     0.00
M2_qp4_burst250    2048 29         -2.0         44.0         56.5         -7.3         57.7    0.00     11.7      3.3      26.0           43.4         5.5              7.8    0.06     0.00
M2_qp4_burst250    8192 28          7.3         78.6         92.7         11.9         94.2    0.00      5.8     0.00     207.8          190.3        13.8             14.5    0.30     0.00
    M2_qp4_half     512 29          8.4         18.1         34.7          9.2         35.5    0.00      6.1     14.1      12.9            7.1        89.7             80.8    0.00     0.00
    M2_qp4_half    2048 29          6.4         14.0         21.9          7.1         23.2    0.00      6.1      2.8      50.2           43.4         7.2              7.8    0.00     0.00
    M2_qp4_half    8192 28          8.7         17.7         26.5         11.3         26.7    0.00      6.0     0.00     202.2          190.3        15.3             14.5    0.00     0.00

## RQ1: analytical isolated baseline (T^A_full + 1 x exposed KV tail) versus the measured half-capacity baseline (B_half); per request, first token (ms)

 bucket  n  ttft_full  tail_full  ttft_analytical  ttft_measured_half  meas_minus_an_med  meas_minus_an_p10  meas_minus_an_p90  later_med  kv_full  kv_half
    512 29      303.9       15.2            339.2               392.8               -7.4              -36.1               55.8       -1.9      6.6      7.1
   2048 29      202.8       30.3            236.6               218.6              -10.4              -30.0               -3.3      -10.9     25.2     43.4
   8192 28      814.9       66.1            881.3               905.7               23.1              -69.6               35.9       24.7    101.1    190.3

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

           cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         A_full     512 29  303.9      392.8       184.2     80.8      15.2          35.9          8.6             29.2       6.6     11.9         11.8         78.9
         A_full    2048 29  202.8      218.6         8.1    151.2      30.3          38.0          5.2             12.6      25.2     12.1         12.0        305.2
         A_full    8192 28  814.9      905.7        13.2    717.4      66.1          67.2          0.0              0.0     101.1     11.9         11.8       1208.0
         B_half     512 29  392.8      392.8        80.8     80.5      14.6         126.5          7.6            115.7       7.1     11.2          7.1         78.9
         B_half    2048 29  218.6      218.6         7.8    151.5      50.5          61.2          7.2             13.4      43.4      7.0          6.4        305.2
         B_half    8192 28  905.7      905.7        14.5    717.5     156.7         157.1          0.0              0.0     190.3      6.3          6.3       1208.0
         C_nic1     512 29  390.3      392.8        94.0     80.4      23.6         125.3         10.9            112.7      12.6      6.3          6.2         78.9
         C_nic1    2048 29  220.0      218.6         6.2    151.5      51.1          73.0          2.7             25.6      48.0      6.4          6.3        305.2
         C_nic1    8192 28  909.6      905.7        13.9    717.4     154.3         156.1          0.0              0.0     189.0      6.4          6.3       1208.0
       D_nicqp4     512 29  655.9      392.8        90.6     80.5     258.2         397.8        228.3            368.8      29.2      2.7          2.7         78.9
       D_nicqp4    2048 29  285.6      218.6         4.9    151.5     113.8         360.2          3.3            251.5     109.7      2.8          2.7        305.2
       D_nicqp4    8192 28 1144.1      905.7        14.5    717.7     400.5         405.0          0.0              0.0     435.1      2.8          2.8       1208.0
       E_nicqp8     512 29  972.0      392.8        87.7     80.7     552.8         698.6        505.4            651.1      46.6      1.7          1.6         78.7
       E_nicqp8    2048 29  865.4      218.6         6.4    151.3     192.1         734.5         10.1            553.1     181.6      1.7          1.7        305.1
       E_nicqp8    8192 28 1429.2      905.7        16.6    717.3     686.7         689.4          0.0              0.0     719.7      1.7          1.7       1208.0
     H_half_rep     512 29  393.8      392.8        90.1     80.2      14.7         126.8          7.8            116.1       7.1     11.1          7.1         78.9
     H_half_rep    2048 29  220.9      218.6         8.6    151.5      51.2          61.9          7.8             14.0      43.4      7.0          6.4        305.2
     H_half_rep    8192 28  904.6      905.7        14.3    717.8     157.0         157.3          0.0              0.0     190.3      6.3          6.3       1208.0
 M2_qp4_burst1s     512 29  358.5      392.8        92.1     80.9      37.0         179.9         30.3            155.5       6.8     11.6          3.2         78.9
 M2_qp4_burst1s    2048 29  253.0      218.6         8.6    151.5      38.5         142.8          3.1            104.0      25.5     12.0          3.3        305.2
 M2_qp4_burst1s    8192 28  952.8      905.7        15.1    717.8     121.1         326.3          0.0              0.0     170.9      7.1          3.4       1208.0
M2_qp4_burst250     512 29  431.9      392.8       183.1     80.9      27.5         170.9         10.2            164.2       6.7     11.7          3.3         78.9
M2_qp4_burst250    2048 29  253.0      218.6         5.5    151.4      54.2          97.0          3.3             15.0      26.0     11.7          3.4        305.2
M2_qp4_burst250    8192 28  932.8      905.7        13.8    717.8     173.3         239.7          0.0              0.0     207.8      5.8          4.4       1208.0
    M2_qp4_half     512 29  406.6      392.8        89.7     81.0      27.3         140.9         14.1            128.5      12.9      6.1          5.3         78.9
    M2_qp4_half    2048 29  229.6      218.6         7.2    151.3      54.4          74.0          2.8             23.7      50.2      6.1          5.9        305.2
    M2_qp4_half    8192 28  917.3      905.7        15.3    717.6     168.0         169.6          0.0              0.0     202.2      6.0          5.9       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

           cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         A_full default           0.00        32           11.95           11.83           11.99            11.93              6.61           101.10             1.00           11.95              45.88                       3.10                      10.48               11.97                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                            NaN
         B_half default           6.12        32            6.35            6.34            6.35            11.17              7.06           190.32             0.55           11.58              45.88                       2.57                       3.10                3.94                        NaN                          NaN                     0.01                       0.52             NaN                  NaN                                                            NaN
         C_nic1 default           0.00        32            6.39            6.34            6.43             6.28             12.57           189.00             1.00            6.39            1482.59                      12.33                      12.35               12.40                       0.00                        12.33                     0.00                      12.33           11.89              1439.00                                    1 flow 1GB continuous, 1 QP
       D_nicqp4 default           0.00        32            2.78            2.76            2.83             2.71             29.15           435.13             1.00            2.78            1492.14                      12.34                      12.37               12.40                        NaN                          NaN                     0.00                      12.35           11.91              1441.00                                   1 flow 1GB continuous, 4 QPs
       E_nicqp8 default           0.00        32            1.68            1.67            1.68             1.69             46.61           719.73             1.00            1.68            1493.17                      12.34                      12.38               12.40                       0.00                        12.35                     0.00                      12.35           11.91              1441.00                                   1 flow 1GB continuous, 8 QPs
     H_half_rep default           6.12        32            6.35            6.35            6.35            11.10              7.11           190.32             0.55           11.55              45.88                       3.11                       6.26                6.59                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                            NaN
 M2_qp4_burst1s default           0.00        32            7.07            3.35           11.79            11.61              6.80           170.87             1.00            7.07             734.58                      11.73                      11.78               12.40                       0.00                         6.11                     0.00                       6.11            5.71             10973.00   4 QP bursts 1.0 s on / 1.0 s off, 64 MB messages, amp 0 GB/s
M2_qp4_burst250 default           0.00        32            5.81            4.41           11.78            11.69              6.74           207.84             1.00            5.81             727.77                      11.44                      11.76               12.36                        NaN                          NaN                     0.00                       6.15            5.66             10925.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
    M2_qp4_half default           0.00        32            5.97            5.93            6.01             6.10             12.94           202.17             1.00            5.97             802.60                       6.25                       6.97               12.39                       0.05                         6.78                     0.05                       6.78            6.22               752.00              4 QPs paced to C/2 aggregate (tenant entitlement)
