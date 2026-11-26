# Model-chosen burst allowance for the mediator of tenant B (prospective; C = 12.1 GB/s, w = 1.3, k_eff = 2.3, B at 0.4 req/s x 16384-token prompts, S_B = 2.42 GB)

A's view: r_A,on = 4.37 GB/s during B's burst phases, C/2 = 6.05 during B's paced phases, C while B is idle; B's lane share r_on = 7.73 GB/s.  burst_window = how long B can send at its lane share from a full bucket.

 burst_mb  burst_window_ms   A_p50  A_p90  A8k_p50  A8k_p90  B_xfer_med_ms  B_xfer_cost_ms  A_viol25  A_viol50  A_viol100  A_viol250
        0              NaN -25.287  5.053 -100.160  -13.256        313.031         113.039     0.033     0.023      0.000      0.000
       32           19.041 -25.287  0.000 -100.160  -10.809        394.694         194.703     0.000     0.000      0.000      0.000
      100           59.504 -25.287  0.000 -100.160  -14.323        383.455         183.463     0.000     0.000      0.000      0.000
      200          119.008 -25.287  0.000 -100.160   -7.568        366.926         166.934     0.009     0.000      0.000      0.000
      300          178.512 -25.287  0.000 -100.160  -13.256        350.397         150.405     0.023     0.000      0.000      0.000
      450          267.769 -25.287  3.444 -100.160  -13.256        325.603         125.612     0.031     0.023      0.000      0.000
      600          357.025 -25.287  5.053 -100.160  -13.256        313.031         113.039     0.033     0.023      0.000      0.000
     1000          595.041 -25.287  5.053 -100.160  -13.256        313.031         113.039     0.033     0.023      0.000      0.000
     1500          892.562 -25.287  5.053 -100.160  -13.256        313.031         113.039     0.033     0.023      0.000      0.000

* delta = 25 ms, target 1 %: largest allowance meeting it = 200 MB (window 119 ms; B's transfer cost there 167 ms)
* delta = 50 ms, target 1 %: largest allowance meeting it = 300 MB (window 179 ms; B's transfer cost there 150 ms)
* delta = 100 ms, target 1 %: largest allowance meeting it = 1500 MB (window 893 ms; B's transfer cost there 113 ms)
* delta = 250 ms, target 1 %: largest allowance meeting it = 1500 MB (window 893 ms; B's transfer cost there 113 ms)
* harness rule of thumb: window <= half of A's largest fair-share transfer (200 ms) = 100 ms -> b <= 168 MB