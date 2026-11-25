# Slurm batch scripts (Della)

Every GPU experiment on Della runs as a batch job so that it continues without an interactive session. Scripts
source [common.sh](common.sh), which loads [../configs/sites/della.env](../configs/sites/della.env), resolves the two
nodes of the allocation (`N0`, `N1`), and appends one row per step to
`results/della/processed_results/slurm_manifest.csv` (job, step, node, start, end, exit code). Job output goes to
`$DNF_SCRATCH/dnf_runs/slurm-<name>-<jobid>.out`; copy the relevant parts into `results/della/logs/` when a campaign
is frozen.

| Script | Nodes x GPUs | Time | What |
|---|---|---|---|
| `a_validate.sbatch` | 2 x 2 A100-80GB | 59 min | Phase A: topology of both nodes, host and GPU-memory RDMA with `ucx_perftest`, NCCL cross-node transport check, smoke test of the organised runner, RQ1 baseline on a same-node pair |

Submit with `sbatch slurm/<script>` from the repository root. Account `mpmilano`, partition `gpu`, constraint `gpu80`
(A100 80 GB nodes `della-l0[1-5]g*`, 4 GPUs each). Jobs under one hour fall into the `gpu-test` QOS (3 jobs per user),
under 24 h into `gpu-short`.

Rules (AGENTS.md): no computation on login nodes; request only the GPUs and time a step needs; one experiment at a
time per node; the manifest and the `*_meta.json` files are the provenance.

**Exclusive nodes.** Two-node jobs are submitted with `--exclusive`: on a shared 4-GPU node another job (ours or
another user's) on the remaining GPUs uses the same NIC and contaminates an uncontended baseline (this happened to job
18320005). `record_job_env` writes the co-located jobs at start so this can be checked post hoc.

**Queue strategy (2026-11-24 evening).** Jobs under one hour run under `gpu-test` and started after 44–97 min; jobs
above one hour fall to `gpu-short`, where ~1,200 higher-priority jobs were queued. Every remaining experiment is
therefore submitted twice: as sub-hour `gpu-test` pieces (`--time=00:55:00`, the cross-node sweep split with
`DNF_XNODE_ONLY=b1+b2+b3` and `b4+b5+b6+b1h+b4h`; `+` because `--export` splits on commas) and once more at its full length under `gpu-short` as a fallback.
`cancel_twins` in `common.sh` reads `results/della/.twins/<DNF_TWIN_GROUP>` (`<job_id> short|long`, written by the
submitter) and, when a job starts, cancels the other role, so one results directory is never written by two jobs at
once. The sweep's in-job calibration file carries the job ID for the same reason. Example:

**Follow-up blocks (2026-11-25 morning).** `DNF_XNODE_ONLY=b7` runs the mixed-transport and remedy block (GPUDirect victim vs host-staged neighbour and the reverse, neighbour with 4 QPs, QP parity for the victim, neighbour with bounded 4 MB messages). `slurm/d_fairness.sbatch` takes `DNF_PD_CONDS=alone+nic1+...` (`+`-separated); new conditions `nicpaced3` (neighbour paced to 3 GB/s in 64 MB chunks), `nicsmall` (neighbour sending 4 MB transfers back to back), `nicqp4` (neighbour with 4 queue pairs). Submitted as 18349948 (b7, 25 min) and 18349950 (8B, `_8b_mech`, 40 min), both `--exclusive`.
`DNF_XNODE_ONLY=b8` (job 18355669): IB service level (`NCCL_IB_SL=1`) and traffic class for the victim against a 4-QP neighbour, QP parity at k = 8. Serving-side mechanisms (8B, 4 conditions each, `--exclusive`, 30 min): 18355670 `MC_NUM_QP_PER_EP=4` (`_8b_qp4`), 18355671 `MC_IB_SL=1` (`_8b_sl1`), 18355672 `MC_USE_TENT=1` (`_8b_tent`; Mooncake's TENT runtime, default priority tier). `record_job_env` now also records each node's HCA LID, SM LID and rate (fabric tools such as `ibtracert` need UMAD access, which the login node refuses).
`DNF_XNODE_ONLY=b9` (job 18358312): two tenants in one SL class against a 4-QP third; equal lane budget; one class per tenant. Confounded: A2 and B shared GPU 1 and were time-sliced (§3.8). `DNF_XNODE_ONLY=b10` (job 18364699, `sbatch --exclusive --gres=gpu:4 --time=00:25:00`): the same with A2 on GPU 2 (one process per GPU), plus the 1-QP three-tenant reference and the same-GPU pair as the time-slicing test. Result: predictions met to 5–11 % (1/3, 1/6, 1/4, 1/10); SL 2 shares SL 0's arbitration; same-GPU pair confirms the b9 confound (§3.8).

```bash
X1=$(sbatch --parsable --time=00:55:00 --job-name=dnf-b-xnode-p1 --export=ALL,DNF_XNODE_ONLY=b1+b2+b3,DNF_TWIN_GROUP=xnode slurm/b_xnode.sbatch)
XL=$(sbatch --parsable --export=ALL,DNF_TWIN_GROUP=xnode slurm/b_xnode.sbatch)
printf '%s short\n%s long\n' "$X1" "$XL" > results/della/.twins/xnode
```
