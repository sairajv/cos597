"""Ablation helper: create CUDA contexts on GPU0 and GPU1 (allocate 1 GiB each), then sleep — no kernels, no DMA."""
import sys, time, torch
a = torch.empty(1 << 30, dtype=torch.uint8, device="cuda:0"); b = torch.empty(1 << 30, dtype=torch.uint8, device="cuda:1")
torch.cuda.synchronize(0); torch.cuda.synchronize(1); print("contexts held", flush=True)
time.sleep(float(sys.argv[1]) if len(sys.argv) > 1 else 900)
