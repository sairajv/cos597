#!/usr/bin/env bash
# pd_launch_xnode.sh -- launch / stop an SGLang prefill/decode stack on TWO NODES of a Slurm allocation:
#   prefill server on node $PD_PREFILL_NODE (GPU $PD_PREFILL_GPU), decode server on node $PD_DECODE_NODE (GPU $PD_DECODE_GPU),
#   sglang-router on the node this script runs on.  Each server is started as one `srun --overlap` step, so it is a
#   proper Slurm step on its node and dies with the job.  Derived from rq10_launch_pd.sh (single node, Adroit).
#
#   bash pd_launch_xnode.sh start | stop | status | env
#
# Knobs (defaults in brackets):
#   PD_BACKEND        [mooncake]  mooncake (RDMA via $PD_IB_DEVICE) | mooncake_tcp (host-staged TCP) | nixl (UCX; transport chosen by UCX)
#   PD_MODEL          [$RQ10_MODEL]        local HF snapshot (offline)
#   PD_PREFILL_NODE / PD_DECODE_NODE      hostnames (REQUIRED)         PD_PREFILL_GPU [0]  PD_DECODE_GPU [0]  (local CUDA index on that node)
#   PD_IB_DEVICE      [$DNF_IB_HCA]        RDMA device for mooncake and (as UCX_NET_DEVICES=<dev>:1) for nixl
#   PD_HOST_IFACE     [ib0]                interface whose IPv4 address each server advertises (SGLANG_HOST_IP) and binds
#   PD_PREFILL_PORT [30000]  PD_DECODE_PORT [30001]  PD_BOOTSTRAP_PORT [8998]  PD_LB_PORT [8000]  PD_LB_POLICY [round_robin]
#   PD_EXTRA_ARGS / PD_PREFILL_EXTRA_ARGS / PD_DECODE_EXTRA_ARGS   extra sglang.launch_server arguments
#   PD_TIME_STATS     [1]  add --enable-request-time-stats-logging (per-request bootstrap/queue/forward/transfer durations in the server logs)
#   PD_UCX_TLS        []   nixl only: UCX_TLS override      PD_UCX_PROTO_INFO [0]: set 1 to log UCX protocol selection (transport check)
#   PD_WAIT_SECS      [1500]   PD_TAG [pd]  (log file prefix)
set -euo pipefail
REPO=${DNF_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}
: "${DNF_SITE:?set DNF_SITE or source configs/sites/<site>.env}"
ROOT=${DNF_RESULTS_DIR:-$REPO/results/$DNF_SITE}
PY=${DNF_SGLANG_PYTHON:?set DNF_SGLANG_PYTHON}
[ -e "$ROOT/FROZEN" ] && [ "${DNF_ALLOW_FROZEN_WRITE:-0}" != 1 ] && { echo "refusing to write into frozen $ROOT" >&2; exit 1; }
LOGDIR=$ROOT/logs; mkdir -p "$LOGDIR"
PD_TAG=${PD_TAG:-pd}; PIDFILE=$LOGDIR/${PD_TAG}_pids.txt; METAFILE=$LOGDIR/${PD_TAG}_launch_meta.json
PD_BACKEND=${PD_BACKEND:-mooncake}
PD_MODEL=${PD_MODEL:-${RQ10_MODEL:?set PD_MODEL or RQ10_MODEL}}
PD_PREFILL_NODE=${PD_PREFILL_NODE:?}; PD_DECODE_NODE=${PD_DECODE_NODE:?}
PD_PREFILL_GPU=${PD_PREFILL_GPU:-0}; PD_DECODE_GPU=${PD_DECODE_GPU:-0}
PD_IB_DEVICE=${PD_IB_DEVICE:-${DNF_IB_HCA:-mlx5_0}}
PD_HOST_IFACE=${PD_HOST_IFACE:-ib0}
PD_PREFILL_PORT=${PD_PREFILL_PORT:-30000}; PD_DECODE_PORT=${PD_DECODE_PORT:-30001}; PD_BOOTSTRAP_PORT=${PD_BOOTSTRAP_PORT:-8998}; PD_LB_PORT=${PD_LB_PORT:-8000}
PD_LB_POLICY=${PD_LB_POLICY:-round_robin}
PD_EXTRA_ARGS=${PD_EXTRA_ARGS:-}; PD_PREFILL_EXTRA_ARGS=${PD_PREFILL_EXTRA_ARGS:-}; PD_DECODE_EXTRA_ARGS=${PD_DECODE_EXTRA_ARGS:-}
PD_TIME_STATS=${PD_TIME_STATS:-1}; PD_UCX_TLS=${PD_UCX_TLS:-}; PD_UCX_PROTO_INFO=${PD_UCX_PROTO_INFO:-0}
PD_WAIT_SECS=${PD_WAIT_SECS:-1500}
CACHE=${RQ10_CACHE_DIR:-$REPO/.cache}
log()  { echo "[$PD_TAG $(date +%H:%M:%S)] $*" | tee -a "$LOGDIR/${PD_TAG}_launch.log" >&2; }
show() { echo "+ $*" | tee -a "$LOGDIR/${PD_TAG}_launch.log" >&2; }
die()  { log "ERROR: $*"; exit 1; }
node_ip() { srun --overlap -N1 -n1 -w "$1" bash -c "ip -4 -o addr show $PD_HOST_IFACE 2>/dev/null | awk '{print \$4}' | cut -d/ -f1 | head -1"; }
PIP=$(node_ip "$PD_PREFILL_NODE"); DIP=$(node_ip "$PD_DECODE_NODE")
[ -n "$PIP" ] && [ -n "$DIP" ] || die "could not resolve $PD_HOST_IFACE addresses: prefill='$PIP' decode='$DIP'"
LB_URL="http://$(hostname -s):$PD_LB_PORT"

COMMON_ENV=("HF_HOME=${DNF_HF_HOME:?}" "HF_HUB_OFFLINE=1" "TRANSFORMERS_OFFLINE=1" "HF_HUB_DISABLE_TELEMETRY=1"
  "SGLANG_CACHE_DIR=$CACHE/sglang" "FLASHINFER_WORKSPACE_BASE=$CACHE/sglang" "TRITON_CACHE_DIR=$CACHE/sglang/triton"
  "TORCHINDUCTOR_CACHE_DIR=$CACHE/sglang/inductor" "CUDA_CACHE_PATH=$CACHE/sglang/nv" "XDG_CACHE_HOME=$CACHE/xdg" "TOKENIZERS_PARALLELISM=false"
  "PATH=$(dirname "$PY"):$PATH")
BACKEND_ENV=(); BACKEND_ARGS=()
case "$PD_BACKEND" in
  mooncake)     BACKEND_ARGS=(--disaggregation-transfer-backend mooncake --disaggregation-ib-device "$PD_IB_DEVICE"); BACKEND_ENV+=("MOONCAKE_PROTOCOL=rdma");;
  mooncake_tcp) BACKEND_ARGS=(--disaggregation-transfer-backend mooncake_tcp); BACKEND_ENV+=("MC_FORCE_TCP=1" "MOONCAKE_PROTOCOL=tcp");;
  nixl)         BACKEND_ARGS=(--disaggregation-transfer-backend nixl); BACKEND_ENV+=("SGLANG_DISAGGREGATION_NIXL_BACKEND=UCX" "UCX_LOG_LEVEL=${PD_UCX_LOG_LEVEL:-warn}" "UCX_NET_DEVICES=${PD_IB_DEVICE}:1")
                [ -n "$PD_UCX_TLS" ] && BACKEND_ENV+=("UCX_TLS=$PD_UCX_TLS"); [ "$PD_UCX_PROTO_INFO" = 1 ] && BACKEND_ENV+=("UCX_PROTO_INFO=y" "UCX_PROTO_ENABLE=y");;
  *) die "unknown PD_BACKEND=$PD_BACKEND";;
esac
OBS=(--log-level info --enable-metrics --log-requests --log-requests-level 0); [ "$PD_TIME_STATS" = 1 ] && OBS+=(--enable-request-time-stats-logging)
# shellcheck disable=SC2206
EXTRA=($PD_EXTRA_ARGS); PEXTRA=($PD_PREFILL_EXTRA_ARGS); DEXTRA=($PD_DECODE_EXTRA_ARGS)
SERVED=pd-$(basename "$PD_MODEL" | tr 'A-Z' 'a-z' | cut -c1-30)
PREFILL_CMD=("$PY" -m sglang.launch_server --model-path "$PD_MODEL" --served-model-name "$SERVED" --disaggregation-mode prefill
  --host 0.0.0.0 --port "$PD_PREFILL_PORT" --disaggregation-bootstrap-port "$PD_BOOTSTRAP_PORT" "${BACKEND_ARGS[@]}" "${OBS[@]}" "${EXTRA[@]}" "${PEXTRA[@]}")
DECODE_CMD=("$PY" -m sglang.launch_server --model-path "$PD_MODEL" --served-model-name "$SERVED" --disaggregation-mode decode
  --host 0.0.0.0 --port "$PD_DECODE_PORT" "${BACKEND_ARGS[@]}" "${OBS[@]}" "${EXTRA[@]}" "${DEXTRA[@]}")
LB_CMD=("$PY" -m sglang_router.launch_router --pd-disaggregation --prefill "http://$PIP:$PD_PREFILL_PORT" "$PD_BOOTSTRAP_PORT" --decode "http://$DIP:$PD_DECODE_PORT"
  --host 0.0.0.0 --port "$PD_LB_PORT" --prometheus-port "$(( PD_LB_PORT + 21000 ))" --policy "$PD_LB_POLICY" --worker-startup-timeout-secs 900 --worker-startup-check-interval 5 --log-level info)

print_env() { cat <<EOF
PD two-node configuration ($PD_TAG)
  backend   : $PD_BACKEND  args: ${BACKEND_ARGS[*]}  env: ${BACKEND_ENV[*]:-<none>}
  model     : $PD_MODEL
  prefill   : node $PD_PREFILL_NODE ($PD_HOST_IFACE $PIP) GPU $PD_PREFILL_GPU  http://$PIP:$PD_PREFILL_PORT  bootstrap $PD_BOOTSTRAP_PORT
  decode    : node $PD_DECODE_NODE ($PD_HOST_IFACE $DIP) GPU $PD_DECODE_GPU   http://$DIP:$PD_DECODE_PORT
  router    : $LB_URL  policy $PD_LB_POLICY
  prefill cmd: ${PREFILL_CMD[*]}
  decode cmd : ${DECODE_CMD[*]}
  lb cmd     : ${LB_CMD[*]}
EOF
}
start_step() {  # start_step <name> <node> <gpu> <hostip> <logfile> -- <cmd...>
  local name=$1 node=$2 gpu=$3 hip=$4 logfile=$5; shift 5; shift
  show "srun --overlap -w $node CUDA_VISIBLE_DEVICES=$gpu SGLANG_HOST_IP=$hip $* > $logfile"
  nohup srun --overlap -N1 -n1 -w "$node" --export=ALL --job-name="${PD_TAG}_$name" \
     env "${COMMON_ENV[@]}" "${BACKEND_ENV[@]}" "CUDA_VISIBLE_DEVICES=$gpu" "SGLANG_HOST_IP=$hip" "$@" > "$logfile" 2>&1 < /dev/null &
  echo "$name $!" >> "$PIDFILE"; log "$name started on $node pid=$! log=$logfile"; echo $!
}
wait_http() {  # wait_http <name> <pid> <url> <budget>
  local name=$1 pid=$2 url=$3 budget=$4 t0; t0=$(date +%s)
  while :; do
    curl -sf -m 20 "$url" >/dev/null 2>&1 && { log "$name healthy: $url"; return 0; }
    kill -0 "$pid" 2>/dev/null || { log "$name (pid $pid) exited before healthy; tail of log:"; tail -n 40 "$LOGDIR/${PD_TAG}_${name}.log" >&2; return 1; }
    (( $(date +%s) - t0 > budget )) && { log "$name health wait timed out (${budget}s)"; tail -n 40 "$LOGDIR/${PD_TAG}_${name}.log" >&2; return 1; }
    sleep 5
  done
}
cmd_start() {
  print_env | tee -a "$LOGDIR/${PD_TAG}_launch.log" >&2
  [ -f "$PD_MODEL/config.json" ] || die "no config.json under $PD_MODEL"
  if [ -s "$PIDFILE" ]; then while read -r n p; do kill -0 "$p" 2>/dev/null && die "$n (pid $p) still alive; run stop first"; done < "$PIDFILE"; rm -f "$PIDFILE"; fi
  mkdir -p "$CACHE/sglang" "$CACHE/xdg"
  "$PY" - "$METAFILE" <<EOF
import json, sys, time, importlib.metadata as m, socket
def v(p):
    try: return m.version(p)
    except Exception: return None
json.dump(dict(time=time.strftime("%Y-%m-%d %H:%M:%S"), launcher_host=socket.gethostname(), backend="$PD_BACKEND", model="$PD_MODEL",
  prefill_node="$PD_PREFILL_NODE", prefill_ip="$PIP", prefill_gpu="$PD_PREFILL_GPU", decode_node="$PD_DECODE_NODE", decode_ip="$DIP", decode_gpu="$PD_DECODE_GPU",
  ib_device="$PD_IB_DEVICE", lb_url="$LB_URL", backend_env="${BACKEND_ENV[*]:-}", backend_args="${BACKEND_ARGS[*]}", extra="$PD_EXTRA_ARGS", prefill_extra="$PD_PREFILL_EXTRA_ARGS", decode_extra="$PD_DECODE_EXTRA_ARGS",
  versions=dict(sglang=v("sglang"), torch=v("torch"), sglang_router=v("sglang-router"), nixl=v("nixl"), nixl_cu13=v("nixl-cu13"), mooncake=v("mooncake-transfer-engine"), flashinfer=v("flashinfer-python"), transformers=v("transformers"))), open(sys.argv[1], "w"), indent=2)
EOF
  local pp dp lp
  pp=$(start_step prefill "$PD_PREFILL_NODE" "$PD_PREFILL_GPU" "$PIP" "$LOGDIR/${PD_TAG}_prefill.log" -- "${PREFILL_CMD[@]}")
  dp=$(start_step decode  "$PD_DECODE_NODE"  "$PD_DECODE_GPU"  "$DIP" "$LOGDIR/${PD_TAG}_decode.log"  -- "${DECODE_CMD[@]}")
  wait_http prefill "$pp" "http://$PIP:$PD_PREFILL_PORT/health" "$PD_WAIT_SECS" || { cmd_stop; exit 1; }
  wait_http decode  "$dp" "http://$DIP:$PD_DECODE_PORT/health"  "$PD_WAIT_SECS" || { cmd_stop; exit 1; }
  show "nohup env ${COMMON_ENV[*]} ${LB_CMD[*]} > $LOGDIR/${PD_TAG}_lb.log"
  nohup env "${COMMON_ENV[@]}" "${LB_CMD[@]}" > "$LOGDIR/${PD_TAG}_lb.log" 2>&1 < /dev/null & lp=$!; echo "lb $lp" >> "$PIDFILE"
  wait_http lb "$lp" "$LB_URL/health" 300 || { cmd_stop; exit 1; }
  curl -s -m 10 "$LB_URL/v1/models" | tee -a "$LOGDIR/${PD_TAG}_launch.log" >&2; echo >&2
  log "stack up: LB $LB_URL  prefill http://$PIP:$PD_PREFILL_PORT  decode http://$DIP:$PD_DECODE_PORT"
  echo "$LB_URL"
}
cmd_stop() {
  if [ -s "$PIDFILE" ]; then
    while read -r n p; do kill -0 "$p" 2>/dev/null && { show "kill -TERM $p ($n)"; kill -TERM "$p" 2>/dev/null || true; }; done < "$PIDFILE"
    sleep 8
    while read -r n p; do kill -0 "$p" 2>/dev/null && { show "kill -KILL $p ($n)"; kill -KILL "$p" 2>/dev/null || true; }; done < "$PIDFILE"
    rm -f "$PIDFILE"
  fi
  # the srun steps carry a job-name; cancel any that survived, and kill stray servers on both nodes
  for s in prefill decode; do scancel --name="${PD_TAG}_$s" --jobid="${SLURM_JOB_ID:-0}" 2>/dev/null || true; done
  for node in "$PD_PREFILL_NODE" "$PD_DECODE_NODE"; do
    srun --overlap -N1 -n1 -w "$node" bash -c "pkill -u $USER -f 'sglang.launch_server' 2>/dev/null; sleep 1; nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader" 2>/dev/null | sed "s/^/[$node] left: /" >&2 || true
  done
  pkill -u "$USER" -f "sglang_router.launch_router.*--port $PD_LB_PORT" 2>/dev/null || true
  log "stop done"
}
cmd_status() {
  [ -s "$PIDFILE" ] && while read -r n p; do kill -0 "$p" 2>/dev/null && echo "$n pid $p ALIVE" || echo "$n pid $p DEAD"; done < "$PIDFILE"
  for u in "http://$PIP:$PD_PREFILL_PORT/health" "http://$DIP:$PD_DECODE_PORT/health" "$LB_URL/health"; do printf '%s -> HTTP %s\n' "$u" "$(curl -s -o /dev/null -w '%{http_code}' -m 20 "$u" || echo ERR)"; done
}
case "${1:-start}" in start) cmd_start;; stop) cmd_stop;; status) cmd_status;; env) print_env;; *) echo "usage: $0 {start|stop|status|env}" >&2; exit 2;; esac
