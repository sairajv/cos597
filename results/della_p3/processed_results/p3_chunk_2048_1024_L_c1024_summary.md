# Phase II per-token delta-fairness — plan p3_chunk_2048_1024 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_2048_1024)

Baseline (measured isolated fair share): **L_half_c1024** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.096,"burst_mb":32}; wire C = 12.191 GB/s (job 18399939, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms      0     25    50    100   250   500   1000
cond                                                  
L_full_c1024  36.7   0.0   0.0   0.0   0.0   0.0   0.0
L_half_c1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0
L_qp4_c1024   66.7  35.9  16.7   8.3   8.3   8.3   8.3

## Fraction of requests with at least one violating token

delta_ms      0     25    50    100   250   500   1000
cond                                                  
L_full_c1024  50.0   0.0   0.0   0.0   0.0   0.0   0.0
L_half_c1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0
L_qp4_c1024   66.7  41.7  16.7   8.3   8.3   8.3   8.3

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

              n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%      ci50_%  viol250_%     ci250_%
cond                                                                                                                                                                     
L_full_c1024     12    384          -4.0          16.1          18.6          18.6          -3.4           9.8          14.9       0.0   [0.0,0.0]        0.0   [0.0,0.0]
L_half_c1024     12    384           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0   [0.0,0.0]        0.0   [0.0,0.0]
L_qp4_c1024      12    384          23.0        6384.4        6463.8        6522.8          24.1        2966.6        6522.8      16.7  [0.0,41.7]        8.3  [0.0,25.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

        cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
L_full_c1024    2048  3        -12.7         -1.1          1.8        -12.9          1.8    0.00      8.8     0.00      34.4           37.3       206.8            226.4    0.00     0.00
L_full_c1024    8192  3          4.2         12.7         14.9          2.5         18.6    0.00     10.7     0.00     113.1          147.1        14.2             14.5    0.00     0.00
L_full_c1024   16384  3         -4.3          3.6          5.6         -1.0          5.4    0.00      9.9     0.00     243.6          310.2        24.4             25.0    0.00     0.00
L_full_c1024   32768  3        -10.0         -1.4         0.81        -13.1        -0.13    0.00     10.0     0.00     482.1          641.5        46.4             48.0    0.00     0.00
L_half_c1024    2048  3         0.00         0.00         0.00         0.00         0.00    0.00      8.1     0.00      37.3           37.3       226.4            226.4    0.00     0.00
L_half_c1024    8192  3         0.00         0.00         0.00         0.00         0.00    0.00      8.2     0.00     147.1          147.1        14.5             14.5    0.00     0.00
L_half_c1024   16384  3         0.00         0.00         0.00         0.00         0.00    0.00      7.8     0.00     310.2          310.2        25.0             25.0    0.00     0.00
L_half_c1024   32768  3         0.00         0.00         0.00         0.00         0.00    0.00      7.5     0.00     641.5          641.5        48.0             48.0    0.00     0.00
 L_qp4_c1024    2048  3         35.2         52.7         57.1         34.5         56.7    0.00      2.3     0.00     129.8           37.3       218.8            226.4    0.33     0.00
 L_qp4_c1024    8192  3         24.8         32.1         33.9         24.4         33.9    0.00      2.5     0.00     488.8          147.1        13.7             14.5    0.00     0.00
 L_qp4_c1024   16384  3          2.9       5218.8       6522.8          2.6       6507.3    0.00      2.3     0.00    1048.9          310.2        25.1             25.0    0.33     0.33
 L_qp4_c1024   32768  3        -11.3         -5.7         -4.3         -9.7         -3.2    0.00      2.5     0.00    1968.7          641.5        46.7             48.0    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

        cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
L_full_c1024    2048  3  507.5      530.3       206.8    281.5      15.0          15.7          0.0              0.0      34.4      8.8          6.4        302.0
L_full_c1024    8192  3  916.7      911.0        14.2    895.4       2.5           3.1          0.0              0.0     113.1     10.7         10.1       1208.0
L_full_c1024   16384  3 2426.8     2426.3        24.4   2394.0       2.7           2.7          0.0              0.0     243.6      9.9          9.6       2415.9
L_full_c1024   32768  3 7396.3     7415.6        46.4   7279.2       2.4           3.1          0.0              0.0     482.1     10.0          9.4       4831.8
L_half_c1024    2048  3  530.3      530.3       226.4    280.7      15.8          18.5          0.0              0.0      37.3      8.1          6.8        302.0
L_half_c1024    8192  3  911.0      911.0        14.5    889.5       2.5           2.7          0.0              0.0     147.1      8.2          7.5       1208.0
L_half_c1024   16384  3 2426.3     2426.3        25.0   2393.1       2.3           2.4          0.0              0.0     310.2      7.8          7.5       2415.9
L_half_c1024   32768  3 7415.6     7415.6        48.0   7294.2       2.5           3.0          0.0              0.0     641.5      7.5          7.5       4831.8
 L_qp4_c1024    2048  3  560.1      530.3       218.8    280.9      58.8          59.2          0.0              0.0     129.8      2.3          2.1        302.0
 L_qp4_c1024    8192  3  944.0      911.0        13.7    893.4      27.4          31.7          0.0              0.0     488.8      2.5          2.3       1208.0
 L_qp4_c1024   16384  3 2424.1     2426.3        25.1   2383.2      10.1        5104.6          0.0              0.0    1048.9      2.3          0.7       2415.9
 L_qp4_c1024   32768  3 7407.6     7415.6        46.7   7283.0       3.5           3.5          0.0              0.0    1968.7      2.5          2.0       4831.8

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

        cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
L_full_c1024 default           0.00        32           10.68           10.11           11.53              NaN               NaN           113.14             1.00           10.68              26.93                       1.53                       1.54                1.58                       0.01                         0.32                     0.44                       0.75             NaN                  NaN                          NaN
L_half_c1024 default           6.10        32            8.21            7.52            8.31              NaN               NaN           147.06             0.86            9.58              26.85                       1.53                       1.54                2.00                       0.01                         0.32                     0.48                       0.79             NaN                  NaN                          NaN
 L_qp4_c1024 default           0.00        32            2.47            2.33            2.47              NaN               NaN           488.84             1.00            2.47            1094.14                       9.62                      10.85               12.28                       0.00                         8.64                     0.15                       9.10            8.64              1045.00 1 flow 1GB continuous, 4 QPs
