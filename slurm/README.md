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
