# Phase II per-token delta-fairness — plan p4_multi_rep3 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep3)

Baseline (measured isolated fair share): **ref_quarter_g8192** ctl=; wire C = 12.243 GB/s (job 18448245, nodes della-l08g6 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_g8192         23.9   0.0   0.0   0.0   0.0   0.0   0.0
nat3_g8192         16.1   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms           0     25    50    100   250   500   1000
cond                                                       
ali3_g8192         32.6   0.0   0.0   0.0   0.0   0.0   0.0
nat3_g8192         23.6   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                   n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
ali3_g8192            89   4272          -7.5           6.5          14.0          14.5          -6.9           6.9          14.5       0.0  [0.0,0.0]        0.0  [0.0,0.0]
nat3_g8192            89   4272          -8.2           2.5           4.8           6.1          -7.9           3.6           5.5       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_g8192     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

             cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
       ali3_g8192     512 30         -9.6         0.54          5.9         -9.7          6.9    0.00     11.7      2.8       6.7           11.9        13.3             13.3    0.00     0.00
       ali3_g8192    2048 30        -11.1          3.0          7.6        -10.5          8.0    0.00      7.9     0.00      38.3           67.0         6.3              5.1    0.00     0.00
       ali3_g8192    8192 29         0.32          7.8         14.5        -0.34         14.2    0.00      7.5     0.00     160.9          332.3        17.9             15.3    0.00     0.00
       nat3_g8192     512 30         -9.7          1.2          4.2        -10.1          6.1    0.00     11.8      2.6       6.7           11.9        13.0             13.3    0.00     0.00
       nat3_g8192    2048 30        -17.7         -1.4          1.4        -18.4          1.9    0.00     11.6     0.00      26.2           67.0         7.4              5.1    0.00     0.00
       nat3_g8192    8192 29        -0.19          3.8          5.5         -1.7          5.9    0.00     10.3     0.00     117.2          332.3        14.9             15.3    0.00     0.00
ref_quarter_g8192     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.6     11.7      11.9           11.9        13.3             13.3    0.00     0.00
ref_quarter_g8192    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      4.5     0.00      67.0           67.0         5.1              5.1    0.00     0.00
ref_quarter_g8192    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      3.6     0.00     332.3          332.3        15.3             15.3    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

             cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
       ali3_g8192     512 30  79.3      115.5        13.3     50.9       9.9          21.6          2.8              8.7       6.7     11.7          8.7         78.7
       ali3_g8192    2048 30 211.3      225.5         6.3    182.0      10.1          21.3          0.0              0.0      38.3      7.9          6.5        303.9
       ali3_g8192    8192 29 921.7      922.2        17.9    859.9       2.3           2.6          0.0              0.0     160.9      7.5          7.0       1210.9
       nat3_g8192     512 30  82.1      115.5        13.0     50.7       9.6          21.7          2.6              9.5       6.7     11.8          6.1         78.9
       nat3_g8192    2048 30 208.6      225.5         7.4    181.9       5.4          11.7          0.0              0.0      26.2     11.6          7.9        304.1
       nat3_g8192    8192 29 921.9      922.2        14.9    859.9       2.2           2.7          0.0              0.0     117.2     10.3          8.0       1210.9
ref_quarter_g8192     512 30 115.5      115.5        13.3     51.5      23.6          27.4         11.7             15.4      11.9      6.6          6.6         78.9
ref_quarter_g8192    2048 30 225.5      225.5         5.1    182.1      23.0          33.6          0.0              0.0      67.0      4.5          4.5        304.1
ref_quarter_g8192    8192 29 922.2      922.2        15.3    859.1       3.8           4.5          0.0              0.0     332.3      3.6          3.6       1210.9

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

             cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
       ali3_g8192   orig              0       NaN            7.53            7.02            8.77            11.72              6.72           160.86             1.00            7.53             210.11                       4.90                      11.98               12.41                       1.85                         2.37                     1.85                       2.37
       nat3_g8192   orig              0       NaN           10.33            7.99           11.92            11.83              6.67           117.18             1.00           10.33             210.14                       3.94                      10.64               12.42                       1.83                         2.36                     1.83                       2.36
ref_quarter_g8192   orig              0       NaN            3.64            3.64            3.65             6.64             11.87           332.26             0.32           11.38              47.50                       1.55                       2.99                3.50                       0.01                         0.54                     0.01                       0.54
