# Phase II per-token delta-fairness — plan p3_chunk_8192_4096 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_8192_4096)

Baseline (measured isolated fair share): **L_half_c8192** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.795,"burst_mb":32}; wire C = 11.59 GB/s (job 18399938, nodes della-l09g3 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms       0      25     50    100   250   500   1000
cond                                                     
L_full_c8192    0.0    0.0    0.0   0.0   0.0   0.0   0.0
L_half_c8192    0.0    0.0    0.0   0.0   0.0   0.0   0.0
L_qp4_c8192   100.0  100.0  100.0  75.0  28.6   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms       0      25     50    100   250   500   1000
cond                                                     
L_full_c8192    0.0    0.0    0.0   0.0   0.0   0.0   0.0
L_half_c8192    0.0    0.0    0.0   0.0   0.0   0.0   0.0
L_qp4_c8192   100.0  100.0  100.0  75.0  50.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

              n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%         ci50_%  viol250_%     ci250_%
cond                                                                                                                                                                        
L_full_c8192     12    384         -84.4         -20.0         -19.9         -19.6         -86.9         -21.2         -19.6       0.0      [0.0,0.0]        0.0   [0.0,0.0]
L_half_c8192     12    384           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0      [0.0,0.0]        0.0   [0.0,0.0]
L_qp4_c8192      12    384         244.4         285.3         285.7         285.8         246.8         266.3         279.0     100.0  [100.0,100.0]       28.6  [9.1,54.3]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

        cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
L_full_c8192    2048  3        -22.5        -20.2        -19.6        -21.0        -19.8    0.00     11.9      2.7      25.7           45.5         4.7              4.7    0.00     0.00
L_full_c8192    8192  3        -84.7        -72.9        -70.0        -84.6        -73.1    0.00     10.9     0.00     111.2          200.9        13.1             14.1    0.00     0.00
L_full_c8192   16384  3        -89.1        -76.0        -72.8        -79.8        -72.9    0.00     11.8     0.00     205.3          401.7        24.9             24.4    0.00     0.00
L_full_c8192   32768  3        -95.8        -95.7        -95.6        -95.7        -94.9    0.00     11.5     0.00     420.9          804.2        48.4             46.8    0.00     0.00
L_half_c8192    2048  3         0.00         0.00         0.00         0.00         0.00    0.00      6.7      3.4      45.5           45.5         4.7              4.7    0.00     0.00
L_half_c8192    8192  3         0.00         0.00         0.00         0.00         0.00    0.00      6.0     0.00     200.9          200.9        14.1             14.1    0.00     0.00
L_half_c8192   16384  3         0.00         0.00         0.00         0.00         0.00    0.00      6.0     0.00     401.7          401.7        24.4             24.4    0.00     0.00
L_half_c8192   32768  3         0.00         0.00         0.00         0.00         0.00    0.00      6.0     0.00     804.2          804.2        46.8             46.8    0.00     0.00
 L_qp4_c8192    2048  3         63.2         64.6         65.0         63.4         65.8    0.00      2.7      2.5     110.7           45.5         4.8              4.7     1.0     0.00
 L_qp4_c8192    8192  3        250.7        254.8        255.9        246.8        256.6    0.00      2.7     0.00     442.1          200.9        13.6             14.1     1.0     0.34
 L_qp4_c8192   16384  3        248.6        273.0        279.0        252.1        285.8    0.00      2.7     0.00     898.2          401.7        24.6             24.4     1.0     0.53
 L_qp4_c8192   32768  3        251.5        251.8        251.9        244.4        256.4    0.00      2.7     0.00    1785.9          804.2        47.3             46.8     1.0     0.27

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

        cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
L_full_c8192    2048  3  189.7      212.2         4.7    150.7      28.3          28.7          2.7              2.8      25.7     11.9         11.8        306.7
L_full_c8192    8192  3  835.7      914.0        13.1    742.1      76.0          76.4          0.0              0.0     111.2     10.9         10.8       1208.0
L_full_c8192   16384  3 2007.1     2094.0        24.9   1927.1      42.8          48.3          0.0              0.0     205.3     11.8         11.5       2415.9
L_full_c8192   32768  3 5862.7     5959.8        48.4   5804.9       3.1           3.4          0.0              0.0     420.9     11.5         11.5       4831.8
L_half_c8192    2048  3  212.2      212.2         4.7    151.0      48.9          49.1          3.4              3.5      45.5      6.7          6.7        303.0
L_half_c8192    8192  3  914.0      914.0        14.1    727.7     167.5         167.6          0.0              0.0     200.9      6.0          6.0       1208.0
L_half_c8192   16384  3 2094.0     2094.0        24.4   1917.6     142.9         145.6          0.0              0.0     401.7      6.0          6.0       2415.9
L_half_c8192   32768  3 5959.8     5959.8        46.8   5816.4      91.3          91.4          0.0              0.0     804.2      6.0          6.0       4831.8
 L_qp4_c8192    2048  3  277.2      212.2         4.8    150.5     113.3         114.3          2.5              2.6     110.7      2.7          2.7        302.9
 L_qp4_c8192    8192  3 1164.6      914.0        13.6    736.5     407.2         407.5          0.0              0.0     442.1      2.7          2.7       1208.0
 L_qp4_c8192   16384  3 2339.0     2094.0        24.6   1926.5     381.7         413.9          0.0              0.0     898.2      2.7          2.5       2415.9
 L_qp4_c8192   32768  3 6209.9     5959.8        47.3   5822.3     332.7         337.4          0.0              0.0    1785.9      2.7          2.6       4831.8

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

        cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
L_full_c8192 default           0.00        32           10.86           10.83           11.43              NaN               NaN           111.20             1.00           10.86              26.90                       5.53                       9.91               11.41                       0.01                         0.32                     0.11                       0.43             NaN                  NaN                          NaN
L_half_c8192 default           5.79        32            6.01            6.01            6.01              NaN               NaN           200.86             0.52           11.62              26.82                       4.85                       5.92                6.18                       0.01                         0.32                     0.12                       0.43             NaN                  NaN                          NaN
 L_qp4_c8192 default           0.00        32            2.73            2.73            2.74              NaN               NaN           442.11             1.00            2.73            1264.53                      10.72                      11.77               12.39                       0.00                        10.40                     0.13                      10.69           10.24              1239.00 1 flow 1GB continuous, 4 QPs
