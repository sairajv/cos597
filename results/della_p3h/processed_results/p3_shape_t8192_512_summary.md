# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_t8192_512** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.109,"burst_mb":32,"chunk_max":8192,"chunk_tail":512}; wire C = 12.219 GB/s (job 18409637, nodes della-l08g1 della-l08g2).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms            0     25    50    100   250   500   1000
cond                                                        
B_half_t8192_512     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_t8192_512  97.6  91.5  87.4  65.5  53.9   2.6   0.0

## Fraction of requests with at least one violating token

delta_ms            0     25    50    100   250   500   1000
cond                                                        
B_half_t8192_512     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_t8192_512  98.8  94.2  90.7  69.8  57.0   7.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                    n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                             
B_half_t8192_512       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4_t8192_512     86   4128         253.0         304.0         632.1         690.6         235.9         657.4         690.6      87.4  [81.1,93.4]       53.9  [43.4,64.3]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

              cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_t8192_512     512 29         0.00         0.00         0.00         0.00         0.00    0.00      7.1     65.7      10.5           10.5       159.5            159.5    0.00     0.00
  B_half_t8192_512    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.9     0.00      38.6           38.6         7.7              7.7    0.00     0.00
  B_half_t8192_512    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     191.3          191.3        15.8             15.8    0.00     0.00
D_nicqp4_t8192_512     512 29        232.8        292.9        690.6        273.5        690.6    0.00      2.6    329.6      28.2           10.5       164.8            159.5    0.74     0.58
D_nicqp4_t8192_512    2048 29         62.2        299.4        658.1         62.3        647.5    0.00      2.7     0.00     113.8           38.6        10.5              7.7    0.89     0.26
D_nicqp4_t8192_512    8192 28        255.5        276.1        690.0        257.8        690.0    0.00      2.7     0.00     450.5          191.3        17.0             15.8     1.0     0.78

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

              cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_t8192_512     512 29  370.7      370.7       159.5    129.6      76.6          77.5         65.7             66.8      10.5      7.1          6.8         74.6
  B_half_t8192_512    2048 29  197.7      197.7         7.7    167.6      10.5          14.5          0.0              0.0      38.6      7.9          7.7        305.2
  B_half_t8192_512    8192 28  883.6      883.6        15.8    740.1     109.9         111.0          0.0              0.0     191.3      6.3          6.3       1211.4
D_nicqp4_t8192_512     512 29  657.0      370.7       164.8    129.0     358.0         363.6        329.6            335.5      28.2      2.6          2.5         74.6
D_nicqp4_t8192_512    2048 29  260.3      197.7        10.5    167.4      76.1         311.5          0.0            198.1     113.8      2.7          2.6        305.2
D_nicqp4_t8192_512    8192 28 1132.6      883.6        17.0    739.5     368.5         372.5          0.0              0.0     450.5      2.7          2.7       1211.4

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

              cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_t8192_512 default           6.11        32            6.33            6.32            6.36             7.11             10.49           191.35             0.56           11.34              45.95                       3.10                       6.20                6.56                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
D_nicqp4_t8192_512 default           0.00        32            2.69            2.66            2.71             2.65             28.20           450.51             1.00            2.69            1338.90                      10.67                      12.22               12.41                       0.03                        11.06                     0.03                      11.06           10.53              1274.00 1 flow 1GB continuous, 4 QPs
