# sitecustomize.py — put serving/sglang/dnf_patch on PYTHONPATH and set DNF_KV_SCHED=1 to load dnf_kv_sched into every
# Python process of the SGLang stack (the scheduler is a spawned subprocess, so a plain import in the launcher is not enough).
import os, sys
if os.environ.get("DNF_KV_SCHED") == "1":
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import dnf_kv_sched
        dnf_kv_sched.install()
    except Exception as e:
        print(f"[dnf_kv_sched] install failed: {e!r}", file=sys.stderr)
