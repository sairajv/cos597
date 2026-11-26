# Phase II per-token delta-fairness — plan p3_chunk_2048_1024 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_2048_1024)

Baseline (measured isolated fair share): **L_half_c2048** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.096,"burst_mb":32}; wire C = 12.191 GB/s (job 18399939, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms      0     25    50    100   250   500   1000
cond                                                  
L_full_c2048  41.7   0.0   0.0   0.0   0.0   0.0   0.0
L_half_c2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0
L_qp4_c2048   80.5  75.0  45.8   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms      0     25    50    100   250   500   1000
cond                                                  
L_full_c2048  41.7   0.0   0.0   0.0   0.0   0.0   0.0
L_half_c2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0
L_qp4_c2048   91.7  75.0  50.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

              n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
L_full_c2048     12    384          -7.6          22.3          22.8          22.9          -7.9          18.3          22.6       0.0    [0.0,0.0]        0.0  [0.0,0.0]
L_half_c2048     12    384           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
L_qp4_c2048      12    384          47.8          73.7          74.6          75.1          48.7          71.2          75.1      45.8  [16.7,73.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

        cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
L_full_c2048    2048  3        -18.8        -17.9        -17.6        -18.6        -17.3    0.00     11.4     0.00      26.4           43.3         4.7              5.2    0.00     0.00
L_full_c2048    8192  3        -12.6        -10.5        -10.0        -11.6         -9.1    0.00     11.8     0.00     102.1          173.0        14.2             14.4    0.00     0.00
L_full_c2048   16384  3         13.9         20.9         22.6         14.0         22.9    0.00     11.9     0.00     202.5          345.9        25.2             25.9    0.00     0.00
L_full_c2048   32768  3          7.8         13.4         14.8         10.4         15.3    0.00     12.0     0.00     404.3          691.8        47.3             47.5    0.00     0.00
L_half_c2048    2048  3         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00      43.3           43.3         5.2              5.2    0.00     0.00
L_half_c2048    8192  3         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     173.0          173.0        14.4             14.4    0.00     0.00
L_half_c2048   16384  3         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     345.9          345.9        25.9             25.9    0.00     0.00
L_half_c2048   32768  3         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     691.8          691.8        47.5             47.5    0.00     0.00
 L_qp4_c2048    2048  3         68.0         73.7         75.1         67.8         74.7    0.00      2.7     0.00     110.6           43.3         4.7              5.2     1.0     0.00
 L_qp4_c2048    8192  3         56.1         62.9         64.6         55.7         68.8    0.00      2.7     0.00     444.8          173.0        13.4             14.4    0.67     0.00
 L_qp4_c2048   16384  3         47.9         49.3         49.6         45.0         50.8    0.00      2.7     0.00     887.1          345.9        24.5             25.9    0.17     0.00
 L_qp4_c2048   32768  3          1.7          1.9          2.0         -2.6          2.0    0.00      2.7     0.00    1778.1          691.8        48.5             47.5    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

        cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
L_full_c2048    2048  3  176.2      195.0         4.7    157.5       9.7          10.0          0.0              0.0      26.4     11.4         11.4        302.0
L_full_c2048    8192  3  810.5      823.2        14.2    788.7       2.8           2.9          0.0              0.0     102.1     11.8         11.8       1208.0
L_full_c2048   16384  3 2119.1     2105.3        25.2   2085.9       3.1           3.2          0.0              0.0     202.5     11.9         11.9       2415.9
L_full_c2048   32768  3 6335.9     6327.6        47.3   6276.9       3.2           3.4          0.0              0.0     404.3     12.0         11.9       4831.8
L_half_c2048    2048  3  195.0      195.0         5.2    157.7      27.4          28.0          0.0              0.0      43.3      7.0          7.0        302.0
L_half_c2048    8192  3  823.2      823.2        14.4    795.1       8.9           8.9          0.0              0.0     173.0      7.0          7.0       1208.0
L_half_c2048   16384  3 2105.3     2105.3        25.9   2071.2       2.8           2.9          0.0              0.0     345.9      7.0          7.0       2415.9
L_half_c2048   32768  3 6327.6     6327.6        47.5   6270.3       3.0           3.1          0.0              0.0     691.8      7.0          7.0       4831.8
 L_qp4_c2048    2048  3  261.7      195.0         4.7    157.4      94.4          95.3          0.0              0.0     110.6      2.7          2.7        302.0
 L_qp4_c2048    8192  3  887.5      823.2        13.4    792.6      76.2          76.3          0.0              0.0     444.8      2.7          2.7       1208.0
 L_qp4_c2048   16384  3 2154.9     2105.3        24.5   2074.5      50.1          50.7          0.0              0.0     887.1      2.7          2.7       2415.9
 L_qp4_c2048   32768  3 6326.5     6327.6        48.5   6270.0       2.9           3.1          0.0              0.0    1778.1      2.7          2.7       4831.8

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

        cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
L_full_c2048 default           0.00        32           11.84           11.84           11.86              NaN               NaN           102.05             1.00           11.84              26.89                       3.07                       3.07                3.96                       0.01                         0.32                     0.01                       0.32             NaN                  NaN                          NaN
L_half_c2048 default           6.10        32            6.98            6.98            6.98              NaN               NaN           173.01             0.60           11.65              26.86                       1.95                       3.07                3.08                       0.01                         0.32                     0.01                       0.32             NaN                  NaN                          NaN
 L_qp4_c2048 default           0.00        32            2.72            2.71            2.72              NaN               NaN           444.77             1.00            2.72            1314.55                      10.74                      11.61               12.39                       0.00                        10.93                     0.00                      10.93           10.62              1285.00 1 flow 1GB continuous, 4 QPs
