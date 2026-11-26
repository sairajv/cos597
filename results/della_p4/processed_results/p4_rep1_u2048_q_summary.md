# Phase II per-token delta-fairness — plan p4_multi_rep1 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep1)

Baseline (measured isolated fair share): **ref_quarter_u2048** ctl=; wire C = 12.244 GB/s (job 18448243, nodes della-l09g1 della-l09g3).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms               0     25    50    100   250   500   1000
cond                                                           
ali3_u2048              1.9   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u2048              1.2   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u2048       0.0   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u2048_rep  53.7   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms               0     25    50    100   250   500   1000
cond                                                           
ali3_u2048              9.0   0.0   0.0   0.0   0.0   0.0   0.0
nat3_u2048              5.6   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u2048       0.0   0.0   0.0   0.0   0.0   0.0   0.0
ref_quarter_u2048_rep  68.5   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                       n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                            
ali3_u2048                89   4272         -44.1          -6.3           5.6          11.3         -39.3           3.1          10.4       0.0  [0.0,0.0]        0.0  [0.0,0.0]
nat3_u2048                89   4272         -55.0          -5.8           2.9           4.6         -53.6          -2.8           3.7       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_u2048         89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_quarter_u2048_rep     89   4272           0.3           2.7           4.5           7.0           0.2           2.9           6.5       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

                 cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
           ali3_u2048     512 30        -13.4          3.5         10.4        -18.0         11.3    0.00     11.4      7.1       6.9           11.9         9.2              9.7    0.00     0.00
           ali3_u2048    2048 30        -62.5        -51.4          5.2        -62.2          5.2    0.00     11.9      2.8      25.2           84.9         6.2              6.5    0.00     0.00
           ali3_u2048    8192 29        -34.3        -18.9         -8.3        -32.4        -10.6    0.00      8.7     0.00     139.0          339.7        15.1             15.2    0.00     0.00
           nat3_u2048     512 30        -17.6         -4.7          3.7        -22.0          4.6    0.00     11.7      2.7       6.8           11.9         9.1              9.7    0.00     0.00
           nat3_u2048    2048 30        -62.0        -32.8          3.5        -62.0          3.5    0.00     12.0      2.7      25.1           84.9         5.8              6.5    0.00     0.00
           nat3_u2048    8192 29        -52.1        -34.2        -16.4        -58.2        -15.3    0.00     10.0     0.00     121.3          339.7        17.8             15.2    0.00     0.00
    ref_quarter_u2048     512 30         0.00         0.00         0.00         0.00         0.00    0.00      6.6     15.1      11.9           11.9         9.7              9.7    0.00     0.00
    ref_quarter_u2048    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      3.5      5.3      84.9           84.9         6.5              6.5    0.00     0.00
    ref_quarter_u2048    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      3.6     0.00     339.7          339.7        15.2             15.2    0.00     0.00
ref_quarter_u2048_rep     512 30         0.44          2.6          6.5         0.45          7.0    0.00      6.6     15.2      12.0           11.9         6.5              9.7    0.00     0.00
ref_quarter_u2048_rep    2048 30         0.11          1.5          2.1         0.24          2.5    0.00      3.5      5.6      84.9           84.9         5.3              6.5    0.00     0.00
ref_quarter_u2048_rep    8192 29         0.09          2.4          3.9         0.39          6.9    0.00      3.6     0.00     339.7          339.7        13.1             15.2    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

                 cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
           ali3_u2048     512 30  76.3       89.0         9.2     48.7      13.7          28.4          7.1             13.3       6.9     11.4          5.7         78.9
           ali3_u2048    2048 30 198.7      263.3         6.2    152.0      28.0          37.1          2.8             12.1      25.2     11.9         11.8        301.1
           ali3_u2048    8192 29 846.1      874.5        15.1    762.7      53.9          65.8          0.0              0.0     139.0      8.7          6.0       1208.0
           nat3_u2048     512 30  74.9       89.0         9.1     48.4      10.3          17.6          2.7              8.1       6.8     11.7          6.0         78.9
           nat3_u2048    2048 30 199.5      263.3         5.8    151.7      28.2          40.0          2.7             12.5      25.1     12.0         11.3        301.1
           nat3_u2048    8192 29 833.9      874.5        17.8    761.4      27.9          52.3          0.0              0.0     121.3     10.0          8.6       1208.0
    ref_quarter_u2048     512 30  89.0       89.0         9.7     48.3      27.0          72.7         15.1             51.1      11.9      6.6          3.6         78.9
    ref_quarter_u2048    2048 30 263.3      263.3         6.5    151.7      90.2          96.5          5.3             11.6      84.9      3.5          3.5        301.1
    ref_quarter_u2048    8192 29 874.5      874.5        15.2    760.3      90.8          91.1          0.0              0.0     339.7      3.6          3.6       1208.0
ref_quarter_u2048_rep     512 30  89.3       89.0         6.5     48.4      27.0          72.8         15.2             51.3      12.0      6.6          3.7         78.9
ref_quarter_u2048_rep    2048 30 263.6      263.3         5.3    151.6      90.5          96.4          5.6             11.5      84.9      3.5          3.5        301.1
ref_quarter_u2048_rep    8192 29 872.3      874.5        13.1    761.0      90.9          91.1          0.0              0.0     339.7      3.6          3.6       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

                 cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
           ali3_u2048   orig              0       NaN            8.69            6.04            9.39            11.42              6.91           139.03             1.00            8.69             210.13                       4.70                      12.32               12.41                       1.85                         2.37                     1.85                       2.37
           nat3_u2048   orig              0       NaN            9.96            8.58           11.94            11.67              6.76           121.31             1.00            9.96             210.14                       3.90                      10.91               12.39                       1.84                         2.36                     1.83                       2.36
    ref_quarter_u2048   orig              0       NaN            3.56            3.56            3.56             6.61             11.93           339.66             0.31           11.40              47.57                       1.77                       2.93                3.48                       0.01                         0.54                     0.01                       0.54
ref_quarter_u2048_rep   orig              0       NaN            3.56            3.56            3.56             6.60             11.96           339.66             0.31           11.37              47.58                       1.63                       2.93                3.40                       0.01                         0.54                     0.01                       0.54
