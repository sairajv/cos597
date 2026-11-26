# Layer-pipelined KV transfer smoke test (fork branch clarkliucs/feature/disagg-layer-pipeline-pr @ 2c88fb2; venv sglang-lp)

```
sglang 0.0.0.dev50+g2c88fb2a7 mooncake 0.3.14 torch 2.11.0
2c88fb2a7ab17af6735d4a9d976ed84207792b8d Thu Jul 9 20:05:49 2026 +0800
```

## per stack

    stack  launched  n  n_ok  ttft_8192_med  ttft_8192_min  ttft_2048_med  ttft_2048_min  lp_chunks_total  lp_groups_count  forward_med_s  lp_log_lines
lp0_c8192      True 17    17          837.2          834.7          203.9          196.3              NaN              NaN          438.0             1
lp1_c8192      True 17    17          830.7          825.8          168.9          161.6            426.0              NaN          497.7             4
lp1_c2048      True 17    17          869.8          857.5          185.1          181.6              NaN              NaN          523.7             4
lp0_c2048      True 17    17          822.1          811.6          185.1          184.8              NaN              NaN          205.8             1

* greedy outputs lp0_c8192 vs lp1_c8192: identical for prompt lengths ['64', '400', '1500', '3000']; DIFFERENT for []
* greedy outputs lp0_c2048 vs lp1_c2048: identical for prompt lengths ['64', '400', '1500', '3000']; DIFFERENT for []

Verdict rule: LP engaged iff kv_transfer_layer_group_chunks_total > 0 on the LP stacks and 0 on the others; LP is correct iff greedy outputs are identical; the layer-wise comparison in the main experiment is possible only if LP engages with chunked prefill 2048 as well.