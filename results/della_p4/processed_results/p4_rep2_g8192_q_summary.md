# Phase II per-token delta-fairness — plan p4_multi_rep2 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep2)

Baseline (measured isolated fair share): **ref_quarter_g8192** ctl=; wire C = 12.239 GB/s (job 18448244, nodes della-l09g4 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_g8192         47.9   2.1   0.0   0.0   0.0   0.0   0.0
nat3_g8192         28.4   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_g8192         53.9   3.4   0.0   0.0   0.0   0.0   0.0
nat3_g8192         38.2   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
ali3_g8192            89   4272          -4.7          18.3          28.4          43.5          -4.5          16.1          43.5       0.0  [0.0,0.0]        0.0  [0.0,0.0]
nat3_g8192            89   4272          -8.8           4.7          10.2          10.5          -8.0           5.4          10.5       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_g8192     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
       ali3_g8192     512 30         -6.4         15.7         16.8         -5.0         29.0    0.00     10.9      7.7       7.3           11.8        14.3             12.1    0.00     0.00
       ali3_g8192    2048 30        -19.8         -5.8          6.3        -19.8          6.2    0.00     11.6     0.00      26.2           67.0         5.2              5.0    0.00     0.00
       ali3_g8192    8192 29          4.9         15.4         43.5         12.4         40.5    0.00      6.8     0.00     176.9          332.3        13.8             14.2    0.00     0.00
       nat3_g8192     512 30         -9.2          1.8          4.6         -9.6          4.6    0.00     11.7      2.5       6.7           11.8        11.6             12.1    0.00     0.00
       nat3_g8192    2048 30        -19.8        -0.66          6.4        -19.8          6.3    0.00     11.6     0.00      26.3           67.0         5.2              5.0    0.00     0.00
       nat3_g8192    8192 29          2.1          5.7         10.5          1.5         10.5    0.00     10.8     0.00     112.1          332.3        14.7             14.2    0.00     0.00
ref_quarter_g8192     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.7     11.5      11.8           11.8        12.1             12.1    0.00     0.00
ref_quarter_g8192    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00      67.0           67.0         5.0              5.0    0.00     0.00
ref_quarter_g8192    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      3.6     0.00     332.3          332.3        14.2             14.2    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
       ali3_g8192     512 30  98.9      116.1        14.3     50.9      14.8          36.6          7.7             10.4       7.3     10.9          3.0         78.9
       ali3_g8192    2048 30 203.3      225.0         5.2    182.4       2.4           8.7          0.0              0.0      26.2     11.6         11.2        304.1
       ali3_g8192    8192 29 924.5      923.5        13.8    862.1      14.9          16.0          0.0              0.0     176.9      6.8          4.9       1210.9
       nat3_g8192     512 30  87.2      116.1        11.6     50.7       9.2          18.5          2.5              8.8       6.7     11.7         11.0         78.9
       nat3_g8192    2048 30 207.6      225.0         5.2    182.3       2.6          11.1          0.0              0.0      26.3     11.6          6.1        304.1
       nat3_g8192    8192 29 924.7      923.5        14.7    862.4       2.4           2.6          0.0              0.0     112.1     10.8          8.8       1210.9
ref_quarter_g8192     512 30 116.1      116.1        12.1     51.1      23.4          27.3         11.5             15.5      11.8      6.7          6.6         78.9
ref_quarter_g8192    2048 30 225.0      225.0         5.0    182.4      22.8          31.9          0.0              0.0      67.0      4.5          4.5        304.1
ref_quarter_g8192    8192 29 923.5      923.5        14.2    860.1       3.7           4.3          0.0              0.0     332.3      3.6          3.6       1210.9

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
       ali3_g8192   orig              0       NaN            6.84            4.94            7.00            10.86              7.28           176.93             1.00            6.84             210.14                       6.16                      12.35               12.42                       1.85                         2.37                     1.85                       2.37
       nat3_g8192   orig              0       NaN           10.80            8.84           11.82            11.73              6.73           112.15             1.00           10.80             210.13                       3.72                      10.97               12.33                       1.83                         2.36                     1.83                       2.36
ref_quarter_g8192   orig              0       NaN            3.64            3.64            3.64             6.67             11.83           332.30             0.32           11.44              47.52                       1.56                       3.05                3.58                       0.01                         0.54                     0.01                       0.54
