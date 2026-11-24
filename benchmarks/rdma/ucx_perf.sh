#!/bin/bash
# ucx_perf.sh — Phase A3/A4: host-memory and GPU-memory RDMA bandwidth/latency between two nodes with ucx_perftest.
#
#   bash benchmarks/rdma/ucx_perf.sh <server_node> <client_node> <out_prefix> [host|cuda] [sizes]
#
# Runs inside a Slurm allocation that contains both nodes (uses `srun --overlap -w <node>`).  For every message size it
# starts a ucx_perftest server on <server_node> and a client on <client_node> (ucp_put_bw, then ucp_put_lat for sizes
# <= 1 MB) and appends one CSV row per (test, size) with the numbers ucx_perftest prints.  With `cuda` both buffers are
# GPU memory: UCX_PROTO_INFO=y output is kept so that the protocol actually used (rendezvous zero-copy over rc_mlx5 =
# GPUDirect RDMA, versus copy-in/copy-out through cuda_copy = host staging) can be read from <out_prefix>_<size>_<mem>.log.
# Environment: UCX_NET_DEVICES (optional, e.g. mlx5_0:1), DNF_UCX_TLS (optional).
set -u
SERVER=$1; CLIENT=$2; OUT=$3; MEM=${4:-host}; SIZES=${5:-4096,65536,1048576,16777216,67108864,268435456,1073741824}
PORT=${UCX_PERF_PORT:-$((20000 + RANDOM % 20000))}
CSV=${OUT}_${MEM}.csv
[ -f "$CSV" ] || echo "test,mem,bytes,iters,server,client,lat_avg_us,lat_p50_us,bw_avg_MBps,msgrate_avg,raw" > "$CSV"
export UCX_PROTO_INFO=y UCX_PROTO_ENABLE=y UCX_LOG_LEVEL=${UCX_LOG_LEVEL:-warn}
[ -n "${DNF_UCX_TLS:-}" ] && export UCX_TLS=$DNF_UCX_TLS
run_pair() {  # run_pair <test> <size> <iters> <tag>
  local test=$1 size=$2 iters=$3 tag=$4
  local log=${OUT}_${tag}_${MEM}.log
  local common=(-t "$test" -s "$size" -n "$iters" -w 5 -m "$MEM,$MEM" -p "$PORT")
  echo "### $(date +%H:%M:%S) $test size=$size iters=$iters mem=$MEM server=$SERVER client=$CLIENT port=$PORT" | tee -a "$log"
  srun --overlap -N1 -n1 -w "$SERVER" --export=ALL ucx_perftest "${common[@]}" >> "$log" 2>&1 &
  local spid=$!
  sleep 3
  local cout; cout=$(srun --overlap -N1 -n1 -w "$CLIENT" --export=ALL ucx_perftest "$SERVER" "${common[@]}" 2>&1); local rc=$?
  echo "$cout" >> "$log"
  wait $spid 2>/dev/null
  # ucx_perftest final line: "Final:" then columns: iterations, typical/avg/overall latency (us), avg/overall bandwidth (MB/s), avg/overall msg rate
  local fin; fin=$(echo "$cout" | grep -E '^\s*Final:' | tail -1)
  if [ -z "$fin" ]; then fin=$(echo "$cout" | grep -vE '^\s*[#+|]' | grep -E '^\s*[0-9]+\s' | tail -1); fi
  local raw; raw=$(echo "$fin" | tr -s ' ' | sed 's/,/;/g')
  # fields after "Final:" : iters  lat_typ lat_avg lat_overall  bw_avg bw_overall  mr_avg mr_overall
  local f; f=($(echo "$fin" | sed 's/Final://' | tr -s ' '))
  local lat_avg=${f[2]:-} bw_avg=${f[4]:-} mr_avg=${f[6]:-}
  echo "$test,$MEM,$size,$iters,$SERVER,$CLIENT,$lat_avg,,$bw_avg,$mr_avg,\"$raw\"" >> "$CSV"
  echo "   -> rc=$rc lat_avg_us=$lat_avg bw_avg_MBps=$bw_avg  ($log)"
  PORT=$((PORT + 1))
}
# ucx_perftest 1.21: the UCP put tests reject cuda<->cuda memory ("Unsupported memory types", seen on Della 2026-11-24);
# the tag-matching tests accept it, so GPU memory is measured with tag_bw / tag_lat (UCP tag API, rendezvous for large messages).
BWTEST=ucp_put_bw; LATTEST=ucp_put_lat
if [ "$MEM" != host ]; then BWTEST=tag_bw; LATTEST=tag_lat; fi
IFS=, read -ra SZ <<< "$SIZES"
for s in "${SZ[@]}"; do
  if   [ "$s" -ge 268435456 ]; then it=40
  elif [ "$s" -ge 16777216 ]; then it=200
  elif [ "$s" -ge 1048576 ]; then it=1000
  else it=5000; fi
  run_pair "$BWTEST" "$s" "$it" "bw_$s"
done
for s in "${SZ[@]}"; do
  [ "$s" -le 1048576 ] || continue
  run_pair "$LATTEST" "$s" 2000 "lat_$s"
done
echo "ucx_perf done: $CSV"
