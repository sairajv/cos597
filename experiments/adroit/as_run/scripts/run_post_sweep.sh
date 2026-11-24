#!/bin/bash
# Runs ON the node after run_sweep.py: extra CE runs, RQ4b queue-engine, phase 2 NCCL transports.
set -u
ROOT=/scratch/network/sv4318/pd_comm_fairness; PY=/scratch/network/sv4318/venvs/latagg/bin/python
cd $ROOT
echo "=== extra ($(date +%H:%M:%S)) ==="; $PY scripts/run_extra.py
echo "=== rq4b queue engine ($(date +%H:%M:%S)) ==="; mkdir -p raw_results/rq4b
$PY scripts/queue_engine.py --trials 20 --a_bytes $((64*1024*1024)) --out raw_results/rq4b/queue_A64MB.csv
$PY scripts/queue_engine.py --trials 20 --a_bytes $((256*1024*1024)) --out raw_results/rq4b/queue_A256MB.csv
echo "=== phase2 nccl ($(date +%H:%M:%S)) ==="; $PY scripts/run_phase2.py
echo "POST-SWEEP DONE $(date +%H:%M:%S)"
