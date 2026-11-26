# Phase II per-token delta-fairness — plan sched (/home/sv4318/cos597/results/della_p2/raw_results/p2_sched)

Baseline (measured isolated fair share): **H6_slack_half** ctl={"policy":"slack","chunk_mb":32,"spread":1,"rate_gbps":5.54,"burst_mb":32}; wire C = 11.079 GB/s (job 18386530, nodes della-l09g3 della-l09g6).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms        0     25    50    100   250   500   1000
cond                                                    
H6_combined     19.5   1.2   1.1   0.0   0.0   0.0   0.0
H6_deadline     93.4  86.1  81.0  58.9  36.3   0.3   0.0
H6_default      95.6  88.2  82.9  62.7  21.1   1.0   0.0
H6_fair         22.4  10.9   6.7   2.5   0.0   0.0   0.0
H6_slack_alone   7.8   0.0   0.0   0.0   0.0   0.0   0.0
H6_slack_half    0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms        0     25    50    100   250   500   1000
cond                                                    
H6_combined     25.6   2.3   1.2   0.0   0.0   0.0   0.0
H6_deadline     95.3  89.5  88.4  64.0  41.9   1.2   0.0
H6_default      96.5  90.7  87.2  65.1  24.4   2.3   0.0
H6_fair         26.7  12.8   8.1   3.5   0.0   0.0   0.0
H6_slack_alone  12.8   0.0   0.0   0.0   0.0   0.0   0.0
H6_slack_half    0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%       ci50_%  viol250_%      ci250_%
cond                                                                                                                                                                         
H6_combined        86   4128          -4.0           6.7          68.7          73.4          -3.8           8.3          49.0       1.1    [0.0,3.4]        0.0    [0.0,0.0]
H6_deadline        86   4128         215.7         318.0         333.3         676.3         225.8         314.8         676.3      81.0  [73.5,88.0]       36.3  [26.2,46.0]
H6_default         86   4128         216.5         330.2         492.2         813.9         217.0         309.7         813.9      82.9  [75.2,89.5]       21.1  [13.2,29.0]
H6_fair            86   4128          -7.9          58.0         140.6         163.9          -6.4          28.7         137.1       6.7   [2.3,12.0]        0.0    [0.0,0.0]
H6_slack_alone     86   4128         -33.5           1.0          16.1          17.2         -26.5           1.0          17.2       0.0    [0.0,0.0]        0.0    [0.0,0.0]
H6_slack_half      86   4128           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0    [0.0,0.0]        0.0    [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

          cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
   H6_combined     512 29         -5.0          2.0         49.0         -5.2         73.4    0.00      5.9     12.4      13.4           14.4        87.9             88.6    0.03     0.00
   H6_combined    2048 29         -2.9          2.7          5.9         -3.1         13.0    0.00      5.9      4.0      51.8           52.1         7.7             10.6    0.00     0.00
   H6_combined    8192 28         -5.2          7.4         35.7         -4.5         25.1    0.00      5.6     0.00     216.4          218.4        12.9             15.4    0.00     0.00
   H6_deadline     512 29        218.7        276.4        292.4        192.2        293.9    0.00      2.6    214.0      30.2           14.4        89.0             88.6    0.67     0.28
   H6_deadline    2048 29         62.8        307.9        321.6         62.8        324.8    0.00      2.6      4.3     116.0           52.1         7.4             10.6    0.78     0.18
   H6_deadline    8192 28        261.8        314.3        676.3        258.6        653.0    0.00      2.6     0.00     471.9          218.4        16.2             15.4    0.99     0.65
    H6_default     512 29        234.5        307.7        813.9        242.6        803.5    0.00      2.7    244.8      29.5           14.4        71.2             88.6    0.75     0.36
    H6_default    2048 29         60.3        294.9        322.6         63.0        370.2    0.00      2.7      4.8     114.3           52.1         9.8             10.6    0.75     0.20
    H6_default    8192 28        225.7        242.9        671.1        221.9        647.7    0.00      2.7     0.00     451.8          218.4        17.8             15.4    0.99     0.06
       H6_fair     512 29         -4.0         36.6        137.1         0.19        163.9    0.00      6.0     13.7      13.1           14.4        80.7             88.6    0.17     0.00
       H6_fair    2048 29         -5.2        -0.89         23.1         -5.9        121.2    0.00      6.0      2.8      51.3           52.1         6.2             10.6    0.02     0.00
       H6_fair    8192 28        -20.2         -4.1          7.1        -26.4          1.8    0.00      5.9     0.00     204.2          218.4        13.1             15.4    0.00     0.00
H6_slack_alone     512 29         -6.6          3.1         17.2         -8.4         17.0    0.00      6.2     11.5      12.8           14.4        92.7             88.6    0.00     0.00
H6_slack_alone    2048 29        -22.6         -2.1          1.0        -24.2          1.2    0.00      8.5      3.2      36.0           52.1         5.8             10.6    0.00     0.00
H6_slack_alone    8192 28        -86.2         -6.2         -1.6        -88.0         -1.9    0.00      9.4     0.00     129.0          218.4        14.4             15.4    0.00     0.00
 H6_slack_half     512 29         0.00         0.00         0.00         0.00         0.00    0.00      5.5     14.0      14.4           14.4        88.6             88.6    0.00     0.00
 H6_slack_half    2048 29         0.00         0.00         0.00         0.00         0.00    0.00      5.9      8.2      52.1           52.1        10.6             10.6    0.00     0.00
 H6_slack_half    8192 28         0.00         0.00         0.00         0.00         0.00    0.00      5.5     0.00     218.4          218.4        15.4             15.4    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

          cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
   H6_combined     512 29  358.8      371.0        87.9     80.6      27.3         121.0         12.4            108.1      13.4      5.9          5.0         78.9
   H6_combined    2048 29  228.7      230.8         7.7    150.8      57.2          74.2          4.0             22.7      51.8      5.9          5.5        305.2
   H6_combined    8192 28  925.9      929.3        12.9    714.0     182.0         199.0          0.0              0.0     216.4      5.6          5.2       1208.0
   H6_deadline     512 29  663.4      371.0        89.0     80.5     244.3         402.5        214.0            373.3      30.2      2.6          2.5         78.9
   H6_deadline    2048 29  299.1      230.8         7.4    150.5     121.3         388.1          4.3            271.8     116.0      2.6          2.6        305.2
   H6_deadline    8192 28 1210.3      929.3        16.2    714.0     439.4         498.4          0.0              9.1     471.9      2.6          2.5       1208.0
    H6_default     512 29  681.1      371.0        71.2     81.1     274.9         415.6        244.8            386.7      29.5      2.7          2.6         78.9
    H6_default    2048 29  296.8      230.8         9.8    150.5     118.8         389.8          4.8            275.5     114.3      2.7          2.6        305.2
    H6_default    8192 28 1158.9      929.3        17.8    713.3     418.0         420.8          0.0              0.0     451.8      2.7          2.7       1208.0
       H6_fair     512 29  394.9      371.0        80.7     80.8      27.9         149.8         13.7            136.0      13.1      6.0          5.4         78.9
       H6_fair    2048 29  229.8      230.8         6.2    150.3      55.3          79.1          2.8             24.1      51.3      6.0          5.6        305.2
       H6_fair    8192 28  913.8      929.3        13.1    713.5     169.2         177.1          0.0              0.0     204.2      5.9          5.7       1208.0
H6_slack_alone     512 29  275.4      371.0        92.7     80.6      22.1          33.7         11.5             25.6      12.8      6.2          5.5         78.9
H6_slack_alone    2048 29  207.3      230.8         5.8    150.9      40.3          50.5          3.2             20.2      36.0      8.5          8.2        305.2
H6_slack_alone    8192 28  848.5      929.3        14.4    714.2      94.9         108.4          0.0              0.0     129.0      9.4          8.8       1208.0
 H6_slack_half     512 29  371.0      371.0        88.6     79.7      27.5         133.5         14.0            118.7      14.4      5.5          4.3         78.9
 H6_slack_half    2048 29  230.8      230.8        10.6    150.9      63.5          76.5          8.2             22.0      52.1      5.9          5.0        305.2
 H6_slack_half    8192 28  929.3      929.3        15.4    714.2     182.3         199.4          0.0              0.0     218.4      5.5          5.2       1208.0

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

          cond  policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k  nic_xmit_total_GB  nic_100ms_active_med_gbps  nic_100ms_active_p90_gbps  nic_100ms_max_gbps  neighbour_gbps  neighbour_transfers                                   neighbour_label  foreign_xmit_prefill_gbps  nic_total_xmit_prefill_gbps  foreign_rcv_decode_gbps  nic_total_rcv_decode_gbps
   H6_combined   slack           0.00        32            5.58            5.25            5.89             5.87             13.43           216.37             0.99            5.73             730.83                       5.74                       6.45               12.06            5.62               680.00 4 QPs paced to C/2 aggregate (tenant entitlement)                       0.07                         6.20                     0.05                       6.18
   H6_deadline   slack           0.00        32            2.56            2.45            2.64             2.62             30.17           471.89             0.97            2.64            1358.30                      11.14                      12.32               12.40           10.86              1313.00                      1 flow 1GB continuous, 4 QPs                       0.02                        11.38                     0.03                      11.39
    H6_default default           0.00        32            2.67            2.66            2.69             2.67             29.49           451.84             1.00            2.67            1343.90                      10.72                      12.24               12.41           10.70              1294.00                      1 flow 1GB continuous, 4 QPs                       0.06                        11.27                     0.07                      11.27
       H6_fair default           0.00        32            5.91            5.72            6.14             6.04             13.06           204.24             1.00            5.91             729.35                       5.74                       6.44               12.31            5.62               680.00 4 QPs paced to C/2 aggregate (tenant entitlement)                       0.05                         6.18                     0.06                       6.19
H6_slack_alone   slack           0.00        32            9.37            8.77            9.57             6.17             12.78           128.96             0.99            9.48              45.88                       3.10                       9.24               11.33             NaN                  NaN                                               NaN                       0.01                         0.52                     0.03                       0.54
 H6_slack_half   slack           5.54        32            5.53            5.24            5.66             5.50             14.35           218.43             0.67            8.10              45.88                       3.11                       5.67                6.06             NaN                  NaN                                               NaN                       0.01                         0.52                     0.86                       1.36
