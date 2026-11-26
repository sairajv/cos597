# Phase II per-token delta-fairness — plan p4_multi_rep1 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep1)

Baseline (measured isolated fair share): **ref_quarter_u1024** ctl=; wire C = 12.244 GB/s (job 18448243, nodes della-l09g1 della-l09g3).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u1024         21.0   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u1024          6.7   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u1024         37.1   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u1024         32.6   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
ali3_u1024            89   4272          -9.9          10.3          12.4          15.3          -8.8          10.9          12.7       0.0  [0.0,0.0]        0.0  [0.0,0.0]
nat3_u1024            89   4272         -17.5           0.3           6.6          12.8         -10.3           7.4          12.8       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_u1024     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
       ali3_u1024     512 30         -8.0         11.1         12.7         -7.7         15.3    0.00     11.7      3.2       6.7           11.9        12.0             13.1    0.00     0.00
       ali3_u1024    2048 30        -24.0        -13.6         11.2        -23.5         10.4    0.00     11.3     0.00      26.6           66.8         6.2              5.2    0.00     0.00
       ali3_u1024    8192 29         0.76          8.9         10.3        -0.58         10.7    0.00      7.3     0.00     165.0          267.2        14.5             13.3    0.00     0.00
       nat3_u1024     512 30         -8.3         0.35         11.8         -8.8         11.8    0.00     11.7      3.0       6.7           11.9        12.9             13.1    0.00     0.00
       nat3_u1024    2048 30        -19.6         0.90          9.9        -22.6         10.9    0.00     11.3     0.00      26.8           66.8         5.7              5.2    0.00     0.00
       nat3_u1024    8192 29         -8.4          7.2         12.8        -23.9          5.1    0.00     10.5     0.00     114.9          267.2        15.5             13.3    0.00     0.00
ref_quarter_u1024     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.6      6.9      11.9           11.9        13.1             13.1    0.00     0.00
ref_quarter_u1024    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00      66.8           66.8         5.2              5.2    0.00     0.00
ref_quarter_u1024    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00     267.2          267.2        13.3             13.3    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
       ali3_u1024     512 30  84.4      115.0        12.0     48.5      13.8          30.9          3.2             11.6       6.7     11.7          3.9         78.9
       ali3_u1024    2048 30 206.5      230.1         6.2    168.4      15.3          22.3          0.0              0.0      26.6     11.3         11.2        302.0
       ali3_u1024    8192 29 935.4      934.6        14.5    868.0      39.7          41.0          0.0              0.0     165.0      7.3          6.8       1208.0
       nat3_u1024     512 30 112.1      115.0        12.9     48.0      10.8          18.3          3.0              8.0       6.7     11.7          6.0         78.9
       nat3_u1024    2048 30 208.6      230.1         5.7    168.2      20.6          39.2          0.0              0.0      26.8     11.3          5.8        302.0
       nat3_u1024    8192 29 935.2      934.6        15.5    867.6      15.1          21.7          0.0              0.0     114.9     10.5          8.6       1208.0
ref_quarter_u1024     512 30 115.0      115.0        13.1     48.3      23.1          27.1          6.9             15.3      11.9      6.6          4.8         78.9
ref_quarter_u1024    2048 30 230.1      230.1         5.2    168.4      41.5          48.5          0.0              0.0      66.8      4.5          4.5        302.0
ref_quarter_u1024    8192 29 934.6      934.6        13.3    867.5      41.5          42.0          0.0              0.0     267.2      4.5          4.5       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
       ali3_u1024   orig              0       NaN            7.32            6.84            7.42            11.70              6.74           164.99             1.00            7.32             210.13                       1.87                      12.26               12.42                       1.85                         2.37                     1.85                       2.37
       nat3_u1024   orig              0       NaN           10.51            8.64           11.79            11.69              6.75           114.90             1.00           10.51             210.15                       2.25                      10.68               12.39                       1.83                         2.36                     1.83                       2.36
ref_quarter_u1024   orig              0       NaN            4.52            4.51            4.52             6.64             11.87           267.19             0.39           11.59              47.51                       1.53                       1.85                2.51                       0.01                         0.54                     0.01                       0.54
