"""Ablation helper: one process burning one CPU core (no CUDA)."""
import sys, time
t_end = time.time() + (float(sys.argv[1]) if len(sys.argv) > 1 else 900); x = 0
while time.time() < t_end: x += 1
