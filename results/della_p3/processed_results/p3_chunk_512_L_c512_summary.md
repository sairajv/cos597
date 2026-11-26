# Phase II per-token delta-fairness — plan p3_chunk_512 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_512)

Baseline (measured isolated fair share): **L_half_c512** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.12,"burst_mb":32}; wire C = 12.239 GB/s (job 18399940, nodes della-l09g3 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms     0     25    50    100   250   500   1000
cond                                                 
L_full_c512   1.8   0.0   0.0   0.0   0.0   0.0   0.0
L_half_c512   0.0   0.0   0.0   0.0   0.0   0.0   0.0
L_qp4_c512   43.2   1.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms     0     25    50    100   250   500   1000
cond                                                 
L_full_c512   8.3   0.0   0.0   0.0   0.0   0.0   0.0
L_half_c512   0.0   0.0   0.0   0.0   0.0   0.0   0.0
L_qp4_c512   50.0   8.3   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

             n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                  
L_full_c512     12    384         -11.6          -0.8           0.1           0.2         -11.9          -0.4           0.1       0.0  [0.0,0.0]        0.0  [0.0,0.0]
L_half_c512     12    384           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]
L_qp4_c512      12    384          -1.8          24.8          25.0          25.2          -3.7          21.6          23.2       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

       cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
L_full_c512    2048  3        -13.9         -3.5        -0.88        -12.7        -0.22    0.00     11.4     0.00      26.9           27.2      1692.0           1707.5    0.00     0.00
L_full_c512    8192  3        -10.0         -2.0         0.07         -9.4         0.17    0.00     11.7     0.00     103.7          108.4        14.0             13.8    0.00     0.00
L_full_c512   16384  3         -9.4         -3.5         -2.1         -9.0         -1.1    0.00     11.7     0.00     206.9          215.7        24.9             24.5    0.00     0.00
L_full_c512   32768  3        -18.1        -15.6        -14.9        -15.5        -13.0    0.00     11.7     0.00     413.8          432.8        47.6             48.1    0.00     0.00
L_half_c512    2048  3         0.00         0.00         0.00         0.00         0.00    0.00     11.1     0.00      27.2           27.2      1707.5           1707.5    0.00     0.00
L_half_c512    8192  3         0.00         0.00         0.00         0.00         0.00    0.00     11.1     0.00     108.4          108.4        13.8             13.8    0.00     0.00
L_half_c512   16384  3         0.00         0.00         0.00         0.00         0.00    0.00     11.2     0.00     215.7          215.7        24.5             24.5    0.00     0.00
L_half_c512   32768  3         0.00         0.00         0.00         0.00         0.00    0.00     11.2     0.00     432.8          432.8        48.1             48.1    0.00     0.00
 L_qp4_c512    2048  3         20.2         22.6         23.2         20.5         25.2    0.00      2.7     0.00     113.6           27.2      1705.4           1707.5    0.00     0.00
 L_qp4_c512    8192  3         -9.0         -3.1         -1.7         -8.1         -1.4    0.00      2.7     0.00     450.7          108.4        13.3             13.8    0.00     0.00
 L_qp4_c512   16384  3         -9.5         -4.4         -3.1        -14.5         0.23    0.00      2.7     0.00     894.7          215.7        23.7             24.5    0.00     0.00
 L_qp4_c512   32768  3         -4.2        -0.53         0.39         20.1         24.5    0.00      2.7     0.00    1791.4          432.8        47.4             48.1    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

       cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
L_full_c512    2048  3 2223.0     2238.9      1692.0    517.1       9.9          10.3          0.0              0.0      26.9     11.4         11.4        306.7
L_full_c512    8192  3 1027.7     1031.6        14.0   1006.1       2.7           2.7          0.0              0.0     103.7     11.7         11.6       1208.0
L_full_c512   16384  3 2870.3     2878.9        24.9   2837.1       2.6           2.7          0.0              0.0     206.9     11.7         11.6       2415.9
L_full_c512   32768  3 9112.7     9129.7        47.6   9019.6       7.9           7.9          0.0              0.0     413.8     11.7         11.7       4831.8
L_half_c512    2048  3 2238.9     2238.9      1707.5    518.9       6.5           8.5          0.0              0.0      27.2     11.1         11.0        301.1
L_half_c512    8192  3 1031.6     1031.6        13.8   1010.5       2.4           2.5          0.0              0.0     108.4     11.1         11.1       1208.0
L_half_c512   16384  3 2878.9     2878.9        24.5   2846.2       2.4           2.4          0.0              0.0     215.7     11.2         11.2       2415.9
L_half_c512   32768  3 9129.7     9129.7        48.1   9032.4       8.2           8.3          0.0              0.0     432.8     11.2         11.2       4831.8
 L_qp4_c512    2048  3 2259.0     2238.9      1705.4    519.8      29.8          30.4          0.0              0.0     113.6      2.7          2.7        301.0
 L_qp4_c512    8192  3 1027.1     1031.6        13.3   1006.7       2.6           2.6          0.0              0.0     450.7      2.7          2.7       1208.0
 L_qp4_c512   16384  3 2870.2     2878.9        23.7   2838.5       2.5           2.7          0.0              0.0     894.7      2.7          2.7       2415.9
 L_qp4_c512   32768  3 9126.6     9129.7        47.4   9033.6      29.0          29.7          0.0              0.0    1791.4      2.7          2.7       4831.8

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

       cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
L_full_c512 default           0.00        32           11.65           11.64           11.66              NaN               NaN           103.68             1.00           11.65              26.78                       0.77                       1.53                2.01                       0.01                         0.31                     0.01                       0.31             NaN                  NaN                          NaN
L_half_c512 default           6.12        32           11.15           11.14           11.19              NaN               NaN           108.37             0.99           11.27              26.78                       0.77                       1.53                2.30                       0.01                         0.31                     0.01                       0.31             NaN                  NaN                          NaN
 L_qp4_c512 default           0.00        32            2.68            2.66            2.70              NaN               NaN           450.71             1.00            2.68            1354.44                      11.09                      12.02               12.35                       0.00                        11.15                     0.00                      11.16           10.93              1322.00 1 flow 1GB continuous, 4 QPs
