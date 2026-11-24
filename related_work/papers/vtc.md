# VTC — Fairness in Serving Large Language Models (Virtual Token Counter)
- **Citation:** Ying Sheng, Shiyi Cao, Dacheng Li, Banghua Zhu, Zhuohan Li, Danyang Zhuo, Joseph E. Gonzalez, Ion Stoica. 18th USENIX Symposium on Operating Systems Design and Implementation (OSDI 24), pp. 965-988 (venue and pages from the USENIX presentation page). arXiv:2401.00588v2 (v1 31 Dec 2023, v2 5 Jun 2024). Code: https://github.com/Ying1123/VTC-artifact (not fetched).
- **Links:** https://arxiv.org/abs/2401.00588 ; https://arxiv.org/html/2401.00588 ; https://www.usenix.org/conference/osdi24/presentation/sheng
- **Verification status:** Full text read 2026-11-24 (arXiv v2 HTML): Sections 1-7 in full, Appendix B and C in full, Appendix A (proofs) skimmed and not checked. Figures are images and were not inspected; numbers below come from the text and Tables 2-6. FairInference's statements about VTC were re-read in FairInference v1 HTML (Secs. 1, 2.3, 7, 8; Tables 1, 4, 7) on the same day. The artifact repository was not fetched.

## Problem it solves
FCFS scheduling in LLM serving engines gives no isolation: "a client sending a disproportionate number of requests can negatively impact the service of all the other clients sharing the same server" (Sec. 1). The common fix, a per-client requests-per-minute limit, wastes capacity when the system is idle. Classical fair queueing cannot be applied directly because (i) output length is unknown when a request is scheduled, (ii) input and output tokens cost different amounts, and (iii) the server's token-rate capacity varies with the batch mix (Secs. 1, 2.3).

## Main abstraction
**Service is measured in weighted tokens.** "W(t1,t2) = w_p * n_p(t1,t2) + w_q * n_q(t1,t2)" where n_p, n_q are processed input and generated output tokens and w_p, w_q their weights (Sec. 3.1). The evaluation uses w_p = 1, w_q = 2 "following OpenAI pricing" (Sec. 5.1). A general cost function h(n_p, n_q) is allowed (Secs. 3.1, 4.2).

**Fairness = max-min fairness over that service** (Sec. 3.2), stated as three properties of an idealised system:
1. Backlogged clients: two clients continuously backlogged over an interval "should receive the same service during this interval".
2. Non-backlogged clients: a backlogged client "should not receive less service than another client" that is not continuously backlogged.
3. Work conservation: "As long as there are requests in the queue, the server should not be idle."

The formal target (Definition 4.2): a schedule is fair with bound delta if for any two clients backlogged over [t1, t2), |W_f(t1,t2) - W_g(t1,t2)| <= delta. Note that this "delta" is a **service-difference bound in weighted tokens**, unrelated to the delay bound delta of Delta Fair Sharing / FairInference.

## Mechanism
Algorithm 2 (Sec. 4.1), layered on continuous batching:
- One virtual counter c_i per client. When a new minibatch can be admitted, repeatedly pick the queued request of the client with the smallest counter until memory is full; charge w_p x input length at admission (line 24); after every decode step charge w_q per running request of that client (line 30).
- **Counter lift:** when a client with no queued requests submits one, its counter is raised to the minimum counter among queued clients (or to the last departing client's counter if the queue was empty), so that "the credits for a client are utilized immediately and cannot be carried over or accumulated".
- It "only manipulates the dispatch order and does not reject a request if it can fit in the batch", hence "(mostly) work-conserving". There is no preemption: "a request only leaves the batch when it generates an EOS token or reaches the pre-defined maximum number of generated tokens" (Sec. 2.1).
- Variants: weighted VTC (divide the charge by a client weight, Sec. 4.3), VTC with output-length prediction (Sec. 4.4, Appendix B.3).

The resource being scheduled is **admission order into the running batch of one serving engine**, i.e. GPU compute/memory of one server as seen through token counts. Implementation: about 100 lines on top of S-LoRA (Sec. 5.1).

**Guarantees (Sec. 4.1):**
- Lemma 4.3: max_i c_i - min_i c_i <= max(w_p * L_input, w_q * M) among queued clients, where L_input is the maximum input length and M the maximum number of tokens that fit in a running batch.
- Theorem 4.4: for backlogged f, g: |W_f - W_g| <= 2 * max(w_p * L_input, w_q * M), independent of interval length.
- Theorem 4.8: any work-conserving, non-preemptive scheduler has some arrival sequence with |W_f - W_g| >= w_q * M; hence the "2x tight" claim in the abstract.
- Theorem 4.9: a backlogged client receives at least W_g - 4U of any other client's service (U is the bound of Lemma 4.3).
- Theorem 4.11 (the only latency statement): if client f is not backlogged and has nothing running at t1, its next request r_f is dispatched within D(r_f) - A(r_f) <= 2 * (n-1) * max(w_p * L_input, w_q * M) / a, where n is the number of clients and a a lower bound on server capacity. Remark 4.12: "The bound in Theorem 4.11 is irrelevant to the request rate of others, giving an upper bound for latency against ill-behavior clients."
- Theorem 4.13: a client that requests less than T/n - 5U of the total service has all its requests dispatched.

## Evaluation
- **Setup (Sec. 5.1):** implemented in S-LoRA (LightLLM backbone, continuous batching, PagedAttention). Synthetic and real workloads: Llama-2-7b on one A10G (24 GB) with a KV-cache pool of 10000 tokens. Ablation: Llama-2-13b on one A100 (80 GB) with pools of 35000 and 65000 tokens.
- **Baselines:** FCFS, per-client RPM limit, Least Counter First (VTC without the counter lift); plus VTC(predict) and VTC(oracle).
- **Metrics (Sec. 5.1):** service per client over a sliding window (T = 30 s), maximum accumulated service difference, and "response time", defined as "the average first token latency of the requests sent by client i during the time window". No percentile latency is reported anywhere (I searched the text for "p99", "percentile", "tail": no occurrences).
- **Synthetic (Sec. 5.2, Figs. 3-10):** two or three clients, mostly 256-token inputs and outputs, rates of 15-480 requests per minute. Fig. 3: two overloaded clients receive equal service under VTC, not under FCFS. Fig. 4: two under-share clients are served immediately while a third consumes the remainder. Fig. 9 ("Isolation"): client 1 at 30 requests/min while client 2's rate ramps up; "the response time of requests from client 1 is roughly unchanged".
- **Real trace (Sec. 5.3, Figs. 11-14, Table 2):** LMSYS Chatbot Arena trace, each of 27 served models treated as a client, 10 minutes at 210 requests/min. Table 2 (max service difference / throughput in tokens/s): FCFS 759.97 / 777; LCF 750.49 / 778; VTC 368.40 / 779; VTC(predict) 365.47 / 773; VTC(oracle) 329.46 / 781; RPM(5) 143.86 / 340; RPM(20) 446.76 / 694; RPM(30) 693.66 / 747. So VTC halves the service difference at FCFS throughput, while a strict RPM limit lowers the difference further but loses more than half the throughput.
- **Ablation (Sec. 5.4, Fig. 15):** a larger memory pool (65000 vs 35000) and longer requests increase the variation of the service difference, consistent with Theorem 4.4's dependence on M.
- **Appendix B:** weighted VTC with weights 1:2:3:4 gives service in those ratios (Fig. 16); a profiled quadratic cost function (B.2, Tables 3-4); length prediction reduces the 2-client maximum difference from 192.88 to 33.98 (+/-50% predictor) and 5.87 (oracle) (Table 5).

## Relation to our work
VTC is the baseline notion of fairness that FairInference argues is insufficient, and FairInference's argument is the reason our project uses a latency-relative definition. FairInference's own statements:
- "Existing work on fair LLM serving, such as VTC ..., DLPM ..., and FairServe ..., targets performance isolation by using fair queuing and batching to equalize throughput across clients over time. However, optimizing for throughput and defining fairness in terms of throughput over long periods of time, has a significant drawback. These systems can arbitrarily delay individual requests, causing latency spikes for well-behaved clients whose resource usage remains below their fair share." (FairInference Sec. 1)
- "in prioritizing throughput, they overlook degradations to token-level latencies ... In VTC and DLPM, a single high-demand client can increase another client's TTFT by up to an order of magnitude, only ~25% better than SGLang" (FairInference Sec. 2.3).
- Measured (ledger row 8): FairInference Table 1, relative to FairInference at delta = 1 s: VTC TTFT 28x, TBT 3.1x, TTLT 18x (plain SGLang 66x / 1.8x / 41x). Table 4 (Workload 2, p99): VTC TTFT 92.5 s versus 0.90 s for a static partition (103x). Table 7 (macrobenchmark, p99): VTC TTFT 171 s.
- FairInference Sec. 8: these systems "do not provide strict token-level latency guarantees ... under high contention from high-demand clients that trigger KV-cache evictions and require expensive state restoration."

My reading of *why* the two papers can both be right: VTC's Theorem 4.11 does bound a delay, but (a) it bounds the **dispatch** time of the next request of a non-backlogged client, not the completion time of each token; (b) the bound grows with (n-1) and with M, the full batch capacity in tokens, because nothing is preempted; (c) it is an absolute bound, not a bound relative to what the client would get in an isolated fair-share execution; (d) KV-cache eviction and restoration, FairInference's second interference source, is outside VTC's model. VTC's own evidence of latency isolation is an average first-token latency over a 30-second window on a 2-client synthetic workload (Fig. 9), whereas FairInference measures p99 TTFT/TBT/TTLT with 4-8 clients and a client that saturates the GPU. I did not find a statement in VTC that claims per-token latency isolation; the paper's stated goal is service fairness.

For our communication-path question VTC matters in two ways. First, it is the precedent for "fair service does not imply bounded latency": equal byte shares on a transfer path (which is what we measured across CUDA contexts, share = 1/(k+1)) is the transfer-path analogue of equal token service, and by the same argument it does not by itself bound a tenant's transfer completion time. Second, VTC accounts service only in tokens processed by the engine; bytes moved between a prefill and a decode worker are not part of its cost function.

## What it already solves — do NOT claim as novel
- Defining LLM-serving fairness as max-min fairness over a weighted input/output token cost, and noting that request-count fairness (RPM) is both unfair and not work-conserving.
- A work-conserving, non-preemptive, token-granularity fair scheduler with a proved service-difference bound and a matching lower bound within 2x.
- The counter-lift rule that prevents idle clients from banking credit.
- A dispatch-delay bound for under-share clients that is independent of other clients' request rates (Theorem 4.11).
- Weighted (tiered) fairness and pluggable cost functions.
- The observation that the fairness bound loosens as batch memory M grows, and that preemption or per-client memory caps would tighten it at a utilization cost (Remark 4.7, Appendix C.3).

## What remains unanswered (relative to our question)
- No per-token (TTFT/TBT/TTLT) guarantee and no isolation baseline; latency is evaluated only as a windowed average of first-token latency.
- Single engine, single GPU. Multi-engine operation is future work: "we will have a central request dispatcher where we can keep the token counter ... The bound now is dependent on the total memory capacity of all the serving engines ... raising the problem of counter synchronization" (Appendix C.3).
- No communication resource of any kind. I searched the full text for "disaggreg", "transfer", "network", "RDMA", "NIC", "KV cache": "network" appears only as the fair-queueing analogy and in references; "KV cache" appears only as the memory pool size; "disaggreg", "transfer" (as data movement), "RDMA", "NIC" do not appear. So VTC neither helps nor hurts on the transfer path; a token-fair admission order says nothing about how the resulting KV transfers contend.
- Whether token-count fairness at admission correlates with fair use of the transfer path: a tenant with long prompts and short outputs has a small weighted-token cost per KV byte moved, so equal token service could mean very unequal transfer load. This is our inference; no paper read here measures it.

## Relevant sections and figures
- Sec. 2.2-2.3: fair queueing background and why SFQ/DRR do not apply directly.
- Sec. 3.1-3.2: service measure and the three fairness properties.
- Sec. 4.1, Algorithm 2, Lemma 4.3, Theorems 4.4, 4.8, 4.9, 4.11, 4.13, Remarks 4.5-4.7, 4.12.
- Sec. 5.1 (setup, metrics), Sec. 5.2 (Figs. 3-10, esp. Fig. 9 isolation), Sec. 5.3 (Table 2, Figs. 12-14), Sec. 5.4 (Fig. 15).
- Appendix C.1 (general integration, conflict with cache-aware scheduling), C.3 (preemption, distributed VTC, autoscaling).
- FairInference Secs. 1, 2.3, 8 and Tables 1, 4, 7 for the critique and the measured VTC latencies.

## Claims that still require verification
- UNVERIFIED: the proofs in Appendix A (skimmed only).
- UNVERIFIED: plotted values in Figs. 3-19; only text and tables were read.
- UNVERIFIED: how FairInference re-implemented VTC inside SGLang v0.3.0 (FairInference Sec. 6 says its fork "is consistent with prior work (Sheng et al., 2024b; Cao et al., 2025)"); the 28x / 103x TTFT figures are FairInference's measurements of that port under its own workloads, not numbers from the VTC paper.
- Our inference, not a claim of either paper: the four-point explanation above of why Theorem 4.11 does not give latency isolation in FairInference's sense.
- Our inference: that equal-share behaviour on a transfer path is "the analogue" of token-service fairness. It is an analogy to motivate measurement, not an established equivalence.
