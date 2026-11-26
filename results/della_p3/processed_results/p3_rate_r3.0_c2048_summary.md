# Phase II per-token delta-fairness — plan rate (/home/sv4318/cos597/results/della_p3/raw_results/p3_rate)

Baseline (measured isolated fair share): **B_half_r3.0_c2048** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.58,"burst_mb":32}; wire C = 11.161 GB/s (job 18399941, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r3.0_c2048     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r3.0_c2048  97.7  91.7  75.9   1.4   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms              0     25    50    100   250   500   1000
cond                                                          
B_half_r3.0_c2048      0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r3.0_c2048  100.0  99.6  90.0   6.5   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                            
B_half_r3.0_c2048      260  12480           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_r3.0_c2048    260  12480          64.1          85.9         109.4         179.1           1.3         125.6         170.1      75.9  [72.4,79.4]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_r3.0_c2048     512 87         0.00         0.00         0.00         0.00         0.00    0.00      6.4     36.7      12.4           12.4       667.0            667.0    0.00     0.00
  B_half_r3.0_c2048    2048 87         0.00         0.00         0.00         0.00         0.00    0.00      6.4      3.8      47.1           47.1       353.1            353.1    0.00     0.00
  B_half_r3.0_c2048    8192 86         0.00         0.00         0.00         0.00         0.00    0.00      6.4     0.00     188.4          188.4       265.1            265.1    0.00     0.00
D_nicqp4_r3.0_c2048     512 87          1.4         62.8        157.2         74.0        132.6    0.00      2.6     93.3      30.0           12.4       668.1            667.0    0.85     0.00
D_nicqp4_r3.0_c2048    2048 87          1.2         69.0        170.1         69.1        179.1    0.00      2.7      1.9     114.8           47.1       359.3            353.1    0.89     0.00
D_nicqp4_r3.0_c2048    8192 86          1.4         44.1        170.1         53.1        157.6    0.00      2.6     0.00     457.4          188.4       261.5            265.1    0.53     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_r3.0_c2048     512 87 1171.7     1171.7       667.0    377.4      49.1          55.7         36.7             45.8      12.4      6.4          6.3         78.9
  B_half_r3.0_c2048    2048 87 1011.1     1011.1       353.1    512.3      51.5          56.5          3.8              8.6      47.1      6.4          6.2        305.2
  B_half_r3.0_c2048    8192 86 1403.4     1403.4       265.1   1007.5      35.4          49.2          0.0              0.0     188.4      6.4          6.4       1211.3
D_nicqp4_r3.0_c2048     512 87 1199.9     1171.7       668.1    377.7     124.0         128.7         93.3             98.6      30.0      2.6          2.5         78.9
D_nicqp4_r3.0_c2048    2048 87 1036.0     1011.1       359.3    513.1     118.5         128.5          1.9             13.8     114.8      2.7          2.5        305.2
D_nicqp4_r3.0_c2048    8192 86 1401.8     1403.4       261.5   1007.8      85.4         113.5          0.0              0.0     457.4      2.6          2.6       1211.3

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_r3.0_c2048 default           5.58        32            6.41            6.39            6.58             6.36             12.39           188.44             0.58           11.17             140.08                       2.60                       3.08                3.95                       0.03                         1.52                     0.11                       1.60             NaN                  NaN                          NaN
D_nicqp4_r3.0_c2048 default           0.00        32            2.64            2.58            2.69             2.63             30.01           457.38             1.00            2.64            1330.56                      11.16                      12.05               12.38                       0.00                        11.28                     0.01                      11.37            9.87              1194.00 1 flow 1GB continuous, 4 QPs
