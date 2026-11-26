# Phase II per-token delta-fairness — plan p3_tenants (/home/sv4318/cos597/results/della_p3h/raw_results/p3_tenants)

Baseline (measured isolated fair share): **B_alone_B** ctl=; wire C = 11.147 GB/s (job 18410048, nodes della-l08g4 della-l09g6).

## Fraction of tokens with T^MT_k > T^ISO_k + delta (all prompt lengths), per condition

delta_ms          0     25    50    100   250   500   1000
cond                                                      
AB_paced_b100_B   82.9  14.6  14.6   0.0   0.0   0.0   0.0
AB_paced_b1500_B  70.8   0.0   0.0   0.0   0.0   0.0   0.0
AB_paced_b200_B   65.8  17.1  10.7   0.0   0.0   0.0   0.0
AB_paced_b300_B   80.5  14.6   5.0   0.0   0.0   0.0   0.0
AB_paced_b32_B    68.3  14.6  14.6   4.9   0.0   0.0   0.0
AB_paced_b600_B   95.0  14.9   2.4   0.0   0.0   0.0   0.0
AB_unpaced_B      58.5   2.4   0.0   0.0   0.0   0.0   0.0
B_alone_B          0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Fraction of requests with at least one violating token

delta_ms          0     25    50    100   250   500   1000
cond                                                      
AB_paced_b100_B   82.9  14.6  14.6   0.0   0.0   0.0   0.0
AB_paced_b1500_B  73.2   0.0   0.0   0.0   0.0   0.0   0.0
AB_paced_b200_B   65.9  17.1  12.2   0.0   0.0   0.0   0.0
AB_paced_b300_B   80.5  14.6   7.3   0.0   0.0   0.0   0.0
AB_paced_b32_B    68.3  14.6  14.6   4.9   0.0   0.0   0.0
AB_paced_b600_B   97.6  17.1   2.4   0.0   0.0   0.0   0.0
AB_unpaced_B      58.5   2.4   0.0   0.0   0.0   0.0   0.0
B_alone_B          0.0   0.0   0.0   0.0   0.0   0.0   0.0

## Excess delay Delta_k (ms, all tokens): median / p95 / p99 / max, and first-token median / p95 / max; 95 % request-bootstrap CI of the token violation fraction at delta = 50 and 250 ms

                  n_req  n_tok  delta_med_ms  delta_p95_ms  delta_p99_ms  delta_max_ms  first_med_ms  first_p95_ms  first_max_ms  viol50_%      ci50_%  viol250_%    ci250_%
cond                                                                                                                                                                        
AB_paced_b100_B      41   1312          14.7          79.9          98.5          98.7          14.5          80.0          97.8      14.6  [4.9,26.8]        0.0  [0.0,0.0]
AB_paced_b1500_B     41   1312           5.1          21.3          23.1          24.3           4.9          21.9          24.3       0.0   [0.0,0.0]        0.0  [0.0,0.0]
AB_paced_b200_B      41   1312          10.3          64.7          85.0          85.2          10.2          65.0          83.8      10.7  [2.4,22.0]        0.0  [0.0,0.0]
AB_paced_b300_B      41   1312          10.7          45.0          66.4          66.6          10.7          45.0          66.0       5.0  [0.0,14.7]        0.0  [0.0,0.0]
AB_paced_b32_B       41   1312           2.7          93.0         114.5         115.2           3.3          93.2         115.2      14.6  [4.9,26.8]        0.0  [0.0,0.0]
AB_paced_b600_B      41   1312           9.6          27.9          71.4          71.9           9.3          27.9          70.9       2.4   [0.0,7.3]        0.0  [0.0,0.0]
AB_unpaced_B         41   1312           1.7          15.9          26.8          27.1           1.6          16.3          27.1       0.0   [0.0,0.0]        0.0  [0.0,0.0]
B_alone_B            41   1312           0.0           0.0           0.0           0.0           0.0           0.0           0.0       0.0   [0.0,0.0]        0.0  [0.0,0.0]

## By prompt length: first-token excess median / p90 and token violation fraction at 50 / 250 ms

            cond  bucket  n  d_first_med  d_first_p90  d_first_max  d_later_med  d_later_max  cached  kv_rate  kv_wait  kv_total  kv_total_base  wait_sched  wait_sched_base  viol50  viol250
 AB_paced_b100_B   16384 41         14.5         77.1         97.8         14.7         98.7    0.00      6.1     0.00     399.6          255.9      1455.4           1440.9    0.15     0.00
AB_paced_b1500_B   16384 41          4.9         18.2         24.3          5.1         24.3    0.00      9.6     0.00     251.6          255.9      1442.3           1440.9    0.00     0.00
 AB_paced_b200_B   16384 41         10.2         49.2         83.8         10.3         85.2    0.00      6.7     0.00     362.9          255.9      1449.4           1440.9    0.11     0.00
 AB_paced_b300_B   16384 41         10.7         40.2         66.0         10.7         66.6    0.00      7.4     0.00     328.1          255.9      1448.8           1440.9    0.05     0.00
  AB_paced_b32_B   16384 41          3.3         82.5        115.2          2.7        114.9    0.00      5.7     0.00     423.9          255.9      1436.2           1440.9    0.15     0.00
 AB_paced_b600_B   16384 41          9.3         26.9         70.9          9.6         71.9    0.00      9.5     0.00     253.4          255.9      1448.4           1440.9    0.02     0.00
    AB_unpaced_B   16384 41          1.6         13.0         27.1          1.7         27.1    0.00      9.6     0.00     252.8          255.9      1437.7           1440.9    0.00     0.00
       B_alone_B   16384 41         0.00         0.00         0.00         0.00         0.00    0.00      9.5     0.00     255.9          255.9      1440.9           1440.9    0.00     0.00

## Stage decomposition per condition and prompt length (medians, ms): prefill wait, forward, KV stage (prefill finished -> decode start), KV-sender wait estimate (KV stage minus on-wire time) and on-wire time, achieved KV rate (GB/s)

            cond  bucket  n   ttft  ttft_base  wait_sched  forward  kv_stage  kv_stage_p90  kv_wait_est  kv_wait_est_p90  kv_total  kv_rate  kv_rate_p10  kv_bytes_MB
 AB_paced_b100_B   16384 41 6314.1     6298.3      1455.4   3687.0     202.2         203.8          0.0              0.0     399.6      6.1          6.0       2419.3
AB_paced_b1500_B   16384 41 6304.1     6298.3      1442.3   3686.4     125.9         129.0          0.0              0.0     251.6      9.6          9.2       2419.3
 AB_paced_b200_B   16384 41 6310.1     6298.3      1449.4   3686.4     183.9         185.9          0.0              0.0     362.9      6.7          6.6       2419.3
 AB_paced_b300_B   16384 41 6309.4     6298.3      1448.8   3686.1     166.5         170.7          0.0              0.0     328.1      7.4          7.3       2419.3
  AB_paced_b32_B   16384 41 6299.3     6298.3      1436.2   3688.2     214.6         215.7          0.0              0.0     423.9      5.7          5.7       2419.3
 AB_paced_b600_B   16384 41 6305.8     6298.3      1448.4   3685.4     125.8         137.1          0.0              0.0     253.4      9.5          9.2       2419.3
    AB_unpaced_B   16384 41 6299.5     6298.3      1437.7   3685.5     125.3         131.2          0.0              0.0     252.8      9.6          9.3       2419.3
       B_alone_B   16384 41 6298.3     6298.3      1440.9   3683.0     122.6         138.3          0.0              0.0     255.9      9.5          9.1       2419.3

## Pacer / neighbour validation: set rate vs achieved KV rate per request (8 k = 1.15 GB; 512 = 78 MB), 100 ms-window NIC rate of the prefill node while active, neighbour throughput

            cond policy  rate_set_gbps  chunk_mb  kv_rate_8k_med  kv_rate_8k_p10  kv_rate_8k_p90  kv_rate_512_med  kv_total_512_med  kv_total_8k_med  kv_busy_frac_8k  kv_sub_rate_8k
 AB_paced_b100_B   orig              0       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN
AB_paced_b1500_B   orig              0       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN
 AB_paced_b200_B   orig              0       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN
 AB_paced_b300_B   orig              0       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN
  AB_paced_b32_B   orig              0       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN
 AB_paced_b600_B   orig              0       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN
    AB_unpaced_B   orig              0       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN
       B_alone_B   orig              0       NaN             NaN             NaN             NaN              NaN               NaN              NaN              NaN             NaN
