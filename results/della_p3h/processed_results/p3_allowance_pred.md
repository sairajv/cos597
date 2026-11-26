# Model-chosen burst allowance for the mediator of tenant B (prospective; C = 12.1 GB/s, w = 1.3, k_eff = 2.3, B at 0.7 req/s x 8 k prompts)

A's view: r_A,on = 4.37 GB/s during B's burst phases, C/2 = 6.05 during B's paced phases, C while B is idle; B's lane share r_on = 7.73 GB/s.  burst_window = how long B can send at its lane share from a full bucket.

 burst_mb  burst_window_ms   A_p50  A_p90  A8k_p50  A8k_p90  B_xfer_med_ms  B_xfer_cost_ms  A_viol25  A_viol50  A_viol100  A_viol250
        0              NaN -25.287 -6.568 -100.160  -44.725        156.773          56.612     0.000     0.000      0.000      0.000
       32           19.041 -25.287 -6.568 -100.160  -42.638        195.032          94.871     0.000     0.000      0.000      0.000
      100           59.504 -25.287 -6.568 -100.160  -43.266        183.792          83.631     0.000     0.000      0.000      0.000
      200          119.008 -25.287 -6.568 -100.160  -44.725        167.263          67.103     0.000     0.000      0.000      0.000
      300          178.512 -25.287 -6.568 -100.160  -44.725        156.773          56.612     0.000     0.000      0.000      0.000
      450          267.769 -25.287 -6.568 -100.160  -44.725        156.773          56.612     0.000     0.000      0.000      0.000
      600          357.025 -25.287 -6.568 -100.160  -44.725        156.773          56.612     0.000     0.000      0.000      0.000
     1000          595.041 -25.287 -6.568 -100.160  -44.725        156.773          56.612     0.000     0.000      0.000      0.000
     1500          892.562 -25.287 -6.568 -100.160  -44.725        156.773          56.612     0.000     0.000      0.000      0.000

* delta = 25 ms, target 1 %: largest allowance meeting it = 1500 MB (window 893 ms; B's transfer cost there 57 ms)
* delta = 50 ms, target 1 %: largest allowance meeting it = 1500 MB (window 893 ms; B's transfer cost there 57 ms)
* delta = 100 ms, target 1 %: largest allowance meeting it = 1500 MB (window 893 ms; B's transfer cost there 57 ms)
* delta = 250 ms, target 1 %: largest allowance meeting it = 1500 MB (window 893 ms; B's transfer cost there 57 ms)
* harness rule of thumb: window <= half of A's largest fair-share transfer (200 ms) = 100 ms -> b <= 168 MB