"""p2_common.py — loaders shared by the Phase II analyses (p2_fairness.py, p2_sequences.py): SGLang ReqTimeStats / Finish
lines, the dnf_kv_sched KV-sender log, and the per-condition join with the client trace."""
import os, re, glob, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
RX_STATS = re.compile(r"ReqTimeStats\(rid=(?P<rid>[^,]+), bootstrap_room=(?P<room>[^,]+), input_len=(?P<inlen>\d+), cached_input_len=(?P<cached>\d+), output_len=(?P<outlen>\d+), attempts=(?P<att>\d+), type=(?P<type>\w+)\): (?P<rest>.*)$")
RX_FIN = re.compile(r"Finish: obj=GenerateReqInput\(rid='(?P<rid>[^']+)'.*?bootstrap_room=(?P<room>-?\d+)")
TS = ["request_received_ts", "forward_entry_time", "prefill_finished_time", "request_finished_ts"]

def parse_stats(path):
    rows = []
    for line in open(path, errors="ignore"):
        m = RX_STATS.search(line)
        if not m: continue
        r = dict(rid=m["rid"], room=m["room"], input_len=int(m["inlen"]), cached=int(m["cached"]))
        for k, v in re.findall(r"(\w+)=([0-9.]+)(?:ms| GB/s| MB)?", m["rest"]): r[k] = float(v)
        rows.append(r)
    return pd.DataFrame(rows)

def parse_finish(path):
    rows = []
    for line in open(path, errors="ignore"):
        m = RX_FIN.search(line)
        if not m: continue
        r = dict(rid=m["rid"], room=m["room"])
        for k in TS:
            mm = re.search(rf"'{k}': ([0-9.]+)", line)
            if mm: r[k] = float(mm.group(1))
        rows.append(r)
    return pd.DataFrame(rows)

def read_kvlog(paths):
    """The sender log is 'kind,t_mono,t_wall,pid,room,<json>' with an UNQUOTED json field that contains commas: split each
    line on the first five commas only."""
    rows = []
    for f in paths:
        for line in open(f, errors="ignore"):
            parts = line.rstrip("\n").split(",", 5)
            if len(parts) < 6 or parts[0] == "kind": continue
            try: d = json.loads(parts[5]) if parts[5].startswith("{") else {}
            except Exception: d = {}
            rows.append(dict(kind=parts[0], t_mono=float(parts[1]), t_wall=float(parts[2]), pid=parts[3], room=parts[4], d=d))
    return pd.DataFrame(rows) if rows else None

def parse_kvlog(cond, D):
    """Per room: the MAIN KV transfers (>= 8 MB; SGLang also sends an early ~1.4 MB cached-prefix chunk at bootstrap and a small
    aux buffer after the KV, which must not define the KV stage), with queue wait (start - matching enqueue, paired by order),
    total on-wire duration, achieved rate, sub-batch count, policy; from the prefill node's kvlog slice of the condition."""
    k = read_kvlog(glob.glob(f"{D}/{cond}_*.kvlog.csv"))
    if k is None: return None
    k = k[k["kind"].isin(["enq", "start", "sub", "end", "xfer", "meta"])].copy()
    rooms = {}
    for _, r in k.iterrows():
        room = str(r["room"]); d = r["d"]; e = rooms.setdefault(room, dict(enq=[], xfers=[], cur=None, meta={}))
        if r["kind"] == "enq": e["enq"].append(r["t_mono"])
        elif r["kind"] == "meta": e["meta"] = d
        elif r["kind"] == "xfer": e["xfers"].append(dict(t0=d.get("t_submit"), t1=d.get("t_done"), bytes=d.get("bytes", 0), nsub=1, busy=d.get("ms", 0) / 1e3, policy="default", rate_set=0.0, t0_wall=r["t_wall"] - d.get("ms", 0) / 1e3, t1_wall=r["t_wall"]))
        elif r["kind"] == "start": e["cur"] = dict(t0=r["t_mono"], t1=None, bytes=0, nsub=0, busy=0.0, policy=d.get("policy", ""), rate_set=d.get("rate_gbps", 0.0), wait_ms=d.get("wait_ms", np.nan), t0_wall=r["t_wall"], t1_wall=None)
        elif r["kind"] == "sub" and e["cur"] is not None:
            e["cur"]["bytes"] += d.get("bytes", 0); e["cur"]["nsub"] += 1; e["cur"]["busy"] += max(0.0, (d.get("t_done") or 0) - (d.get("t_submit") or 0))
        elif r["kind"] == "end" and e["cur"] is not None:
            e["cur"]["t1"] = r["t_mono"]; e["cur"]["t1_wall"] = r["t_wall"]; e["cur"]["bytes"] = d.get("total", e["cur"]["bytes"]); e["xfers"].append(e["cur"]); e["cur"] = None
    out = []
    for room, e in rooms.items():
        xs = [x for x in e["xfers"] if x["t1"] is not None]
        if not xs: continue
        # pair enqueues with transfers by order (one enqueue per transfer chunk; aux sends have no enqueue, so pair from the front)
        for i, x in enumerate(xs): x["t_enq"] = e["enq"][i] if i < len(e["enq"]) else np.nan
        main = [x for x in xs if x["bytes"] >= 8e6] or [max(xs, key=lambda x: x["bytes"])]
        tot_b = sum(x["bytes"] for x in main); dur = sum(x["t1"] - x["t0"] for x in main); busy = sum(x["busy"] for x in main)
        big = max(main, key=lambda x: x["bytes"])
        out.append(dict(room=room, kv_bytes=tot_b, kv_nmain=len(main), kv_nsub=sum(x["nsub"] for x in main), kv_total_ms=dur * 1e3, kv_rate_gbps=tot_b / dur / 1e9 if dur > 0 else np.nan,
                        kv_busy_frac=busy / dur if dur > 0 else np.nan, kv_sub_rate_gbps=tot_b / busy / 1e9 if busy > 0 else np.nan,
                        # enqueue -> first sub-batch of the main chunk.  NOTE: under overlap scheduling SGLang enqueues a chunk when its forward is
                        # LAUNCHED and the worker blocks on the CUDA event until the forward ends, so for the first chunk this is forward time, not
                        # queueing; the analyses use kv_wait_est_ms = kv_stage - kv_total (exposed KV stage minus on-wire time) instead.
                        kv_enq_to_start_ms=max((x["t0"] - x["t_enq"]) * 1e3 for x in main if not np.isnan(x["t_enq"])) if any(not np.isnan(x["t_enq"]) for x in main) else np.nan,
                        kv_big_bytes=big["bytes"], kv_big_ms=(big["t1"] - big["t0"]) * 1e3, kv_big_rate_gbps=big["bytes"] / (big["t1"] - big["t0"]) / 1e9 if big["t1"] > big["t0"] else np.nan,
                        kv_t_start=main[0]["t0"], kv_t_end=main[-1]["t1"], kv_policy=big.get("policy", ""), kv_rate_set=big.get("rate_set", 0.0), kv_early_bytes=sum(x["bytes"] for x in xs if x not in main),
                        # Phase III: wall-clock start/end of the first/last main transfer and the per-main-transfer list (wall times, bytes) for the dependency models
                        kv_t_start_wall=main[0].get("t0_wall", np.nan), kv_t_end_wall=main[-1].get("t1_wall", np.nan),
                        kv_main_json=json.dumps([dict(t0=round(x.get("t0_wall") or 0, 6), t1=round(x.get("t1_wall") or 0, 6), b=int(x["bytes"])) for x in main])))
    return pd.DataFrame(out).set_index("room") if out else None

def load_condition(cond, D, WIRE=None):
    WIRE = WIRE or {}
    c = f"{D}/{cond}.csv"
    if not os.path.exists(c): return None
    df = pd.read_csv(c)
    if "http_status" not in df.columns or cond.startswith("warm") or cond.startswith("bg_"): return None
    df = df[df["http_status"] == 200].copy(); df["cond"] = cond
    df["tokens"] = df["token_times_ms_json"].apply(lambda s: json.loads(s) if isinstance(s, str) else [])
    BUCKETS = [512, 1024, 2048, 4096, 8192, 16384, 32768]   # Phase III adds 16 k / 32 k prompts: nearest nominal length (prompts carry a ~8-token unique prefix)
    df["bucket"] = df["prompt_tokens"].map(lambda p: min(BUCKETS, key=lambda b: abs(b - p)))
    dl, pl = f"{D}/{cond}_decode.log", f"{D}/{cond}_prefill.log"
    if os.path.exists(dl):
        Sd = parse_stats(dl)
        if len(Sd):
            Sd = Sd.drop_duplicates("rid", keep="last").set_index("rid")
            df["room"] = df["rid"].map(Sd["room"]); df["d_cached"] = df["rid"].map(Sd["cached"])
            for col in ("transfer_duration", "queue_duration", "forward_duration", "alloc_wait_duration"):
                if col in Sd: df["d_" + col] = df["rid"].map(Sd[col])
        Fd = parse_finish(dl)
        if len(Fd):
            Fd = Fd.drop_duplicates("rid", keep="last").set_index("rid")
            for k in ("request_received_ts", "forward_entry_time", "request_finished_ts"): df["d_" + k] = df["rid"].map(Fd[k])
    if os.path.exists(pl) and "room" in df:
        Sp = parse_stats(pl)
        if len(Sp):
            Sp = Sp.drop_duplicates("room", keep="last").set_index("room")
            df["p_rid"] = df["room"].map(Sp["rid"]); df["p_cached"] = df["room"].map(Sp["cached"])
            df["prefix_cached"] = (df["p_cached"] + 1 >= df["prompt_tokens"]).astype(float)
            for col in ("queue_duration", "forward_duration", "bootstrap_duration"):
                if col in Sp: df["p_" + col] = df["room"].map(Sp[col])
        Fp = parse_finish(pl)
        if len(Fp):
            Fp = Fp.drop_duplicates("room", keep="last").set_index("room")
            for k in TS: df["p_" + k] = df["room"].map(Fp[k])
            df["wait_sched_ms"] = (df["p_forward_entry_time"] - df["p_request_received_ts"]) * 1e3
            df["forward_ms"] = (df["p_prefill_finished_time"] - df["p_forward_entry_time"]) * 1e3
            if "d_forward_entry_time" in df: df["kv_stage_ms"] = (df["d_forward_entry_time"] - df["p_prefill_finished_time"]) * 1e3
            df["kv_stage_sender_ms"] = (df["p_request_finished_ts"] - df["p_prefill_finished_time"]) * 1e3
    K = parse_kvlog(cond, D)
    if K is not None and "room" in df:
        df["room_s"] = df["room"].astype(str)
        for col in K.columns:
            if col.startswith("kv_"): df[col] = df["room_s"].map(K[col])
        if "kv_stage_ms" in df: df["kv_wait_est_ms"] = (df["kv_stage_ms"] - df["kv_total_ms"]).clip(lower=0)
    ctl = f"{D}/ctl_{cond}.json"
    df["ctl"] = json.dumps(json.load(open(ctl)), separators=(",", ":")) if os.path.exists(ctl) else ""
    return df

