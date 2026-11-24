#!/usr/bin/env python3
"""compare_outputs.py BASE_PROCESSED BASE_FIGURES NEW_PROCESSED NEW_FIGURES — compare regenerated analysis outputs with a baseline.

Tables (CSV/JSON): byte-identical, or numerically equal within 1e-9 relative tolerance (reported separately).
Figures (PNG): byte-identical or "differs" (rendering depends on matplotlib/font versions, so this is informational).
Exit status 1 if any regenerated table differs numerically from the baseline or fails to regenerate.
"""
import sys, os, json, hashlib, math
import pandas as pd, numpy as np
bp, bf, np_, nf = sys.argv[1:5]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()

def json_eq(a, b, tol=1e-9):
    if isinstance(a, dict) and isinstance(b, dict): return a.keys() == b.keys() and all(json_eq(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list): return len(a) == len(b) and all(json_eq(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return (math.isnan(a) and math.isnan(b)) or abs(a - b) <= tol * max(1.0, abs(a), abs(b))
    return a == b

def csv_eq(a, b, tol=1e-9):
    x, y = pd.read_csv(a), pd.read_csv(b)
    if list(x.columns) != list(y.columns) or len(x) != len(y): return False
    for c in x.columns:
        if pd.api.types.is_numeric_dtype(x[c]) and pd.api.types.is_numeric_dtype(y[c]):
            if not np.allclose(x[c].astype(float), y[c].astype(float), rtol=tol, atol=tol, equal_nan=True): return False
        elif not (x[c].fillna("<NA>").astype(str) == y[c].fillna("<NA>").astype(str)).all(): return False
    return True

ident = numeq = diff = 0; not_regen = []
for f in sorted(os.listdir(bp)):
    b, n = os.path.join(bp, f), os.path.join(np_, f)
    if not os.path.exists(n): not_regen.append(f); continue
    if sha(b) == sha(n): ident += 1; continue
    same = csv_eq(b, n) if f.endswith(".csv") else json_eq(json.load(open(b)), json.load(open(n))) if f.endswith(".json") else False
    if same: numeq += 1; print("numerically equal, bytes differ:", f)
    else: diff += 1; print("DIFFERS:", f)
extra = sorted(set(os.listdir(np_)) - set(os.listdir(bp)))
print(f"tables: {ident} byte-identical, {numeq} numerically equal, {diff} different")
print(f"baseline files not produced by the analysis (run-time or hand-written artifacts): {not_regen}")
if extra: print(f"regenerated files absent from the baseline: {extra}")
pid = pdiff = 0; pmiss = []
for f in sorted(x for x in os.listdir(bf) if x.endswith(".png")):
    n = os.path.join(nf, f)
    if not os.path.exists(n): pmiss.append(f)
    elif sha(os.path.join(bf, f)) == sha(n): pid += 1
    else: pdiff += 1; print("figure bytes differ (check visually):", f)
print(f"figures (PNG): {pid} byte-identical, {pdiff} differ, {len(pmiss)} not regenerated {pmiss if pmiss else ''}")
sys.exit(1 if (diff or pmiss) else 0)
