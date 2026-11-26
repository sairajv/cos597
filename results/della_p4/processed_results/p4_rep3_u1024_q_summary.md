# Phase II per-token delta-fairness — plan p4_multi_rep3 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep3)

Baseline (measured isolated fair share): **ref_quarter_u1024** ctl=; wire C = 12.243 GB/s (job 18448245, nodes della-l08g6 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u1024         38.1   1.8   0.2   0.0   0.0   0.0   0.0
nat3_u1024          3.8   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_u1024         46.1   7.9   3.4   0.0   0.0   0.0   0.0
nat3_u1024         22.5   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
ali3_u1024            89   4272          -9.7          21.8          26.4          75.0          -7.1          25.8          75.0       0.2  [0.0,0.4]        0.0  [0.0,0.0]
nat3_u1024            89   4272         -21.1          -1.4           2.9          10.9         -10.7           4.5          10.9       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_u1024     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
       ali3_u1024     512 30         -2.3         15.0         26.5         -1.6         27.6    0.00      7.6      6.9      14.1           11.9        13.4             11.3    0.00     0.00
       ali3_u1024    2048 30        -25.6        -14.8          1.3        -26.0         0.40    0.00     11.4     0.00      26.5           66.8         5.1              4.8    0.00     0.00
       ali3_u1024    8192 29          6.5         35.0         75.0         10.8         67.0    0.00      7.1     0.00     169.8          267.5        13.4             13.3    0.01     0.00
       nat3_u1024     512 30         -8.7          2.3          4.3         -9.1          6.5    0.00     11.7      2.8       6.7           11.9        16.0             11.3    0.00     0.00
       nat3_u1024    2048 30        -24.3         -1.2          4.6        -24.7          3.0    0.00     11.4     0.00      26.4           66.8         5.3              4.8    0.00     0.00
       nat3_u1024    8192 29        -16.0          5.2         10.9        -23.1          3.7    0.00      9.8     0.00     123.3          267.5        15.9             13.3    0.00     0.00
ref_quarter_u1024     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.6      6.7      11.9           11.9        11.3             11.3    0.00     0.00
ref_quarter_u1024    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00      66.8           66.8         4.8              4.8    0.00     0.00
ref_quarter_u1024    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00     267.5          267.5        13.3             13.3    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
       ali3_u1024     512 30 102.7      114.3        13.4     48.0      21.5          40.7          6.9             14.3      14.1      7.6          3.0         78.9
       ali3_u1024    2048 30 205.4      229.1         5.1    167.8      15.1          22.7          0.0              0.0      26.5     11.4          8.2        302.0
       ali3_u1024    8192 29 935.8      930.0        13.4    865.3      52.2          52.9          0.0              0.0     169.8      7.1          5.7       1208.0
       nat3_u1024     512 30  81.8      114.3        16.0     48.1       9.7          18.0          2.8              8.5       6.7     11.7         11.6         78.9
       nat3_u1024    2048 30 206.1      229.1         5.3    168.1      17.7          27.6          0.0              0.0      26.4     11.4          7.7        302.0
       nat3_u1024    8192 29 928.9      930.0        15.9    866.6      15.2          15.4          0.0              0.0     123.3      9.8          8.1       1208.0
ref_quarter_u1024     512 30 114.3      114.3        11.3     48.2      23.1          27.3          6.7             15.4      11.9      6.6          4.8         78.9
ref_quarter_u1024    2048 30 229.1      229.1         4.8    168.0      41.2          47.9          0.0              0.0      66.8      4.5          4.5        302.0
ref_quarter_u1024    8192 29 930.0      930.0        13.3    864.7      41.3          41.5          0.0              0.0     267.5      4.5          4.5       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
       ali3_u1024   orig              0       NaN            7.12            5.67            8.54             7.58             14.09           169.76             1.00            7.12             210.12                       1.62                      12.34               12.42                       1.85                         2.37                     1.85                       2.37
       nat3_u1024   orig              0       NaN            9.80            8.11           11.79            11.73              6.72           123.31             1.00            9.80             210.13                       2.35                      10.59               12.42                       1.82                         2.35                     1.82                       2.34
ref_quarter_u1024   orig              0       NaN            4.52            4.51            4.52             6.63             11.90           267.50             0.40           11.35              47.50                       1.53                       1.86                2.83                       0.01                         0.54                     0.01                       0.54
