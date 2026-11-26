# Phase II per-token delta-fairness — plan p3_shape (/home/sv4318/cos597/results/della_p3h/raw_results/p3_shape)

Baseline (measured isolated fair share): **B_half_u8192** ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":6.109,"burst_mb":32,"chunk_max":8192,"chunk_tail":0}; wire C = 12.219 GB/s (job 18409637, nodes della-l08g1 della-l08g2).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms               0     25    50    100   250   500   1000
cond                                                           
B_half_u8192            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_u8192         95.8  92.8  89.3  67.6  58.1   1.1   0.0
H_half_u8192           56.6   1.2   1.2   1.2   0.8   0.3   0.0
M2_qp4_burst250_u8192  50.7  35.2  22.6   6.1   2.6   1.1   0.0

## Fraction of requests with at least one violating token

delta_ms               0     25    50    100   250   500   1000
cond                                                           
B_half_u8192            0.0   0.0   0.0   0.0   0.0   0.0   0.0
D_nicqp4_u8192         96.5  95.3  91.9  70.9  62.8   3.5   0.0
H_half_u8192           64.0   1.2   1.2   1.2   1.2   1.2   0.0
M2_qp4_burst250_u8192  58.1  37.2  25.6   8.1   3.5   3.5   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                       n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                                
B_half_u8192              86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
D_nicqp4_u8192            86   4128         285.2         366.7         514.1         675.4         261.8         377.8         675.4      89.3  [82.2,94.2]       58.1  [47.3,68.2]
H_half_u8192              86   4128           0.4          16.0         168.3         612.5          -0.6          16.4         612.5       1.2    [0.0,3.5]        0.8    [0.0,2.5]
M2_qp4_burst250_u8192     86   4128           0.0         106.1         513.4         675.4           0.2         157.2         675.4      22.6  [13.6,31.0]        2.6    [0.0,6.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

                 cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
         B_half_u8192     512 29         0.00         0.00         0.00         0.00         0.00    0.00     10.4      8.2       7.6            7.6        76.0             76.0    0.00     0.00
         B_half_u8192    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      7.0      8.0      43.5           43.5         8.7              8.7    0.00     0.00
         B_half_u8192    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      6.3     0.00     190.7          190.7        14.6             14.6    0.00     0.00
       D_nicqp4_u8192     512 29        284.2        337.6        675.4        287.7        675.4    0.00      2.5    277.9      32.0            7.6        91.9             76.0    0.82     0.55
       D_nicqp4_u8192    2048 29         82.3        370.5        622.6         83.2        622.6    0.00      2.5      3.1     122.7           43.5         6.4              8.7    0.87     0.23
       D_nicqp4_u8192    8192 28        294.8        316.1        675.4        298.1        675.4    0.00      2.5     0.00     486.1          190.7        14.5             14.6    0.99     0.97
         H_half_u8192     512 29        -0.45          8.0         18.0         0.94         21.9    0.00     11.1      8.4       7.1            7.6        93.8             76.0    0.00     0.00
         H_half_u8192    2048 29        -0.63          9.5        612.5         0.27        612.5    0.00      7.0      7.6      43.4           43.5         8.5              8.7    0.03     0.02
         H_half_u8192    8192 28        -0.78         13.2         19.4         0.15         21.8    0.00      6.3     0.00     190.6          190.7        14.1             14.6    0.00     0.00
M2_qp4_burst250_u8192     512 29          4.4         94.2        675.4          1.6        675.4    0.00     11.4     10.5       6.9            7.6        93.3             76.0    0.23     0.03
M2_qp4_burst250_u8192    2048 29         -3.9         56.8        612.6         0.04        612.6    0.00      9.8      3.0      31.0           43.5         5.1              8.7    0.20     0.02
M2_qp4_burst250_u8192    8192 28         -3.1         97.1        674.9        -16.8        674.9    0.00      6.5     0.00     186.0          190.7        14.9             14.6    0.25     0.03

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

                 cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
         B_half_u8192     512 29  388.1      388.1        76.0     80.4      15.1         134.8          8.2            123.8       7.6     10.4          6.9         78.9
         B_half_u8192    2048 29  222.3      222.3         8.7    149.9      51.4          63.7          8.0             15.6      43.5      7.0          6.3        305.2
         B_half_u8192    8192 28  908.3      908.3        14.6    712.4     157.0         157.5          0.0              0.0     190.7      6.3          6.3       1208.0
       D_nicqp4_u8192     512 29  714.7      388.1        91.9     80.8     309.5         456.8        277.9            419.6      32.0      2.5          2.3         78.9
       D_nicqp4_u8192    2048 29  310.4      222.3         6.4    150.0     129.1         432.3          3.1            307.2     122.7      2.5          2.4        305.2
       D_nicqp4_u8192    8192 28 1200.5      908.3        14.5    712.1     452.2         465.2          0.0              0.0     486.1      2.5          2.4       1208.0
         H_half_u8192     512 29  388.3      388.1        93.8     80.3      15.3         127.5          8.4            116.5       7.1     11.1          7.0         78.9
         H_half_u8192    2048 29  222.0      222.3         8.5    149.9      51.1          64.4          7.6             16.4      43.4      7.0          6.4        305.2
         H_half_u8192    8192 28  902.1      908.3        14.1    712.6     157.2         157.5          0.0              0.0     190.6      6.3          6.3       1208.0
M2_qp4_burst250_u8192     512 29  479.7      388.1        93.3     80.9      30.4         219.7         10.5            211.8       6.9     11.4          3.1         78.9
M2_qp4_burst250_u8192    2048 29  259.9      222.3         5.1    149.8      64.1         112.1          3.0             39.0      31.0      9.8          3.0        305.2
M2_qp4_burst250_u8192    8192 28  920.5      908.3        14.9    712.2     140.6         250.1          0.0              0.0     186.0      6.5          4.3       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

                 cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps  neighbour_gbps  neighbour_transfers                                                neighbour_label
         B_half_u8192 default           6.11        32            6.34            6.33            6.34            10.36              7.62           190.65             0.55           11.64              58.69                       2.87                       6.46                7.99                       0.13                         0.64                     0.01                       0.52             NaN                  NaN                                                            NaN
       D_nicqp4_u8192 default           0.00        32            2.49            2.42            2.54             2.47             31.98           486.09             1.00            2.49            1301.96                      10.29                      11.89               12.29                       0.40                        10.71                     0.00                      10.29            9.81              1186.00                                   1 flow 1GB continuous, 4 QPs
         H_half_u8192 default           6.11        32            6.34            6.33            6.34            11.09              7.11           190.64             0.56           11.46              45.88                       3.26                       6.23                6.50                       0.01                         0.52                     0.01                       0.52             NaN                  NaN                                                            NaN
M2_qp4_burst250_u8192 default           0.00        32            6.50            4.25           11.04            11.39              6.91           186.03             1.00            6.50             589.05                       8.83                      10.61               12.13                       0.06                         5.02                     0.21                       5.16            4.45              8588.00 4 QP bursts 0.25 s on / 0.25 s off, 64 MB messages, amp 0 GB/s
