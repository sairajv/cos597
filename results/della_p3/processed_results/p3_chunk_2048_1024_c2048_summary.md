# Phase II per-token delta-fairness — plan p3_chunk_2048_1024 (/home/sv4318/cos597/results/della_p3/raw_results/p3_chunk_2048_1024)

Baseline (measured isolated fair share): **B_half_c2048** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.096,"burst_mb":32}; wire C = 12.191 GB/s (job 18399939, nodes della-l07g5 della-l08g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half_c2048     0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c2048  99.2  89.5  71.6   1.4   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms         0     25    50    100   250   500   1000
cond                                                     
B_half_c2048      0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c2048  100.0  96.5  77.9   5.8   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                       
B_half_c2048       86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_c2048     86   4128          64.7          82.2         186.0         194.8          62.0         108.3         194.8      71.6  [62.1,80.4]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
  B_half_c2048     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.4      9.3       6.9            6.9       171.2            171.2    0.00     0.00
  B_half_c2048    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00      43.2           43.2         6.3              6.3    0.00     0.00
  B_half_c2048    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     172.9          172.9        13.8             13.8    0.00     0.00
D_nicqp4_c2048     512 29         32.4         79.1        115.1         52.3         97.6    0.00      2.7     40.7      29.5            6.9       181.7            171.2    0.52     0.00
D_nicqp4_c2048    2048 29         70.4         81.8        194.8         70.6        186.6    0.00      2.7     0.00     112.8           43.2         8.2              6.3    0.93     0.00
D_nicqp4_c2048    8192 28         53.8         79.8        126.3         61.1        116.3    0.00      2.7     0.00     450.7          172.9        14.9             13.8    0.69     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
  B_half_c2048     512 29 331.5      331.5       171.2     82.0      16.2          46.0          9.3             34.6       6.9     11.4          7.0         78.9
  B_half_c2048    2048 29 206.0      206.0         6.3    157.8      27.6          35.0          0.0              0.0      43.2      7.0          7.0        302.0
  B_half_c2048    8192 28 821.0      821.0        13.8    794.7       8.4          32.3          0.0              0.0     172.9      7.0          7.0       1208.0
D_nicqp4_c2048     512 29 384.2      331.5       181.7     82.0      74.7         122.6         40.7             93.0      29.5      2.7          2.5         78.9
D_nicqp4_c2048    2048 29 278.1      206.0         8.2    157.5      98.7         110.6          0.0              0.0     112.8      2.7          2.5        302.0
D_nicqp4_c2048    8192 28 874.8      821.0        14.9    795.1      76.0          83.2          0.0              0.0     450.7      2.7          2.6       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers              neighbour_label
  B_half_c2048 default           6.10        32            6.99            6.98            6.99            11.38              6.93           172.93             0.60           11.67              45.96                       2.47                       3.10                3.94                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                          NaN
D_nicqp4_c2048 default           0.00        32            2.68            2.56            2.87             2.67             29.49           450.73             1.00            2.68            1247.09                      10.36                      11.46               12.34                       0.00                        10.44                     0.41                      10.87            9.96              1204.00 1 flow 1GB continuous, 4 QPs
  L_full_c2048 default           0.00        32           11.84           11.84           11.86              NaN               NaN           102.05             1.00           11.84              26.89                       3.07                       3.07                3.96                       0.01                         0.32                     0.01                       0.32             NaN                  NaN                          NaN
  L_half_c2048 default           6.10        32            6.98            6.98            6.98              NaN               NaN           173.01             0.60           11.65              26.86                       1.95                       3.07                3.08                       0.01                         0.32                     0.01                       0.32             NaN                  NaN                          NaN
   L_qp4_c2048 default           0.00        32            2.72            2.71            2.72              NaN               NaN           444.77             1.00            2.72            1314.55                      10.74                      11.61               12.39                       0.00                        10.93                     0.00                      10.93           10.62              1285.00 1 flow 1GB continuous, 4 QPs
