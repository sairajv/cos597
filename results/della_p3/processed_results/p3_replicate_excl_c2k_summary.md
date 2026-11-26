# Phase II per-token delta-fairness — plan p3_replicate_excl (/home/sv4318/cos597/results/della_p3/raw_results/p3_replicate_excl)

Baseline (measured isolated fair share): **B_half_c2k** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.121,"burst_mb":32}; wire C = 12.242 GB/s (job 18398454, nodes della-l09g3 della-l09g4).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms             0     25    50    100   250   500   1000
cond                                                         
B_half_c2k            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c2k         99.3  90.6  66.1   0.3   0.0   0.0   0.0
H_half_c2k           70.6   0.2   0.1   0.0   0.0   0.0   0.0
M2_qp4_burst250_c2k  59.0  29.5   5.9   0.1   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms              0     25    50    100   250   500   1000
cond                                                          
B_half_c2k             0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_c2k         100.0  95.3  72.1   5.8   0.0   0.0   0.0
H_half_c2k            76.7   1.2   1.2   1.2   0.0   0.0   0.0
M2_qp4_burst250_c2k   67.4  34.9  11.6   3.5   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                     n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                            
B_half_c2k              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0  [0.0,0.0]
D_nicqp4_c2k            86   4128          60.3          75.2          78.5         128.6          56.2         101.1         128.6      66.1  [57.2,76.8]        0.0  [0.0,0.0]
H_half_c2k              86   4128           1.3          12.8          16.0         111.6           1.2          13.9         111.6       0.1    [0.0,0.4]        0.0  [0.0,0.0]
M2_qp4_burst250_c2k     86   4128           6.9          51.4          58.5         132.7           3.8          54.3         132.7       5.9   [2.0,10.7]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

               cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         B_half_c2k     512 29         0.00         0.00         0.00         0.00         0.00    0.00     11.4      9.5       6.9            6.9       179.7            179.7    0.00     0.00
         B_half_c2k    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00      43.1           43.1        10.9             10.9    0.00     0.00
         B_half_c2k    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      7.0     0.00     172.3          172.3        12.9             12.9    0.00     0.00
       D_nicqp4_c2k     512 29         31.9         72.5        112.0         52.9         98.4    0.00      2.7     42.8      29.1            6.9       179.8            179.7    0.50     0.00
       D_nicqp4_c2k    2048 29         64.0         72.7        127.0         64.9        122.8    0.00      2.8     0.00     107.6           43.1         8.0             10.9    0.94     0.00
       D_nicqp4_c2k    8192 28         48.0         72.4        128.6         51.3        118.7    0.00      2.8     0.00     435.6          172.3        15.7             12.9    0.54     0.00
         H_half_c2k     512 29          1.3         11.1         14.8          1.6         14.5    0.00     11.1      9.2       7.1            6.9       180.6            179.7    0.00     0.00
         H_half_c2k    2048 29         0.83          7.6        111.6         0.94        104.6    0.00      7.0     0.00      43.1           43.1         9.9             10.9    0.00     0.00
         H_half_c2k    8192 28          3.2         13.7         16.8          3.3         17.1    0.00      7.0     0.00     172.4          172.3        13.2             12.9    0.00     0.00
M2_qp4_burst250_c2k     512 29          6.8         36.7        113.2          8.9         99.5    0.00     11.5      9.7       6.9            6.9       177.7            179.7    0.00     0.00
M2_qp4_burst250_c2k    2048 29         -1.5         48.0        110.3        -10.1        103.3    0.00     11.3     0.00      26.7           43.1         7.2             10.9    0.04     0.00
M2_qp4_burst250_c2k    8192 28          6.1         48.7        132.7         14.6        122.8    0.00      5.4     0.00     225.2          172.3        13.7             12.9    0.13     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

               cond  bucket  n  ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         B_half_c2k     512 29 330.0      330.0       179.7     81.9      16.5          45.9          9.5             34.4       6.9     11.4          7.0         78.9
         B_half_c2k    2048 29 206.7      206.7        10.9    158.0      27.8          35.0          0.0              0.0      43.1      7.0          7.0        302.0
         B_half_c2k    8192 28 826.0      826.0        12.9    795.2       8.2          32.1          0.0              0.0     172.3      7.0          7.0       1208.0
       D_nicqp4_c2k     512 29 387.5      330.0       179.8     82.0      70.1         114.8         42.8             85.7      29.1      2.7          2.7         78.9
       D_nicqp4_c2k    2048 29 272.1      206.7         8.0    158.2      93.6          99.4          0.0              0.0     107.6      2.8          2.7        302.0
       D_nicqp4_c2k    8192 28 868.2      826.0        15.7    792.2      73.4          77.9          0.0              0.0     435.6      2.8          2.8       1208.0
         H_half_c2k     512 29 335.8      330.0       180.6     81.8      16.3          45.9          9.2             34.4       7.1     11.1          6.9         78.9
         H_half_c2k    2048 29 206.7      206.7         9.9    158.6      27.7          34.7          0.0              0.0      43.1      7.0          7.0        302.0
         H_half_c2k    8192 28 823.7      826.0        13.2    795.0       8.6          32.1          0.0              0.0     172.4      7.0          7.0       1208.0
M2_qp4_burst250_c2k     512 29 356.5      330.0       177.7     82.0      27.0          52.2          9.7             28.7       6.9     11.5          3.2         78.9
M2_qp4_burst250_c2k    2048 29 245.5      206.7         7.2    158.1      19.4          75.9          0.0              0.0      26.7     11.3          3.3        302.0
M2_qp4_burst250_c2k    8192 28 845.4      826.0        13.7    791.9      22.4          56.9          0.0              0.0     225.2      5.4          4.7       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

               cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         B_half_c2k default           6.12        32            7.01            7.01            7.01            11.38              6.95           172.25             0.60           11.70              45.88                       2.57                       3.10                3.94                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                            NaN
       D_nicqp4_c2k default           0.00        32            2.77            2.77            2.80             2.71             29.06           435.63             1.00            2.77            1492.14                      12.34                      12.37               12.40                       0.00                        12.34                     0.00                      12.35           11.91              1440.00                                   1 flow 1GB continuous, 4 QPs
         H_half_c2k default           6.12        32            7.01            7.01            7.01            11.12              7.09           172.38             0.62           11.39              45.87                       2.36                       3.10                3.91                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                            NaN
M2_qp4_burst250_c2k default           0.00        32            5.36            4.67            6.80            11.45              6.89           225.19             1.00            5.36             727.77                      11.44                      11.76               12.36                       0.00                         6.09                     0.00                       6.09            5.62             10865.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
