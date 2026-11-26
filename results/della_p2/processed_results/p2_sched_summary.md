# Phase II per-token delta-fairness — plan sched (/home/sv4318/cos597/results/della_p2/raw_results/p2_sched)

Baseline (measured isolated fair share): **B_half** from /home/sv4318/cos597/results/della_p2/raw_results/p2_main ctl={"policy":"default","chunk_mb":32,"spread":0,"rate_gbps":5.521,"burst_mb":32}; wire C = 11.079 GB/s (job 18386530, nodes della-l09g3 della-l09g6).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half           0.0   0.0   0.0   0.0   0.0   0.0   0.0
H6_combined     49.2   5.7   1.2   1.1   0.8   0.3   0.0
H6_deadline     92.2  86.2  81.9  59.7  33.5   0.7   0.0
H6_default      97.9  90.9  86.4  63.8  21.6   0.9   0.0
H6_fair         30.1   1.2   1.2   1.1   0.8   0.2   0.0
H6_slack_alone  15.2   1.2   1.2   1.1   0.8   0.2   0.0
H6_slack_half   57.4  11.3   1.2   1.1   0.8   0.3   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
B_half           0.0   0.0   0.0   0.0   0.0   0.0   0.0
H6_combined     55.8   8.1   1.2   1.2   1.2   1.2   0.0
H6_deadline     94.2  88.4  86.0  62.8  38.4   2.3   0.0
H6_default      98.8  93.0  90.7  66.3  26.7   3.5   0.0
H6_fair         33.7   2.3   1.2   1.2   1.2   1.2   0.0
H6_slack_alone  18.6   1.2   1.2   1.2   1.2   1.2   0.0
H6_slack_half   64.0  12.8   1.2   1.2   1.2   1.2   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                         
B_half             86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]
H6_combined        86   4128          -0.1          25.7         157.9         604.5          -0.9          21.2         604.5       1.2    [0.0,3.5]        0.8    [0.0,2.4]
H6_deadline        86   4128         205.3         325.6         408.9         678.0         223.0         324.3         678.0      81.9  [74.0,89.1]       33.5  [24.2,43.2]
H6_default         86   4128         227.8         315.5         490.3         673.4         221.8         316.2         673.4      86.4  [79.4,92.5]       21.6  [13.9,30.1]
H6_fair            86   4128          -7.7           8.3         152.6         599.2          -6.4           7.6         599.2       1.2    [0.0,3.5]        0.8    [0.0,2.4]
H6_slack_alone     86   4128         -35.4           6.3         152.5         599.1         -20.2           9.9         599.1       1.2    [0.0,3.5]        0.8    [0.0,2.4]
H6_slack_half      86   4128           2.9          32.1         159.3         605.8           0.6          30.0         605.8       1.2    [0.0,3.5]        0.8    [0.0,2.5]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
        B_half     512 29         0.00         0.00         0.00         0.00         0.00    0.00      9.2     14.8       8.6            8.6        99.0             99.0    0.00     0.00
        B_half    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      6.4     14.3      48.0           48.0         5.7              5.7    0.00     0.00
        B_half    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      5.7     0.00     210.8          210.8        16.0             16.0    0.00     0.00
   H6_combined     512 29        -0.56         12.1         21.3         -4.0         22.3    0.00      5.9     12.4      13.4            8.6        87.9             99.0    0.00     0.00
   H6_combined    2048 29         0.28          8.8        604.5         0.20        604.0    0.00      5.9      4.0      51.8           48.0         7.7              5.7    0.03     0.02
   H6_combined    8192 28         -2.0         20.7         34.5          3.1         39.7    0.00      5.6     0.00     216.4          210.8        12.9             16.0    0.00     0.00
   H6_deadline     512 29        218.4        253.1        286.7        195.8        287.2    0.00      2.6    214.0      30.2            8.6        89.0             99.0    0.67     0.09
   H6_deadline    2048 29         64.8        323.9        601.3         64.6        600.8    0.00      2.6      4.3     116.0           48.0         7.4              5.7    0.81     0.20
   H6_deadline    8192 28        273.6        317.4        678.0        272.3        678.0    0.00      2.6     0.00     471.9          210.8        16.2             16.0    0.99     0.72
    H6_default     512 29        238.2        269.8        673.4        237.4        650.8    0.00      2.7    244.8      29.5            8.6        71.2             99.0    0.77     0.41
    H6_default    2048 29         63.5        316.2        604.0         64.0        603.4    0.00      2.7      4.8     114.3           48.0         9.8              5.7    0.84     0.20
    H6_default    8192 28        234.0        244.8        672.8        237.6        672.8    0.00      2.7     0.00     451.8          210.8        17.8             16.0    0.99     0.03
       H6_fair     512 29         -3.1          7.5         15.4         -3.1         16.2    0.00      6.0     13.7      13.1            8.6        80.7             99.0    0.00     0.00
       H6_fair    2048 29         -5.6          6.3        599.2         -4.1        598.7    0.00      6.0      2.8      51.3           48.0         6.2              5.7    0.03     0.02
       H6_fair    8192 28        -10.8        -0.91          5.9        -14.2          5.9    0.00      5.9     0.00     204.2          210.8        13.1             16.0    0.00     0.00
H6_slack_alone     512 29         -2.5          9.9         20.4         -6.6         21.1    0.00      6.2     11.5      12.8            8.6        92.7             99.0    0.00     0.00
H6_slack_alone    2048 29        -19.5         -2.6        599.1        -19.7        598.6    0.00      8.5      3.2      36.0           48.0         5.8              5.7    0.03     0.02
H6_slack_alone    8192 28        -82.2         -2.9        -0.51        -82.3         -1.7    0.00      9.4     0.00     129.0          210.8        14.4             16.0    0.00     0.00
 H6_slack_half     512 29          1.7         17.3         32.3          2.3         37.2    0.00      5.5     14.0      14.4            8.6        88.6             99.0    0.00     0.00
 H6_slack_half    2048 29         0.46         18.1        605.8         0.96        605.3    0.00      5.9      8.2      52.1           48.0        10.6              5.7    0.03     0.02
 H6_slack_half    8192 28        -0.77         19.3         31.0          8.5         45.5    0.00      5.5     0.00     218.4          210.8        15.4             16.0    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
        B_half     512 29  412.9      412.9        99.0     79.5      22.1         148.3         14.8            136.6       8.6      9.2          6.5         78.9
        B_half    2048 29  231.8      231.8         5.7    151.9      62.2          71.5         14.3             18.6      48.0      6.4          5.8        305.2
        B_half    8192 28  928.7      928.7        16.0    715.4     178.2         179.8          0.0              0.0     210.8      5.7          5.7       1208.0
   H6_combined     512 29  358.8      412.9        87.9     80.6      27.3         121.0         12.4            108.1      13.4      5.9          5.0         78.9
   H6_combined    2048 29  228.7      231.8         7.7    150.8      57.2          74.2          4.0             22.7      51.8      5.9          5.5        305.2
   H6_combined    8192 28  925.9      928.7        12.9    714.0     182.0         199.0          0.0              0.0     216.4      5.6          5.2       1208.0
   H6_deadline     512 29  663.4      412.9        89.0     80.5     244.3         402.5        214.0            373.3      30.2      2.6          2.5         78.9
   H6_deadline    2048 29  299.1      231.8         7.4    150.5     121.3         388.1          4.3            271.8     116.0      2.6          2.6        305.2
   H6_deadline    8192 28 1210.3      928.7        16.2    714.0     439.4         498.4          0.0              9.1     471.9      2.6          2.5       1208.0
    H6_default     512 29  681.1      412.9        71.2     81.1     274.9         415.6        244.8            386.7      29.5      2.7          2.6         78.9
    H6_default    2048 29  296.8      231.8         9.8    150.5     118.8         389.8          4.8            275.5     114.3      2.7          2.6        305.2
    H6_default    8192 28 1158.9      928.7        17.8    713.3     418.0         420.8          0.0              0.0     451.8      2.7          2.7       1208.0
       H6_fair     512 29  394.9      412.9        80.7     80.8      27.9         149.8         13.7            136.0      13.1      6.0          5.4         78.9
       H6_fair    2048 29  229.8      231.8         6.2    150.3      55.3          79.1          2.8             24.1      51.3      6.0          5.6        305.2
       H6_fair    8192 28  913.8      928.7        13.1    713.5     169.2         177.1          0.0              0.0     204.2      5.9          5.7       1208.0
H6_slack_alone     512 29  275.4      412.9        92.7     80.6      22.1          33.7         11.5             25.6      12.8      6.2          5.5         78.9
H6_slack_alone    2048 29  207.3      231.8         5.8    150.9      40.3          50.5          3.2             20.2      36.0      8.5          8.2        305.2
H6_slack_alone    8192 28  848.5      928.7        14.4    714.2      94.9         108.4          0.0              0.0     129.0      9.4          8.8       1208.0
 H6_slack_half     512 29  371.0      412.9        88.6     79.7      27.5         133.5         14.0            118.7      14.4      5.5          4.3         78.9
 H6_slack_half    2048 29  230.8      231.8        10.6    150.9      63.5          76.5          8.2             22.0      52.1      5.9          5.0        305.2
 H6_slack_half    8192 28  929.3      928.7        15.4    714.2     182.3         199.4          0.0              0.0     218.4      5.5          5.2       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  neighbour_gbps  neighbour_transfers                                   neighbour_label  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
   H6_combined   slack           0.00        32            5.58            5.25            5.89             5.87             13.43           216.37             0.99            5.73             730.83                       5.74                       6.45               12.06            5.62               680.00 4 QPs paced to C/2 aggregate (tenant entitlement)                       0.07                         6.20                     0.05                       6.18
   H6_deadline   slack           0.00        32            2.56            2.45            2.64             2.62             30.17           471.89             0.97            2.64            1358.30                      11.14                      12.32               12.40           10.86              1313.00                      1 flow 1GB continuous, 4 QPs                       0.02                        11.38                     0.03                      11.39
    H6_default default           0.00        32            2.67            2.66            2.69             2.67             29.49           451.84             1.00            2.67            1343.90                      10.72                      12.24               12.41           10.70              1294.00                      1 flow 1GB continuous, 4 QPs                       0.06                        11.27                     0.07                      11.27
       H6_fair default           0.00        32            5.91            5.72            6.14             6.04             13.06           204.24             1.00            5.91             729.35                       5.74                       6.44               12.31            5.62               680.00 4 QPs paced to C/2 aggregate (tenant entitlement)                       0.05                         6.18                     0.06                       6.19
H6_slack_alone   slack           0.00        32            9.37            8.77            9.57             6.17             12.78           128.96             0.99            9.48              45.88                       3.10                       9.24               11.33             NaN                  NaN                                               NaN                       0.01                         0.52                     0.03                       0.54
 H6_slack_half   slack           5.54        32            5.53            5.24            5.66             5.50             14.35           218.43             0.67            8.10              45.88                       3.11                       5.67                6.06             NaN                  NaN                                               NaN                       0.01                         0.52                     0.86                       1.36
        B_half default           5.52        32            5.73            5.71            5.73             9.23              8.56           210.79             0.57           10.07                NaN                        NaN                        NaN                 NaN             NaN                  NaN                                               NaN                        NaN                          NaN                      NaN                        NaN
