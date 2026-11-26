# Phase II per-token delta-fairness — plan p3_chunk_8192_4096 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_8192_4096)

Baseline (measured isolated fair share): **L_half_c4096** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.795,"burst_mb":32}; wire C = 11.59 GB/s (job 18399938, nodes della-l09g3 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms       0      25     50    100   250   500   1000
cond                                                     
L_full_c4096    0.0    0.0    0.0   0.0   0.0   0.0   0.0
L_half_c4096    0.0    0.0    0.0   0.0   0.0   0.0   0.0
L_qp4_c4096   100.0  100.0  100.0  75.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms       0      25     50    100   250   500   1000
cond                                                     
L_full_c4096    0.0    0.0    0.0   0.0   0.0   0.0   0.0
L_half_c4096    0.0    0.0    0.0   0.0   0.0   0.0   0.0
L_qp4_c4096   100.0  100.0  100.0  75.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

              n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%         ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                       
L_full_c4096     12    384         -28.8          -8.3          -5.8          -5.6         -30.8          -7.3          -5.8       0.0      [0.0,0.0]        0.0  [0.0,0.0]
L_half_c4096     12    384           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0      [0.0,0.0]        0.0  [0.0,0.0]
L_qp4_c4096      12    384         109.9         128.5         131.2         131.3         110.7         125.6         128.0     100.0  [100.0,100.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

        cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
L_full_c4096    2048  3        -21.8        -21.4        -21.3        -21.7        -21.3    0.00     12.0      2.4      25.5           45.5         5.0              5.1    0.00     0.00
L_full_c4096    8192  3        -50.4        -47.2        -46.4        -51.9        -45.1    0.00     11.7     0.00     103.3          192.7        14.2             14.0    0.00     0.00
L_full_c4096   16384  3        -38.9        -37.5        -37.2        -42.2        -32.9    0.00     11.7     0.00     205.9          385.4        24.9             24.9    0.00     0.00
L_full_c4096   32768  3         -8.6         -6.4         -5.8        -10.6         -5.6    0.00     11.8     0.00     408.4          770.9        47.3             47.4    0.00     0.00
L_half_c4096    2048  3         0.00         0.00         0.00         0.00         0.00    0.00      6.7      3.5      45.5           45.5         5.1              5.1    0.00     0.00
L_half_c4096    8192  3         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     192.7          192.7        14.0             14.0    0.00     0.00
L_half_c4096   16384  3         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     385.4          385.4        24.9             24.9    0.00     0.00
L_half_c4096   32768  3         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     770.9          770.9        47.4             47.4    0.00     0.00
 L_qp4_c4096    2048  3         64.8         65.3         65.5         64.9         67.8    0.00      2.7      2.3     111.4           45.5         4.5              5.1     1.0     0.00
 L_qp4_c4096    8192  3        121.4        123.2        123.6        120.9        128.6    0.00      2.7     0.00     443.8          192.7        13.2             14.0     1.0     0.00
 L_qp4_c4096   16384  3        122.6        126.9        128.0        120.2        131.3    0.00      2.7     0.00     886.3          385.4        24.6             24.9     1.0     0.00
 L_qp4_c4096   32768  3        109.8        111.2        111.5        108.8        111.7    0.00      2.7     0.00    1762.7          770.9        47.7             47.4     1.0     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

        cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
L_full_c4096    2048  3  187.4      209.0         5.0    150.8      27.9          28.3          2.4              2.8      25.5     12.0         12.0        306.7
L_full_c4096    8192  3  794.3      845.5        14.2    756.7      17.0          19.9          0.0              0.0     103.3     11.7         11.0       1208.0
L_full_c4096   16384  3 2049.5     2087.5        24.9   2016.9       3.1           3.3          0.0              0.0     205.9     11.7         11.7       2415.9
L_full_c4096   32768  3 6181.1     6192.9        47.3   6122.7       3.4           3.5          0.0              0.0     408.4     11.8         11.8       4831.8
L_half_c4096    2048  3  209.0      209.0         5.1    151.2      49.1          49.3          3.5              3.8      45.5      6.7          6.7        302.9
L_half_c4096    8192  3  845.5      845.5        14.0    762.6      63.9          64.0          0.0              0.0     192.7      6.3          6.3       1208.0
L_half_c4096   16384  3 2087.5     2087.5        24.9   2019.1      38.0          38.5          0.0              0.0     385.4      6.3          6.3       2415.9
L_half_c4096   32768  3 6192.9     6192.9        47.4   6135.6       3.3           3.4          0.0              0.0     770.9      6.3          6.3       4831.8
 L_qp4_c4096    2048  3  273.7      209.0         4.5    150.8     114.0         114.1          2.3              2.6     111.4      2.7          2.7        302.9
 L_qp4_c4096    8192  3  963.0      845.5        13.2    758.0     186.5         186.9          0.0              0.0     443.8      2.7          2.7       1208.0
 L_qp4_c4096   16384  3 2210.8     2087.5        24.6   2019.4     161.2         161.6          0.0              0.0     886.3      2.7          2.7       2415.9
 L_qp4_c4096   32768  3 6304.0     6192.9        47.7   6139.6     110.6         111.8          0.0              0.0    1762.7      2.7          2.7       4831.8

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

        cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
L_full_c4096 default           0.00        32           11.69           10.96           11.71              NaN               NaN           103.29             1.00           11.69              26.80                       3.87                       6.14                6.18                       0.01                         0.32                     0.02                       0.33             NaN                  NaN                          NaN
L_half_c4096 default           5.79        32            6.27            6.27            6.27              NaN               NaN           192.71             0.55           11.37              26.84                       3.25                       5.61                6.14                       0.01                         0.32                     0.01                       0.32             NaN                  NaN                          NaN
 L_qp4_c4096 default           0.00        32            2.72            2.72            2.73              NaN               NaN           443.77             1.00            2.72            1330.70                      10.73                      12.07               12.39                       0.00                        11.03                     0.00                      11.07           10.77              1303.00 1 flow 1GB continuous, 4 QPs
