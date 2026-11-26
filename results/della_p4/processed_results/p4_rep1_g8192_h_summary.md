# Phase II per-token delta-fairness — plan p4_multi_rep1 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep1)

Baseline (measured isolated fair share): **ref_half_g8192** ctl=; wire C = 12.244 GB/s (job 18448243, nodes della-l09g1 della-l09g3).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_g8192      41.6   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_g8192      60.7   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
nat1_g8192         89   4272          -0.6           7.2          11.7          12.5          -0.7           7.5          11.8       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_half_g8192     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    nat1_g8192     512 30         -1.1          5.0         10.1         -1.0         11.9    0.00     11.6      2.5       6.8            7.1        15.2             12.2    0.00     0.00
    nat1_g8192    2048 30        -0.77          5.0          7.5        -0.72         12.5    0.00     11.6     0.00      26.3           35.9         6.9              6.9    0.00     0.00
    nat1_g8192    8192 29         0.07          7.3         11.8         0.43         12.1    0.00     11.7     0.00     103.5          170.2        16.8             13.7    0.00     0.00
ref_half_g8192     512 30         0.00         0.00         0.00         0.00         0.00    0.00     11.0      7.3       7.1            7.1        12.2             12.2    0.00     0.00
ref_half_g8192    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00      35.9           35.9         6.9              6.9    0.00     0.00
ref_half_g8192    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      7.1     0.00     170.2          170.2        13.7             13.7    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    nat1_g8192     512 30  80.9       77.7        15.2     50.8       9.3          14.9          2.5              7.9       6.8     11.6         11.4         78.9
    nat1_g8192    2048 30 205.2      202.8         6.9    182.3       2.4           9.5          0.0              0.0      26.3     11.6         11.4        304.1
    nat1_g8192    8192 29 925.5      924.5        16.8    862.2       2.3           2.5          0.0              0.0     103.5     11.7         10.3       1210.9
ref_half_g8192     512 30  77.7       77.7        12.2     50.7      14.4          21.8          7.3             14.6       7.1     11.0         10.7         78.9
ref_half_g8192    2048 30 202.8      202.8         6.9    182.7       3.8           9.7          0.0              0.0      35.9      8.5          8.4        304.1
ref_half_g8192    8192 29 924.5      924.5        13.7    862.2       2.4           2.6          0.0              0.0     170.2      7.1          7.1       1210.9

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    nat1_g8192   orig              0       NaN           11.70           10.30           11.92            11.63              6.78           103.47             1.00           11.70             101.72                       2.44                       8.56               12.28                       0.62                         1.15                     0.62                       1.15
ref_half_g8192   orig              0       NaN            7.11            7.11            7.12            11.04              7.15           170.25             0.63           11.37              47.51                       1.55                       3.88                6.16                       0.01                         0.54                     0.01                       0.54
