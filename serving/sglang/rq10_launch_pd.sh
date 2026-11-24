#!/usr/bin/env bash
# rq10_launch_pd.sh -- launch / stop a 1-prefill (GPU0) + 1-decode (GPU1) SGLang
# PD-disaggregated stack on ONE node plus the sglang-router PD load balancer.
#
#   bash rq10_launch_pd.sh start    # launch prefill, decode, LB in background; wait for health; print LB URL
#   bash rq10_launch_pd.sh stop     # kill the three processes (process groups) + port-based fallback
#   bash rq10_launch_pd.sh status   # pids alive? + /health of each endpoint
#   bash rq10_launch_pd.sh env      # print the resolved configuration and exit (no launch)
#
# Every command that is executed is echoed with a leading "+ ".
# Logs: $ROOT/logs/rq10_prefill.log, rq10_decode.log, rq10_lb.log, rq10_launch.log
#
# Environment knobs (defaults in brackets):
#   RQ10_BACKEND      [nixl]  nixl | mooncake_tcp | mooncake_p2p | mooncake | fake (rejected, see below)
#                       nixl         : NIXL/UCX; intra-node GPU->GPU via UCX cuda_ipc (CUDA P2P), no GPUDirect RDMA needed
#                       mooncake_tcp : Mooncake with MC_FORCE_TCP=1 (TCP transport, host-staged; most conservative)
#                       mooncake_p2p : Mooncake IntraNodeNvlinkTransport (cudaMemcpyBatchAsync P2P over PCIe) -- EXPERIMENTAL
#                       mooncake     : Mooncake RDMA via $RQ10_IB_DEVICE (needs GPUDirect RDMA or dmabuf) -- likely to FAIL here
#   RQ10_MODEL        [Qwen2.5-0.5B-Instruct local snapshot]   local HF snapshot directory (offline)
#   RQ10_GPU_MODE     [base_gpu_id] base_gpu_id : CUDA_VISIBLE_DEVICES=0,1 for both + --base-gpu-id N (docs layout; CUDA IPC safe)
#                                   cvd         : CUDA_VISIBLE_DEVICES=$RQ10_PREFILL_GPU / $RQ10_DECODE_GPU (one GPU per process)
#   RQ10_PREFILL_GPU  [0]   RQ10_DECODE_GPU [1]
#   RQ10_HOST         [127.0.0.1]   RQ10_PREFILL_PORT [30000]  RQ10_DECODE_PORT [30001]
#   RQ10_BOOTSTRAP_PORT [8998]      RQ10_LB_PORT [8000]
#   RQ10_LB_MODE      [router]  router : Rust sglang-router PD mode  |  mini_lb : same CLI with --mini-lb (Python MiniLoadBalancer)
#   RQ10_LB_POLICY    [round_robin]
#   RQ10_IB_DEVICE    [mlx5_0]  only used when RQ10_BACKEND=mooncake
#   RQ10_UCX_TLS      []        nixl only; e.g. "cuda_copy,cuda_ipc,tcp,sm,self" keeps UCX off the IB HCA
#   RQ10_HOST_IP      []        if set, exported as SGLANG_HOST_IP (hostname the transfer engines advertise)
#   RQ10_ENABLE_METRICS [1]   RQ10_LOG_REQUESTS [1]   RQ10_LOG_REQUESTS_LEVEL [0]   RQ10_LOG_LEVEL [info]
#   RQ10_EXTRA_ARGS / RQ10_PREFILL_EXTRA_ARGS / RQ10_DECODE_EXTRA_ARGS   extra sglang.launch_server args (word-split)
#   RQ10_WAIT_SECS    [1200]    health-wait budget per process
#   RQ10_CACHE_DIR    [$ROOT/.cache]  JIT caches (flashinfer/triton/inductor) -- keeps /home (at quota) untouched
set -euo pipefail

# --- site configuration (2026-11-24: was hardcoded to the Adroit paths; see experiments/adroit/as_run/scripts/) ---
REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}
: "${DNF_SITE:?set DNF_SITE (e.g. della) or source configs/sites/<site>.env}"
ROOT=${DNF_RESULTS_DIR:-$REPO/results/$DNF_SITE}
PY=${DNF_SGLANG_PYTHON:?set DNF_SGLANG_PYTHON (python of the SGLang venv)}
VENV=$(dirname "$(dirname "$PY")")
if [ "${1:-start}" = start ] && [ -e "$ROOT/FROZEN" ] && [ "${DNF_ALLOW_FROZEN_WRITE:-0}" != 1 ]; then
  echo "Refusing to write logs into frozen results directory $ROOT (see $ROOT/FROZEN)." >&2; exit 1
fi
LOGDIR=$ROOT/logs
PIDFILE=$LOGDIR/rq10_pids.txt
METAFILE=$LOGDIR/rq10_launch_meta.json
mkdir -p "$LOGDIR"

RQ10_BACKEND=${RQ10_BACKEND:-nixl}
RQ10_MODEL=${RQ10_MODEL:?set RQ10_MODEL to a local Hugging Face snapshot directory (config.json + *.safetensors)}
RQ10_GPU_MODE=${RQ10_GPU_MODE:-base_gpu_id}
RQ10_PREFILL_GPU=${RQ10_PREFILL_GPU:-0}
RQ10_DECODE_GPU=${RQ10_DECODE_GPU:-1}
RQ10_HOST=${RQ10_HOST:-127.0.0.1}
RQ10_PREFILL_PORT=${RQ10_PREFILL_PORT:-30000}
RQ10_DECODE_PORT=${RQ10_DECODE_PORT:-30001}
RQ10_BOOTSTRAP_PORT=${RQ10_BOOTSTRAP_PORT:-8998}
RQ10_LB_PORT=${RQ10_LB_PORT:-8000}
RQ10_LB_MODE=${RQ10_LB_MODE:-router}
RQ10_LB_POLICY=${RQ10_LB_POLICY:-round_robin}
RQ10_IB_DEVICE=${RQ10_IB_DEVICE:-mlx5_0}
RQ10_UCX_TLS=${RQ10_UCX_TLS:-}
RQ10_HOST_IP=${RQ10_HOST_IP:-}
RQ10_ENABLE_METRICS=${RQ10_ENABLE_METRICS:-1}
RQ10_LOG_REQUESTS=${RQ10_LOG_REQUESTS:-1}
RQ10_LOG_REQUESTS_LEVEL=${RQ10_LOG_REQUESTS_LEVEL:-0}
RQ10_LOG_LEVEL=${RQ10_LOG_LEVEL:-info}
RQ10_EXTRA_ARGS=${RQ10_EXTRA_ARGS:-}
RQ10_PREFILL_EXTRA_ARGS=${RQ10_PREFILL_EXTRA_ARGS:-}
RQ10_DECODE_EXTRA_ARGS=${RQ10_DECODE_EXTRA_ARGS:-}
RQ10_WAIT_SECS=${RQ10_WAIT_SECS:-1200}
RQ10_CACHE_DIR=${RQ10_CACHE_DIR:-$REPO/.cache}

log()  { echo "[rq10 $(date +%H:%M:%S)] $*" | tee -a "$LOGDIR/rq10_launch.log" >&2; }
show() { echo "+ $*" | tee -a "$LOGDIR/rq10_launch.log" >&2; }
die()  { log "ERROR: $*"; exit 1; }

# ---------------------------------------------------------------- environment
# Common env for all three processes. HF offline + all JIT/download caches on scratch.
COMMON_ENV=(
  "HF_HOME=${DNF_HF_HOME:?set DNF_HF_HOME (Hugging Face cache directory)}"
  "HF_HUB_OFFLINE=1"
  "TRANSFORMERS_OFFLINE=1"
  "HF_HUB_DISABLE_TELEMETRY=1"
  "SGLANG_CACHE_DIR=$RQ10_CACHE_DIR/sglang"          # sglang redirects triton/inductor/flashinfer caches under this (environ.py:third_party_cache_defaults)
  "FLASHINFER_WORKSPACE_BASE=$RQ10_CACHE_DIR/sglang"  # set explicitly too (flashinfer resolves it at import time)
  "TRITON_CACHE_DIR=$RQ10_CACHE_DIR/sglang/triton"
  "TORCHINDUCTOR_CACHE_DIR=$RQ10_CACHE_DIR/sglang/inductor"
  "CUDA_CACHE_PATH=$RQ10_CACHE_DIR/sglang/nv"
  "XDG_CACHE_HOME=$RQ10_CACHE_DIR/xdg"
  "TOKENIZERS_PARALLELISM=false"
)
[ -n "$RQ10_HOST_IP" ] && COMMON_ENV+=("SGLANG_HOST_IP=$RQ10_HOST_IP")

# Backend-specific env + launch_server args.
BACKEND_ENV=()
BACKEND_ARGS=()
case "$RQ10_BACKEND" in
  nixl)
    BACKEND_ARGS=(--disaggregation-transfer-backend nixl)
    BACKEND_ENV+=("SGLANG_DISAGGREGATION_NIXL_BACKEND=UCX" "UCX_LOG_LEVEL=${RQ10_UCX_LOG_LEVEL:-warn}")
    [ -n "$RQ10_UCX_TLS" ] && BACKEND_ENV+=("UCX_TLS=$RQ10_UCX_TLS")
    ;;
  mooncake_tcp)
    # sglang rewrites mooncake_tcp -> mooncake + MC_FORCE_TCP=1 (arg_groups/pd_disaggregation_hook.py:30-44)
    BACKEND_ARGS=(--disaggregation-transfer-backend mooncake_tcp)
    BACKEND_ENV+=("MC_FORCE_TCP=1" "MOONCAKE_PROTOCOL=tcp")
    ;;
  mooncake_p2p)
    # Mooncake intra-node GPU P2P transport (cudaIpc + cudaMemcpyBatchAsync); docs call it INTRA_NODE_NVLINK but it only
    # requires cudaDeviceCanAccessPeer()==1 (Mooncake intranode_nvlink_transport.cpp:enableP2PAccess). EXPERIMENTAL.
    BACKEND_ARGS=(--disaggregation-transfer-backend mooncake)
    BACKEND_ENV+=("MC_INTRANODE_NVLINK=1" "SGLANG_MOONCAKE_CUSTOM_MEM_POOL=INTRA_NODE_NVLINK")
    ;;
  mooncake)
    # Plain Mooncake RDMA loopback through the HCA. Needs GPU memory registration (nvidia_peermem or dmabuf) -> expected to fail here.
    BACKEND_ARGS=(--disaggregation-transfer-backend mooncake --disaggregation-ib-device "$RQ10_IB_DEVICE")
    BACKEND_ENV+=("MOONCAKE_PROTOCOL=rdma")
    ;;
  fake)
    die "RQ10_BACKEND=fake is rejected by sglang on the PREFILL side (arg_groups/pd_disaggregation_hook.py:146 'Prefill server does not support fake'); it only exists for decode-only synthetic benchmarks."
    ;;
  *) die "unknown RQ10_BACKEND=$RQ10_BACKEND (nixl|mooncake_tcp|mooncake_p2p|mooncake)";;
esac

# GPU placement per process.
case "$RQ10_GPU_MODE" in
  base_gpu_id)
    PREFILL_GPU_ENV=("CUDA_VISIBLE_DEVICES=$RQ10_PREFILL_GPU,$RQ10_DECODE_GPU"); PREFILL_GPU_ARGS=(--base-gpu-id 0)
    DECODE_GPU_ENV=("CUDA_VISIBLE_DEVICES=$RQ10_PREFILL_GPU,$RQ10_DECODE_GPU");  DECODE_GPU_ARGS=(--base-gpu-id 1)
    ;;
  cvd)
    PREFILL_GPU_ENV=("CUDA_VISIBLE_DEVICES=$RQ10_PREFILL_GPU"); PREFILL_GPU_ARGS=()
    DECODE_GPU_ENV=("CUDA_VISIBLE_DEVICES=$RQ10_DECODE_GPU");   DECODE_GPU_ARGS=()
    ;;
  *) die "unknown RQ10_GPU_MODE=$RQ10_GPU_MODE (base_gpu_id|cvd)";;
esac

OBS_ARGS=(--log-level "$RQ10_LOG_LEVEL")
[ "$RQ10_ENABLE_METRICS" = 1 ] && OBS_ARGS+=(--enable-metrics)
[ "$RQ10_LOG_REQUESTS" = 1 ] && OBS_ARGS+=(--log-requests --log-requests-level "$RQ10_LOG_REQUESTS_LEVEL")

# shellcheck disable=SC2206
EXTRA_ARGS=($RQ10_EXTRA_ARGS); PREFILL_EXTRA=($RQ10_PREFILL_EXTRA_ARGS); DECODE_EXTRA=($RQ10_DECODE_EXTRA_ARGS)

PREFILL_CMD=("$PY" -m sglang.launch_server
  --model-path "$RQ10_MODEL" --served-model-name rq10-qwen2.5-0.5b
  --disaggregation-mode prefill
  --host "$RQ10_HOST" --port "$RQ10_PREFILL_PORT"
  --disaggregation-bootstrap-port "$RQ10_BOOTSTRAP_PORT"
  "${BACKEND_ARGS[@]}" "${PREFILL_GPU_ARGS[@]}" "${OBS_ARGS[@]}" "${EXTRA_ARGS[@]}" "${PREFILL_EXTRA[@]}")

DECODE_CMD=("$PY" -m sglang.launch_server
  --model-path "$RQ10_MODEL" --served-model-name rq10-qwen2.5-0.5b
  --disaggregation-mode decode
  --host "$RQ10_HOST" --port "$RQ10_DECODE_PORT"
  "${BACKEND_ARGS[@]}" "${DECODE_GPU_ARGS[@]}" "${OBS_ARGS[@]}" "${EXTRA_ARGS[@]}" "${DECODE_EXTRA[@]}")

LB_CMD=("$PY" -m sglang_router.launch_router
  --pd-disaggregation
  --prefill "http://$RQ10_HOST:$RQ10_PREFILL_PORT" "$RQ10_BOOTSTRAP_PORT"
  --decode "http://$RQ10_HOST:$RQ10_DECODE_PORT"
  --host "$RQ10_HOST" --port "$RQ10_LB_PORT"
  --policy "$RQ10_LB_POLICY"
  --worker-startup-timeout-secs 600 --worker-startup-check-interval 5
  --log-level "$RQ10_LOG_LEVEL")
[ "$RQ10_LB_MODE" = mini_lb ] && LB_CMD+=(--mini-lb)

LB_URL="http://$RQ10_HOST:$RQ10_LB_PORT"

# ---------------------------------------------------------------- helpers
print_env() {
  cat <<EOF
RQ10 configuration
  backend        : $RQ10_BACKEND   (args: ${BACKEND_ARGS[*]} ; env: ${BACKEND_ENV[*]:-<none>})
  model          : $RQ10_MODEL
  gpu mode       : $RQ10_GPU_MODE  (prefill GPU $RQ10_PREFILL_GPU, decode GPU $RQ10_DECODE_GPU)
  prefill        : http://$RQ10_HOST:$RQ10_PREFILL_PORT   bootstrap port $RQ10_BOOTSTRAP_PORT
  decode         : http://$RQ10_HOST:$RQ10_DECODE_PORT
  LB ($RQ10_LB_MODE) : $LB_URL   policy=$RQ10_LB_POLICY
  caches         : $RQ10_CACHE_DIR
  common env     : ${COMMON_ENV[*]}
  prefill cmd    : ${PREFILL_GPU_ENV[*]} ${PREFILL_CMD[*]}
  decode cmd     : ${DECODE_GPU_ENV[*]} ${DECODE_CMD[*]}
  lb cmd         : ${LB_CMD[*]}
EOF
}

port_busy() { (ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null) | awk '{print $4}' | grep -Eq "[:.]$1\$"; }

run_bg() {  # run_bg <name> <logfile> <env...> -- <cmd...>
  local name=$1 logfile=$2; shift 2
  local envs=()
  while [ "$1" != "--" ]; do envs+=("$1"); shift; done; shift
  show "env ${envs[*]} $* >$logfile 2>&1 &"
  # setsid => own process group so 'stop' can kill the whole tree (scheduler/detokenizer subprocesses).
  nohup setsid env "${envs[@]}" "$@" >"$logfile" 2>&1 < /dev/null &
  local pid=$!
  echo "$name $pid" >> "$PIDFILE"
  log "$name started pid=$pid log=$logfile"
  echo "$pid"
}

wait_http() {  # wait_http <name> <pid> <url> <budget_s>
  local name=$1 pid=$2 url=$3 budget=$4 t0 now
  t0=$(date +%s)
  show "curl -sf -m 30 $url   # repeated until 200 or ${budget}s"
  while :; do
    if curl -sf -m 30 "$url" >/dev/null 2>&1; then log "$name healthy: $url"; return 0; fi
    if ! kill -0 "$pid" 2>/dev/null; then
      log "$name (pid $pid) exited before becoming healthy. Last log lines:"; tail -n 40 "$LOGDIR/rq10_${name}.log" >&2; return 1
    fi
    now=$(date +%s)
    if (( now - t0 > budget )); then log "$name health wait timed out after ${budget}s"; tail -n 40 "$LOGDIR/rq10_${name}.log" >&2; return 1; fi
    sleep 5
  done
}

write_meta() {
  "$PY" - "$METAFILE" <<EOF
import json, sys, time, importlib.metadata as m, socket
def v(p):
    try: return m.version(p)
    except Exception: return None
meta = dict(time=time.strftime("%Y-%m-%d %H:%M:%S"), host=socket.gethostname(),
  backend="$RQ10_BACKEND", gpu_mode="$RQ10_GPU_MODE", model="$RQ10_MODEL", lb_mode="$RQ10_LB_MODE", lb_url="$LB_URL",
  prefill_url="http://$RQ10_HOST:$RQ10_PREFILL_PORT", decode_url="http://$RQ10_HOST:$RQ10_DECODE_PORT", bootstrap_port=$RQ10_BOOTSTRAP_PORT,
  backend_env="${BACKEND_ENV[*]:-}", backend_args="${BACKEND_ARGS[*]}", extra_args="$RQ10_EXTRA_ARGS", prefill_extra="$RQ10_PREFILL_EXTRA_ARGS", decode_extra="$RQ10_DECODE_EXTRA_ARGS",
  versions=dict(sglang=v("sglang"), torch=v("torch"), sglang_router=v("sglang-router"), nixl=v("nixl"), nixl_cu13=v("nixl-cu13"), mooncake=v("mooncake-transfer-engine"), flashinfer=v("flashinfer-python"), transformers=v("transformers")))
json.dump(meta, open(sys.argv[1], "w"), indent=2); print(json.dumps(meta, indent=2))
EOF
}

# ---------------------------------------------------------------- subcommands
cmd_start() {
  print_env | tee -a "$LOGDIR/rq10_launch.log" >&2
  [ -x "$PY" ] || die "venv python not found: $PY"
  [ -f "$RQ10_MODEL/config.json" ] || die "model config.json not found under $RQ10_MODEL"
  ls "$RQ10_MODEL"/*.safetensors >/dev/null 2>&1 || die "no *.safetensors under $RQ10_MODEL"
  if [ -s "$PIDFILE" ]; then
    while read -r n p; do kill -0 "$p" 2>/dev/null && die "$n (pid $p) from a previous start is still alive; run '$0 stop' first"; done < "$PIDFILE"
    rm -f "$PIDFILE"
  fi
  for p in "$RQ10_PREFILL_PORT" "$RQ10_DECODE_PORT" "$RQ10_BOOTSTRAP_PORT" "$RQ10_LB_PORT"; do
    port_busy "$p" && die "port $p is already in use (ss -ltn). Choose other RQ10_*_PORT values."
  done
  mkdir -p "$RQ10_CACHE_DIR/sglang" "$RQ10_CACHE_DIR/xdg"
  show "nvidia-smi --query-gpu=index,name,memory.used --format=csv"
  nvidia-smi --query-gpu=index,name,memory.used --format=csv 2>&1 | tee -a "$LOGDIR/rq10_launch.log" >&2 || log "nvidia-smi unavailable (not fatal)"

  # Import-only check of the transfer backend package (no CUDA initialisation).
  case "$RQ10_BACKEND" in
    nixl) show "$PY -c 'from nixl._api import nixl_agent'"; "$PY" -c 'from nixl._api import nixl_agent' || die "nixl import failed";;
    *)    show "$PY -c 'import mooncake.engine'";          "$PY" -c 'import mooncake.engine'          || die "mooncake import failed";;
  esac
  write_meta >/dev/null

  local ppid dpid lpid
  ppid=$(run_bg prefill "$LOGDIR/rq10_prefill.log" "${COMMON_ENV[@]}" "${BACKEND_ENV[@]}" "${PREFILL_GPU_ENV[@]}" -- "${PREFILL_CMD[@]}")
  dpid=$(run_bg decode  "$LOGDIR/rq10_decode.log"  "${COMMON_ENV[@]}" "${BACKEND_ENV[@]}" "${DECODE_GPU_ENV[@]}"  -- "${DECODE_CMD[@]}")
  wait_http prefill "$ppid" "http://$RQ10_HOST:$RQ10_PREFILL_PORT/health" "$RQ10_WAIT_SECS" || { log "prefill failed; stopping"; cmd_stop; exit 1; }
  wait_http decode  "$dpid" "http://$RQ10_HOST:$RQ10_DECODE_PORT/health"  "$RQ10_WAIT_SECS" || { log "decode failed; stopping";  cmd_stop; exit 1; }
  show "curl -sf -m 30 http://$RQ10_HOST:$RQ10_PREFILL_PORT/health   # bootstrap server lives on port $RQ10_BOOTSTRAP_PORT"
  curl -sf -m 10 "http://$RQ10_HOST:$RQ10_BOOTSTRAP_PORT/health" >/dev/null 2>&1 && log "bootstrap server healthy on $RQ10_BOOTSTRAP_PORT" || log "note: bootstrap /health not answering yet on $RQ10_BOOTSTRAP_PORT (ok if the LB still comes up)"

  lpid=$(run_bg lb "$LOGDIR/rq10_lb.log" "${COMMON_ENV[@]}" -- "${LB_CMD[@]}")
  wait_http lb "$lpid" "$LB_URL/health" 300 || { log "LB failed; stopping"; cmd_stop; exit 1; }
  show "curl -s -m 10 $LB_URL/v1/models"
  curl -s -m 10 "$LB_URL/v1/models" | tee -a "$LOGDIR/rq10_launch.log" >&2 || true; echo >&2

  cat <<EOF | tee -a "$LOGDIR/rq10_launch.log"
RQ10 PD stack is up  (backend=$RQ10_BACKEND, gpu_mode=$RQ10_GPU_MODE)
  LB URL   : $LB_URL
  prefill  : http://$RQ10_HOST:$RQ10_PREFILL_PORT   (bootstrap $RQ10_BOOTSTRAP_PORT, GPU $RQ10_PREFILL_GPU)  metrics: http://$RQ10_HOST:$RQ10_PREFILL_PORT/metrics
  decode   : http://$RQ10_HOST:$RQ10_DECODE_PORT   (GPU $RQ10_DECODE_GPU)                       metrics: http://$RQ10_HOST:$RQ10_DECODE_PORT/metrics
  logs     : $LOGDIR/rq10_prefill.log  rq10_decode.log  rq10_lb.log   pids: $PIDFILE   meta: $METAFILE
  smoke    : $PY $REPO/serving/sglang/rq10_client.py --url $LB_URL --lengths 512 --n 2 --tag smoke_$RQ10_BACKEND
EOF
  echo "$LB_URL"
}

cmd_stop() {
  local killed=0
  if [ -s "$PIDFILE" ]; then
    while read -r n p; do
      [ -z "${p:-}" ] && continue
      if kill -0 "$p" 2>/dev/null; then show "kill -TERM -- -$p   # $n process group"; kill -TERM -- "-$p" 2>/dev/null || kill -TERM "$p" 2>/dev/null || true; killed=1; fi
    done < "$PIDFILE"
    for _ in $(seq 1 15); do
      local alive=0
      while read -r n p; do kill -0 "$p" 2>/dev/null && alive=1; done < "$PIDFILE"
      [ $alive = 0 ] && break; sleep 1
    done
    while read -r n p; do
      if kill -0 "$p" 2>/dev/null; then show "kill -KILL -- -$p   # $n"; kill -KILL -- "-$p" 2>/dev/null || kill -KILL "$p" 2>/dev/null || true; fi
    done < "$PIDFILE"
    rm -f "$PIDFILE"
  fi
  # Port-based fallback for strays (schedulers/detokenizers of these servers).
  for pat in "sglang.launch_server.*--port $RQ10_PREFILL_PORT" "sglang.launch_server.*--port $RQ10_DECODE_PORT" "sglang_router.launch_router.*--port $RQ10_LB_PORT"; do
    if pgrep -u "$USER" -f "$pat" >/dev/null 2>&1; then show "pkill -u $USER -KILL -f '$pat'"; pkill -u "$USER" -KILL -f "$pat" || true; killed=1; fi
  done
  log "stop done (killed=$killed)"
}

cmd_status() {
  if [ -s "$PIDFILE" ]; then
    while read -r n p; do if kill -0 "$p" 2>/dev/null; then echo "$n pid $p ALIVE"; else echo "$n pid $p DEAD"; fi; done < "$PIDFILE"
  else echo "no pidfile ($PIDFILE)"; fi
  for u in "http://$RQ10_HOST:$RQ10_PREFILL_PORT/health" "http://$RQ10_HOST:$RQ10_DECODE_PORT/health" "http://$RQ10_HOST:$RQ10_BOOTSTRAP_PORT/health" "$LB_URL/health"; do
    show "curl -s -o /dev/null -w '%{http_code}' -m 30 $u"
    printf '%s -> HTTP %s\n' "$u" "$(curl -s -o /dev/null -w '%{http_code}' -m 30 "$u" || echo ERR)"
  done
}

case "${1:-start}" in
  start)  cmd_start ;;
  stop)   cmd_stop ;;
  status) cmd_status ;;
  env)    print_env ;;
  *) echo "usage: $0 {start|stop|status|env}" >&2; exit 2 ;;
esac
