#!/usr/bin/env python
"""rq10_client.py -- streaming latency probe for the RQ10 PD-disaggregated SGLang stack (CPU only).

For each prompt length L (default 512,2048,4096,8192,16384,30000 tokens; capped at
max_position_embeddings - max_tokens - margin) send N streaming requests with max_tokens=32 and record,
per request: prompt_tokens (server usage), send time, first-content-chunk time (TTFT), every later chunk
time (ITLs), end time, HTTP status and the server-side fields of the final chunk (OpenAI `usage` chunk
with stream_options.include_usage, or /generate `meta_info` incl. e2e_latency).

Prompts are deterministic synthetic text: a fixed sentence repeated, trimmed with the local tokenizer so
that the *templated* prompt tokenizes to ~L tokens (chat API) or the raw text does (generate API).

Examples
  python rq10_client.py --url http://127.0.0.1:8000 --tag smoke --lengths 512 --n 2
  python rq10_client.py --url http://127.0.0.1:8000 --tag nixl_seq --n 8
  python rq10_client.py --url http://127.0.0.1:8000 --tag nixl_c4 --concurrency 4 --order interleaved
  python rq10_client.py --api generate --tag nixl_gen        # native /generate: meta_info.e2e_latency per request
"""
import os
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")  # belt and braces: this client must never touch a GPU
import argparse, csv, json, socket, statistics, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

# site configuration (2026-11-24: was hardcoded to the Adroit paths; see experiments/adroit/as_run/scripts/)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.environ.get("DNF_RESULTS_DIR") or os.path.join(REPO, "results", os.environ.get("DNF_SITE", "UNSET_SITE"))
DEFAULT_SNAPSHOT = os.environ.get("RQ10_MODEL")   # local HF snapshot dir (tokenizer + config.json)
SENTENCE = ("The quick brown fox jumps over the lazy dog while the patient grey owl watches quietly "
            "from the old oak tree at the edge of the sleepy village. ")

CSV_FIELDS = ["tag", "backend", "api", "phase", "job_idx", "rep", "target_tokens", "local_prompt_tokens",
              "prompt_tokens", "completion_tokens", "n_content_chunks", "concurrency",
              "t_send_wall", "first_byte_ms", "ttft_ms", "e2e_ms",
              "itl_mean_ms", "itl_p50_ms", "itl_max_ms", "itl_ms_json",
              "http_status", "finish_reason", "request_id", "server_e2e_latency_s", "server_json", "error"]


# ----------------------------------------------------------------------------- prompt construction
class PromptBuilder:
    def __init__(self, tok, api, max_ctx, max_tokens, margin):
        self.tok, self.api = tok, api
        self.cap = max_ctx - max_tokens - margin
        self.base_ids = tok(SENTENCE * 64, add_special_tokens=False)["input_ids"]
        self.overhead = self._count("x") - 1 if api == "chat" else 0  # chat-template tokens (incl. Qwen default system prompt)

    def _templated(self, text):
        if self.api == "chat":
            return self.tok.apply_chat_template([{"role": "user", "content": text}],
                                                add_generation_prompt=True, tokenize=False)
        return text

    def _count(self, text):
        return len(self.tok(self._templated(text), add_special_tokens=False)["input_ids"])

    def _text_with_tokens(self, k):
        reps = k // len(self.base_ids) + 1
        return self.tok.decode((self.base_ids * reps)[:k], skip_special_tokens=True)

    def build(self, target):
        """Return (text, local_prompt_tokens, capped_target)."""
        target = min(int(target), self.cap)
        body = max(1, target - self.overhead)
        text = self._text_with_tokens(body)
        n = self._count(text)
        for _ in range(4):  # detokenize/retokenize is not an exact round trip; nudge
            if abs(n - target) <= 2:
                break
            body = max(1, body + (target - n))
            text = self._text_with_tokens(body)
            n = self._count(text)
        return text, n, target


# ----------------------------------------------------------------------------- one request
_tls = threading.local()


def _session():
    s = getattr(_tls, "s", None)
    if s is None:
        s = _tls.s = requests.Session()
    return s


def run_one(args, model, job):
    """job: dict(job_idx, rep, phase, target, text, local_tokens). Returns a CSV row dict."""
    row = {k: "" for k in CSV_FIELDS}
    row.update(tag=args.tag, backend=args.backend, api=args.api, phase=job["phase"], job_idx=job["job_idx"],
               rep=job["rep"], target_tokens=job["target"], local_prompt_tokens=job["local_tokens"],
               concurrency=args.concurrency)
    base = args.url.rstrip("/")
    if args.api == "chat":
        url = base + "/v1/chat/completions"
        payload = {"model": model, "messages": [{"role": "user", "content": job["text"]}],
                   "max_tokens": args.max_tokens, "temperature": 0, "stream": True,
                   "stream_options": {"include_usage": True}, "ignore_eos": True}
    else:
        url = base + "/generate"
        payload = {"text": job["text"], "stream": True,
                   "sampling_params": {"max_new_tokens": args.max_tokens, "temperature": 0, "ignore_eos": True}}

    chunk_times, first_byte, first_content, server, finish, rid = [], None, None, None, "", ""
    text_len = 0
    row["t_send_wall"] = f"{time.time():.6f}"
    t0 = time.perf_counter()
    try:
        with _session().post(url, json=payload, stream=True, timeout=(10, args.timeout)) as r:
            row["http_status"] = r.status_code
            if r.status_code != 200:
                row["error"] = r.text[:500]
            else:
                for raw in r.iter_lines(decode_unicode=False):
                    t = time.perf_counter()
                    if not raw:
                        continue
                    if first_byte is None:
                        first_byte = t
                    line = raw.decode("utf-8", errors="replace")
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        obj = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if args.api == "chat":
                        rid = obj.get("id") or rid
                        if obj.get("usage"):
                            server = obj["usage"]
                        for ch in obj.get("choices") or []:
                            delta = ch.get("delta") or {}
                            content = delta.get("content") or delta.get("reasoning_content")
                            if content:
                                chunk_times.append(t)
                                if first_content is None:
                                    first_content = t
                            if ch.get("finish_reason"):
                                finish = ch["finish_reason"]
                    else:  # native /generate: cumulative text + meta_info per chunk
                        mi = obj.get("meta_info") or {}
                        if mi:
                            server = mi
                            rid = mi.get("id") or rid
                            fr = mi.get("finish_reason")
                            if isinstance(fr, dict):
                                finish = fr.get("type", "")
                        txt = obj.get("text") or ""
                        if len(txt) > text_len or obj.get("output_ids"):
                            text_len = len(txt)
                            chunk_times.append(t)
                            if first_content is None:
                                first_content = t
    except Exception as e:  # network / timeout
        row["error"] = f"{type(e).__name__}: {e}"[:500]
    t_end = time.perf_counter()

    row["first_byte_ms"] = f"{(first_byte - t0) * 1e3:.3f}" if first_byte else ""
    row["ttft_ms"] = f"{(first_content - t0) * 1e3:.3f}" if first_content else ""
    row["e2e_ms"] = f"{(t_end - t0) * 1e3:.3f}"
    row["n_content_chunks"] = len(chunk_times)
    itls = [(b - a) * 1e3 for a, b in zip(chunk_times, chunk_times[1:])]
    if itls:
        row["itl_mean_ms"] = f"{statistics.fmean(itls):.3f}"
        row["itl_p50_ms"] = f"{statistics.median(itls):.3f}"
        row["itl_max_ms"] = f"{max(itls):.3f}"
    row["itl_ms_json"] = json.dumps([round(x, 3) for x in itls])
    row["finish_reason"], row["request_id"] = finish, rid
    if server:
        row["prompt_tokens"] = server.get("prompt_tokens", "")
        row["completion_tokens"] = server.get("completion_tokens", "")
        row["server_e2e_latency_s"] = server.get("e2e_latency", "")
        row["server_json"] = json.dumps(server, separators=(",", ":"))
    return row


# ----------------------------------------------------------------------------- helpers
def http_get(url, timeout=20):
    try:
        r = requests.get(url, timeout=timeout)
        return r.status_code, r.text
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def resolve_model(args):
    if args.model:
        return args.model
    code, txt = http_get(args.url.rstrip("/") + "/v1/models")
    if code == 200:
        try:
            data = json.loads(txt).get("data") or []
            if data:
                return data[0]["id"]
        except Exception:
            pass
    return "rq10-qwen2.5-0.5b"  # --served-model-name used by rq10_launch_pd.sh


def scrape_metrics(args, suffix):
    if args.no_metrics:
        return
    for u in [x.strip() for x in args.metrics_urls.split(",") if x.strip()]:
        code, txt = http_get(u.rstrip("/") + "/metrics", timeout=20)
        port = u.rstrip("/").rsplit(":", 1)[-1]
        path = f"{args.out}.metrics_{suffix}_{port}.txt"
        with open(path, "w") as f:
            f.write(txt if code == 200 else f"# GET {u}/metrics failed: HTTP {code} {txt[:200]}\n")
        print(f"[metrics] {u}/metrics -> {path} (HTTP {code})", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8000", help="PD load-balancer base URL")
    ap.add_argument("--api", choices=["chat", "generate"], default="chat",
                    help="chat = /v1/chat/completions (usage chunk); generate = native /generate (meta_info.e2e_latency)")
    ap.add_argument("--model", default=None, help="served model name; default: first id from /v1/models")
    ap.add_argument("--tokenizer", default=DEFAULT_SNAPSHOT, help="local HF snapshot dir (tokenizer + config.json)")
    ap.add_argument("--lengths", default="512,2048,4096,8192,16384,30000", help="comma-separated target prompt tokens")
    ap.add_argument("--n", type=int, default=8, help="measured requests per length")
    ap.add_argument("--warmup", type=int, default=1, help="warm-up requests per length (phase=warmup, still recorded)")
    ap.add_argument("--max-tokens", type=int, default=32)
    ap.add_argument("--margin", type=int, default=16, help="tokens kept free below max_position_embeddings")
    ap.add_argument("--concurrency", type=int, default=1, help="1 = strictly sequential")
    ap.add_argument("--order", choices=["by_length", "interleaved"], default="by_length",
                    help="by_length: all N of one length, then next; interleaved: rep-major (spreads drift over lengths)")
    ap.add_argument("--timeout", type=float, default=600, help="per-request read timeout (s)")
    ap.add_argument("--tag", default="rq10")
    ap.add_argument("--backend", default=os.environ.get("RQ10_BACKEND", ""), help="recorded in CSV only")
    ap.add_argument("--out", default=None, help=f"CSV path (default {ROOT}/raw_results/rq10/rq10_<tag>_<ts>.csv)")
    ap.add_argument("--metrics-urls", default="http://127.0.0.1:30000,http://127.0.0.1:30001",
                    help="prefill,decode base URLs whose /metrics are saved before and after the run")
    ap.add_argument("--no-metrics", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="build and report the prompts, send nothing (no server needed)")
    args = ap.parse_args()
    if not args.tokenizer:
        ap.error("no tokenizer/model directory: pass --tokenizer or set RQ10_MODEL to a local HF snapshot")

    ts = time.strftime("%Y%m%d_%H%M%S")
    if args.out is None:
        os.makedirs(f"{ROOT}/raw_results/rq10", exist_ok=True)
        args.out = f"{ROOT}/raw_results/rq10/rq10_{args.tag}_{ts}.csv"
    else:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)

    from transformers import AutoTokenizer  # CPU only; HF offline
    os.environ.setdefault("HF_HUB_OFFLINE", "1"); os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    tok = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    with open(os.path.join(args.tokenizer, "config.json")) as f:
        cfg = json.load(f)
    max_ctx = int(cfg.get("max_position_embeddings", 32768))

    model = "dry-run" if args.dry_run else resolve_model(args)
    pb = PromptBuilder(tok, args.api, max_ctx, args.max_tokens, args.margin)
    lengths = [int(x) for x in args.lengths.split(",") if x.strip()]
    prompts = {}
    for L in lengths:
        text, n, target = pb.build(L)
        prompts[L] = (text, n, target)
        note = "" if target == L else f"  (capped from {L}: max_position_embeddings={max_ctx})"
        print(f"[prompt] target={target:6d} local_prompt_tokens={n:6d} chars={len(text)}{note}", file=sys.stderr)
    print(f"[info] model={model} api={args.api} chat_template_overhead={pb.overhead} tokens; out={args.out}", file=sys.stderr)
    if args.dry_run:
        print("[dry-run] prompts built; exiting without sending requests", file=sys.stderr)
        return

    # job list
    jobs, idx = [], 0
    def add(L, phase, rep):
        nonlocal idx
        text, n, target = prompts[L]
        jobs.append(dict(job_idx=idx, rep=rep, phase=phase, target=target, text=text, local_tokens=n)); idx += 1
    if args.order == "by_length":
        for L in lengths:
            for w in range(args.warmup): add(L, "warmup", -1 - w)
            for r in range(args.n): add(L, "measure", r)
    else:
        for L in lengths:
            for w in range(args.warmup): add(L, "warmup", -1 - w)
        for r in range(args.n):
            for L in lengths: add(L, "measure", r)

    scrape_metrics(args, "before")
    meta = dict(args=vars(args), model=model, max_position_embeddings=max_ctx, chat_template_overhead=pb.overhead,
                prompts={str(L): dict(target=prompts[L][2], local_prompt_tokens=prompts[L][1]) for L in lengths},
                n_jobs=len(jobs), host=socket.gethostname(), start_wall=time.time(), start=time.strftime("%Y-%m-%d %H:%M:%S"))
    try:
        import importlib.metadata as m
        meta["versions"] = {p: m.version(p) for p in ("sglang", "sglang-router", "nixl-cu13", "mooncake-transfer-engine", "transformers", "requests") if _has(m, p)}
    except Exception:
        pass
    code, txt = http_get(args.url.rstrip("/") + "/v1/models")
    meta["v1_models"] = txt[:2000] if code == 200 else f"HTTP {code}"

    t_run0 = time.time()
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS); w.writeheader(); f.flush()
        done = 0
        def emit(row):
            nonlocal done
            w.writerow(row); f.flush(); done += 1
            print(f"[{done:4d}/{len(jobs)}] {row['phase']:7s} target={row['target_tokens']:>6} prompt={row['prompt_tokens'] or '?':>6} "
                  f"ttft={row['ttft_ms'] or 'NA':>9} ms  e2e={row['e2e_ms']:>9} ms  itl_mean={row['itl_mean_ms'] or 'NA':>7} ms "
                  f"chunks={row['n_content_chunks']} status={row['http_status']} {('ERR ' + row['error'][:80]) if row['error'] else ''}",
                  file=sys.stderr)
        if args.concurrency <= 1:
            for job in jobs:
                emit(run_one(args, model, job))
        else:
            # warm-ups first and sequentially, then the measured jobs with the requested concurrency
            for job in [j for j in jobs if j["phase"] == "warmup"]:
                emit(run_one(args, model, job))
            measured = [j for j in jobs if j["phase"] == "measure"]
            with ThreadPoolExecutor(max_workers=args.concurrency) as ex:
                futs = [ex.submit(run_one, args, model, j) for j in measured]
                for fut in as_completed(futs):
                    emit(fut.result())
    meta["end"] = time.strftime("%Y-%m-%d %H:%M:%S"); meta["elapsed_s"] = round(time.time() - t_run0, 3)
    scrape_metrics(args, "after")
    with open(args.out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    print(f"[done] {len(jobs)} requests -> {args.out}  (+ .meta.json, .metrics_*.txt)", file=sys.stderr)


def _has(m, p):
    try:
        m.version(p); return True
    except Exception:
        return False


if __name__ == "__main__":
    main()
