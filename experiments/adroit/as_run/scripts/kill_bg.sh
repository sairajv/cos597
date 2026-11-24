#!/bin/bash
# Kill background tenant/helper processes (incl. multiprocessing spawn children) on this node; report GPU apps left.
pkill -u "$USER" -f "multiprocessing.spawn" 2>/dev/null
pkill -u "$USER" -f "scripts/tenants.py" 2>/dev/null
pkill -u "$USER" -f "scripts/hold_ctx.py" 2>/dev/null
pkill -u "$USER" -f "scripts/cpu_spin.py" 2>/dev/null
sleep 2
left=$(nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | grep -vciE "sglang|^$")
echo "kill_bg: non-sglang GPU apps left = $left"
