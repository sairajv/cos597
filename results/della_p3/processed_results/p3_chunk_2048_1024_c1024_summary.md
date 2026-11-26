# Phase II per-token delta-fairness — plan p3_chunk_2048_1024 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_2048_1024)

Baseline (measured isolated fair share): **B_half_c1024** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.096,"burst_mb":32}; wire C = 12.191 GB/s (job 18399939, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half_c1024     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c1024  95.4  60.5   6.6   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half_c1024     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c1024  96.5  69.8   9.3   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%      ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                      
B_half_c1024       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0   [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_c1024     86   4128          30.0          50.6          72.3          81.9          22.8          51.0          81.2       6.6  [2.2,11.6]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_c1024     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.0      9.1       7.2            7.2       195.5            195.5    0.00     0.00
  B_half_c1024    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      8.4     0.00      35.8           35.8        10.1             10.1    0.00     0.00
  B_half_c1024    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      8.2     0.00     147.7          147.7        14.2             14.2    0.00     0.00
D_nicqp4_c1024     512 29         22.7         35.5         69.7         27.7         54.3    0.00      2.5     10.3      31.5            7.2       195.4            195.5    0.06     0.00
D_nicqp4_c1024    2048 29         37.2         52.6         81.2         39.8         81.9    0.00      2.5     0.00     119.9           35.8         8.7             10.1    0.14     0.00
D_nicqp4_c1024    8192 28          6.5         36.2         43.6         19.9         44.2    0.00      2.5     0.00     476.8          147.7        15.3             14.2    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_c1024     512 29 423.6      423.6       195.5    207.0      16.3          21.4          9.1             11.3       7.2     11.0          7.0         78.9
  B_half_c1024    2048 29 194.9      194.9        10.1    171.5       6.2          20.9          0.0              0.0      35.8      8.4          7.7        302.0
  B_half_c1024    8192 28 922.1      922.1        14.2    899.8       2.5           7.5          0.0              0.0     147.7      8.2          7.7       1208.0
D_nicqp4_c1024     512 29 449.0      423.6       195.4    207.0      42.7          71.1         10.3             40.7      31.5      2.5          2.2         78.9
D_nicqp4_c1024    2048 29 239.3      194.9         8.7    171.1      45.2          63.0          0.0              0.0     119.9      2.5          2.3        302.0
D_nicqp4_c1024    8192 28 934.1      922.1        15.3    900.3      24.1          33.8          0.0              0.0     476.8      2.5          2.4       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_c1024 default           6.10        32            8.17            7.71            8.41            10.96              7.20           147.74             0.81           10.17              45.94                       1.53                       2.01                3.08                       0.01                         0.52                     0.23                       0.74             NaN                  NaN                          NaN
D_nicqp4_c1024 default           0.00        32            2.53            2.37            2.60             2.50             31.53           476.76             1.00            2.53            1210.54                      10.08                      11.14               12.19                       0.03                        10.17                     0.20                      10.34            9.64              1166.00 1 flow 1GB continuous, 4 QPs
  L_full_c1024 default           0.00        32           10.68           10.11           11.53              NaN               NaN           113.14             1.00           10.68              26.93                       1.53                       1.54                1.58                       0.01                         0.32                     0.44                       0.75             NaN                  NaN                          NaN
  L_half_c1024 default           6.10        32            8.21            7.52            8.31              NaN               NaN           147.06             0.86            9.58              26.85                       1.53                       1.54                2.00                       0.01                         0.32                     0.48                       0.79             NaN                  NaN                          NaN
   L_qp4_c1024 default           0.00        32            2.47            2.33            2.47              NaN               NaN           488.84             1.00            2.47            1094.14                       9.62                      10.85               12.28                       0.00                         8.64                     0.15                       9.10            8.64              1045.00 1 flow 1GB continuous, 4 QPs
