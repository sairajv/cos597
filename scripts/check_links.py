#!/usr/bin/env python3
"""check_links.py — verify that every relative Markdown link in the repository points to an existing file or directory."""
import os, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "__pycache__"}
SKIP_FILES = {os.path.join("results", "adroit", "processed_results", "rq10_feasibility.md"),   # frozen evidence; cites paths inside the installed sglang package
              os.path.join("reports", "adroit_original", "SUMMARY.md"), os.path.join("reports", "adroit_original", "EVIDENCE.md"),
              os.path.join("reports", "adroit_original", "README_original.md")}                   # original memo; old layout
link = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
bad = n = files = 0
for root, dirs, fs in os.walk(REPO):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in fs:
        if not f.endswith(".md"): continue
        rel = os.path.relpath(os.path.join(root, f), REPO)
        if rel in SKIP_FILES: continue
        files += 1
        text = re.sub(r"```.*?```", "", open(os.path.join(root, f), encoding="utf-8").read(), flags=re.S)
        for m in link.finditer(text):
            t = m.group(1)
            if re.match(r"^(https?:|mailto:|#)", t): continue
            t = t.split("#")[0].replace("\\*", "*").replace("\\|", "|")
            if not t or "*" in t or "<" in t: continue          # glob-style or placeholder links are descriptive
            n += 1
            if not os.path.exists(os.path.normpath(os.path.join(root, t))):
                bad += 1; print(f"BROKEN  {rel}: {m.group(1)}")
print(f"{files} Markdown files, {n} relative links checked, {bad} broken")
sys.exit(1 if bad else 0)
