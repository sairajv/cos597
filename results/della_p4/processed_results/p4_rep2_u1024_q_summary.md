# Phase II per-token delta-fairness — plan p4_multi_rep2 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep2)

Baseline (measured isolated fair share): **ref_quarter_u1024** ctl=; wire C = 12.239 GB/s (job 18448244, nodes della-l09g4 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u1024          4.2   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u1024          6.0   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u1024         16.9   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u1024         19.1   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
ali3_u1024            89   4272         -22.9          -1.7           6.4          12.5         -17.6           3.3          11.5       0.0  [0.0,0.0]        0.0  [0.0,0.0]
nat3_u1024            89   4272         -21.6           2.6          10.6          13.2         -16.0           6.8          12.1       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_u1024     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
       ali3_u1024     512 30         -9.6         0.22         11.5        -10.1         12.5    0.00     11.6      2.6       6.8           11.9        15.2             14.4    0.00     0.00
       ali3_u1024    2048 30        -25.8         -3.8          3.5        -25.6          3.5    0.00     11.3     0.00      26.8           66.9         5.4              8.0    0.00     0.00
       ali3_u1024    8192 29        -11.0          2.3          8.2        -25.0          4.5    0.00      8.6     0.00     141.1          267.8        14.3             13.7    0.00     0.00
       nat3_u1024     512 30         -8.2          3.3          9.4         -9.3         13.2    0.00     11.6      2.8       6.8           11.9        11.0             14.4    0.00     0.00
       nat3_u1024    2048 30        -24.7         -7.9          1.8        -24.3          1.8    0.00     11.2     0.00      26.9           66.9         5.9              8.0    0.00     0.00
       nat3_u1024    8192 29        -10.9          6.4         12.1        -26.3          5.5    0.00     10.5     0.00     115.6          267.8        15.6             13.7    0.00     0.00
ref_quarter_u1024     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.6      6.6      11.9           11.9        14.4             14.4    0.00     0.00
ref_quarter_u1024    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00      66.9           66.9         8.0              8.0    0.00     0.00
ref_quarter_u1024    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00     267.8          267.8        13.7             13.7    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
       ali3_u1024     512 30  86.2      111.4        15.2     48.3       9.4          18.5          2.6             11.1       6.8     11.6         11.3         78.9
       ali3_u1024    2048 30 202.0      230.9         5.4    168.6      15.3          22.1          0.0              0.0      26.8     11.3         11.2        302.0
       ali3_u1024    8192 29 932.2      934.3        14.3    868.1      15.2          15.8          0.0              0.0     141.1      8.6          7.9       1208.0
       nat3_u1024     512 30  83.0      111.4        11.0     48.2       9.8          18.9          2.8             10.7       6.8     11.6          6.0         78.9
       nat3_u1024    2048 30 205.6      230.9         5.9    168.6      17.1          28.8          0.0              0.0      26.9     11.2          6.9        302.0
       nat3_u1024    8192 29 932.0      934.3        15.6    868.5      15.4          18.3          0.0              0.0     115.6     10.5          8.8       1208.0
ref_quarter_u1024     512 30 111.4      111.4        14.4     48.1      22.7          27.4          6.6             15.5      11.9      6.6          4.8         78.9
ref_quarter_u1024    2048 30 230.9      230.9         8.0    168.4      41.4          48.9          0.0              0.0      66.9      4.5          4.5        302.0
ref_quarter_u1024    8192 29 934.3      934.3        13.7    867.8      41.2          41.6          0.0              0.0     267.8      4.5          4.5       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
       ali3_u1024   orig              0       NaN            8.56            7.87            8.87            11.62              6.79           141.12             1.00            8.56             210.13                       3.28                      11.45               12.37                       1.85                         2.37                     1.85                       2.37
       nat3_u1024   orig              0       NaN           10.45            8.83           11.70            11.59              6.80           115.59             1.00           10.45             210.14                       2.45                      10.37               12.36                       1.83                         2.36                     1.83                       2.36
ref_quarter_u1024   orig              0       NaN            4.51            4.51            4.52             6.63             11.90           267.77             0.40           11.27              47.52                       1.53                       1.85                2.48                       0.01                         0.54                     0.01                       0.54
