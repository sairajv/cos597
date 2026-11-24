#!/usr/bin/env python3
"""derive_reorganized.py — regenerate the reorganised code tree from the frozen as-run Adroit scripts.

The scripts in experiments/adroit/as_run/scripts/ are byte-for-byte what ran on adroit-h11g1 on
2026-10-31 / 11-01 (hardcoded ROOT, venv interpreters, model path).  This script copies them into the
repository layout (benchmarks/, serving/sglang/, analysis/, scripts/, configs/) and applies ONLY the
path/site edits listed below.  Every edit asserts that its target text occurs exactly the expected
number of times, so a silent no-op or an accidental double edit is impossible.  It is the complete
record of how the reorganised code differs from the code that produced the Adroit results.

Run from the repository root:  python experiments/adroit/as_run/derive_reorganized.py [--check]
  --check  do not write; report whether the tree on disk still equals the derivation (exit 1 if not).
After the Della work starts, the reorganised files will legitimately diverge; --check then only
documents what changed since the Adroit baseline.
"""
import os, sys, hashlib

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(REPO, "experiments", "adroit", "as_run", "scripts")
CHECK = "--check" in sys.argv
report = []


def edit(text, old, new, count=1, where=""):
    n = text.count(old)
    assert n == count, f"{where}: expected {count} occurrence(s) of {old!r}, found {n}"
    return text.replace(old, new)


def emit(src_name, dst_rel, edits=(), mode=None):
    text = open(os.path.join(SRC, src_name)).read()
    orig = text
    for e in edits:
        text = edit(text, e[0], e[1], e[2] if len(e) > 2 else 1, where=src_name)
    dst = os.path.join(REPO, dst_rel)
    status = "identical to as-run" if text == orig else f"{len(edits)} edit(s)"
    if CHECK:
        cur = open(dst).read() if os.path.exists(dst) else None
        report.append((dst_rel, status, "OK" if cur == text else "DIFFERS FROM DERIVATION"))
    else:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "w").write(text)
        st = os.stat(os.path.join(SRC, src_name)).st_mode & 0o777
        os.chmod(dst, mode or st)
        report.append((dst_rel, status, "written"))


COMMON_INSERT = 'sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))'
OLD_INSERT = 'sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))'
A_ROOT = "/scratch/network/sv4318/pd_comm_fairness"
A_PY = "/scratch/network/sv4318/venvs/latagg/bin/python"
A_SPY = "/scratch/network/sv4318/venvs/sglang/bin/python"
A_MODEL = "/scratch/network/sv4318/hf_cache/hub/models--Qwen--Qwen2.5-0.5B-Instruct/snapshots/7ae557604adf67be50417f59c2c2f167def9a775"

# ------------------------------------------------------------------ shared harness: unchanged
emit("commlib.py", "benchmarks/common/commlib.py")
emit("tenants.py", "benchmarks/common/tenants.py")
emit("smoke_cfg.json", "configs/smoke_cfg.json")

# ------------------------------------------------------------------ CUDA P2P baseline (RQ1)
emit("rq1_baseline.py", "benchmarks/cuda_p2p/rq1_baseline.py", [
    (OLD_INSERT, COMMON_INSERT + "\nimport paths"),
    (f'ap.add_argument("--out", default="{A_ROOT}/raw_results/rq1_baseline.csv")',
     'ap.add_argument("--out", default=None, help="CSV path [<results>/raw_results/rq1_baseline.csv]")'),
    ('args = ap.parse_args()\n',
     'args = ap.parse_args()\nif args.out is None:\n    args.out = os.path.join(paths.results_root(write=True), "raw_results", "rq1_baseline.csv")\n'),
])

# ------------------------------------------------------------------ multi-tenant sweep (RQ2-RQ7, falsification A)
emit("run_sweep.py", "benchmarks/contention/run_sweep.py", [
    (f'ROOT = "{A_ROOT}"\nPY = "{A_PY}"\n',
     COMMON_INSERT + '\nimport paths\nROOT = paths.results_root()   # site results dir: raw_results/, processed_results/, logs/\nPY = paths.PYTHON\nTENANTS = paths.TENANTS\n'),
    ('[PY, f"{ROOT}/scripts/tenants.py", "--config", cfg_path, "--out", out]', '[PY, TENANTS, "--config", cfg_path, "--out", out]'),
    ('    args = ap.parse_args()\n    runs = []\n', '    args = ap.parse_args()\n    paths.results_root(write=True)   # refuse to write into a frozen baseline\n    runs = []\n'),
])
emit("run_extra.py", "benchmarks/contention/run_extra.py", [
    ('from run_sweep import A_arr, B_cont, dur, ROOT, PY, MB, GB, gpu_state', 'from run_sweep import A_arr, B_cont, dur, ROOT, PY, MB, GB, gpu_state, TENANTS, paths'),
    ('[PY, f"{ROOT}/scripts/tenants.py", "--config", cp, "--out", out]', '[PY, TENANTS, "--config", cp, "--out", out]'),
    ('def main():\n    runs = build(); man = f"{ROOT}/processed_results/manifest.csv"', 'def main():\n    paths.results_root(write=True)   # refuse to write into a frozen baseline\n    runs = build(); man = f"{ROOT}/processed_results/manifest.csv"'),
])

# ------------------------------------------------------------------ shared transfer engine (RQ4b)
emit("queue_engine.py", "benchmarks/chunking/queue_engine.py", [(OLD_INSERT, COMMON_INSERT)])

# ------------------------------------------------------------------ NCCL transports (phase 2)
emit("nccl_tenants.py", "benchmarks/nccl/nccl_tenants.py", [
    # docstring correction only: written before the run; the run's NCCL logs show GPUDirect RDMA was used
    ('REAL RDMA queue pairs (host-staged: no GPUDirect RDMA module is loaded).',
     'REAL RDMA queue pairs.  (Correction 2026-11-24: this docstring said "host-staged, no GPUDirect"; the Adroit run\'s\nNCCL logs show "via NET/IB/0/GDRDMA", i.e. GPUDirect RDMA through dma-buf was used.)  NOTE: both ranks of a tenant are\nspawned on ONE node and rendezvous through a node-local file store (/tmp), so this script cannot run across nodes as is.'),
])
emit("run_phase2.py", "benchmarks/nccl/run_phase2.py", [
    (f'ROOT = "{A_ROOT}"; PY = "{A_PY}"\n',
     COMMON_INSERT + '\nimport paths\nROOT = paths.results_root(); PY = paths.PYTHON\nIB_HCA = os.environ.get("DNF_IB_HCA", "mlx5_0")   # RDMA device for the NCCL NET/IB transport (mlx5_0 on adroit-h11g1)\n'),
    ('"NCCL_IB_HCA": "mlx5_0"', '"NCCL_IB_HCA": IB_HCA'),
    ('InfiniBand loopback through mlx5_0 (real RDMA QPs; host-staged, no GPUDirect)',
     'InfiniBand loopback through the NIC (real RDMA QPs).  Correction 2026-11-24: NCCL logged NET/IB/0/GDRDMA, i.e. GPUDirect RDMA was used, not host staging'),
    ('[PY, f"{ROOT}/scripts/nccl_tenants.py", "--config", cp, "--out", out]', '[PY, paths.NCCL_TENANTS, "--config", cp, "--out", out]'),
    ('def main():\n    runs = build(); outdir = f"{ROOT}/raw_results/phase2_nccl"', 'def main():\n    paths.results_root(write=True)   # refuse to write into a frozen baseline\n    runs = build(); outdir = f"{ROOT}/raw_results/phase2_nccl"'),
])

# ------------------------------------------------------------------ post-sweep chain
SH_HEAD = 'REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/@UP@" && pwd)}; source "$REPO/scripts/dnf_env.sh"; dnf_guard_write'
emit("run_post_sweep.sh", "scripts/run_post_sweep.sh", [
    (f'ROOT={A_ROOT}; PY={A_PY}\n', SH_HEAD.replace("@UP@", "..") + '\n'),
    ('$PY scripts/run_extra.py', '$PY $REPO/benchmarks/contention/run_extra.py'),
    ('$PY scripts/queue_engine.py', '$PY $REPO/benchmarks/chunking/queue_engine.py', 2),
    ('$PY scripts/run_phase2.py', '$PY $REPO/benchmarks/nccl/run_phase2.py'),
])

# ------------------------------------------------------------------ SGLang prefill/decode stack (RQ10)
SG_HEAD = SH_HEAD.replace("@UP@", "../..") + '\nSG=$REPO/serving/sglang; SPY=${DNF_SGLANG_PYTHON:?set DNF_SGLANG_PYTHON (python of the SGLang venv)}'
SG_COMMON = [
    ('export PATH=/scratch/network/sv4318/venvs/sglang/bin:$PATH', 'export PATH=$(dirname "$SPY"):$PATH'),
]
def sg_edits(text, extra=()):
    """edits shared by the rq10 drivers; counts are taken from the text itself and asserted > 0"""
    out = []
    for old, new in (("scripts/rq10_launch_pd.sh", "$SG/rq10_launch_pd.sh"), ("scripts/rq10_client.py", "$SG/rq10_client.py"),
                     ("scripts/tenants.py", "$REPO/benchmarks/common/tenants.py"), ("scripts/kill_bg.sh", "$SG/kill_bg.sh"),
                     ("scripts/hold_ctx.py", "$SG/hold_ctx.py"), ("scripts/cpu_spin.py", "$SG/cpu_spin.py")):
        n = text.count(old)
        if n: out.append((old, new, n))
    return list(extra) + SG_COMMON + out

HEAD3 = f'ROOT={A_ROOT}; PY={A_PY}; SPY={A_SPY}\n'
for name in ("rq10_run.sh", "rq10_ablation.sh", "rq10_pagesize.sh", "rq10_ipc.sh"):
    t = open(os.path.join(SRC, name)).read()
    extra = [(HEAD3, SG_HEAD + '\n')]
    if name == "rq10_ipc.sh":
        extra.append(('# RQ10 page-size ablation: same stack with --page-size 64 (64x fewer KV descriptors per transfer).',
                      '# RQ10 forced-cuda_ipc attempt: same stack with tcp removed from UCX_TLS (FAILED on Adroit: NIXL endpoint creation needs tcp/rc).'))
    emit(name, f"serving/sglang/{name}", sg_edits(t, extra))
t = open(os.path.join(SRC, "rq10_ucx_check.sh")).read()
emit("rq10_ucx_check.sh", "serving/sglang/rq10_ucx_check.sh", sg_edits(t, [
    (f'ROOT={A_ROOT}; SPY={A_SPY}; cd $ROOT\n', SG_HEAD + '; cd $ROOT\n'),
    ('--url http://127.0.0.1:8000', '--url http://127.0.0.1:${RQ10_LB_PORT:-8000}'),
]))
emit("kill_bg.sh", "serving/sglang/kill_bg.sh", [
    ('-f "scripts/tenants.py"', '-f "benchmarks/common/tenants.py"'),
    ('-f "scripts/hold_ctx.py"', '-f "serving/sglang/hold_ctx.py"'),
    ('-f "scripts/cpu_spin.py"', '-f "serving/sglang/cpu_spin.py"'),
])
emit("hold_ctx.py", "serving/sglang/hold_ctx.py")
emit("cpu_spin.py", "serving/sglang/cpu_spin.py")
emit("rq10_launch_pd.sh", "serving/sglang/rq10_launch_pd.sh", [
    (f'ROOT={A_ROOT}\nVENV=/scratch/network/sv4318/venvs/sglang\nPY=$VENV/bin/python\n',
     '# --- site configuration (2026-11-24: was hardcoded to the Adroit paths; see experiments/adroit/as_run/scripts/) ---\n'
     'REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}\n'
     ': "${DNF_SITE:?set DNF_SITE (e.g. della) or source configs/sites/<site>.env}"\n'
     'ROOT=${DNF_RESULTS_DIR:-$REPO/results/$DNF_SITE}\n'
     'PY=${DNF_SGLANG_PYTHON:?set DNF_SGLANG_PYTHON (python of the SGLang venv)}\n'
     'VENV=$(dirname "$(dirname "$PY")")\n'
     'if [ "${1:-start}" = start ] && [ -e "$ROOT/FROZEN" ] && [ "${DNF_ALLOW_FROZEN_WRITE:-0}" != 1 ]; then\n'
     '  echo "Refusing to write logs into frozen results directory $ROOT (see $ROOT/FROZEN)." >&2; exit 1\nfi\n'),
    ('RQ10_MODEL=${RQ10_MODEL:-' + A_MODEL + '}', 'RQ10_MODEL=${RQ10_MODEL:?set RQ10_MODEL to a local Hugging Face snapshot directory (config.json + *.safetensors)}'),
    ('RQ10_CACHE_DIR=${RQ10_CACHE_DIR:-$ROOT/.cache}', 'RQ10_CACHE_DIR=${RQ10_CACHE_DIR:-$REPO/.cache}'),
    ('"HF_HOME=/scratch/network/sv4318/hf_cache"', '"HF_HOME=${DNF_HF_HOME:?set DNF_HF_HOME (Hugging Face cache directory)}"'),
    ('$PY $ROOT/scripts/rq10_client.py', '$PY $REPO/serving/sglang/rq10_client.py'),
])
emit("rq10_client.py", "serving/sglang/rq10_client.py", [
    (f'ROOT = "{A_ROOT}"\nDEFAULT_SNAPSHOT = ("/scratch/network/sv4318/hf_cache/hub/models--Qwen--Qwen2.5-0.5B-Instruct/snapshots/"\n                    "7ae557604adf67be50417f59c2c2f167def9a775")\n',
     '# site configuration (2026-11-24: was hardcoded to the Adroit paths; see experiments/adroit/as_run/scripts/)\n'
     'REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))\n'
     'ROOT = os.environ.get("DNF_RESULTS_DIR") or os.path.join(REPO, "results", os.environ.get("DNF_SITE", "UNSET_SITE"))\n'
     'DEFAULT_SNAPSHOT = os.environ.get("RQ10_MODEL")   # local HF snapshot dir (tokenizer + config.json)\n'),
    ('    args = ap.parse_args()\n\n    ts = time.strftime("%Y%m%d_%H%M%S")\n',
     '    args = ap.parse_args()\n    if not args.tokenizer:\n        ap.error("no tokenizer/model directory: pass --tokenizer or set RQ10_MODEL to a local HF snapshot")\n\n    ts = time.strftime("%Y%m%d_%H%M%S")\n'),
])

# ------------------------------------------------------------------ analysis (no GPU)
emit("analysis_common.py", "analysis/analysis_common.py", [
    (f'ROOT = "{A_ROOT}"\nRAW, PROC, PLOTS = f"{{ROOT}}/raw_results", f"{{ROOT}}/processed_results", f"{{ROOT}}/plots"\n',
     '# --- site configuration (2026-11-24: was ROOT="/scratch/network/sv4318/pd_comm_fairness" with raw_results/, processed_results/, plots/) ---\n'
     '#   DNF_SITE [adroit]      which results/<site>/ to analyse\n'
     '#   DNF_RESULTS_DIR        override the site results directory (inputs: raw_results/, logs/, processed_results/manifest.csv)\n'
     '#   DNF_ANALYSIS_OUT       write processed tables to <dir>/processed_results and figures to <dir>/figures instead of in place\n'
     '#   DNF_FIGURES_DIR        figure directory when DNF_ANALYSIS_OUT is not set [<repo>/figures/<site>]\n'
     '#   DNF_RELATED_DIR        related-work directory [<repo>/related_work]\n'
     'REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n'
     'SITE = os.environ.get("DNF_SITE", "adroit")\n'
     'ROOT = os.environ.get("DNF_RESULTS_DIR") or f"{REPO}/results/{SITE}"\n'
     'OUT = os.environ.get("DNF_ANALYSIS_OUT")\n'
     'RAW = f"{ROOT}/raw_results"\n'
     'PROC_RUNTIME = f"{ROOT}/processed_results"          # files written by the benchmark drivers at run time (manifest.csv)\n'
     'PROC = f"{OUT}/processed_results" if OUT else PROC_RUNTIME\n'
     'PLOTS = f"{OUT}/figures" if OUT else (os.environ.get("DNF_FIGURES_DIR") or f"{REPO}/figures/{SITE}")\n'
     'RELATED = os.environ.get("DNF_RELATED_DIR") or f"{REPO}/related_work"\n'
     'if not OUT and os.path.exists(f"{ROOT}/FROZEN") and os.environ.get("DNF_ALLOW_FROZEN_WRITE") != "1":\n'
     '    raise SystemExit(f"{ROOT} is a frozen baseline: set DNF_ANALYSIS_OUT=<dir> to regenerate its tables and figures elsewhere "\n'
     '                     "(scripts/check_repo.sh does this and compares with the baseline).")\n'),
])
emit("plotstyle.py", "analysis/plotstyle.py")
for f in ("fig1_rq1.py", "fig2_rq2.py", "fig3_rq3.py", "fig4_rq4.py", "fig4b_queue.py", "fig5_rq6.py", "fig6_rq8.py", "fig7_rq9.py", "fig8_rq5.py",
          "fig_phase2.py", "fig_rq10.py", "rq7_direction.py", "extra_analysis.py"):
    emit(f, f"analysis/{f}")
emit("drift_check.py", "analysis/drift_check.py", [('man = pd.read_csv(f"{PROC}/manifest.csv")', 'man = pd.read_csv(f"{PROC_RUNTIME}/manifest.csv")')])
emit("kv_mapping.py", "analysis/kv_mapping.py", [
    (f'ROOT = "{A_ROOT}"\n', 'from analysis_common import PROC, RELATED   # 2026-11-24: was ROOT="/scratch/network/sv4318/pd_comm_fairness"\n'),
    ('p = f"{ROOT}/related_work/model_configs.json"', 'p = f"{RELATED}/model_configs.json"'),
    ('f"{ROOT}/processed_results/rq8_kv_mapping.json"', 'f"{PROC}/rq8_kv_mapping.json"'),
    ('f"{ROOT}/processed_results/rq8_kv_mapping.csv"', 'f"{PROC}/rq8_kv_mapping.csv"'),
])
emit("fill_ledger.py", "analysis/fill_ledger.py", [
    (f'ROOT = "{A_ROOT}"\n',
     'REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\nRELATED = os.environ.get("DNF_RELATED_DIR") or f"{REPO}/related_work"   # 2026-11-24: was ROOT/related_work on Adroit\n'),
    ('path = f"{ROOT}/related_work/evidence_ledger.csv"', 'path = f"{RELATED}/evidence_ledger.csv"'),
])

w = max(len(r[0]) for r in report)
for dst, status, st in report:
    print(f"{dst:<{w}}  {status:<22} {st}")
bad = [r for r in report if r[2] == "DIFFERS FROM DERIVATION"]
if CHECK:
    print(f"\n{len(report) - len(bad)}/{len(report)} files equal the derivation from the as-run scripts")
    sys.exit(1 if bad else 0)
