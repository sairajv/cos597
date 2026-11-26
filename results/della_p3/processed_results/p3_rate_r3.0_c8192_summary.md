# Phase II per-token delta-fairness — plan rate (/home/sv4318/cos597/results/della_p3/raw_results/p3_rate)

Baseline (measured isolated fair share): **B_half_r3.0_c8192** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.58,"burst_mb":32}; wire C = 11.161 GB/s (job 18399941, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r3.0_c8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r3.0_c8192  84.4  71.5  69.2  62.2  30.4   8.6   0.0

## Fraction of requests with at least one violating token

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_r3.0_c8192     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_r3.0_c8192  98.8  97.3  97.3  90.0  46.2  20.4   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                              
B_half_r3.0_c8192      260  12480           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4_r3.0_c8192    260  12480         182.1         595.5         700.1         877.4           5.8         687.2         877.4      69.2  [65.5,72.9]       30.4  [26.4,35.6]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_r3.0_c8192     512 87         0.00         0.00         0.00         0.00         0.00    0.00      6.5    133.5      12.2           12.2       359.7            359.7    0.00     0.00
  B_half_r3.0_c8192    2048 87         0.00         0.00         0.00         0.00         0.00    0.00      5.8     67.4      52.7           52.7       206.7            206.7    0.00     0.00
  B_half_r3.0_c8192    8192 86         0.00         0.00         0.00         0.00         0.00    0.00      5.8     0.00     208.5          208.5       140.5            140.5    0.00     0.00
D_nicqp4_r3.0_c8192     512 87         38.4        674.1        865.7        179.6        840.9    0.00      2.6    314.8      29.8           12.2       362.0            359.7    0.72     0.34
D_nicqp4_r3.0_c8192    2048 87          5.1        607.5        856.8        114.4        851.0    0.00      2.7    303.7     114.1           52.7       206.3            206.7    0.67     0.28
D_nicqp4_r3.0_c8192    8192 86          5.7        679.9        877.4        150.3        864.7    0.00      2.7     0.00     454.5          208.5       133.3            140.5    0.68     0.29

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_r3.0_c8192     512 87 1457.2     1457.2       359.7    744.5     145.6         168.4        133.5            156.2      12.2      6.5          6.1         78.9
  B_half_r3.0_c8192    2048 87 1328.9     1328.9       206.7    617.8     120.1         221.0         67.4            168.5      52.7      5.8          5.6        305.2
  B_half_r3.0_c8192    8192 86 1504.6     1504.6       140.5    928.8     146.3         178.8          0.0              0.0     208.5      5.8          5.7       1208.0
D_nicqp4_r3.0_c8192     512 87 1672.2     1457.2       362.0    745.5     345.6         427.9        314.8            396.8      29.8      2.6          2.5         78.9
D_nicqp4_r3.0_c8192    2048 87 1605.1     1328.9       206.3    617.6     417.9         469.5        303.7            352.7     114.1      2.7          2.5        305.2
D_nicqp4_r3.0_c8192    8192 86 1740.1     1504.6       133.3    928.6     384.4         430.3          0.0              0.0     454.5      2.7          2.6       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_r3.0_c8192 default           5.58        32            5.79            5.69            5.96             6.47             12.20           208.54             0.54           10.79             140.09                       4.21                       5.79                6.08                       0.03                         1.52                     0.39                       1.88             NaN                  NaN                          NaN
D_nicqp4_r3.0_c8192 default           0.00        32            2.66            2.59            2.70             2.64             29.84           454.52             1.00            2.66            1340.62                      10.87                      12.25               12.39                       0.00                        11.24                     0.00                      11.33            9.90              1198.00 1 flow 1GB continuous, 4 QPs
