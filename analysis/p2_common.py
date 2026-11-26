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
    """per room: enqueue, start, end, bytes, sub-batch count/rates, policy; from the prefill node's kvlog"""
    k = read_kvlog(glob.glob(f"{D}/{cond}_*.kvlog.csv"))
    if k is None: return None
    k = k[k["kind"].isin(["enq", "deq", "start", "sub", "end", "xfer", "meta"])].copy()
    rows = {}
    for _, r in k.iterrows():
        room = str(r["room"]); d = r["d"]; e = rows.setdefault(room, dict(room=room, kv_bytes=0.0, kv_nsub=0, kv_subs=[], kv_wait_ms=np.nan, kv_xfer_ms=np.nan, kv_policy="", kv_rate_set=np.nan))
        if r["kind"] == "enq": e.setdefault("t_enq", r["t_mono"]); e["t_enq_wall"] = r["t_wall"]
        elif r["kind"] == "deq": e.setdefault("t_deq", r["t_mono"])
        elif r["kind"] == "meta": e.update(rid_p=d.get("rid"), prompt_len=d.get("prompt_len"))
        elif r["kind"] == "xfer":
            e["kv_bytes"] += d.get("bytes", 0); e["kv_nsub"] += 1; e.setdefault("t_start", d.get("t_submit")); e["t_end"] = d.get("t_done"); e["kv_policy"] = "default"
        elif r["kind"] == "start":
            e.setdefault("t_start", r["t_mono"]); e["kv_policy"] = d.get("policy", ""); e["kv_rate_set"] = d.get("rate_gbps", np.nan); e["kv_wait_ms"] = d.get("wait_ms", np.nan)
        elif r["kind"] == "sub":
            e["kv_bytes"] += d.get("bytes", 0); e["kv_nsub"] += 1; e["kv_subs"].append((d.get("t_submit"), d.get("t_done"), d.get("bytes"))); e["t_end"] = d.get("t_done")
        elif r["kind"] == "end":
            e["t_end"] = r["t_mono"]; e["kv_xfer_ms"] = d.get("ms", np.nan)
    out = []
    for room, e in rows.items():
        if e["kv_bytes"] <= 0 or "t_start" not in e: continue
        dur = (e.get("t_end", e["t_start"]) - e["t_start"])
        e["kv_total_ms"] = dur * 1e3; e["kv_rate_gbps"] = e["kv_bytes"] / dur / 1e9 if dur > 0 else np.nan
        e["kv_queue_wait_ms"] = (e["t_start"] - e["t_enq"]) * 1e3 if "t_enq" in e else np.nan
        # on-wire fraction: time the sub-batches were actually in flight / total
        if e["kv_subs"]:
            busy = sum((b - a) for a, b, _ in e["kv_subs"] if a and b); e["kv_busy_frac"] = busy / dur if dur > 0 else np.nan
            e["kv_sub_rate_gbps"] = e["kv_bytes"] / busy / 1e9 if busy > 0 else np.nan
        e.pop("kv_subs", None); out.append(e)
    return pd.DataFrame(out).set_index("room") if out else None

def load_condition(cond, D, WIRE=None):
    WIRE = WIRE or {}
    c = f"{D}/{cond}.csv"
    if not os.path.exists(c): return None
    df = pd.read_csv(c)
    if "http_status" not in df.columns or cond.startswith("warm") or cond.startswith("bg_"): return None
    df = df[df["http_status"] == 200].copy(); df["cond"] = cond
    df["tokens"] = df["token_times_ms_json"].apply(lambda s: json.loads(s) if isinstance(s, str) else [])
    df["bucket"] = df["prompt_tokens"].map(lambda p: 512 if p < 1000 else (2048 if p < 5000 else (8192 if p < 12000 else 16384)))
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
    ctl = f"{D}/ctl_{cond}.json"
    df["ctl"] = json.dumps(json.load(open(ctl)), separators=(",", ":")) if os.path.exists(ctl) else ""
    return df

