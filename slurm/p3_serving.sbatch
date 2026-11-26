#!/bin/bash
#SBATCH --job-name=dnf-p3-serving
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:2
#SBATCH --mem=160G
#SBATCH --time=00:55:00
#SBATCH --requeue
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase III serving jobs (2026-11-25 22:40; derived from p2_serving.sbatch, same stack, same instrumentation).  Plans:
#   replicate  Phase A: the eight decisive Phase II conditions on ONE node pair (B_half, A_full, 1/4/8-QP neighbours, 4-QP paced,
#              4-QP 250 ms and 1 s bursts, repeat of B) with chunked prefill 8192, then 2048 with its own B/H and the 4-QP conditions
#   burst      Phase B3: 4-QP neighbour bursts 10 ... 1000 ms on/off at 50 % average (sender-driven generator), smooth control, B/H
#   chunk      Phase C1: DNF_P3_CHUNKS=8192+4096 (+-separated) prefill chunk sizes; per stack: long-prompt open-loop sequence
#              (2 k / 8 k / 16 k / 32 k) alone, at C/2 and under a 4-QP neighbour; the standard Poisson trace at C/2 and under 4 QPs
#   rate       Phase C2: standard mix at DNF_P3_RATES=0.5+2.0+3.0 req/s, baseline (C/2) and 4-QP neighbour per rate, chunk 8192 then 2048
# Results: $DNF_RESULTS_DIR (default results/della_p3)/raw_results/p3_<plan><suffix>/.  Phase II text follows.
# Phase II serving jobs (2026-11-25).  Two exclusive nodes: prefill N0 GPU 0 -> decode N1 GPU 0 (Qwen3-8B, Mooncake over
# RDMA); synthetic network neighbour on GPU 1 of both nodes (xnode_tenants.py, NCCL GPUDirect, same direction as the KV).
# The SGLang stack is launched with serving/sglang/dnf_patch on PYTHONPATH and DNF_KV_SCHED=1, which instruments the KV
# sender and lets a JSON control file ($OUT/kv_ctl.json) switch pacing rate / chunk size / within-tenant policy between
# conditions without a relaunch.  The wire capacity C is calibrated in-job (10 s NCCL GPUDirect stream on GPU 1); the
# measured fair-share baseline paces the tenant's KV sender to C/2.
#   DNF_P2_PLAN   validate | main | mech | fairshare | sched      (sequence of stacks and conditions, see below)
#   DNF_P2_SUFFIX results go to $DNF_RESULTS_DIR/raw_results/p2_<plan><suffix>/
SBDIR=$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")
export DNF_RESULTS_DIR=${DNF_RESULTS_DIR:-$(cd "$SBDIR/.." && pwd)/results/della_p3}
source "$SBDIR/common.sh"
cd "$REPO"; cancel_twins; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
# Phase III: clock synchronisation state of both nodes (cross-node timestamps: prefill_finished on N0 vs decode entry on N1), and the exclusive flag
{ echo; echo "exclusive=$(scontrol show job $SLURM_JOB_ID | grep -oE 'OverSubscribe=[A-Z]+|Shared=[A-Z0-9]+' | tr '\n' ' ')"; for n in "${NODES[@]}"; do echo "chrony $n: $(on_node "$n" chronyc tracking 2>&1 | grep -E 'System time|Last offset|RMS offset|Stratum' | tr '\n' ';')"; done; } >> "$ENVF"
grep chrony "$ENVF"
# Non-exclusive allocations (2026-11-25): if another job of mine is already running on one of these nodes (its NCCL neighbour
# would share the NIC with this job's measurements), exclude these nodes and requeue instead of measuring a contaminated run.
MINE=$(squeue -h -u "$USER" -t RUNNING -w "$SLURM_JOB_NODELIST" -o "%i" 2>/dev/null | grep -v "^$SLURM_JOB_ID$" | tr "\n" " ")
if [ -n "$MINE" ]; then
  log "another job of mine ($MINE) is running on $SLURM_JOB_NODELIST: excluding these nodes and requeueing"
  manifest self_requeue "$N0,$N1" "$(date +%F' '%T)" 0 "co-located own jobs: $MINE"
  scontrol update JobId="$SLURM_JOB_ID" ExcNodeList="$SLURM_JOB_NODELIST" 2>&1 | head -2; sleep 5; scontrol requeue "$SLURM_JOB_ID" 2>&1 | head -2; sleep 30; exit 0
fi
export DNF_PYTHON DNF_SGLANG_PYTHON
PLAN=${DNF_P2_PLAN:-validate}
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${DNF_IB_HCA_OVERRIDE:-${HCA:-$DNF_IB_HCA}}
MODEL=$RQ10_MODEL_8B; [ "${DNF_PD_MODEL:-8b}" = small ] && MODEL=$RQ10_MODEL
OUT=$ROOT/raw_results/p3_${PLAN}${DNF_P2_SUFFIX:-}; mkdir -p "$OUT"
export PD_PREFILL_NODE=$N0 PD_DECODE_NODE=$N1 PD_PREFILL_GPU=0 PD_DECODE_GPU=0 PD_IB_DEVICE=$DNF_IB_HCA PD_BACKEND=mooncake PD_MODEL=$MODEL
export PD_EXTRA_ARGS=${PD_EXTRA_ARGS:---mem-fraction-static 0.7 --attention-backend triton --sampling-backend pytorch}
SG=serving/sglang; SPY=$DNF_SGLANG_PYTHON; GB=1073741824
for n in "${NODES[@]}"; do echo "== $n"; on_node "$n" nvidia-smi topo -m 2>&1 | head -6; done

# ---------------- wire calibration: 10 s continuous 1 GB GPUDirect stream on the KV GPUs (GPU 0 of N0 -> GPU 0 of N1), before the stack starts ----------------
# (job 18385527 calibrated on GPU 1, which on non-exclusive allocations may sit on the other socket than the NIC: 11.17 GB/s vs ~12.2 on the NIC-local GPU)
CAL=$OUT/calib; mkdir -p "$CAL"
cat > "$CAL/calib_cfg.json" <<JSON
{"_duration_s": 10, "_label": "calibration: continuous 1GB GPUDirect alone (GPU 1 -> GPU 1)", "_nic_sample_ms": 5,
 "_env": {"NCCL_NET_GDR_LEVEL": "SYS", "NCCL_P2P_DISABLE": "1", "NCCL_SHM_DISABLE": "1", "NCCL_IB_HCA": "$DNF_IB_HCA"},
 "A": {"pattern": "continuous", "bytes": $GB, "src_gpu": 0, "dst_gpu": 0}}
JSON
t0=$(date +%F' '%T)
srun --nodes=2 --ntasks=2 --ntasks-per-node=1 --export=ALL --kill-on-bad-exit=1 "$DNF_PYTHON" benchmarks/xnode/xnode_tenants.py --config "$CAL/calib_cfg.json" --out "$CAL/calib" --t0 $(( $(date +%s) + 20 )) > "$CAL/calib.log" 2>&1
WIRE=$("$DNF_ANALYSIS_PYTHON" - "$CAL/calib_A.csv" <<'PY'
import sys, pandas as pd
d = pd.read_csv(sys.argv[1]); d = d[d["i"] > 0]
print(f"{d['bytes'].sum() / (d['t_done'].max() - d['t_issue'].min()) / 1e9:.3f}")
PY
)
manifest calib "$N0,$N1" "$t0" $? "wire=$WIRE GB/s $(grep -o '"transports": \[[^]]*\]' "$CAL/calib.log" | head -1)"
HALF=$("$DNF_ANALYSIS_PYTHON" -c "print(f'{$WIRE/2:.3f}')"); QUART=$("$DNF_ANALYSIS_PYTHON" -c "print(f'{$WIRE/4:.3f}')")
log "calibrated wire C=$WIRE GB/s; C/2=$HALF; C/4=$QUART (transports: $(grep -o '"transports": \[[^]]*\]' "$CAL/calib.log" | head -1))"
echo "{\"wire_gbps\": $WIRE, \"half\": $HALF, \"quarter\": $QUART, \"job\": \"$JOB\", \"nodes\": \"$N0 $N1\"}" > "$OUT/wire.json"

# ---------------- stack control ----------------
CTL=$OUT/kv_ctl.json
set_ctl() {  # set_ctl '<json>'  (atomic replace; the patched sender re-reads on mtime change)
  echo "$1" > "$CTL.tmp" && mv -f "$CTL.tmp" "$CTL"; echo "$(date +%T) ctl <- $1" >> "$OUT/ctl_history.txt"; sleep 0.5
}
STACK=""
launch_stack() {  # launch_stack <tag> [patched:0|1] [extra env assignments...]
  local tag=$1 patched=${2:-1}; shift 2 || true
  export PD_TAG=p3_${PLAN}_${tag}; STACK=$tag
  if [ "$patched" = 1 ]; then
    export PYTHONPATH=$REPO/serving/sglang/dnf_patch${PYTHONPATH:+:$PYTHONPATH} DNF_KV_SCHED=1 DNF_KV_LOG=$OUT/kvlog_${tag}_%h.csv DNF_KV_CTL=$CTL
    export SGLANG_DISAGGREGATION_QUEUE_SIZE=8 SGLANG_DISAGGREGATION_THREAD_POOL_SIZE=8   # spread=1 shards rooms over 8 workers (default: everything to one decode -> one worker)
    set_ctl '{"policy":"default","rate_gbps":0,"chunk_mb":32,"spread":0}'
  else
    unset DNF_KV_SCHED DNF_KV_LOG DNF_KV_CTL SGLANG_DISAGGREGATION_QUEUE_SIZE SGLANG_DISAGGREGATION_THREAD_POOL_SIZE
    PP=${PYTHONPATH:-}; PP=${PP#$REPO/serving/sglang/dnf_patch:}; [ "$PP" = "$REPO/serving/sglang/dnf_patch" ] && PP=""; if [ -n "$PP" ]; then export PYTHONPATH=$PP; else unset PYTHONPATH; fi
  fi
  for kv in "$@"; do export "$kv"; done
  local t1; t1=$(date +%F' '%T)
  LB_URL=$(bash $SG/pd_launch_xnode.sh start 2>&1 | tee "$OUT/launch_${tag}.out" | tail -1)
  [[ "$LB_URL" == http* ]] || { manifest "launch_$tag" "$N0,$N1" "$t1" 1 "LAUNCH FAILED"; bash $SG/pd_launch_xnode.sh stop; return 1; }
  manifest "launch_$tag" "$N0,$N1" "$t1" 0 "patched=$patched env=$*"
  { echo "stack=$tag patched=$patched extra=$* backend=$PD_BACKEND ib_device=$PD_IB_DEVICE model=$MODEL wire=$WIRE"; echo "prefill $N0 GPU 0; decode $N1 GPU 0"; env | grep -E '^(MC_|MOONCAKE|UCX_|NCCL_|SGLANG_|PD_|DNF_KV|PYTHONPATH)' | sort; } > "$OUT/path_record_${tag}.txt" 2>&1
  "$SPY" $SG/tenant_trace_client.py --url "$LB_URL" --tokenizer "$MODEL" --tag warm_$tag --tenants '[{"name":"A","period_s":2,"duration_s":9,"prompt_tokens":['${WARM_LENS:-512,2048,8192,16384}'],"max_tokens":8,"seed":1}]' --out "$OUT/warm_${tag}.csv" 2>&1 | tail -3
  return 0
}
stop_stack() {
  bash $SG/pd_launch_xnode.sh stop 2>&1 | tail -2; cp "$ROOT/logs/${PD_TAG}_launch_meta.json" "$OUT/launch_meta_${STACK}.json" 2>/dev/null
  for kv in "$@"; do unset "${kv%%=*}"; done
  for n in "${NODES[@]}"; do on_node "$n" bash -c "pkill -u $USER -f sglang 2>/dev/null; sleep 2; nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | sed 's/^/[after stop $n] /'" || true; done
  sleep 5
}
mark_logs() { for s in prefill decode; do wc -l < "$ROOT/logs/${PD_TAG}_$s.log" > "$OUT/.mark_$s"; done; for f in "$OUT"/kvlog_${STACK}_*.csv; do [ -f "$f" ] && wc -l < "$f" > "$f.mark"; done; }
save_logs() { for s in prefill decode; do tail -n +$(( $(cat "$OUT/.mark_$s") + 1 )) "$ROOT/logs/${PD_TAG}_$s.log" > "$OUT/$1_$s.log"; done
  for f in "$OUT"/kvlog_${STACK}_*.csv; do [ -f "$f" ] || continue; m=0; [ -f "$f.mark" ] && m=$(cat "$f.mark"); { head -1 "$f"; tail -n +$(( m + 1 )) "$f"; } > "$OUT/$1_$(basename "$f" .csv | sed "s/kvlog_${STACK}_//").kvlog.csv"; done; }
nic_counters() { for n in "${NODES[@]}"; do on_node "$n" bash -c 'for p in /sys/class/infiniband/*/ports/*; do echo "'"$n"' $(basename $(dirname $(dirname $p))) xmit_data=$(cat $p/counters/port_xmit_data) rcv_data=$(cat $p/counters/port_rcv_data) xmit_wait=$(cat $p/counters/port_xmit_wait 2>/dev/null)"; done'; done > "$OUT/nic_$1_$2.txt"; }
DUR=${DNF_PD_DUR:-90}
A_SPEC='{"name":"A","rate_rps":1.0,"duration_s":'$DUR',"prompt_tokens":[512,2048,8192],"max_tokens":48,"seed":11,"concurrency_cap":16}'
BGENV='"_env":{"NCCL_NET_GDR_LEVEL":"SYS","NCCL_P2P_DISABLE":"1","NCCL_SHM_DISABLE":"1","NCCL_IB_HCA":"'$DNF_IB_HCA'"}'
bg() {  # bg <label> <B-json-body>   (B tenant on GPU 1 of both nodes; duration set per condition)
  echo '{"_duration_s":__DUR__,"_label":"'"$1"'",'"$BGENV"',"_nic_sample_ms":5,"B":{"src_gpu":1,"dst_gpu":1,'"$2"'}}'
}
QP4='"env":{"NCCL_IB_QPS_PER_CONNECTION":"4"}'; QP8='"env":{"NCCL_IB_QPS_PER_CONNECTION":"8"}'
BG_NIC1=$(bg "1 flow 1GB continuous, 1 QP" '"pattern":"continuous","bytes":'$GB)
BG_QP4=$(bg "1 flow 1GB continuous, 4 QPs" '"pattern":"continuous","bytes":'$GB','$QP4)
BG_QP8=$(bg "1 flow 1GB continuous, 8 QPs" '"pattern":"continuous","bytes":'$GB','$QP8)
BG_QP4_HALF=$(bg "4 QPs paced to C/2 aggregate (tenant entitlement)" '"pattern":"continuous","bytes":'$GB',"pace_gbps":'$HALF',"chunk":33554432,'$QP4)
BG_QP8_HALF=$(bg "8 QPs paced to C/2 aggregate" '"pattern":"continuous","bytes":'$GB',"pace_gbps":'$HALF',"chunk":33554432,'$QP8)
BG_NIC1_HALF=$(bg "1 QP paced to C/2 (smooth 50 % load)" '"pattern":"continuous","bytes":'$GB',"pace_gbps":'$HALF',"chunk":33554432')
# 50 ms bursts need messages shorter than the burst: a 1 GB message takes 87 ms, which made the first campaign's "50 ms" conditions ~95 % busy (b11, 2026-11-25). 256 MB = 21 ms.
BG_QP4_B50=$(bg "4 QPs bursts 50 ms on / 50 ms off (50 % average), 256 MB messages" '"pattern":"burst","burst_s":0.05,"idle_s":0.05,"bytes":'$((GB/4))','$QP4)
BG_B50=$(bg "1 QP bursts 50 ms on / 50 ms off (50 % average), 256 MB messages" '"pattern":"burst","burst_s":0.05,"idle_s":0.05,"bytes":'$((GB/4)))
BG_B250=$(bg "1 QP bursts 250 ms on / 250 ms off (50 % average)" '"pattern":"burst","burst_s":0.25,"idle_s":0.25,"bytes":'$GB)
BG_B1S=$(bg "1 QP bursts 1 s on / 1 s off (50 % average)" '"pattern":"burst","burst_s":1.0,"idle_s":1.0,"bytes":'$GB)
read -r P2GB N2GB P4GB N4GB <<< "$("$DNF_ANALYSIS_PYTHON" -c "p2=2*$GB/($HALF*1e9); p4=4*$GB/($HALF*1e9); print(round(p2,3), int(($DUR+40)/p2)+1, round(p4,3), int(($DUR+40)/p4)+1)")"
BG_BATCH2=$(bg "synchronised 2 GB batches every $P2GB s (50 % average)" '"pattern":"arrivals","bytes":'$((2*GB))',"period_s":'$P2GB',"n":'$N2GB',"warm_s":0.5,"seed":3')
BG_BATCH4=$(bg "synchronised 4 GB batches every $P4GB s (50 % average)" '"pattern":"arrivals","bytes":'$((4*GB))',"period_s":'$P4GB',"n":'$N4GB',"warm_s":0.5,"seed":3')
SAMPLERS=()
run_cond() {  # run_cond <name> <tenants_json> [bg_json] ; the current ctl is recorded with the condition
  local name=$1 spec=$2 bgj=${3:-}; local bpid=""; local dur_total=$(( DUR + 45 ))
  banner "condition $name (stack $STACK)"; cp "$CTL" "$OUT/ctl_$name.json" 2>/dev/null; mark_logs; nic_counters "$name" before
  SAMPLERS=(); for n in "${NODES[@]}"; do srun --overlap -N1 -n1 -w "$n" --export=ALL python3 scripts/nic_sample.py "$OUT/nicsample_${name}_$n.csv" 5 $(( dur_total + 10 )) > /dev/null 2>&1 & SAMPLERS+=($!); done
  if [ -n "$bgj" ]; then
    echo "${bgj/__DUR__/$(( DUR + 40 ))}" > "$OUT/bg_$name.json"
    srun --nodes=2 --ntasks=2 --ntasks-per-node=1 --export=ALL --overlap "$DNF_PYTHON" benchmarks/xnode/xnode_tenants.py --config "$OUT/bg_$name.json" --out "$OUT/bg_$name" --t0 $(( $(date +%s) + 25 )) > "$OUT/bg_$name.log" 2>&1 &
    bpid=$!; sleep 35
  fi
  for n in "${NODES[@]}"; do on_node "$n" nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader | sed "s/^/[$name gpu-apps $n] /"; done
  local t1; t1=$(date +%F' '%T)
  "$SPY" $SG/tenant_trace_client.py --url "$LB_URL" --tokenizer "$MODEL" --tag "$name" --tenants "$spec" --out "$OUT/$name.csv" 2>&1 | tail -4
  manifest "cond_$name" "$N0,$N1" "$t1" $? "stack=$STACK ctl=$(tr -d '\n ' < "$CTL") bg=${bgj:+yes}"
  if [ -n "$bpid" ]; then wait $bpid 2>/dev/null; fi
  sleep 3; save_logs "$name"; nic_counters "$name" after
  for p in "${SAMPLERS[@]}"; do kill "$p" 2>/dev/null; done
  for n in "${NODES[@]}"; do on_node "$n" bash -c "pkill -u $USER -f xnode_tenants.py; pkill -u $USER -f nic_sample.py; pkill -u $USER -f multiprocessing.spawn; sleep 1; nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | grep -v sglang | sed 's/^/[$name stray $n] /'" || true; done
}
DEF='"policy":"default","chunk_mb":32,"spread":0'
# RQ5 controlled sequences: one request per tenant at an exact time (period trick: start_s=T-0.001, period_s=0.001, duration_s=T+0.0005)
one() { local name=$1 t=$2 len=$3; "$DNF_ANALYSIS_PYTHON" -c "print('{\"name\":\"$name\",\"start_s\":%.3f,\"period_s\":0.001,\"duration_s\":%.4f,\"prompt_tokens\":$len,\"max_tokens\":32,\"seed\":5}' % ($t-0.001, $t+0.0005))"; }
SEQ_SPEC="[$(one s0S 0.5 512),$(one s1L 4.0 8192),$(one s2L 8.0 8192),$(one s2S 8.10 512),$(one s3L 12.0 8192),$(one s3S 12.60 512),$(one s4L 16.0 8192),$(one s4S 16.84 512),$(one s5L 20.0 8192),$(one s5S 20.90 512),$(one s6L 24.0 8192),$(one s6S1 24.82 512),$(one s6S2 24.85 512),$(one s6S3 24.88 512),$(one s7L 28.0 8192),$(one s7S 28.30 512),$(one s7M 28.50 2048),$(one s8S 32.0 512),$(one s8L 32.05 8192),$(one s9L 36.0 8192),$(one s9L2 36.05 8192),$(one s9S 36.95 512),$(one s10L 40.0 8192),$(one s10S 40.40 512),$(one s10S2 40.95 512)]"

# ---------------- Phase III helpers ----------------
aspec() { echo '{"name":"A","rate_rps":'$1',"duration_s":'$DUR',"prompt_tokens":[512,2048,8192],"max_tokens":48,"seed":11,"concurrency_cap":16}'; }
msg_for() { "$DNF_ANALYSIS_PYTHON" -c "m=$1*$WIRE*1e9/8; p=4<<20
while p*2<=m and p<(64<<20): p*=2
print(p)"; }
bgburst() {  # bgburst <qps> <on_s> <off_s> [amp_gbps]  -> 4-QP (or n-QP) neighbour with on/off windows, auto message size, sender-driven generator
  local qps=$1 on=$2 off=$3 amp=${4:-0}; local msg; msg=$(msg_for "$on"); local env=""; [ "$qps" != 1 ] && env=',"env":{"NCCL_IB_QPS_PER_CONNECTION":"'$qps'"}'
  local a=""; [ "$amp" != 0 ] && a=',"burst_gbps":'$amp
  bg "$qps QP bursts $on s on / $off s off, $((msg/1048576)) MB messages${amp:+, amp $amp GB/s}" '"pattern":"burst","burst_s":'$on',"idle_s":'$off',"bytes":'$msg$a$env
}
# long-prompt open-loop sequence (Phase C1): 2 k / 8 k / 16 k / 32 k prompts, three each, one request every 7 s (no overlap: isolates the
# per-request compute / communication structure per chunk size); 32 output tokens
LSEQ_SPEC="["; i=0; for rep in 0 1 2; do for L in 2048 8192 16384 32768; do t=$("$DNF_ANALYSIS_PYTHON" -c "print(1.0+7.0*$i)"); [ $i -gt 0 ] && LSEQ_SPEC+=","; LSEQ_SPEC+=$(one "L${rep}_$L" $t $L); i=$((i+1)); done; done; LSEQ_SPEC+="]"

case $PLAN in
  replicate)  # Phase A: controlled replication of the decisive Phase II conditions on one node pair, both prefill chunk sizes
    launch_stack instr 1 || exit 1
    set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond B_half "[$A_SPEC]"
    set_ctl '{'"$DEF"',"rate_gbps":0}';                        run_cond A_full "[$A_SPEC]"
    run_cond C_nic1 "[$A_SPEC]" "$BG_NIC1"
    run_cond D_nicqp4 "[$A_SPEC]" "$BG_QP4"
    run_cond E_nicqp8 "[$A_SPEC]" "$BG_QP8"
    run_cond M2_qp4_half "[$A_SPEC]" "$BG_QP4_HALF"
    run_cond M2_qp4_burst250 "[$A_SPEC]" "$(bgburst 4 0.25 0.25)"
    run_cond M2_qp4_burst1s "[$A_SPEC]" "$(bgburst 4 1.0 1.0)"
    set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond H_half_rep "[$A_SPEC]"
    stop_stack
    export PD_EXTRA_ARGS="$PD_EXTRA_ARGS --chunked-prefill-size 2048"
    launch_stack c2k 1 || exit 1
    set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond B_half_c2k "[$A_SPEC]"
    set_ctl '{'"$DEF"',"rate_gbps":0}';                        run_cond D_nicqp4_c2k "[$A_SPEC]" "$BG_QP4"
    run_cond M2_qp4_burst250_c2k "[$A_SPEC]" "$(bgburst 4 0.25 0.25)"
    set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond H_half_c2k "[$A_SPEC]"
    stop_stack ;;
  burst)      # Phase B3: burst-duration sweep in real serving (4-QP neighbour, 50 % average, sender-driven generator)
    launch_stack instr 1 || exit 1
    set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond B_half "[$A_SPEC]"
    set_ctl '{'"$DEF"',"rate_gbps":0}'
    for dm in ${DNF_P3_BURSTS:-10 25 50 100 250 500 1000}; do
      run_cond "M2_qp4_burst${dm}ms" "[$A_SPEC]" "$(bgburst 4 $("$DNF_ANALYSIS_PYTHON" -c "print($dm/1000)") $("$DNF_ANALYSIS_PYTHON" -c "print($dm/1000)"))"
    done
    run_cond M2_qp4_half "[$A_SPEC]" "$BG_QP4_HALF"
    set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond H_half_rep "[$A_SPEC]"
    stop_stack ;;
  chunk)      # Phase C1: prefill chunk size x context length, per stack: long sequence alone / at C/2 / under 4 QPs; standard trace at C/2 / under 4 QPs
    BASE_EXTRA=$PD_EXTRA_ARGS
    CH=${DNF_P3_CHUNKS:-8192+4096}
    for c in ${CH//+/ }; do
      export PD_EXTRA_ARGS="$BASE_EXTRA --chunked-prefill-size $c"; export WARM_LENS=512,8192,32768
      launch_stack c$c 1 || exit 1
      set_ctl '{'"$DEF"',"rate_gbps":0}';                        run_cond "L_full_c$c" "$LSEQ_SPEC"
      set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond "L_half_c$c" "$LSEQ_SPEC"
      set_ctl '{'"$DEF"',"rate_gbps":0}';                        run_cond "L_qp4_c$c" "$LSEQ_SPEC" "$BG_QP4"
      set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond "B_half_c$c" "[$A_SPEC]"
      set_ctl '{'"$DEF"',"rate_gbps":0}';                        run_cond "D_nicqp4_c$c" "[$A_SPEC]" "$BG_QP4"
      stop_stack
    done ;;
  rate)       # Phase C2: arrival rate x chunk size, baseline and 4-QP neighbour per rate
    BASE_EXTRA=$PD_EXTRA_ARGS
    CH=${DNF_P3_CHUNKS:-8192+2048}; RS=${DNF_P3_RATES:-0.5+2.0+3.0}
    for c in ${CH//+/ }; do
      export PD_EXTRA_ARGS="$BASE_EXTRA --chunked-prefill-size $c"
      launch_stack c$c 1 || exit 1
      for r in ${RS//+/ }; do
        set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond "B_half_r${r}_c$c" "[$(aspec $r)]"
        set_ctl '{'"$DEF"',"rate_gbps":0}';                        run_cond "D_nicqp4_r${r}_c$c" "[$(aspec $r)]" "$BG_QP4"
      done
      stop_stack
    done ;;
  admit)      # Phase C4: admission between chunks with SGLang's built-in shortest-prefill-first policy (caps the in-progress chunk to
              # reserve budget for shorter waiting requests), vs the default FCFS, at chunk sizes DNF_P3_CHUNKS (default 8192+2048):
              # sequences (short requests arriving during a long prefill), standard trace at C/2 and under a 4-QP neighbour
    BASE_EXTRA=$PD_EXTRA_ARGS; CH=${DNF_P3_CHUNKS:-8192+2048}
    for c in ${CH//+/ }; do
      # the policy goes to the PREFILL server only: the decode server runs without a radix cache and rejects shortest-prefill-first
      # ("requires prefix caching" -> "Unknown schedule_policy", job 18400204)
      export PD_EXTRA_ARGS="$BASE_EXTRA --chunked-prefill-size $c" PD_PREFILL_EXTRA_ARGS="--schedule-policy ${DNF_P3_POLICY:-shortest-prefill-first}"
      launch_stack spf$c 1 || exit 1
      set_ctl '{'"$DEF"',"rate_gbps":0}';                        run_cond "S_default_spf$c" "$SEQ_SPEC"
      set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond "B_half_spf$c" "[$A_SPEC]"
      set_ctl '{'"$DEF"',"rate_gbps":0}';                        run_cond "A_full_spf$c" "[$A_SPEC]"
      run_cond "D_nicqp4_spf$c" "[$A_SPEC]" "$BG_QP4"
      set_ctl '{'"$DEF"',"rate_gbps":'$HALF',"burst_mb":32}';   run_cond "H_half_spf$c" "[$A_SPEC]"
      stop_stack; unset PD_PREFILL_EXTRA_ARGS
    done ;;
  *) echo "unknown DNF_P2_PLAN=$PLAN"; exit 2 ;;
esac
log "p3_serving $PLAN done"
