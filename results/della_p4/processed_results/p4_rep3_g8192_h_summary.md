# Phase II per-token delta-fairness — plan p4_multi_rep3 (/home/sv4318/cos597/results/della_p4/raw_results/p4_multi_rep3)

Baseline (measured isolated fair share): **ref_half_g8192** ctl=; wire C = 12.243 GB/s (job 18448245, nodes della-l08g6 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_g8192      39.3   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
nat1_g8192      50.6   0.0   0.0   0.0   0.0   0.0   0.0
ref_half_g8192   0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%     ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                     
nat1_g8192         89   4272          -1.1           7.4          11.0          19.6          -1.1           7.1          10.5       0.0  [0.0,0.0]        0.0  [0.0,0.0]
ref_half_g8192     89   4272           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0  [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
    nat1_g8192     512 30         -1.4          3.1          7.6         -1.4          8.3    0.00     11.7      2.6       6.7            7.0        13.1             13.7    0.00     0.00
    nat1_g8192    2048 30         -1.0          4.2         10.5         -1.1         19.6    0.00     11.6     0.00      26.3           36.0         6.1              5.6    0.00     0.00
    nat1_g8192    8192 29         0.40          6.6         10.5         0.07         11.2    0.00     11.7     0.00     103.1          170.1        15.6             14.9    0.00     0.00
ref_half_g8192     512 30         0.00         0.00         0.00         0.00         0.00    0.00     11.3      6.0       7.0            7.0        13.7             13.7    0.00     0.00
ref_half_g8192    2048 30         0.00         0.00         0.00         0.00         0.00    0.00      8.4     0.00      36.0           36.0         5.6              5.6    0.00     0.00
ref_half_g8192    8192 29         0.00         0.00         0.00         0.00         0.00    0.00      7.1     0.00     170.1          170.1        14.9             14.9    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
    nat1_g8192     512 30  78.5       79.0        13.1     50.6       9.4          15.0          2.6              8.1       6.7     11.7         11.0         78.9
    nat1_g8192    2048 30 201.3      204.0         6.1    181.6       2.4          10.7          0.0              0.0      26.3     11.6         11.3        304.1
    nat1_g8192    8192 29 923.3      921.8        15.6    860.0       2.3           2.6          0.0              0.0     103.1     11.7         10.4       1210.9
ref_half_g8192     512 30  79.0       79.0        13.7     50.8      13.2          22.0          6.0             15.0       7.0     11.3         11.0         78.9
ref_half_g8192    2048 30 204.0      204.0         5.6    182.2       3.4          10.4          0.0              0.0      36.0      8.4          8.3        304.1
ref_half_g8192    8192 29 921.8      921.8        14.9    859.4       2.5           2.7          0.0              0.0     170.1      7.1          7.1       1210.9

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
    nat1_g8192   orig              0       NaN           11.74           10.40           11.80            11.70              6.74           103.10             1.00           11.74             101.72                       2.36                       8.75               12.35                       0.62                         1.15                     0.62                       1.15
ref_half_g8192   orig              0       NaN            7.12            7.11            7.12            11.30              6.98           170.06             0.61           11.66              47.51                       1.55                       3.90                6.16                       0.01                         0.54                     0.01                       0.54
