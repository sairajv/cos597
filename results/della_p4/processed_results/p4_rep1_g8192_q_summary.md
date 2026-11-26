# Phase II per-token delta-fairness — plan p4_multi_rep1 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep1)

Baseline (measured isolated fair share): **ref_quarter_g8192** ctl=; wire C = 12.244 GB/s (job 18448243, nodes della-l09g1 della-l09g3).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_g8192         27.9   0.0   0.0   0.0   0.0   0.0   0.0
nat3_g8192         24.9   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_g8192         40.4   0.0   0.0   0.0   0.0   0.0   0.0
nat3_g8192         33.7   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
ali3_g8192            89   4272          -8.0           5.1           9.4          11.3          -7.5           5.6          11.3       0.0  [0.0,0.0]        0.0  [0.0,0.0]
nat3_g8192            89   4272          -8.8           3.5          13.5          16.3          -7.6           4.5          15.9       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_g8192     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
       ali3_g8192     512 30         -7.8          1.8          2.9         -8.2          2.9    0.00     11.7      2.2       6.7           11.9        10.8             13.5    0.00     0.00
       ali3_g8192    2048 30        -19.5        -10.2          2.6        -19.0          2.6    0.00     11.5     0.00      26.5           67.0         6.1              5.4    0.00     0.00
       ali3_g8192    8192 29          2.1          6.1         11.3          1.7         11.3    0.00      6.5     0.00     186.0          332.3        16.0             16.1    0.00     0.00
       nat3_g8192     512 30         -7.9          2.4         15.9         -9.3         16.3    0.00     11.6      2.6       6.8           11.9        13.8             13.5    0.00     0.00
       nat3_g8192    2048 30        -19.2         -6.9          4.6        -19.2          4.6    0.00     11.4     0.00      26.6           67.0         6.1              5.4    0.00     0.00
       nat3_g8192    8192 29          1.4          3.6          5.3          1.2          5.3    0.00     10.7     0.00     113.5          332.3        14.2             16.1    0.00     0.00
ref_quarter_g8192     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.7     11.2      11.9           11.9        13.5             13.5    0.00     0.00
ref_quarter_g8192    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00      67.0           67.0         5.4              5.4    0.00     0.00
ref_quarter_g8192    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      3.6     0.00     332.3          332.3        16.1             16.1    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
       ali3_g8192     512 30  79.8      116.1        10.8     50.8       9.1          18.4          2.2              8.1       6.7     11.7         11.1         78.7
       ali3_g8192    2048 30 204.3      223.5         6.1    182.4       2.3          10.6          0.0              0.0      26.5     11.5         11.4        303.9
       ali3_g8192    8192 29 927.9      923.6        16.0    862.8       2.1           2.4          0.0              0.0     186.0      6.5          5.9       1210.9
       nat3_g8192     512 30  86.4      116.1        13.8     50.8       9.4          22.5          2.6              8.9       6.8     11.6          6.0         78.9
       nat3_g8192    2048 30 203.4      223.5         6.1    182.4       2.5          10.3          0.0              0.0      26.6     11.4          7.9        304.1
       nat3_g8192    8192 29 924.4      923.6        14.2    862.7       2.3           2.5          0.0              0.0     113.5     10.7          7.8       1210.9
ref_quarter_g8192     512 30 116.1      116.1        13.5     50.9      23.1          27.1         11.2             15.2      11.9      6.7          6.6         78.9
ref_quarter_g8192    2048 30 223.5      223.5         5.4    182.4      23.0          32.5          0.0              0.0      67.0      4.5          4.5        304.1
ref_quarter_g8192    8192 29 923.6      923.6        16.1    861.7       3.7           4.2          0.0              0.0     332.3      3.6          3.6       1210.9

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
       ali3_g8192   orig              0       NaN            6.51            5.94            7.34            11.68              6.74           185.99             1.00            6.51             210.10                       5.07                      12.26               12.42                       1.85                         2.37                     1.85                       2.37
       nat3_g8192   orig              0       NaN           10.67            7.82           11.73            11.64              6.78           113.47             1.00           10.67             210.13                       3.82                      11.11               12.40                       1.83                         2.36                     1.83                       2.36
ref_quarter_g8192   orig              0       NaN            3.64            3.64            3.64             6.65             11.86           332.31             0.32           11.31              47.52                       1.56                       3.06                3.58                       0.01                         0.54                     0.01                       0.54
