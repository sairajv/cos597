"""p3_theory.py — Phase III: two classical-theory checks on the existing data (no GPU).

(a) Kingman / G/G/1 view of the KV-sender FIFO (plan `rate`, chunk 8192): the sender is one server; under the 4-QP neighbour its service
    time per transfer roughly doubles (1.15 GB at 2.7 instead of 6 GB/s).  Utilisation rho = lambda x E[S] with lambda = request rate and
    E[S] = mean KV transfer time; Kingman's approximation W ~ rho/(1-rho) x (ca^2 + cs^2)/2 x E[S] says the mean queueing wait grows as
    rho/(1-rho), which is why the tail grows faster than the median with load.  We compare the ratio of mean sender waits (contended vs
    isolated) with the Kingman ratio at each rate.  Inputs: p3_rate_r*_c8192_requests.csv (kv_wait_est_ms = KV stage - on-wire time,
    the sender-queue + decode-admission wait; kv_total_ms = on-wire time).
(b) Critical path (PERT/CPM) of the first token near capacity: per request, the stages received -> forward entry (admission), forward,
    KV (prefill finished -> decode entry), decode-side (decode entry -> first token).  A request is "communication-bound" when the KV
    stage's growth under the neighbour exceeds the decode-side slack it had in isolation; the fraction of such requests per rate is the
    fraction for which protecting the transfer can matter at all (slack-stealing view).  Inputs: the same tables plus the stage columns.
Outputs: processed_results/p3_theory.md
"""
import os, sys, glob, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_common import PROC, RAW
from p2_common import load_condition
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P3 = f"{REPO}/results/della_p3"
md = ["# Classical-theory checks (Phase III)\n"]
# ---- (a) Kingman
rows = []
for r in ("0.5", "1.0", "2.0", "3.0"):
    if r == "1.0": f = f"{P3}/processed_results/p3_replicate_excl_requests.csv"; cond_mt, cond_iso = "D_nicqp4", "B_half"
    else: f = f"{P3}/processed_results/p3_rate_r{r}_c8192_requests.csv"; cond_mt, cond_iso = f"D_nicqp4_r{r}_c8192", f"B_half_r{r}_c8192"
    if not os.path.exists(f): continue
    R = pd.read_csv(f); mt = R[R["cond"] == cond_mt]
    lam = float(r); ES_iso = mt["kv_total_base_ms"].mean() / 1e3; ES_mt = mt["kv_total_ms"].mean() / 1e3
    rho_iso, rho_mt = lam * ES_iso, lam * ES_mt
    # Kingman ratio of mean waits (same arrival process, service-time variability taken as equal): [rho_mt/(1-rho_mt) E[S]_mt] / [rho_iso/(1-rho_iso) E[S]_iso]
    king = (rho_mt / max(1e-6, 1 - rho_mt) * ES_mt) / (rho_iso / max(1e-6, 1 - rho_iso) * ES_iso) if rho_mt < 1 else np.inf
    w_iso = mt["kv_wait_est_ms"].where(mt["kv_wait_est_ms"] > 0, 0).mean(); w_mt = (mt["kv_stage_ms"] - mt["kv_total_ms"]).clip(lower=0).mean()
    base_w = (R[R["cond"] == cond_iso]["kv_stage_ms"] - R[R["cond"] == cond_iso]["kv_total_ms"]).clip(lower=0).mean() if (R["cond"] == cond_iso).any() else np.nan
    rows.append(dict(rate=lam, ES_iso_ms=ES_iso * 1e3, ES_mt_ms=ES_mt * 1e3, rho_iso=rho_iso, rho_mt=rho_mt, kingman_wait_ratio=king, meas_wait_iso_ms=base_w, meas_wait_mt_ms=w_mt, meas_wait_ratio=w_mt / base_w if base_w and base_w > 0 else np.nan,
                     meas_p90_excess_ms=mt["delta_first_ms"].quantile(.9), meas_med_excess_ms=mt["delta_first_ms"].median()))
K = pd.DataFrame(rows)
md += ["## (a) The KV-sender FIFO as a single-server queue (chunk 8192, 4-QP neighbour)\n", "E[S] = mean on-wire time of a transfer (all requests), rho = rate x E[S]; the measured wait is the KV stage minus the on-wire time (sender queue + decode admission), isolated vs contended.  Kingman's rho/(1-rho) scaling predicts the growth of the mean wait with load; it is an approximation for a FIFO with these arrivals.\n", K.to_string(index=False, float_format=lambda x: f"{x:.2f}"), ""]
# ---- (b) critical path near capacity
rows = []
for r in ("0.5", "2.0", "3.0"):
    D = f"{P3}/raw_results/p3_rate"
    for c in (8192, 2048):
        mt = load_condition(f"D_nicqp4_r{r}_c{c}", D); iso = load_condition(f"B_half_r{r}_c{c}", D)
        if mt is None or iso is None: continue
        iso = iso.set_index(["tenant", "idx"]); mt = mt.set_index(["tenant", "idx"]); j = mt.join(iso, rsuffix="_iso", how="inner")
        dec_iso = j["ttft_ms_iso"] - (j["wait_sched_ms_iso"] + j["forward_ms_iso"] + j["kv_stage_ms_iso"])   # decode-side time in isolation (slack a later KV can eat)
        dec_mt = j["ttft_ms"] - (j["wait_sched_ms"] + j["forward_ms"] + j["kv_stage_ms"])
        dkv = j["kv_stage_ms"] - j["kv_stage_ms_iso"]
        comm_bound = dkv > dec_iso.clip(lower=0)                                            # the KV growth exceeds the decode-side slack -> reaches the first token
        delta = j["ttft_ms"] - j["ttft_ms_iso"]
        # decode-slack rule as a predictor of the violation fraction: a request violates delta iff it is communication-bound and its KV growth exceeds delta
        pred50 = float(((dkv > dec_iso.clip(lower=0)) & (dkv > 50)).mean()); meas50 = float((delta > 50).mean()); pred100 = float(((dkv > dec_iso.clip(lower=0)) & (dkv > 100)).mean()); meas100 = float((delta > 100).mean())
        rows.append(dict(rate=float(r), chunk=c, n=len(j), kv_growth_med=dkv.median(), decode_slack_iso_med=dec_iso.median(), decode_side_mt_med=dec_mt.median(), frac_comm_bound=float(comm_bound.mean()), rule_viol50=pred50, meas_viol50=meas50, rule_viol100=pred100, meas_viol100=meas100,
                         excess_med_comm_bound=delta[comm_bound].median() if comm_bound.any() else np.nan, excess_med_other=delta[~comm_bound].median() if (~comm_bound).any() else np.nan, viol50_comm_bound=float((delta[comm_bound] > 50).mean()) if comm_bound.any() else np.nan, viol50_other=float((delta[~comm_bound] > 50).mean()) if (~comm_bound).any() else np.nan))
Cp = pd.DataFrame(rows)
md += ["## (b) Critical path of the first token: when does the KV delay reach the token? (plan rate, 4-QP neighbour)\n", "kv_growth = KV stage under the neighbour minus isolated; decode_slack_iso = decode-side time in the isolated run (decode entry -> first token); a request is communication-bound when its KV growth exceeds that slack.  Protecting the transfer can only help the communication-bound fraction.\n", Cp.to_string(index=False, float_format=lambda x: f"{x:.2f}"), ""]
open(f"{PROC}/p3_theory.md", "w").write("\n".join(md)); print("\n".join(md))
