# Phase II per-token delta-fairness — plan p4_multi_rep3 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep3)

Baseline (measured isolated fair share): **ref_quarter_u2048** ctl=; wire C = 12.243 GB/s (job 18448245, nodes della-l08g6 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u2048          2.4   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u2048          2.4   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u2048          5.6   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u2048          4.5   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u2048   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
ali3_u2048            89   4272         -60.2          -7.1           3.0           5.2         -53.7          -0.3           4.7       0.0  [0.0,0.0]        0.0  [0.0,0.0]
nat3_u2048            89   4272         -60.1          -6.8           3.9          16.2         -57.4          -2.3           1.1       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_u2048     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
       ali3_u2048     512 30        -16.9         -3.5          4.7        -21.5          5.2    0.00     11.5      2.7       6.9           11.9        10.2              9.1    0.00     0.00
       ali3_u2048    2048 30        -62.1         -7.7         0.46        -62.1         0.46    0.00     11.8      2.9      25.4           84.8         4.8              5.1    0.00     0.00
       ali3_u2048    8192 29        -51.3        -36.2        -18.7        -60.5        -18.1    0.00     10.5     0.00     115.0          339.6        13.6             13.2    0.00     0.00
       nat3_u2048     512 30        -16.2         -3.5          1.1        -20.7         16.2    0.00     11.7      2.7       6.7           11.9         7.6              9.1    0.00     0.00
       nat3_u2048    2048 30        -63.1        -34.3         0.03        -62.7         0.06    0.00     11.9      3.0      25.3           84.8         5.3              5.1    0.00     0.00
       nat3_u2048    8192 29        -55.5        -42.9        -36.6        -61.3        -38.5    0.00     10.0     0.00     120.2          339.6        14.8             13.2    0.00     0.00
ref_quarter_u2048     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.6     15.4      11.9           11.9         9.1              9.1    0.00     0.00
ref_quarter_u2048    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      3.6      6.1      84.8           84.8         5.1              5.1    0.00     0.00
ref_quarter_u2048    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      3.6     0.00     339.6          339.6        13.2             13.2    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
       ali3_u2048     512 30  76.4       90.9        10.2     48.1       9.7          26.9          2.7             13.9       6.9     11.5          5.9         78.9
       ali3_u2048    2048 30 199.5      261.6         4.8    151.2      28.6          55.1          2.9             10.6      25.4     11.8          5.9        301.1
       ali3_u2048    8192 29 827.3      875.3        13.6    761.1      27.9          53.9          0.0              0.0     115.0     10.5          7.6       1208.0
       nat3_u2048     512 30  75.7       90.9         7.6     48.2      12.6          21.8          2.7              9.0       6.7     11.7          6.0         78.9
       nat3_u2048    2048 30 199.2      261.6         5.3    151.1      29.1          40.7          3.0              9.8      25.3     11.9         10.6        301.1
       nat3_u2048    8192 29 824.3      875.3        14.8    760.9      27.8          41.4          0.0              0.0     120.2     10.0          9.4       1208.0
ref_quarter_u2048     512 30  90.9       90.9         9.1     48.2      27.2          72.8         15.4             51.4      11.9      6.6          3.7         78.9
ref_quarter_u2048    2048 30 261.6      261.6         5.1    151.1      90.9          97.0          6.1             12.2      84.8      3.6          3.5        301.1
ref_quarter_u2048    8192 29 875.3      875.3        13.2    761.3      91.0          91.3          0.0              0.0     339.6      3.6          3.6       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
       ali3_u2048   orig              0       NaN           10.51            7.62           11.22            11.47              6.88           114.96             1.00           10.51             210.14                       4.32                      11.60               12.38                       1.85                         2.37                     1.85                       2.37
       nat3_u2048   orig              0       NaN           10.05            9.41           11.85            11.71              6.74           120.22             1.00           10.05             210.13                       4.24                      10.69               12.41                       1.84                         2.36                     1.83                       2.36
ref_quarter_u2048   orig              0       NaN            3.56            3.56            3.56             6.61             11.94           339.57             0.31           11.60              47.51                       1.77                       3.07                3.40                       0.01                         0.54                     0.01                       0.54
