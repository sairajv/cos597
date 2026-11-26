# Phase II per-token delta-fairness — plan p4_multi_rep2 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep2)

Baseline (measured isolated fair share): **ref_half_g8192** ctl=; wire C = 12.239 GB/s (job 18448244, nodes della-l09g4 della-l09g5).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_g8192      55.1   0.1   0.1   0.0   0.0   0.0   0.0
ref_half_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_g8192      64.0   1.1   1.1   0.0   0.0   0.0   0.0
ref_half_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
nat1_g8192         89   4272           0.3           9.4          13.4          76.8           0.2          10.2          76.8       0.1  [0.0,0.2]        0.0  [0.0,0.0]
ref_half_g8192     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    nat1_g8192     512 30        -0.88          3.7         76.8         -1.0         68.6    0.00     11.8      2.6       6.7            7.1        13.2             13.4    0.00     0.00
    nat1_g8192    2048 30        -0.50          6.9         10.1        -0.17         20.5    0.00     11.6     0.00      26.2           36.0         6.7              4.8    0.00     0.00
    nat1_g8192    8192 29          2.1          9.4         13.4          2.2         13.5    0.00     11.9     0.00     102.1          170.2        18.5             15.1    0.00     0.00
ref_half_g8192     512 30         0.00         0.00         0.00         0.00         0.00    0.00     11.1      7.8       7.1            7.1        13.4             13.4    0.00     0.00
ref_half_g8192    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      8.4     0.00      36.0           36.0         4.8              4.8    0.00     0.00
ref_half_g8192    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      7.1     0.00     170.2          170.2        15.1             15.1    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    nat1_g8192     512 30  81.7       79.1        13.2     50.3       9.3          15.1          2.6              8.2       6.7     11.8         11.6         78.9
    nat1_g8192    2048 30 201.5      203.8         6.7    182.4       3.3           9.5          0.0              0.0      26.2     11.6          8.0        304.1
    nat1_g8192    8192 29 925.4      922.2        18.5    861.2       2.3           2.5          0.0              0.0     102.1     11.9         10.7       1210.9
ref_half_g8192     512 30  79.1       79.1        13.4     50.4      14.9          22.0          7.8             14.9       7.1     11.1         11.0         78.9
ref_half_g8192    2048 30 203.8      203.8         4.8    182.3       3.4          10.6          0.0              0.0      36.0      8.4          8.4        304.1
ref_half_g8192    8192 29 922.2      922.2        15.1    859.8       2.5           2.7          0.0              0.0     170.2      7.1          7.1       1210.9

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    nat1_g8192   orig              0       NaN           11.86           10.66           12.00            11.77              6.69           102.14             1.00           11.86             101.72                       2.26                       8.94               12.27                       0.62                         1.15                     0.62                       1.15
ref_half_g8192   orig              0       NaN            7.11            7.11            7.12            11.14              7.09           170.22             0.62           11.45              47.50                       1.55                       3.58                6.16                       0.01                         0.54                     0.01                       0.54
