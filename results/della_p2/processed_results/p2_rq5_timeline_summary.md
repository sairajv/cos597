# RQ5: where a request waits in the uncontended Qwen3-8B P/D stack (frozen Della runs)

Runs: ['pd_fair_8b:alone2', 'pd_fair_8b_mech:alone', 'pd_fair_8b_mech:alone2', 'pd_fair_8b_qp4:alone', 'pd_fair_8b_sl1:alone', 'pd_fair_8b_tent:alone', 'pd_fair_8b_tent:alone2']; 602 requests. Stages from the SGLang Finish lines (prefill: received -> forward entry -> prefill finished -> request finished = KV sent; decode: forward entry = decode start).

## Stage decomposition by prompt length and by what the previous 8 k request was doing at arrival (ms)

KV stage = decode-side forward entry minus prefill finished (the prefill server's own request_finished_ts lags by up to one forward pass because the inflight queue is polled between iterations; both views are in the CSV).

 bucket arrival_state     n  ttft_med  ttft_p90  ttft_max  wait_sched_med  wait_sched_p90  wait_sched_max  forward_med  forward_p90  kv_stage_med  kv_stage_p90  kv_stage_max  kv_sender_view_med  kv_sender_view_p90
    512          idle  84.0      69.6      78.2      81.2             3.1            12.5            14.6         47.5         52.5           8.8          15.2          15.7                 9.1                 9.5
    512  long_prefill 112.0     700.3     914.7    1507.1           496.9           648.2           680.3         81.5        354.2          35.0          37.2          88.4                28.1               153.5
    512   long_queued   1.0     912.7     912.7     912.7            20.6            20.6            20.6        735.6        735.6          47.3          47.3          47.3               153.8               153.8
    512 long_transfer   6.0      80.8      83.6      83.9             2.3             2.5             2.6         47.0         47.0          28.2          30.8          31.2                21.3                24.2
   2048          idle 147.0     194.0     848.1     869.9             5.0            12.7            16.3        150.7        164.4          27.6          32.0          39.9                28.0               682.6
   2048  long_prefill  42.0     539.4    1219.0    1231.3           245.1           528.8           531.8        221.5        613.7          34.9         109.0         111.4                34.1               313.5
   2048 long_transfer  14.0     226.8     847.8     848.5            24.0            37.9            45.3        149.9        150.6          37.4          39.5          39.7                28.0               683.3
   8192          idle 182.0     815.9     931.5     971.6            13.2            24.4           167.6        716.4        739.3          66.0          67.6          68.6                67.0               188.4
   8192  long_prefill   7.0    1232.6    1244.7    1244.9           256.9           264.3           264.4        924.8        929.1          43.1          44.0          44.1                47.2                47.4
   8192 long_transfer   7.0    1394.9    1406.6    1407.1            97.6           102.0           102.4        722.5        724.3          58.9          67.9          69.0               575.1               583.2

## 512-token requests with first token > 150 ms (n = 112 of 203): excess of each stage over the idle-arrival median

idle-arrival medians (ms): wait_sched_ms 3.1, forward_ms 47.5, kv_stage_ms 8.8, ttft_ms 69.6

arrival_state   n  x_ttft_med  x_wait_sched_med  x_wait_sched_p90  x_forward_med  x_forward_p90  x_kv_med  x_kv_p90  x_kv_max
 long_prefill 111       634.7             494.9             645.1           34.0          306.7      26.2      28.4      79.6
  long_queued   1       843.1              17.4              17.4          688.1          688.1      38.4      38.4      38.4

## All requests more than 100 ms slower than the idle-arrival median of their length (n = 237 of 602): excess per stage and share of the summed excess (%)

 bucket   n  x_ttft_med  x_wait_sched_med  x_forward_med  x_kv_med  x_kv_p90  x_kv_max  share_sched  share_fwd  share_kv
    512 112       635.8             493.8           34.0      26.2      28.4      79.6         76.0       20.0       4.0
   2048  62       646.0             141.1           70.5       7.2      72.2      83.8         61.0       33.0       5.0
   8192  63       117.1               4.9            0.4       0.1       2.0       3.1         64.0       35.0       1.0

Share of the summed excess over all slow 512-token requests: wait_sched 76 %, forward 20 %, kv_stage 4 %

## Reading

A short request that arrives while an 8 k request's prefill chunk (8192 tokens, ~0.78 s on one A100) is in the forward pass is not admitted until that forward ends: the prefill event loop polls the bootstrap queue between iterations and chunked prefill (chunked_prefill_size = 8192, no mixed chunk) does not co-batch it into the running chunk. Its own KV send then queues behind the tail of the long request's 1.15 GB transfer in the single FIFO sender worker (the kv_stage excess). The table quantifies the two shares; the uncontended short-request bimodality reported in DELLA_REPORT §5.4 as 'FIFO in the KV sender' is therefore corrected here (see p2 report).
