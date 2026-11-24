"""RQ8 — KV-cache bytes per token from model dimensions; maps experiment message sizes to context lengths.
KV bytes/token = 2 (K and V) * num_hidden_layers * num_key_value_heads * head_dim * bytes_per_elem.
Model dims are read from related_work/model_configs.json if present (fetched HF config.json), else from the
built-in table (Llama-3 8B/70B public architecture), and the two are cross-checked.
"""
import json, os, sys
from analysis_common import PROC, RELATED   # 2026-11-24: was ROOT="/scratch/network/sv4318/pd_comm_fairness"
BUILTIN = {
    "Llama-3-8B":  {"hidden_size": 4096, "num_hidden_layers": 32, "num_attention_heads": 32, "num_key_value_heads": 8,  "head_dim": 128},
    "Llama-3-70B": {"hidden_size": 8192, "num_hidden_layers": 80, "num_attention_heads": 64, "num_key_value_heads": 8,  "head_dim": 128},
    "Llama-3.2-1B": {"hidden_size": 2048, "num_hidden_layers": 16, "num_attention_heads": 32, "num_key_value_heads": 8, "head_dim": 64},
    "Qwen2.5-0.5B": {"hidden_size": 896, "num_hidden_layers": 24, "num_attention_heads": 14, "num_key_value_heads": 2, "head_dim": 64},
}
def kv_bytes_per_token(m, bytes_per_elem=2):
    hd = m.get("head_dim") or m["hidden_size"] // m["num_attention_heads"]
    return 2 * m["num_hidden_layers"] * m["num_key_value_heads"] * hd * bytes_per_elem
def main():
    models = dict(BUILTIN); source = {k: "builtin" for k in models}
    p = f"{RELATED}/model_configs.json"
    if os.path.exists(p):
        fetched = json.load(open(p))
        for name, cfg in (fetched.get("models", fetched) if isinstance(fetched, dict) else {}).items():
            if not isinstance(cfg, dict) or "num_hidden_layers" not in cfg: continue
            key = next((k for k in BUILTIN if k.replace("-", "").lower() in name.replace("-", "").replace("_", "").lower()), name)
            if key in BUILTIN:
                b = kv_bytes_per_token(BUILTIN[key]); f = kv_bytes_per_token(cfg)
                print(f"cross-check {key}: builtin {b} B/token vs fetched {f} B/token -> {'OK' if b == f else 'MISMATCH'}")
            models[key] = cfg; source[key] = f"fetched ({cfg.get('url', 'related_work/model_configs.json')})"
    out = {"formula": "2 * layers * kv_heads * head_dim * 2 bytes (fp16/bf16)", "models": {}}
    sizes = [("64MB", 64 << 20), ("256MB", 256 << 20), ("1GB", 1 << 30), ("4GB", 4 << 30), ("8GB", 8 << 30)]
    ctxs = [512, 2048, 4096, 8192, 16384, 32768, 65536, 131072]
    for name, m in models.items():
        bpt = kv_bytes_per_token(m)
        out["models"][name] = {"dims": m, "source": source[name], "kv_bytes_per_token_fp16": bpt, "kv_KiB_per_token": bpt / 1024,
                               "ctx_to_GiB": {c: c * bpt / 2**30 for c in ctxs}, "size_to_tokens": {s: n // bpt for s, n in sizes},
                               "transfer_ms_at_22.65GBps": {c: c * bpt / 22.65e9 * 1e3 for c in ctxs}}
    json.dump(out, open(f"{PROC}/rq8_kv_mapping.json", "w"), indent=1)
    import csv
    with open(f"{PROC}/rq8_kv_mapping.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["model", "kv_bytes_per_token", "context_tokens", "kv_GiB", "transfer_ms_at_22.65GBps", "nearest_experiment_size"])
        for name, d in out["models"].items():
            for c in ctxs:
                gib = d["ctx_to_GiB"][c]; near = min(sizes, key=lambda s: abs(s[1] - gib * 2**30))[0]
                w.writerow([name, d["kv_bytes_per_token_fp16"], c, round(gib, 4), round(d["transfer_ms_at_22.65GBps"][c], 2), near])
    for name, d in out["models"].items():
        print(f"{name:14s} {d['kv_KiB_per_token']:7.1f} KiB/token | 4K={d['ctx_to_GiB'][4096]:.3f} GiB 8K={d['ctx_to_GiB'][8192]:.3f} 32K={d['ctx_to_GiB'][32768]:.2f} 128K={d['ctx_to_GiB'][131072]:.1f} GiB | 64MB={d['size_to_tokens']['64MB']} tok 1GB={d['size_to_tokens']['1GB']} tok 4GB={d['size_to_tokens']['4GB']} tok 8GB={d['size_to_tokens']['8GB']} tok [{d['source']}]")
if __name__ == "__main__": main()
