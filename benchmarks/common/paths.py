"""paths.py — site/path configuration for the benchmark drivers.

Added 2026-11-24 when the Adroit code was reorganised into this repository.  The scripts as they
ran on Adroit hardcoded ROOT=/scratch/network/sv4318/pd_comm_fairness and a venv interpreter
(frozen copies: experiments/adroit/as_run/scripts/).  Here those become environment variables:

  DNF_SITE          name of the machine/cluster the run belongs to (adroit, della, ...).  REQUIRED.
  DNF_RESULTS_DIR   results directory for that site          [<repo>/results/$DNF_SITE]
                    It holds raw_results/, processed_results/ and logs/ exactly as on Adroit.
  DNF_PYTHON        interpreter used to launch tenant processes   [the interpreter running the driver]
  DNF_ALLOW_FROZEN_WRITE=1   allow writing into a results directory that contains a FROZEN marker

A results directory that contains a file named FROZEN (results/adroit does) is a published
baseline: drivers refuse to write into it, so new runs can never overwrite old evidence.
"""
import os, sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COMMON = os.path.join(REPO, "benchmarks", "common")
TENANTS = os.path.join(COMMON, "tenants.py")
NCCL_TENANTS = os.path.join(REPO, "benchmarks", "nccl", "nccl_tenants.py")
PYTHON = os.environ.get("DNF_PYTHON") or sys.executable


def site():
    s = os.environ.get("DNF_SITE")
    if not s:
        raise SystemExit("DNF_SITE is not set. Export the site name (e.g. `export DNF_SITE=della`) or "
                         "`source configs/sites/<site>.env`; see benchmarks/common/paths.py.")
    return s


def results_root(write=False):
    """Site results directory.  With write=True, create it and refuse if it is a frozen baseline."""
    root = os.environ.get("DNF_RESULTS_DIR") or os.path.join(REPO, "results", site())
    if write:
        if os.path.exists(os.path.join(root, "FROZEN")) and os.environ.get("DNF_ALLOW_FROZEN_WRITE") != "1":
            raise SystemExit(f"Refusing to write into frozen results directory {root} (see {root}/FROZEN). "
                             "Use a different DNF_SITE / DNF_RESULTS_DIR for new runs.")
        for d in ("raw_results", "processed_results", "logs"):
            os.makedirs(os.path.join(root, d), exist_ok=True)
    return root
