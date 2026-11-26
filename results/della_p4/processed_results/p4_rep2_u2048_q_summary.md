# Phase II per-token delta-fairness — plan p4_multi_rep2 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep2)

Baseline (measured isolated fair share): **ref_quarter_u2048** ctl=; wire C = 12.239 GB/s (job 18448244, nodes della-l09g4 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u2048          1.6   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u2048          1.0   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u2048          7.9   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u2048          2.2   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
ali3_u2048            89   4272         -40.2          -5.3           2.4           4.4         -39.1           0.7           3.5       0.0  [0.0,0.0]        0.0  [0.0,0.0]
nat3_u2048            89   4272         -59.5          -6.4          -0.8           5.1         -55.4          -5.4           4.7       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_u2048     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
       ali3_u2048     512 30        -11.8        -0.37          3.5        -19.2          4.4    0.00      6.0      8.2      13.1           12.0         9.0              9.5    0.00     0.00
       ali3_u2048    2048 30        -63.1         -8.1          2.7        -62.5          2.7    0.00     11.9      2.7      25.3           84.9         5.1              5.5    0.00     0.00
       ali3_u2048    8192 29        -39.4        -13.1         -5.3        -38.9         -5.1    0.00      9.5     0.00     127.5          339.8        14.3             14.1    0.00     0.00
       nat3_u2048     512 30        -17.5         -6.0          4.7        -26.2          5.1    0.00     11.7      2.8       6.7           12.0         7.2              9.5    0.00     0.00
       nat3_u2048    2048 30        -63.2         -9.0        -0.84        -63.4        -0.84    0.00     12.0      2.7      25.1           84.9         5.0              5.5    0.00     0.00
       nat3_u2048    8192 29        -57.4        -44.2        -37.7        -64.8        -41.1    0.00      9.6     0.00     125.8          339.8        14.2             14.1    0.00     0.00
ref_quarter_u2048     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.6     15.4      12.0           12.0         9.5              9.5    0.00     0.00
ref_quarter_u2048    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      3.5      6.0      84.9           84.9         5.5              5.5    0.00     0.00
ref_quarter_u2048    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      3.6     0.00     339.8          339.8        14.1             14.1    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
       ali3_u2048     512 30  79.7       90.0         9.0     48.1      21.4          35.9          8.2             21.6      13.1      6.0          4.0         78.9
       ali3_u2048    2048 30 198.0      263.5         5.1    151.8      28.4          78.6          2.7             10.3      25.3     11.9          4.0        301.1
       ali3_u2048    8192 29 840.3      877.8        14.3    762.8      52.5          77.5          0.0              0.0     127.5      9.5          7.2       1208.0
       nat3_u2048     512 30  74.2       90.0         7.2     48.1      13.8          21.6          2.8             11.8       6.7     11.7          6.0         78.9
       nat3_u2048    2048 30 202.5      263.5         5.0    151.6      30.3          52.3          2.7             12.7      25.1     12.0          6.1        301.1
       nat3_u2048    8192 29 826.6      877.8        14.2    762.5      27.6          35.3          0.0              0.0     125.8      9.6          8.0       1208.0
ref_quarter_u2048     512 30  90.0       90.0         9.5     48.5      27.3          73.0         15.4             51.4      12.0      6.6          3.6         78.7
ref_quarter_u2048    2048 30 263.5      263.5         5.5    152.0      90.9          96.4          6.0             11.4      84.9      3.5          3.5        301.1
ref_quarter_u2048    8192 29 877.8      877.8        14.1    762.9      91.1          91.5          0.0              0.0     339.8      3.6          3.6       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
       ali3_u2048   orig              0       NaN            9.47            7.16            9.60             6.01             13.12           127.54             1.00            9.47             210.13                       4.01                      12.26               12.42                       1.85                         2.37                     1.85                       2.37
       nat3_u2048   orig              0       NaN            9.60            8.02           11.91            11.69              6.75           125.79             1.00            9.60             210.14                       4.44                      10.89               12.38                       1.83                         2.35                     1.83                       2.35
ref_quarter_u2048   orig              0       NaN            3.56            3.55            3.56             6.59             11.95           339.79             0.31           11.32              47.49                       1.63                       2.93                3.40                       0.01                         0.54                     0.01                       0.54
