# Phase II per-token delta-fairness — plan p3_replicate (/home/sv4318/cos597/results/della_p3/raw_results/p3_replicate)

Baseline (measured isolated fair share): **B_half** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.029,"burst_mb":32}; wire C = 12.059 GB/s (job 18398453, nodes della-l08g1 della-l08g2).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms         0     25    50    100   250   500   1000
cond                                                     
A_full            7.3   0.0   0.0   0.0   0.0   0.0   0.0
B_half            0.0   0.0   0.0   0.0   0.0   0.0   0.0
C_nic1           35.5   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4         97.3  88.9  86.9  64.8  38.0   0.8   0.0
E_nicqp8         96.7  95.4  90.6  89.0  74.8  67.0   0.1
H_half_rep       61.0   0.0   0.0   0.0   0.0   0.0   0.0
M2_qp4_burst1s   51.5  38.0  27.3  20.4   0.2   0.0   0.0
M2_qp4_burst250  44.7  22.0  13.3   0.0   0.0   0.0   0.0
M2_qp4_half      76.5   2.1   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms          0     25    50    100   250   500   1000
cond                                                      
A_full            15.1   0.0   0.0   0.0   0.0   0.0   0.0
B_half             0.0   0.0   0.0   0.0   0.0   0.0   0.0
C_nic1            40.7   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4          97.7  90.7  90.7  68.6  41.9   2.3   0.0
E_nicqp8         100.0  97.7  91.9  90.7  75.6  69.8   1.2
H_half_rep        67.4   0.0   0.0   0.0   0.0   0.0   0.0
M2_qp4_burst1s    54.7  41.9  30.2  20.9   1.2   0.0   0.0
M2_qp4_burst250   50.0  25.6  17.4   0.0   0.0   0.0   0.0
M2_qp4_half       81.4   4.7   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                 n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                          
A_full              86   4128         -32.8           0.5           3.9           8.4         -21.7           0.5           7.5       0.0    [0.0,0.0]        0.0    [0.0,0.0]
B_half              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
C_nic1              86   4128          -2.1           7.0          17.5          19.2          -1.1           8.2          17.4       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4            86   4128         240.1         313.1         444.3         677.3         222.3         314.0         677.3      86.9  [79.8,92.6]       38.0  [29.1,48.4]
E_nicqp8            86   4128         558.9         785.5         924.6        1078.2         558.1         780.5        1078.2      90.6  [83.6,96.3]       74.8  [65.5,82.5]
H_half_rep          86   4128           0.4           9.1          12.6          19.0           0.5           9.0          14.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
M2_qp4_burst1s      86   4128           6.9         199.4         245.6         251.4           1.3         195.5         251.3      27.3  [18.3,37.6]        0.2    [0.0,0.6]
M2_qp4_burst250     86   4128          -3.5          57.7          87.8          88.1          -0.4          56.8          87.7      13.3   [7.4,21.3]        0.0    [0.0,0.0]
M2_qp4_half         86   4128           5.4          21.6          27.1          28.1           4.4          16.9          26.3       0.0    [0.0,0.0]        0.0    [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

           cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         A_full     512 29         -2.2        -0.02          7.5        -15.7          8.4    0.00     11.9      8.8       6.6            7.0        77.8             77.7    0.00     0.00
         A_full    2048 29        -21.0         0.22         0.54        -21.2         0.54    0.00     12.0      2.5      25.3           44.0         7.7              9.0    0.00     0.00
         A_full    8192 28        -91.5        -0.22          6.7        -92.1          6.7    0.00     11.8     0.00     102.4          193.1        13.8             14.7    0.00     0.00
         B_half     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.3      8.7       7.0            7.0        77.7             77.7    0.00     0.00
         B_half    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      6.9      4.1      44.0           44.0         9.0              9.0    0.00     0.00
         B_half    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     193.1          193.1        14.7             14.7    0.00     0.00
         C_nic1     512 29        -0.58          5.3         17.4         -1.4         19.2    0.00      6.3     10.8      12.6            7.0        88.1             77.7    0.00     0.00
         C_nic1    2048 29         0.44          5.5         15.2        -0.13         16.8    0.00      6.4      4.2      47.9           44.0         5.8              9.0    0.00     0.00
         C_nic1    8192 28         -4.4          3.1          8.8         -5.2          8.8    0.00      6.4     0.00     189.2          193.1        13.1             14.7    0.00     0.00
       D_nicqp4     512 29        240.2        279.2        677.3        242.9        677.3    0.00      2.7    236.8      29.6            7.0        88.1             77.7    0.79     0.38
       D_nicqp4    2048 29         69.2        313.2        323.8         69.6        326.7    0.00      2.7      4.1     112.7           44.0         7.6              9.0    0.83     0.20
       D_nicqp4    8192 28        247.7        260.5        676.1        250.4        676.1    0.00      2.7     0.00     444.3          193.1        14.3             14.7    0.99     0.56
       E_nicqp8     512 29        564.6        607.5        785.6        564.1        902.0    0.00      1.6    543.5      50.3            7.0        75.5             77.7    0.86     0.74
       E_nicqp8    2048 29        303.1        804.0       1078.2        328.6       1053.3    0.00      1.6      8.8     189.1           44.0         5.5              9.0    0.86     0.51
       E_nicqp8    8192 28        556.7        585.7        736.5        558.8        863.8    0.00      1.6     0.00     749.9          193.1        19.0             14.7     1.0      1.0
     H_half_rep     512 29         0.18          7.1         12.9         0.28         19.0    0.00     11.1      8.5       7.1            7.0        90.3             77.7    0.00     0.00
     H_half_rep    2048 29         0.49          7.6         10.7         0.77         12.1    0.00      6.9      5.0      44.0           44.0         5.5              9.0    0.00     0.00
     H_half_rep    8192 28         0.76          7.5         14.0         0.45         14.5    0.00      6.3     0.00     193.1          193.1        13.9             14.7    0.00     0.00
 M2_qp4_burst1s     512 29          6.6        191.2        245.0         13.1        246.1    0.00      3.4     10.6      23.3            7.0        76.3             77.7    0.23     0.00
 M2_qp4_burst1s    2048 29        -0.05         57.6        251.3          7.0        251.4    0.00      5.4      2.4      56.6           44.0         8.6              9.0    0.20     0.01
 M2_qp4_burst1s    8192 28         -1.1        183.0        232.1        -41.2        233.6    0.00      8.7     0.00     139.1          193.1        14.5             14.7    0.39     0.00
M2_qp4_burst250     512 29          4.1         19.0         52.6          4.3         69.5    0.00     11.7     13.0       6.7            7.0        90.6             77.7    0.06     0.00
M2_qp4_burst250    2048 29        -0.43         57.3         62.9        -0.45         65.9    0.00      8.0      2.4      38.3           44.0        10.0              9.0    0.20     0.00
M2_qp4_burst250    8192 28         -1.0         46.8         87.7        -40.4         88.1    0.00      7.3     0.00     165.6          193.1        15.8             14.7    0.14     0.00
    M2_qp4_half     512 29          4.9         13.2         25.5          6.1         27.7    0.00      6.1     13.6      12.9            7.0        88.9             77.7    0.00     0.00
    M2_qp4_half    2048 29          3.2          9.5         15.8          3.7         19.8    0.00      6.1      2.9      50.0           44.0        10.3              9.0    0.00     0.00
    M2_qp4_half    8192 28          3.1         12.2         26.3          6.5         28.1    0.00      6.0     0.00     200.3          193.1        13.8             14.7    0.00     0.00

## RQ1: analytical isolated baseline (T^A_full + 1 x exposed KV tail) versus the measured half-capacity baseline (B_half); per request, first token (ms)

 bucket  n  ttft_full  tail_full  ttft_analytical  ttft_measured_half  meas_minus_an_med  meas_minus_an_p10  meas_minus_an_p90  later_med  kv_full  kv_half
    512 29      299.1       15.5            335.4               390.3               -7.6              -25.6               62.7        2.1      6.6      7.0
   2048 29      197.7       27.8            226.3               219.4               -8.0              -28.3               -1.6       -8.6     25.3     44.0
   8192 28      811.4       67.2            879.0               913.1               24.2              -67.6               38.6       25.5    102.4    193.1

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

           cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         A_full     512 29  299.1      390.3        77.8     81.2      15.5          37.7          8.8             31.1       6.6     11.9         11.7         78.9
         A_full    2048 29  197.7      219.4         7.7    149.6      27.8          36.9          2.5             11.4      25.3     12.0         12.0        305.2
         A_full    8192 28  811.4      913.1        13.8    712.3      67.2          67.9          0.0              0.0     102.4     11.8         11.7       1208.0
         B_half     512 29  390.3      390.3        77.7     81.2      15.5         129.7          8.7            118.5       7.0     11.3          6.9         78.9
         B_half    2048 29  219.4      219.4         9.0    149.7      48.1          66.3          4.1             17.6      44.0      6.9          6.3        305.2
         B_half    8192 28  913.1      913.1        14.7    712.4     159.3         159.7          0.0              0.0     193.1      6.3          6.3       1208.0
         C_nic1     512 29  388.2      390.3        88.1     81.1      23.5         125.5         10.8            112.9      12.6      6.3          6.2         78.9
         C_nic1    2048 29  223.0      219.4         5.8    149.5      53.1          61.9          4.2             14.4      47.9      6.4          6.3        305.2
         C_nic1    8192 28  893.3      913.1        13.1    712.2     153.9         155.7          0.0              0.0     189.2      6.4          6.3       1208.0
       D_nicqp4     512 29  668.5      390.3        88.1     81.2     266.3         406.6        236.8            377.1      29.6      2.7          2.6         78.9
       D_nicqp4    2048 29  289.1      219.4         7.6    149.7     117.2         380.5          4.1            267.8     112.7      2.7          2.7        305.2
       D_nicqp4    8192 28 1146.8      913.1        14.3    712.3     410.5         412.3          0.0              0.0     444.3      2.7          2.7       1208.0
       E_nicqp8     512 29  997.9      390.3        75.5     81.0     592.6         735.5        543.5            684.7      50.3      1.6          1.5         78.9
       E_nicqp8    2048 29  862.7      219.4         5.5    149.5     195.7         783.8          8.8            592.8     189.1      1.6          1.6        305.2
       E_nicqp8    8192 28 1456.9      913.1        19.0    712.2     718.2         726.4          0.0              0.0     749.9      1.6          1.6       1208.0
     H_half_rep     512 29  391.0      390.3        90.3     81.1      15.7         129.6          8.5            118.3       7.1     11.1          6.8         78.9
     H_half_rep    2048 29  221.5      219.4         5.5    150.1      48.9          66.0          5.0             17.3      44.0      6.9          6.3        305.2
     H_half_rep    8192 28  903.2      913.1        13.9    712.4     159.2         159.5          0.0              0.0     193.1      6.3          6.3       1208.0
 M2_qp4_burst1s     512 29  492.2      390.3        76.3     81.2      35.3         328.1         10.6            302.9      23.3      3.4          3.1         78.7
 M2_qp4_burst1s    2048 29  263.4      219.4         8.6    149.6      96.5         117.2          2.4             40.1      56.6      5.4          3.2        305.1
 M2_qp4_burst1s    8192 28  929.8      913.1        14.5    712.2     104.9         347.3          0.0              0.0     139.1      8.7          3.2       1208.0
M2_qp4_burst250     512 29  344.9      390.3        90.6     81.2      35.2         109.2         13.0             97.2       6.7     11.7          3.1         78.9
M2_qp4_burst250    2048 29  269.6      219.4        10.0    149.7      68.4         107.5          2.4             21.2      38.3      8.0          3.1        305.2
M2_qp4_burst250    8192 28  920.3      913.1        15.8    712.3     126.5         197.1          0.0              0.0     165.6      7.3          5.2       1208.0
    M2_qp4_half     512 29  399.1      390.3        88.9     81.1      28.0         147.8         13.6            132.8      12.9      6.1          5.4         78.9
    M2_qp4_half    2048 29  225.9      219.4        10.3    149.6      53.2          68.2          2.9             18.2      50.0      6.1          5.8        305.2
    M2_qp4_half    8192 28  908.0      913.1        13.8    712.3     165.0         172.7          0.0              0.0     200.3      6.0          5.8       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

           cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         A_full default           0.00        32           11.80           11.73           11.87            11.93              6.60           102.38             1.00           11.80              45.88                       3.11                      10.02               11.90                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                            NaN
         B_half default           6.03        32            6.25            6.25            6.25            11.25              7.02           193.14             0.54           11.68              45.88                       2.69                       3.10                3.94                        NaN                          NaN                     0.01                       0.52             NaN                  NaN                                                            NaN
         C_nic1 default           0.00        32            6.39            6.34            6.42             6.25             12.59           189.16             1.00            6.39            1332.66                      10.76                      12.03               12.41                       0.00                        11.03                     0.00                      11.04           10.63              1285.00                                    1 flow 1GB continuous, 1 QP
       D_nicqp4 default           0.00        32            2.72            2.71            2.73             2.66             29.62           444.33             1.00            2.72            1315.24                      10.71                      11.74               12.40                        NaN                          NaN                     0.03                      11.19           10.66              1290.00                                   1 flow 1GB continuous, 4 QPs
       E_nicqp8 default           0.00        32            1.61            1.60            1.62             1.57             50.31           749.90             1.00            1.61            1364.59                      10.78                      12.36               12.39                       0.03                        11.40                     0.04                      11.41           10.87              1314.00                                   1 flow 1GB continuous, 8 QPs
     H_half_rep default           6.03        32            6.25            6.25            6.25            11.12              7.09           193.15             0.54           11.67              45.88                       3.25                       6.15                6.42                       0.01                         0.52                     0.02                       0.53             NaN                  NaN                                                            NaN
 M2_qp4_burst1s default           0.00        32            8.70            3.17           11.98             3.38             23.31           139.11             1.00            8.70             663.71                      10.35                      11.70               12.41                       0.00                         5.61                     0.08                       5.69            5.10              9803.00   4 QP bursts 1.0 s on / 1.0 s off, 64 MB messages, amp 0 GB/s
M2_qp4_burst250 default           0.00        32            7.30            5.20           11.93            11.72              6.73           165.57             1.00            7.30             609.91                       9.10                      10.88               12.08                        NaN                          NaN                     0.06                       5.51            4.95              9561.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
    M2_qp4_half default           0.00        32            6.03            5.85            6.11             6.12             12.88           200.30             1.00            6.03             790.52                       6.14                       6.88               12.38                       0.05                         6.67                     0.06                       6.68            6.11               740.00              4 QPs paced to C/2 aggregate (tenant entitlement)
