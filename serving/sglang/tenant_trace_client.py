#!/usr/bin/env python
"""tenant_trace_client.py -- multi-tenant request-trace driver with per-token timestamps (CPU only).

Replays the SAME deterministic request trace for one or more tenants against an SGLang (P/D) endpoint and records,
per request: tenant, trace index, scheduled and actual send time, prompt tokens, TTFT, every token's completion time,
server rid (so the row can be joined with the server-side ReqTimeStats log lines that give the prefill / KV-transfer /
decode split), and per request a JSON list of token times.  Built on rq10_client.py's prompt builder and streaming
parser; uses the native /generate API so that meta_info.id is the scheduler rid.

A tenant is {name, rate_rps | period_s, duration_s, prompt_tokens (int or list to cycle), max_tokens, seed, start_s,
concurrency_cap}.  Arrivals: Poisson (rate_rps) or periodic (period_s), drawn once from the seed, so the trace of
a tenant is identical in every condition (uncontended, fair-share, multi-tenant) — the FairInference comparison needs
the same request sequence.  Each tenant runs in its own thread pool; a request is sent at its scheduled time even if
earlier ones are still running (open loop), up to concurrency_cap.

  python tenant_trace_client.py --url http://host:8000 --tokenizer <snapshot> --tenants tenants.json --tag nocomp --out <csv>
Output: <out> (one row per request), <out>.tokens.csv (one row per token), <out>.meta.json.
"""
RUN_NONCE = __import__('time').strftime('%H%M%S') + str(__import__('os').getpid() % 1000)
import os
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
import argparse, csv, json, random, socket, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from rq10_client import PromptBuilder, http_get, _session

FIELDS = ["tag", "tenant", "idx", "t_sched", "t_send", "late_ms", "target_tokens", "local_prompt_tokens", "prompt_tokens", "completion_tokens",
          "ttft_ms", "e2e_ms", "n_tokens", "itl_mean_ms", "itl_p50_ms", "itl_max_ms", "token_times_ms_json", "http_status", "rid", "finish_reason", "server_json", "error"]

def build_trace(t, pb):
    rng = random.Random(t.get("seed", 1)); out = []; tm = t.get("start_s", 0.0); dur = t["duration_s"]
    lens = t["prompt_tokens"] if isinstance(t["prompt_tokens"], list) else [t["prompt_tokens"]]
    i = 0
    if t.get("arrivals_s"):   # Phase IV: an explicit, pre-computed arrival list (aligned or conditioned traces); labelled by the caller
        for tm in t["arrivals_s"]:
            if tm > dur: break
            L = lens[i % len(lens)] if t.get("length_order", "cycle") == "cycle" else rng.choice(lens)
            out.append({"idx": i, "t_sched": float(tm), "target": L}); i += 1
    while not t.get("arrivals_s"):
        gap = rng.expovariate(t["rate_rps"]) if t.get("rate_rps") else t["period_s"]
        tm += gap
        if tm > dur: break
        L = lens[i % len(lens)] if t.get("length_order", "cycle") == "cycle" else rng.choice(lens)
        out.append({"idx": i, "t_sched": tm, "target": L}); i += 1
    cache = {}
    for r in out:
        if r["target"] not in cache: cache[r["target"]] = pb.build(r["target"])
        text, ntok, tgt = cache[r["target"]]
        # Every request gets a unique leading clause so that the prefill's radix (prefix) cache cannot serve it: the
        # 2026-11-24 probe with identical prompts hit the cache (cached_input_len = input_len - 1) and measured no prefill
        # compute at all.  Real tenants do not share prompts.  The unique words shift the shared text by ~8 tokens.
        # RUN_NONCE makes the prompts unique per client invocation as well: on 2026-11-24 (jobs 18320542/3) the conditions
        # replayed the same trace and every condition after the first was served from the radix cache (cached_input_len
        # = input_len - 1), so only the first condition measured prefill compute.
        uid = f"Ticket {t['name']}-{r['idx']:04d} opened at {int(1000 * r['t_sched'])} ms, case {RUN_NONCE}. "
        r["text"], r["local_tokens"], r["target"] = uid + text, ntok + len(pb.tok(uid, add_special_tokens=False)["input_ids"]), tgt
    return out

def run_one(args, tenant, job, t0):
    row = {k: "" for k in FIELDS}; row.update(tag=args.tag, tenant=tenant, idx=job["idx"], t_sched=round(job["t_sched"], 4), target_tokens=job["target"], local_prompt_tokens=job["local_tokens"])
    payload = {"text": job["text"], "stream": True, "sampling_params": {"max_new_tokens": job["max_tokens"], "temperature": 0, "ignore_eos": True}}
    tok_times, server, rid, finish, text_len = [], None, "", "", 0
    ts = time.perf_counter(); row["t_send"] = round(ts - t0, 4); row["late_ms"] = round((ts - t0 - job["t_sched"]) * 1e3, 3)
    try:
        with _session().post(args.url.rstrip("/") + "/generate", json=payload, stream=True, timeout=(10, args.timeout)) as r:
            row["http_status"] = r.status_code
            if r.status_code != 200: row["error"] = r.text[:300]
            else:
                for raw in r.iter_lines(decode_unicode=False):
                    t = time.perf_counter()
                    if not raw: continue
                    line = raw.decode("utf-8", errors="replace")
                    if not line.startswith("data:"): continue
                    data = line[5:].strip()
                    if data == "[DONE]": break
                    try: obj = json.loads(data)
                    except json.JSONDecodeError: continue
                    mi = obj.get("meta_info") or {}
                    if mi:
                        server = mi; rid = mi.get("id") or rid; fr = mi.get("finish_reason")
                        if isinstance(fr, dict): finish = fr.get("type", "")
                    n_out = mi.get("completion_tokens")
                    txt = obj.get("text") or ""
                    if (n_out is not None and n_out > len(tok_times)) or len(txt) > text_len:
                        text_len = len(txt); tok_times.append(t)
    except Exception as e:
        row["error"] = f"{type(e).__name__}: {e}"[:300]
    te = time.perf_counter()
    row["e2e_ms"] = round((te - ts) * 1e3, 3); row["n_tokens"] = len(tok_times)
    if tok_times:
        row["ttft_ms"] = round((tok_times[0] - ts) * 1e3, 3)
        itl = [(b - a) * 1e3 for a, b in zip(tok_times, tok_times[1:])]
        if itl: row["itl_mean_ms"] = round(sum(itl) / len(itl), 3); row["itl_p50_ms"] = round(sorted(itl)[len(itl) // 2], 3); row["itl_max_ms"] = round(max(itl), 3)
    row["token_times_ms_json"] = json.dumps([round((x - ts) * 1e3, 3) for x in tok_times])
    row["rid"], row["finish_reason"] = rid, finish
    if server:
        row["prompt_tokens"] = server.get("prompt_tokens", ""); row["completion_tokens"] = server.get("completion_tokens", ""); row["server_json"] = json.dumps(server, separators=(",", ":"))
    return row

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True); ap.add_argument("--tokenizer", default=os.environ.get("PD_MODEL") or os.environ.get("RQ10_MODEL"))
    ap.add_argument("--tenants", required=True, help="JSON file or inline JSON: list of tenant specs")
    ap.add_argument("--tag", default="trace"); ap.add_argument("--out", required=True); ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--lead_s", type=float, default=3.0, help="seconds between start and the first scheduled arrival (t0 offset)")
    ap.add_argument("--max-tokens", type=int, default=64, help="default max_tokens per tenant")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from transformers import AutoTokenizer
    os.environ.setdefault("HF_HUB_OFFLINE", "1"); os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    tok = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    cfg = json.load(open(os.path.join(args.tokenizer, "config.json"))); max_ctx = int(cfg.get("max_position_embeddings", 32768))
    tenants = json.load(open(args.tenants)) if os.path.exists(args.tenants) else json.loads(args.tenants)
    pb = PromptBuilder(tok, "generate", max_ctx, max(t.get("max_tokens", args.max_tokens) for t in tenants), 16)
    traces = {t["name"]: build_trace(t, pb) for t in tenants}
    for t in tenants:
        for j in traces[t["name"]]: j["max_tokens"] = t.get("max_tokens", args.max_tokens)
    for n, tr in traces.items():
        print(f"[trace] {n}: {len(tr)} requests over {max((j['t_sched'] for j in tr), default=0):.1f} s; lengths {sorted(set(j['target'] for j in tr))}", file=sys.stderr)
    if args.dry_run: return
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    lock = threading.Lock(); rows = []
    fout = open(args.out, "w", newline=""); w = csv.DictWriter(fout, fieldnames=FIELDS); w.writeheader()
    ftok = open(args.out + ".tokens.csv", "w", newline=""); wt = csv.writer(ftok); wt.writerow(["tag", "tenant", "idx", "rid", "k", "t_ms"])
    def emit(row):
        with lock:
            w.writerow(row); fout.flush(); rows.append(row)
            for k, tms in enumerate(json.loads(row["token_times_ms_json"])): wt.writerow([row["tag"], row["tenant"], row["idx"], row["rid"], k, tms])
            ftok.flush()
            print(f"[{row['tenant']:>8s} #{row['idx']:3d}] sched={row['t_sched']:7.2f}s late={row['late_ms']:7.1f}ms prompt={row['prompt_tokens'] or '?':>6} ttft={row['ttft_ms'] or 'NA':>8} ms itl={row['itl_p50_ms'] or 'NA':>6} n={row['n_tokens']} {row['error'][:60]}", file=sys.stderr)
    t0 = time.perf_counter() + args.lead_s; wall0 = time.time() + args.lead_s
    def tenant_thread(t):
        cap = t.get("concurrency_cap", 64)
        with ThreadPoolExecutor(max_workers=cap) as ex:
            futs = []
            for job in traces[t["name"]]:
                while time.perf_counter() < t0 + job["t_sched"]: time.sleep(0.0005)
                futs.append(ex.submit(lambda j=job: emit(run_one(args, t["name"], j, t0))))
            for f in futs: f.result()
    ths = [threading.Thread(target=tenant_thread, args=(t,), daemon=True) for t in tenants]
    for th in ths: th.start()
    for th in ths: th.join()
    fout.close(); ftok.close()
    meta = dict(args=vars(args), tenants=tenants, n_requests={n: len(tr) for n, tr in traces.items()}, host=socket.gethostname(), t0_wall=wall0, start=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(wall0)), end=time.strftime("%Y-%m-%d %H:%M:%S"),
                v1_models=http_get(args.url.rstrip("/") + "/v1/models")[1][:500])
    json.dump(meta, open(args.out + ".meta.json", "w"), indent=2)
    ok = sum(1 for r in rows if r["http_status"] == 200); print(f"[done] {len(rows)} requests, {ok} ok -> {args.out}", file=sys.stderr)

if __name__ == "__main__":
    main()
