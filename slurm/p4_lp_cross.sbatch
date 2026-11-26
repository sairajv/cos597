#!/bin/bash
#SBATCH --job-name=dnf-p4-lp-cross
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=32
#SBATCH --gres=gpu:4
#SBATCH --mem=400G
#SBATCH --time=00:55:00
#SBATCH --requeue
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase IV (2026-11-26): does the frozen geometric prefill chunk schedule improve user-visible token latency when the competing KV traffic
# comes from INDEPENDENT inference jobs?  Two nodes x four GPUs.  Sender node N0: tenant A's prefill on GPU 0, competitors B1..B3 (own
# Qwen3-8B stacks, default engine settings) on GPUs 1..3; receiver node N1: the four decode servers on GPUs 0..3.  All KV flows N0 -> N1
# through mlx5_0 (recorded per stack).  Tenants are independent and equal-weight: A's entitlement is C/2 against one competitor and C/4
# against three; the isolated reference paces A's sender to that share with the other stacks idle (same stacks launched, no load).
#   DNF_P4_REP     repetition index 1..3 (fixes the schedule order: 1 = u2048,u1024,g8192; 2 = g8192,u2048,u1024; 3 = u1024,g8192,u2048)
#   DNF_P4_SCHEDS  override: +-separated name:chunk_max:chunk_tail:chunk_ratio
#   DNF_P4_NCOMP   competitors to launch (3)
# Conditions per schedule S (A's ctl = S): ref_half_S (A paced to C/2, alone), ref_quarter_S (C/4, alone), nat1_S (A + B1), nat3_S (A + B1..B3),
# ali3_S (A + B1..B3 with arrivals aligned to A's).  Rep 1 adds ref_quarter_<first S>_rep (noise floor).
SBDIR=$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")
export DNF_RESULTS_DIR=${DNF_RESULTS_DIR:-$(cd "$SBDIR/.." && pwd)/results/della_p4}
source "$SBDIR/common.sh"
cd "$REPO"; cancel_twins; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
{ echo; echo "exclusive=$(scontrol show job $SLURM_JOB_ID | grep -oE 'OverSubscribe=[A-Z]+|Shared=[A-Z0-9]+' | tr '\n' ' ')"; for n in "${NODES[@]}"; do echo "chrony $n: $(on_node "$n" chronyc tracking 2>&1 | grep -E 'System time|Last offset|RMS offset' | tr '\n' ';')"; done; } >> "$ENVF"
grep chrony "$ENVF"
MINE=$(squeue -h -u "$USER" -t RUNNING -w "$SLURM_JOB_NODELIST" -o "%i" 2>/dev/null | grep -v "^$SLURM_JOB_ID$" | tr "\n" " ")
if [ -n "$MINE" ]; then
  log "another job of mine ($MINE) is running on $SLURM_JOB_NODELIST: excluding these nodes and requeueing"
  manifest self_requeue "$N0,$N1" "$(date +%F' '%T)" 0 "co-located own jobs: $MINE"
  scontrol update JobId="$SLURM_JOB_ID" ExcNodeList="$SLURM_JOB_NODELIST" 2>&1 | head -2; sleep 5; scontrol requeue "$SLURM_JOB_ID" 2>&1 | head -2; sleep 30; exit 0
fi
export DNF_PYTHON DNF_SGLANG_PYTHON
PLAN=lpcross; REP=${DNF_P4_REP:-1}; NCOMP=${DNF_P4_NCOMP:-3}
LPPY=/scratch/gpfs/MPMILANO/sv4318/venvs/sglang-lp/bin/python   # tenant A's stack runs on the layer-pipeline fork branch (no DNF patch); competitors stay on 0.5.23 + patch
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${DNF_IB_HCA_OVERRIDE:-${HCA:-$DNF_IB_HCA}}
MODEL=$RQ10_MODEL_8B
OUT=$ROOT/raw_results/p4_${PLAN}_rep${REP}; mkdir -p "$OUT"
export PD_PREFILL_NODE=$N0 PD_DECODE_NODE=$N1 PD_IB_DEVICE=$DNF_IB_HCA PD_BACKEND=mooncake PD_MODEL=$MODEL
export PD_EXTRA_ARGS=${PD_EXTRA_ARGS:---mem-fraction-static 0.7 --attention-backend triton --sampling-backend pytorch}
SG=serving/sglang; SPY=$DNF_SGLANG_PYTHON; GB=1073741824
for n in "${NODES[@]}"; do echo "== $n"; on_node "$n" nvidia-smi topo -m 2>&1 | head -8; done | tee "$OUT/topo.txt"
git -C "$REPO" rev-parse HEAD > "$OUT/commit.txt"; "$SPY" -c "import sglang, importlib.metadata as m; print('sglang', sglang.__version__, 'mooncake', m.version('mooncake-transfer-engine'), 'router', m.version('sglang-router'))" > "$OUT/versions.txt" 2>&1; echo "model=$MODEL" >> "$OUT/versions.txt"

# ---------------- wire calibration (GPU 0 -> GPU 0, before any stack) ----------------
CAL=$OUT/calib; mkdir -p "$CAL"
cat > "$CAL/calib_cfg.json" <<JSON
{"_duration_s": 10, "_label": "calibration: continuous 1GB GPUDirect alone (GPU 0 -> GPU 0)", "_nic_sample_ms": 5,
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
log "calibrated wire C=$WIRE GB/s; C/2=$HALF; C/4=$QUART"
echo "{\"wire_gbps\": $WIRE, \"half\": $HALF, \"quarter\": $QUART, \"job\": \"$JOB\", \"nodes\": \"$N0 $N1\", \"rep\": $REP}" > "$OUT/wire.json"

# ---------------- stacks: k = 0 (A) .. NCOMP (competitors), GPU k on both nodes, own ports / ctl / KV log ----------------
declare -a LBURL TAGS CTLS
ctl_of() { echo "$OUT/kv_ctl_s$1.json"; }
set_ctl_k() { local k=$1 j=$2; local f; f=$(ctl_of "$k"); echo "$j" > "$f.tmp" && mv -f "$f.tmp" "$f"; echo "$(date +%T) ctl s$k <- $j" >> "$OUT/ctl_history.txt"; }
stack_env() {  # stack_env <k>: the PD_* environment of stack k, printed as assignments
  local k=$1; echo "PD_TAG=p4_${PLAN}_rep${REP}_s$k PD_PREFILL_GPU=$k PD_DECODE_GPU=$k PD_PREFILL_PORT=$((30000 + 10*k)) PD_DECODE_PORT=$((30001 + 10*k)) PD_BOOTSTRAP_PORT=$((8998 + k)) PD_LB_PORT=$((8000 + k))"
}
launch_stack_k() {  # background-capable: writes the LB url to $OUT/.lburl_s<k>
  local k=$1; local f; f=$(ctl_of "$k"); set_ctl_k "$k" '{"policy":"default","rate_gbps":0,"chunk_mb":32,"spread":0}'
  ( export $(stack_env "$k") PYTHONPATH=$REPO/serving/sglang/dnf_patch${PYTHONPATH:+:$PYTHONPATH} DNF_KV_SCHED=1 DNF_KV_LOG=$OUT/kvlog_s${k}_%h.csv DNF_KV_CTL=$f \
           SGLANG_DISAGGREGATION_QUEUE_SIZE=8 SGLANG_DISAGGREGATION_THREAD_POOL_SIZE=8
    bash $SG/pd_launch_xnode.sh start 2>&1 | tee "$OUT/launch_s$k.out" | tail -1 > "$OUT/.lburl_s$k"
    { echo "stack s$k gpu=$k ports=$(stack_env "$k") backend=$PD_BACKEND ib=$PD_IB_DEVICE model=$MODEL wire=$WIRE"; env | grep -E '^(MC_|MOONCAKE|NCCL_|SGLANG_|PD_|DNF_KV|PYTHONPATH)' | sort; } > "$OUT/path_record_s$k.txt" 2>&1 )
}
banner "launching $((NCOMP + 1)) stacks in parallel"
t1=$(date +%F' '%T); PIDS=()
for k in $(seq 1 $NCOMP); do launch_stack_k "$k" & PIDS+=($!); sleep 20; done   # competitors only; A's stack is launched per LP variant below
for p in "${PIDS[@]}"; do wait "$p"; done
ok=1; for k in $(seq 1 $NCOMP); do LBURL[$k]=$(cat "$OUT/.lburl_s$k" 2>/dev/null); [[ "${LBURL[$k]}" == http* ]] || { log "stack s$k failed: $(tail -3 "$OUT/launch_s$k.out" | tr '\n' ' ')"; ok=0; }; done
launch_A() {  # launch_A <variant> <chunked_prefill_size> <lp 0|1>: A's stack (s0) on the fork venv, unpatched, with the engine's own uniform chunking
  local var=$1 cps=$2 lp=$3; local lpargs=""; [ "$lp" = 1 ] && lpargs="--enable-disagg-layer-pipeline --disagg-layer-group-size 4 --disagg-layer-pipeline-min-prefill-len 1024"
  ( export $(stack_env 0) DNF_SGLANG_PYTHON=$LPPY PD_TAG=p4_${PLAN}_rep${REP}_s0_$var PD_EXTRA_ARGS="--mem-fraction-static 0.7 --attention-backend triton --sampling-backend pytorch --chunked-prefill-size $cps $lpargs"
    unset PYTHONPATH DNF_KV_SCHED DNF_KV_LOG DNF_KV_CTL
    bash $SG/pd_launch_xnode.sh start 2>&1 | tee "$OUT/launch_s0_$var.out" | tail -1 > "$OUT/.lburl_s0"
    { echo "stack s0 variant=$var cps=$cps lp=$lp venv=$LPPY args=$PD_EXTRA_ARGS"; env | grep -E '^(MC_|MOONCAKE|NCCL_|SGLANG_|PD_)' | sort; } > "$OUT/path_record_s0_$var.txt" 2>&1 )
  LBURL[0]=$(cat "$OUT/.lburl_s0" 2>/dev/null); [[ "${LBURL[0]}" == http* ]] || { log "A stack $var failed: $(grep -iE 'error|Traceback' "$ROOT/logs/p4_${PLAN}_rep${REP}_s0_${var}_prefill.log" | tail -2 | tr '\n' ' ' | cut -c1-200)"; return 1; }
  A_VAR=$var; A_TAG=p4_${PLAN}_rep${REP}_s0_$var
  "$SPY" $SG/tenant_trace_client.py --url "${LBURL[0]}" --tokenizer "$MODEL" --tag warm_s0_$var --tenants '[{"name":"W","period_s":2,"duration_s":9,"prompt_tokens":[512,2048,8192],"max_tokens":8,"seed":7}]' --out "$OUT/warm_s0_$var.csv" > "$OUT/warm_s0_$var.log" 2>&1; tail -1 "$OUT/warm_s0_$var.log"
}
stop_A() { ( export $(stack_env 0) PD_TAG=$A_TAG DNF_SGLANG_PYTHON=$LPPY; bash $SG/pd_launch_xnode.sh stop 2>&1 | tail -1 ); for n in "${NODES[@]}"; do on_node "$n" bash -c "pkill -u $USER -f 'sglang.launch_server.*--port 3000[01] ' 2>/dev/null; pkill -u $USER -f 'launch_router.*--port 8000' 2>/dev/null; sleep 2" || true; done
  for s in prefill decode; do cp "$ROOT/logs/${A_TAG}_$s.log" "$OUT/A_${A_VAR}_$s.log" 2>/dev/null; done; }
manifest "launch_all" "$N0,$N1" "$t1" $(( 1 - ok )) "stacks=$((NCOMP + 1)) urls=${LBURL[*]}"
stop_all() { for k in $(seq 0 $NCOMP); do ( export $(stack_env "$k"); bash $SG/pd_launch_xnode.sh stop 2>&1 | tail -1; cp "$ROOT/logs/p4_${PLAN}_rep${REP}_s${k}_launch_meta.json" "$OUT/launch_meta_s$k.json" 2>/dev/null ); done
  for n in "${NODES[@]}"; do on_node "$n" bash -c "pkill -u $USER -f sglang 2>/dev/null; sleep 2" || true; done; }
[ $ok = 1 ] || { stop_all; exit 1; }
for k in $(seq 1 $NCOMP); do "$SPY" $SG/tenant_trace_client.py --url "${LBURL[$k]}" --tokenizer "$MODEL" --tag warm_s$k --tenants '[{"name":"W","period_s":2,"duration_s":9,"prompt_tokens":[512,2048,8192],"max_tokens":8,"seed":'$((7 + k))'}]' --out "$OUT/warm_s$k.csv" > "$OUT/warm_s$k.log" 2>&1 & done; wait
for k in $(seq 1 $NCOMP); do tail -1 "$OUT/warm_s$k.log"; done

# ---------------- traces (frozen in reports/PHASE4_PLAN.md) ----------------
DUR=${DNF_PD_DUR:-90}
A_SPEC='{"name":"A","rate_rps":1.0,"duration_s":'$DUR',"prompt_tokens":[512,2048,8192],"max_tokens":48,"seed":41,"concurrency_cap":16}'
# competitor arrivals (explicit lists, DNF 2026-11-26): ALIGNED = A's 29 8 k-prompt arrival times plus every second one of A's 2 k arrivals
# (44 in 90 s), so each competitor's 8 k prefill finishes when A's 8 k prefill finishes and the KV sends coincide (and the three competitors
# coincide with each other: the highest fan-in stress); NATURAL = the same count (44) of arrivals as uniform order statistics on (0.5, DUR]
# per seed (a Poisson process conditioned on its count), independent of A.  Identical contents and count -> matched mean offered load.
read -r NAT1 NAT2 NAT3 ALI <<< "$("$DNF_ANALYSIS_PYTHON" - "$DUR" <<'PY'
import sys, random, json
dur = float(sys.argv[1])
rng = random.Random(41); t = 0.0; A = []
while True:
    t += rng.expovariate(1.0)
    if t > dur: break
    A.append(round(t, 4))
eight = [A[i] for i in range(2, len(A), 3)]; two = [A[i] for i in range(1, len(A), 3)]   # A's lengths cycle 512, 2048, 8192 -> idx 2, 5, ... are 8 k
ali = sorted(eight + two[::2]); n = len(ali)
out = []
for seed in (101, 102, 103):
    r = random.Random(seed); out.append(json.dumps(sorted(round(r.uniform(0.5, dur), 4) for _ in range(n)), separators=(",", ":")))
out.append(json.dumps(ali, separators=(",", ":")))
print(" ".join(out))
PY
)"
bspec() { echo '{"name":"'$1'","arrivals_s":'$2',"duration_s":'$DUR',"prompt_tokens":[8192],"max_tokens":32,"seed":'$3',"concurrency_cap":16}'; }
B1N=$(bspec B1 "$NAT1" 101); B2N=$(bspec B2 "$NAT2" 102); B3N=$(bspec B3 "$NAT3" 103)
B1A=$(bspec B1 "$ALI" 201); B2A=$(bspec B2 "$ALI" 202); B3A=$(bspec B3 "$ALI" 203)
echo "{\"A\":$A_SPEC,\"B1_nat\":$B1N,\"B2_nat\":$B2N,\"B3_nat\":$B3N,\"B1_ali\":$B1A,\"B2_ali\":$B2A,\"B3_ali\":$B3A}" > "$OUT/traces.json"

nic_counters() { for n in "${NODES[@]}"; do on_node "$n" bash -c 'for p in /sys/class/infiniband/*/ports/*; do echo "'"$n"' $(basename $(dirname $(dirname $p))) xmit_data=$(cat $p/counters/port_xmit_data) rcv_data=$(cat $p/counters/port_rcv_data)"; done' ; done > "$OUT/nic_$1_$2.txt" 2>&1; }
mark_logs() { for k in $(seq 1 $NCOMP); do for s in prefill decode; do wc -l < "$ROOT/logs/p4_${PLAN}_rep${REP}_s${k}_$s.log" > "$OUT/.mark_s${k}_$s"; done; for f in "$OUT"/kvlog_s${k}_*.csv; do [ -f "$f" ] && wc -l < "$f" > "$f.mark"; done; done
  for s in prefill decode; do wc -l < "$ROOT/logs/${A_TAG}_$s.log" > "$OUT/.mark_s0_$s"; done; }
save_logs() {  # <name>: per stack k -> <name>[_B<k>]_{prefill,decode}.log and <name>[_B<k>]_<host>.kvlog.csv (stack 0 = A keeps the bare name)
  local name=$1 k sfx
  for s in prefill decode; do tail -n +$(( $(cat "$OUT/.mark_s0_$s") + 1 )) "$ROOT/logs/${A_TAG}_$s.log" > "$OUT/${name}_$s.log"; done
  for k in $(seq 1 $NCOMP); do sfx="_B$k"
    for s in prefill decode; do tail -n +$(( $(cat "$OUT/.mark_s${k}_$s") + 1 )) "$ROOT/logs/p4_${PLAN}_rep${REP}_s${k}_$s.log" > "$OUT/${name}${sfx}_$s.log"; done
    for f in "$OUT"/kvlog_s${k}_*.csv; do [ -f "$f" ] || continue; m=0; [ -f "$f.mark" ] && m=$(cat "$f.mark"); { head -1 "$f"; tail -n +$(( m + 1 )) "$f"; } > "$OUT/${name}${sfx}_$(basename "$f" .csv | sed "s/kvlog_s${k}_//").kvlog.csv"; done
  done
}
# run_cond <name> <A spec|-> <B1 spec|-> <B2 spec|-> <B3 spec|->
run_cond() {
  local name=$1; shift; local specs=("$@"); local dur_total=$(( DUR + 45 )); local k rc=0 pids=()
  banner "condition $name (rep $REP)"; for k in $(seq 1 $NCOMP); do cp "$(ctl_of $k)" "$OUT/ctl_${name}_s$k.json" 2>/dev/null; done; mark_logs; nic_counters "$name" before
  SAMPLERS=(); for n in "${NODES[@]}"; do srun --overlap -N1 -n1 -w "$n" --export=ALL python3 scripts/nic_sample.py "$OUT/nicsample_${name}_$n.csv" 5 $(( dur_total + 10 )) > /dev/null 2>&1 & SAMPLERS+=($!); done
  for n in "${NODES[@]}"; do on_node "$n" nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader | sed "s/^/[$name gpu-apps $n] /" | head -8; done
  local t1; t1=$(date +%F' '%T)
  for k in $(seq 1 $NCOMP); do [ "${specs[$k]:--}" != "-" ] && { "$SPY" $SG/tenant_trace_client.py --url "${LBURL[$k]}" --tokenizer "$MODEL" --tag "${name}_B$k" --tenants "[${specs[$k]}]" --out "$OUT/${name}_B$k.csv" > "$OUT/${name}_B$k.client.log" 2>&1 & pids+=($!); }; done
  if [ "${specs[0]}" != "-" ]; then "$SPY" $SG/tenant_trace_client.py --url "${LBURL[0]}" --tokenizer "$MODEL" --tag "$name" --tenants "[${specs[0]}]" --out "$OUT/$name.csv" 2>&1 | tail -3; rc=${PIPESTATUS[0]}; fi
  for p in "${pids[@]}"; do wait "$p" || rc=$?; done
  for k in $(seq 1 $NCOMP); do [ -f "$OUT/${name}_B$k.client.log" ] && tail -1 "$OUT/${name}_B$k.client.log"; done
  manifest "cond_$name" "$N0,$N1" "$t1" $rc "rep=$REP A=$A_VAR B=${specs[1]:0:12}"
  sleep 3; save_logs "$name"; nic_counters "$name" after
  for p in "${SAMPLERS[@]}"; do kill "$p" 2>/dev/null; done; for n in "${NODES[@]}"; do on_node "$n" bash -c "pkill -u $USER -f nic_sample.py" || true; done
}
# ---- variants of A's stack: chunked prefill 2048 (the same-cost anchor) and 8192, each with layer pipelining off and on; per variant:
# A alone (unpaced, same engine: the matched control), three natural competitors, three aligned competitors.  No paced reference here (no DNF
# patch on the fork venv): lateness is measured against the same-engine alone run, absolute TTFT per prompt class is the primary readout.
for var in c2048_lp0:2048:0 c2048_lp1:2048:1 c8192_lp0:8192:0 c8192_lp1:8192:1; do
  IFS=: read -r vname cps lp <<< "$var"
  launch_A "$vname" "$cps" "$lp" || { manifest "launch_A_$vname" "$N0,$N1" "$(date +%F' '%T)" 1 "A launch failed"; continue; }
  pip=$(srun --overlap -N1 -n1 -w "$N0" bash -c "ip -4 -o addr show ib0 | awk '{print \$4}' | cut -d/ -f1 | head -1")
  run_cond "alone_$vname" "$A_SPEC" - - -
  run_cond "nat3_$vname" "$A_SPEC" "$B1N" "$B2N" "$B3N"
  run_cond "ali3_$vname" "$A_SPEC" "$B1A" "$B2A" "$B3A"
  curl -s -m 5 "http://$pip:30000/metrics" | grep -E "layer_group|kv_transfer" > "$OUT/metrics_A_$vname.txt"
  stop_A
done
stop_all
log "p4 $PLAN done"
