# Phase II per-token delta-fairness — plan rate (/home/sv4318/cos597/results/della_p3/raw_results/p3_rate)

Baseline (measured isolated fair share): **B_half_r2.0_c8192** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.58,"burst_mb":32}; wire C = 11.161 GB/s (job 18399941, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r2.0_c8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r2.0_c8192  91.9  82.9  81.2  74.0  56.2   9.3   0.0

## Fraction of requests with at least one violating token

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r2.0_c8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r2.0_c8192  97.1  94.1  92.9  86.5  70.0  22.9   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                              
B_half_r2.0_c8192      170   8160           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4_r2.0_c8192    170   8160         260.4         604.3         743.0         938.3         247.4         740.9         938.3      81.2  [76.0,86.4]       56.2  [49.7,62.8]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_r2.0_c8192     512 57         0.00         0.00         0.00         0.00         0.00    0.00      6.5    132.0      12.0           12.0       273.5            273.5    0.00     0.00
  B_half_r2.0_c8192    2048 57         0.00         0.00         0.00         0.00         0.00    0.00      6.3     15.2      48.2           48.2        16.8             16.8    0.00     0.00
  B_half_r2.0_c8192    8192 56         0.00         0.00         0.00         0.00         0.00    0.00      5.8     0.00     208.6          208.6        23.7             23.7    0.00     0.00
D_nicqp4_r2.0_c8192     512 57        274.1        715.9        938.3        276.6        914.0    0.00      2.6    333.5      30.3           12.0       249.0            273.5    0.84     0.63
D_nicqp4_r2.0_c8192    2048 57         68.4        660.6        868.7         93.2        843.6    0.00      2.5    261.1     120.9           48.2        17.5             16.8    0.69     0.37
D_nicqp4_r2.0_c8192    8192 56        263.4        684.6        885.3        268.1        882.8    0.00      2.6     0.00     472.7          208.6        24.7             23.7    0.91     0.69

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_r2.0_c8192     512 57  780.2      780.2       273.5    220.2     144.4         158.2        132.0            146.2      12.0      6.5          5.8         78.9
  B_half_r2.0_c8192    2048 57  845.6      845.6        16.8    164.7      63.3         214.3         15.2            160.9      48.2      6.3          5.8        305.2
  B_half_r2.0_c8192    8192 56  959.0      959.0        23.7    717.5     175.6         177.6          0.0              0.0     208.6      5.8          5.7       1208.0
D_nicqp4_r2.0_c8192     512 57 1177.3      780.2       249.0    220.2     366.9         446.0        333.5            412.9      30.3      2.6          2.2         78.9
D_nicqp4_r2.0_c8192    2048 57  867.6      845.6        17.5    164.6     384.5         474.5        261.1            356.3     120.9      2.5          2.3        305.2
D_nicqp4_r2.0_c8192    8192 56 1337.8      959.0        24.7    717.3     433.8         459.2          0.0              0.0     472.7      2.6          2.4       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_r2.0_c8192 default           5.58        32            5.79            5.74            5.96             6.53             12.02           208.56             0.56           10.29              91.73                       4.26                       5.77                6.11                       0.02                         1.02                     0.20                       1.20             NaN                  NaN                          NaN
D_nicqp4_r2.0_c8192 default           0.00        32            2.56            2.40            2.63             2.60             30.34           472.74             1.00            2.56            1262.67                      10.40                      11.76               12.37                       0.00                        10.61                     0.14                      10.79            9.66              1168.00 1 flow 1GB continuous, 4 QPs
