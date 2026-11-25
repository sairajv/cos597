#!/bin/bash
#SBATCH --job-name=dnf-d-fairness
#SBATCH --account=mpmilano
#SBATCH --constraint=gpu80
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:2
#SBATCH --mem=160G
#SBATCH --time=02:30:00
#SBATCH --output=/scratch/gpfs/MPMILANO/sv4318/dnf_runs/slurm-%x-%j.out
# Phase D3/D4: the well-behaved tenant A's request trace replayed against a two-node SGLang P/D stack
# (prefill node 0 GPU 0, decode node 1 GPU 0) under conditions:
#   alone        A's trace alone (uncontended)
#   nic1 / nic4  A's trace while 1 / 4 synthetic transfer flows (xnode_tenants, GPU 1 of each node, same direction prefill->decode)
#                saturate the NIC: pure communication interference, separate GPUs
#   tenantB      A's trace plus a second inference tenant B (long prompts, high rate) through the same stack:
#                real multi-tenant execution (compute + KV transfer contention)
#   nic1h        as nic1 with a host-staged competitor (NCCL_NET_GDR_LEVEL=LOC); nicburst: competitor bursts 50 ms on / 50 ms off
#   alone2       repeat of alone at the end (drift check).  Prompts are unique per condition (RUN_NONCE in the client).
# Server logs with --enable-request-time-stats-logging are copied per condition so that analysis/pd_fairness.py can
# split TTFT into prefill / KV transfer / decode per request.  DNF_PD_MODEL=8b uses Qwen3-8B (default: Qwen2.5-0.5B).
source "$(dirname "$(scontrol show job "$SLURM_JOB_ID" | awk -F= '/Command=/{print $2}' | head -1)")/common.sh"
cd "$REPO"; cancel_twins; ENVF=$(record_job_env); log "allocation: $N0 $N1 ($ENVF)"
export DNF_PYTHON DNF_SGLANG_PYTHON
HCA=$(grep -h -oE 'mlx5_[0-9]+' "environment/della/$N0/rdma-link.txt" 2>/dev/null | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
export DNF_IB_HCA=${DNF_IB_HCA_OVERRIDE:-${HCA:-$DNF_IB_HCA}}
MODEL=$RQ10_MODEL; [ "${DNF_PD_MODEL:-small}" = 8b ] && MODEL=$RQ10_MODEL_8B
OUT=$ROOT/raw_results/pd_fair${DNF_PD_SUFFIX:-}; mkdir -p "$OUT"
export PD_PREFILL_NODE=$N0 PD_DECODE_NODE=$N1 PD_PREFILL_GPU=0 PD_DECODE_GPU=0 PD_IB_DEVICE=$DNF_IB_HCA PD_BACKEND=${DNF_PD_BACKEND:-mooncake} PD_TAG=pdfair_${DNF_PD_BACKEND:-mooncake}${DNF_PD_SUFFIX:-} PD_MODEL=$MODEL
export PD_EXTRA_ARGS=${PD_EXTRA_ARGS:---mem-fraction-static 0.7 --attention-backend triton --sampling-backend pytorch}
SG=serving/sglang; SPY=$DNF_SGLANG_PYTHON
# --- traces. A: well-behaved, Poisson 1 req/s, prompts 512/2048/8192 tokens cycled, 48 output tokens, 90 s.
#              B: heavy, Poisson 2 req/s, 16k-token prompts (2.3 GB of KV each with Qwen3-8B; 190 MB with the 0.5B model), 8 output tokens.
DUR=${DNF_PD_DUR:-90}
A_SPEC='{"name":"A","rate_rps":1.0,"duration_s":'$DUR',"prompt_tokens":[512,2048,8192],"max_tokens":48,"seed":11,"concurrency_cap":16}'
B_SPEC='{"name":"B","rate_rps":'${DNF_PD_B_RPS:-2.0}',"duration_s":'$DUR',"prompt_tokens":['${DNF_PD_B_LEN:-16384}'],"max_tokens":8,"seed":22,"concurrency_cap":32}'
t0=$(date +%F' '%T)
LB_URL=$(bash $SG/pd_launch_xnode.sh start 2>&1 | tee "$OUT/launch.out" | tail -1)
[[ "$LB_URL" == http* ]] || { manifest pd_launch "$N0,$N1" "$t0" 1 "LAUNCH FAILED"; bash $SG/pd_launch_xnode.sh stop; exit 1; }
manifest pd_launch "$N0,$N1" "$t0" 0 "backend=$PD_BACKEND model=$MODEL"
{ echo "backend=$PD_BACKEND ib_device=$PD_IB_DEVICE model=$MODEL"; echo "prefill $N0 GPU $PD_PREFILL_GPU; decode $N1 GPU $PD_DECODE_GPU"; for n in "${NODES[@]}"; do echo "== $n topo"; on_node "$n" nvidia-smi topo -m | sed -n 1,5p; on_node "$n" bash -c 'echo nvidia_peermem=$(lsmod | grep -c nvidia_peermem); grep -h -oE "mlx5_[0-9]+ .*" /dev/null; for d in /sys/bus/pci/devices/*; do v=$(cat $d/vendor); [ "$v" = 0x10de -o "$v" = 0x15b3 ] && echo "$(basename $d) vendor=$v numa=$(cat $d/numa_node)"; done'; done; env | grep -E '^(MC_|MOONCAKE|UCX_|NCCL_|SGLANG_|PD_)' | sort; } > "$OUT/path_record.txt" 2>&1
# warm-up: every prompt length once
"$SPY" $SG/tenant_trace_client.py --url "$LB_URL" --tokenizer "$MODEL" --tag warm --tenants '[{"name":"A","period_s":2,"duration_s":9,"prompt_tokens":[512,2048,8192,16384],"max_tokens":8,"seed":1}]' --out "$OUT/warm.csv" 2>&1 | tail -3
mark_logs() { for s in prefill decode; do wc -l < "$ROOT/logs/${PD_TAG}_$s.log" > "$OUT/.mark_$s"; done; }
nic_counters() {  # nic_counters <name> <before|after>: port counters of both nodes (bytes on the wire = 4 x port_*_data)
  for n in "${NODES[@]}"; do on_node "$n" bash -c 'for p in /sys/class/infiniband/*/ports/*; do echo "'"$n"' $(basename $(dirname $(dirname $p))) xmit_data=$(cat $p/counters/port_xmit_data) rcv_data=$(cat $p/counters/port_rcv_data) xmit_pkts=$(cat $p/counters/port_xmit_packets) rcv_pkts=$(cat $p/counters/port_rcv_packets) xmit_wait=$(cat $p/counters/port_xmit_wait 2>/dev/null)"; done'; done > "$OUT/nic_$1_$2.txt"
}
save_logs() { for s in prefill decode; do tail -n +$(( $(cat "$OUT/.mark_$s") + 1 )) "$ROOT/logs/${PD_TAG}_$s.log" > "$OUT/$1_$s.log"; done; }
run_cond() {  # run_cond <name> <tenants_json> [bg_cfg_json]
  local name=$1 spec=$2 bg=${3:-}; local bpid=""
  banner "condition $name"; mark_logs; nic_counters "$name" before
  if [ -n "$bg" ]; then
    echo "$bg" > "$OUT/bg_$name.json"
    srun --nodes=2 --ntasks=2 --ntasks-per-node=1 --export=ALL --overlap "$DNF_PYTHON" benchmarks/xnode/xnode_tenants.py --config "$OUT/bg_$name.json" --out "$OUT/bg_$name" --t0 $(( $(date +%s) + 25 )) > "$OUT/bg_$name.log" 2>&1 &
    bpid=$!; sleep 35
  fi
  for n in "${NODES[@]}"; do on_node "$n" nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader | sed "s/^/[$name gpu-apps $n] /"; done
  local t1; t1=$(date +%F' '%T)
  "$SPY" $SG/tenant_trace_client.py --url "$LB_URL" --tokenizer "$MODEL" --tag "$name" --tenants "$spec" --out "$OUT/$name.csv" 2>&1 | tail -4
  manifest "cond_$name" "$N0,$N1" "$t1" $? "$spec"
  if [ -n "$bpid" ]; then wait $bpid 2>/dev/null; fi
  sleep 3; save_logs "$name"; nic_counters "$name" after
  paste -d' ' "$OUT/nic_${name}_before.txt" "$OUT/nic_${name}_after.txt" | awk '{split($3,a,"=");split($10,b,"="); split($4,c,"=");split($11,d,"="); printf "[%s nic %s %s] xmit %.1f MB  rcv %.1f MB on the wire\n", "'"$name"'", $1, $2, (b[2]-a[2])*4/1e6, (d[2]-c[2])*4/1e6}' 
  for n in "${NODES[@]}"; do on_node "$n" bash -c "pkill -u $USER -f xnode_tenants.py; pkill -u $USER -f multiprocessing.spawn; sleep 1; nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | grep -v sglang | sed 's/^/[$name stray $n] /'" || true; done
}
GB=1073741824; BGDUR=$(( DUR + 40 ))
BG1='{"_duration_s":'$BGDUR',"_label":"1 flow 1GB continuous","_env":{"NCCL_NET_GDR_LEVEL":"SYS","NCCL_P2P_DISABLE":"1","NCCL_SHM_DISABLE":"1","NCCL_IB_HCA":"'$DNF_IB_HCA'"},"B":{"pattern":"continuous","bytes":'$GB',"src_gpu":1,"dst_gpu":1}}'
BG4='{"_duration_s":'$BGDUR',"_label":"4 flows 1GB continuous","_env":{"NCCL_NET_GDR_LEVEL":"SYS","NCCL_P2P_DISABLE":"1","NCCL_SHM_DISABLE":"1","NCCL_IB_HCA":"'$DNF_IB_HCA'"},"B":{"pattern":"continuous","bytes":'$GB',"flows":4,"src_gpu":1,"dst_gpu":1}}'
# host-staged competitor (NCCL default on these nodes) and a bursty competitor at 50 % duty: does the competitor's mechanism or burstiness matter?
BG1H='{"_duration_s":'$BGDUR',"_label":"1 flow 1GB continuous, host-staged","_env":{"NCCL_NET_GDR_LEVEL":"LOC","NCCL_NET_GDR_READ":"0","NCCL_P2P_DISABLE":"1","NCCL_SHM_DISABLE":"1","NCCL_IB_HCA":"'$DNF_IB_HCA'"},"B":{"pattern":"continuous","bytes":'$GB',"src_gpu":1,"dst_gpu":1}}'
BGBURST='{"_duration_s":'$BGDUR',"_label":"1 flow 1GB bursts 50 ms on / 50 ms off","_env":{"NCCL_NET_GDR_LEVEL":"SYS","NCCL_P2P_DISABLE":"1","NCCL_SHM_DISABLE":"1","NCCL_IB_HCA":"'$DNF_IB_HCA'"},"B":{"pattern":"burst","burst_s":0.05,"idle_s":0.05,"bytes":'$GB',"src_gpu":1,"dst_gpu":1}}'
BGPACED3='{"_duration_s":'$BGDUR',"_label":"1 flow 1GB continuous, paced to 3 GB/s in 64 MB chunks (large messages, 25 % load)","_env":{"NCCL_NET_GDR_LEVEL":"SYS","NCCL_P2P_DISABLE":"1","NCCL_SHM_DISABLE":"1","NCCL_IB_HCA":"'$DNF_IB_HCA'"},"B":{"pattern":"continuous","bytes":'$GB',"pace_gbps":3.0,"chunk":67108864,"src_gpu":1,"dst_gpu":1}}'
BGSMALL='{"_duration_s":'$BGDUR',"_label":"1 flow continuous 4 MB transfers (neighbour with bounded messages)","_env":{"NCCL_NET_GDR_LEVEL":"SYS","NCCL_P2P_DISABLE":"1","NCCL_SHM_DISABLE":"1","NCCL_IB_HCA":"'$DNF_IB_HCA'"},"B":{"pattern":"continuous","bytes":4194304,"src_gpu":1,"dst_gpu":1}}'
BGQP4='{"_duration_s":'$BGDUR',"_label":"1 flow 1GB continuous with NCCL_IB_QPS_PER_CONNECTION=4 (lane multiplication)","_env":{"NCCL_NET_GDR_LEVEL":"SYS","NCCL_P2P_DISABLE":"1","NCCL_SHM_DISABLE":"1","NCCL_IB_HCA":"'$DNF_IB_HCA'","NCCL_IB_QPS_PER_CONNECTION":"4"},"B":{"pattern":"continuous","bytes":'$GB',"src_gpu":1,"dst_gpu":1}}'
# conditions: DNF_PD_CONDS=alone+nic1+... (sbatch --export splits on commas); default = the seven of the 0.5B/8B rounds
CONDS=${DNF_PD_CONDS:-alone+nic1+nic1h+nicburst+nic4+tenantB+alone2}; CONDS=${CONDS//[+:,]/ }
for c in $CONDS; do
  case $c in
    alone|alone2|alone3) run_cond "$c" "[$A_SPEC]" ;;
    nic1)     run_cond nic1     "[$A_SPEC]" "$BG1" ;;
    nic1h)    run_cond nic1h    "[$A_SPEC]" "$BG1H" ;;
    nicburst) run_cond nicburst "[$A_SPEC]" "$BGBURST" ;;
    nic4)     run_cond nic4     "[$A_SPEC]" "$BG4" ;;
    nicpaced3) run_cond nicpaced3 "[$A_SPEC]" "$BGPACED3" ;;
    nicsmall) run_cond nicsmall "[$A_SPEC]" "$BGSMALL" ;;
    nicqp4)   run_cond nicqp4   "[$A_SPEC]" "$BGQP4" ;;
    tenantB)  run_cond tenantB  "[$A_SPEC,$B_SPEC]" ;;
    *) echo "unknown condition $c" ;;
  esac
done
bash $SG/pd_launch_xnode.sh stop 2>&1 | tail -3
cp "$ROOT/logs/${PD_TAG}_launch_meta.json" "$OUT/" 2>/dev/null
log "d_fairness done"
