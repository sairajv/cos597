# Classical-theory checks (Phase III)

## (a) The KV-sender FIFO as a single-server queue (chunk 8192, 4-QP neighbour)

E[S] = mean on-wire time of a transfer (all requests), rho = rate x E[S]; the measured wait is the KV stage minus the on-wire time (sender queue + decode admission), isolated vs contended.  Kingman's rho/(1-rho) scaling predicts the growth of the mean wait with load; it is an approximation for a FIFO with these arrivals.

 rate  ES_iso_ms  ES_mt_ms  rho_iso  rho_mt  kingman_wait_ratio  meas_wait_iso_ms  meas_wait_mt_ms  meas_wait_ratio  meas_p90_excess_ms  meas_med_excess_ms
 0.50      88.87    209.83     0.04    0.10                5.95             20.01            58.15             2.91              301.88               86.19
 1.00      79.77    187.79     0.08    0.19                6.28             21.50            91.90             4.27              274.47              215.02
 2.00      89.28    208.23     0.18    0.42                7.66             41.73           165.40             3.96              685.51              247.37
 3.00      90.68    200.18     0.27    0.60                8.88             62.97           181.98             2.89              678.26                5.78

## (b) Critical path of the first token: when does the KV delay reach the token? (plan rate, 4-QP neighbour)

kv_growth = KV stage under the neighbour minus isolated; decode_slack_iso = decode-side time in the isolated run (decode entry -> first token); a request is communication-bound when its KV growth exceeds that slack.  Protecting the transfer can only help the communication-bound fraction.

 rate  chunk   n  kv_growth_med  decode_slack_iso_med  decode_side_mt_med  frac_comm_bound  rule_viol50  meas_viol50  rule_viol100  meas_viol100  excess_med_comm_bound  excess_med_other  viol50_comm_bound  viol50_other
 0.50   8192  39          86.65                  4.35                4.03             0.95         0.74         0.74          0.46          0.46                  93.81             -0.54               0.78          0.00
 0.50   2048  39          64.82                  3.77                3.74             0.95         0.67         0.64          0.00          0.00                  64.42             -1.21               0.68          0.00
 2.00   8192 170         263.41                 11.71              112.09             0.74         0.71         0.71          0.65          0.65                 279.67             -0.45               0.95          0.00
 2.00   2048 170          66.33                 25.36               15.91             0.56         0.44         0.41          0.01          0.11                  65.51             -2.39               0.72          0.01
 3.00   8192 260         238.09                312.53              273.13             0.45         0.44         0.45          0.42          0.43                 278.05             -1.11               0.97          0.03
 3.00   2048 260          66.14                 96.30               29.10             0.22         0.15         0.15          0.00          0.06                  62.83              0.53               0.68          0.00
