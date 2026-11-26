# Phase II per-token delta-fairness — plan p4_multi_rep1 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep1)

Baseline (measured isolated fair share): **ref_half_u1024** ctl=; wire C = 12.244 GB/s (job 18448243, nodes della-l09g1 della-l09g3).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u1024      34.3   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_u1024      48.3   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_u1024   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
nat1_u1024         89   4272          -4.7           6.3          10.4          12.1          -2.6           8.0          12.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_half_u1024     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    nat1_u1024     512 30         0.34          7.8         10.6         0.13         11.2    0.00     11.9      2.6       6.6            6.9        11.3             14.3    0.00     0.00
    nat1_u1024    2048 30         -5.6          3.0          7.6         -5.7          7.6    0.00     11.5     0.00      26.3           35.4         6.1              5.2    0.00     0.00
    nat1_u1024    8192 29        -0.13          6.0         12.0         -4.9         12.1    0.00     11.9     0.00     101.6          141.6        17.4             13.6    0.00     0.00
ref_half_u1024     512 30         0.00         0.00         0.00         0.00         0.00    0.00     11.4      7.5       6.9            6.9        14.3             14.3    0.00     0.00
ref_half_u1024    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00      35.4           35.4         5.2              5.2    0.00     0.00
ref_half_u1024    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      8.5     0.00     141.6          141.6        13.6             13.6    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    nat1_u1024     512 30  82.7       79.9        11.3     48.6       9.5          18.4          2.6             11.8       6.6     11.9         11.5         78.9
    nat1_u1024    2048 30 201.1      211.5         6.1    168.6      15.3          22.1          0.0              0.0      26.3     11.5         11.2        302.0
    nat1_u1024    8192 29 933.2      931.4        17.4    867.8      15.0          15.5          0.0              0.0     101.6     11.9         10.7       1208.0
ref_half_u1024     512 30  79.9       79.9        14.3     48.2      14.4          16.4          7.5              9.6       6.9     11.4         11.2         78.9
ref_half_u1024    2048 30 211.5      211.5         5.2    168.2      21.9          32.2          0.0              0.0      35.4      8.5          8.5        302.0
ref_half_u1024    8192 29 931.4      931.4        13.6    866.4      21.9          22.2          0.0              0.0     141.6      8.5          8.5       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    nat1_u1024   orig              0       NaN           11.89           10.66           11.96            11.88              6.64           101.62             1.00           11.89             101.72                       1.53                       7.06               12.39                       0.62                         1.15                     0.62                       1.15
ref_half_u1024   orig              0       NaN            8.53            8.53            8.53            11.39              6.92           141.60             0.74           11.58              47.51                       1.53                       1.87                3.07                       0.01                         0.54                     0.01                       0.54
