# Phase II per-token delta-fairness — plan p4_multi_rep3 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep3)

Baseline (measured isolated fair share): **ref_half_u1024** ctl=; wire C = 12.243 GB/s (job 18448245, nodes della-l08g6 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u1024      27.2   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u1024      46.1   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
nat1_u1024         89   4272          -3.7           7.3          13.3          15.3          -1.2           7.2          13.9       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_half_u1024     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    nat1_u1024     512 30        -0.52          6.2          9.6         -1.2          9.8    0.00     11.7      2.7       6.7            7.1        13.8             13.8    0.00     0.00
    nat1_u1024    2048 30         -4.0          5.3          8.1         -4.6          8.8    0.00     11.4     0.00      26.5           35.5         5.0              5.0    0.00     0.00
    nat1_u1024    8192 29          1.0          4.1         13.9         -4.1         15.3    0.00     11.8     0.00     102.1          141.9        13.1             14.0    0.00     0.00
ref_half_u1024     512 30         0.00         0.00         0.00         0.00         0.00    0.00     11.2      7.4       7.1            7.1        13.8             13.8    0.00     0.00
ref_half_u1024    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00      35.5           35.5         5.0              5.0    0.00     0.00
ref_half_u1024    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00     141.9          141.9        14.0             14.0    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    nat1_u1024     512 30  79.0       78.5        13.8     48.0       9.5          15.3          2.7              8.5       6.7     11.7         11.6         78.9
    nat1_u1024    2048 30 205.3      206.5         5.0    167.8      15.2          25.1          0.0              0.0      26.5     11.4          8.1        302.0
    nat1_u1024    8192 29 928.4      925.7        13.1    864.5      15.2          17.4          0.0              0.0     102.1     11.8         10.6       1208.0
ref_half_u1024     512 30  78.5       78.5        13.8     47.9      14.6          16.4          7.4              9.3       7.1     11.2         11.0         78.9
ref_half_u1024    2048 30 206.5      206.5         5.0    167.8      21.7          25.4          0.0              0.0      35.5      8.5          8.5        302.0
ref_half_u1024    8192 29 925.7      925.7        14.0    863.3      21.7          21.9          0.0              0.0     141.9      8.5          8.5       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    nat1_u1024   orig              0       NaN           11.83           10.56           11.86            11.73              6.73           102.07             1.00           11.83             101.72                       1.53                       7.35               12.37                       0.62                         1.15                     0.62                       1.15
ref_half_u1024   orig              0       NaN            8.52            8.51            8.52            11.16              7.07           141.86             0.75           11.38              47.50                       1.53                       1.83                3.08                       0.01                         0.54                     0.01                       0.54
