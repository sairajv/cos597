# Model-chosen burst allowance for the mediator of tenant B (prospective; C = 12.1 GB/s, w = 1.3, k_eff = 4.0, B at 0.4 req/s x 16384-token prompts, S_B = 2.42 GB)

A's view: r_A,on = 2.97 GB/s during B's burst phases, C/2 = 6.05 during B's paced phases, C while B is idle; B's lane share r_on = 9.13 GB/s.  burst_window = how long B can send at its lane share from a full bucket.

 burst_mb  burst_window_ms   A_p50  A_p90  A8k_p50  A8k_p90  B_xfer_med_ms  B_xfer_cost_ms  A_viol25  A_viol50  A_viol100  A_viol250
        0              NaN -25.287  2.518 -100.160  -18.905        264.989          64.997     0.070     0.052      0.000      0.000
       32           10.383 -25.287  0.000 -100.160  -10.809        394.694         194.703     0.000     0.000      0.000      0.000
      100           32.446 -25.287  0.000 -100.160  -14.323        383.455         183.463     0.000     0.000      0.000      0.000
      200           64.891 -25.287  0.000 -100.160   -7.568        366.926         166.934     0.008     0.000      0.000      0.000
      300           97.337 -25.287  0.000 -100.160  -13.194        350.397         150.405     0.029     0.000      0.000      0.000
      450          146.006 -25.287  0.000 -100.160  -16.021        325.603         125.612     0.049     0.028      0.000      0.000
      600          194.674 -25.287  0.000 -100.160  -18.905        300.810         100.818     0.062     0.041      0.000      0.000
     1000          324.457 -25.287  2.518 -100.160  -18.905        264.989          64.997     0.070     0.052      0.000      0.000
     1500          486.685 -25.287  2.518 -100.160  -18.905        264.989          64.997     0.070     0.052      0.000      0.000

* delta = 25 ms, target 1 %: largest allowance meeting it = 200 MB (window 65 ms; B's transfer cost there 167 ms)
* delta = 50 ms, target 1 %: largest allowance meeting it = 300 MB (window 97 ms; B's transfer cost there 150 ms)
* delta = 100 ms, target 1 %: largest allowance meeting it = 1500 MB (window 487 ms; B's transfer cost there 65 ms)
* delta = 250 ms, target 1 %: largest allowance meeting it = 1500 MB (window 487 ms; B's transfer cost there 65 ms)
* harness rule of thumb: window <= half of A's largest fair-share transfer (200 ms) = 100 ms -> b <= 309 MB