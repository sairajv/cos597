# Sources fetched for the related-work evidence ledger

All fetches on 2026-10-31 from the Adroit login node. "Full text read" means the complete body was downloaded and read by me (arXiv HTML converted to text with a stdlib HTML parser, or PDF text extracted with pypdf 6.21.4 installed into the scratchpad); "WebFetch summary" means only a model-generated summary of the page was obtained.

## Papers

| Paper | URL(s) fetched | Venue / year | Version | Status |
|---|---|---|---|---|
| FairInference: Token Latency Fairness (Bali, Ponnapalli, Wang, Crooks, Shenker, Zaharia) | https://arxiv.org/abs/2609.18112 ; https://arxiv.org/html/2609.18112v1 ; https://arxiv.org/pdf/2609.18112v1 | arXiv preprint, no venue listed; UC Berkeley | v1, submitted 2026-09-16 (only version) | Full text read (HTML). PDF downloaded as backup, not parsed. |
| FairBatching (Lyu, Liu, Wu, Chen) | https://arxiv.org/abs/2510.14392 ; https://arxiv.org/html/2510.14392v1 ; https://arxiv.org/pdf/2510.14392v1 | arXiv preprint, no venue listed | v1, submitted 2025-10-16 (only version) | Full text read (HTML). |
| Justitia: Software Multi-Tenancy in Hardware Kernel-Bypass Networks (Zhang, Tan, Stephens, Chowdhury) | https://www.usenix.org/conference/nsdi22/presentation/zhang-yiwen ; https://www.usenix.org/system/files/nsdi22-paper-zhang_yiwen.pdf | NSDI 2022 (pp. 1307-1326) | Final published PDF | Full text read (PDF, 21 pages incl. appendices). |
| Splitwise (Patel, Choukse, Zhang, Shah, Goiri, Maleki, Bianchini) | https://arxiv.org/abs/2311.18677 ; https://arxiv.org/html/2311.18677v2 ; https://arxiv.org/pdf/2311.18677v2 | ISCA 2024 (venue not shown on the arXiv page; comments field "12 pages, 19 figures") | v2, revised 2024-05-20 | Full text read (HTML). |
| DistServe (Zhong, Liu, Chen, Hu, Zhu, Liu, Jin, Zhang) | https://arxiv.org/abs/2401.09670 ; https://arxiv.org/html/2401.09670v3 ; https://arxiv.org/pdf/2401.09670v3 | OSDI 2024 (arXiv comments field) | v3, 2024-06-06 | Full text read (HTML). |
| KVDirect: Distributed Disaggregated LLM Inference (Chen, Jiang, Yu, Xu, Chao, Meng, Jiang, Xu, Liu) | https://arxiv.org/abs/2501.14743 ; https://arxiv.org/html/2501.14743 ; https://arxiv.org/pdf/2501.14743 | arXiv preprint (ByteDance / Rutgers); code https://github.com/TensorDirect/KVDirect (not fetched) | v1, dated 13 Dec 2024 on the HTML | Full text read (HTML). Found via WebSearch "KVDirect distributed disaggregated LLM inference arXiv". |
| NetKV: Network-Aware Decode Instance Selection for Disaggregated LLM Inference (Ojewale) | https://arxiv.org/abs/2606.03910 ; https://arxiv.org/html/2606.03910v1 ; https://arxiv.org/pdf/2606.03910v1 | arXiv preprint (cs.PF), National College of Ireland | v1, 2026-06-02 | Full text read (HTML). Candidate disambiguation: the WebSearch for "NetKV" also returned "An Optical KV Cache Network for Disaggregated LLM Serving" (arXiv:2610.18444) and "An Internet for the KV Cache" (arXiv:2608.01526); neither is named NetKV, so 2606.03910 was used. |
| P/D-Serve (Jin et al., Huawei, 30 authors) | https://arxiv.org/abs/2408.08147 ; https://arxiv.org/html/2408.08147v1 ; https://arxiv.org/pdf/2408.08147v1 | arXiv preprint, no venue listed | v1, 2024-08-15 (only version) | Full text read (HTML). |
| D3: Better Never than Late: Meeting Deadlines in Datacenter Networks (Wilson, Ballani, Karagiannis, Rowstron) | https://conferences.sigcomm.org/sigcomm/2011/papers/sigcomm/p50.pdf (read) ; https://microsoft.com/en-us/research/wp-content/uploads/2016/02/sigcomm11-d3.pdf (WebFetch failed: returned only a compressed PDF stream) | SIGCOMM 2011 | Conference PDF | Full text read except page 9 of 12 (pypdf "Reached maximum number of tokens per stream" even after raising the parsing budget; page 9 contains Figures 9-11 of Sec. 6.1.1). See "Choice of D3" below. |
| PDQ: Finishing Flows Quickly with Preemptive Scheduling (Hong, Caesar, Godfrey) | https://conferences.sigcomm.org/sigcomm/2012/paper/sigcomm/p127.pdf (read) ; https://arxiv.org/abs/1206.2057 (WebFetch summary of abstract page) | SIGCOMM 2012 | Conference PDF; arXiv tech-report version is v2, 2012-06-12 | Full text read (PDF). |
| pFabric: Minimal Near-Optimal Datacenter Transport (Alizadeh, Yang, Sharif, Katti, McKeown, Prabhakar, Shenker) | https://conferences.sigcomm.org/sigcomm/2013/papers/sigcomm/p435.pdf | SIGCOMM 2013 | Conference PDF | Full text read (PDF). |

### Choice of "D3"

The task listed "D3" between P/D-Serve and PDQ. Five searches for an LLM-serving paper named D3/D³ returned nothing:
WebSearch (extended) "D3 disaggregated LLM inference prefill decode dataflow paper arXiv 2025"; WebSearch (extended) "D³ OR D3 LLM serving disaggregation decode paper arXiv D3:"; WebSearch (extended, arxiv/semanticscholar/openreview/acm/usenix only) "D3 disaggregated LLM inference decode arXiv 2025 OR 2026 system D3 dynamic"; WebSearch (extended) "D³ LLM inference serving paper disaggregation OR dataflow OR KV cache"; Semantic Scholar Graph API searches for "D3 disaggregated LLM inference", "D3 LLM serving prefill decode", "D^3 LLM inference dataflow" (empty results); arXiv API title search ti:"D3" AND (LLM OR "language model") (empty). Candidates surfaced by those searches that are not named D3: Nexus (2507.06608), Arrow (2505.11916), TaiChi (2508.01989), DuetServe (2511.04791), OpWeave (2609.14237), 3DLS (2607.01617), DOPO. None was adopted. Because PDQ's abstract and Sec. 2.1 evaluate against "D3" (Wilson et al., SIGCOMM 2011, the deadline-aware datacenter transport), and the task groups D3 with PDQ and pFabric, the SIGCOMM 2011 paper was used. Rows for it are labelled accordingly in the ledger.

## SGLang documentation and code

| Item | URL | Notes |
|---|---|---|
| Docs root | https://docs.sglang.ai/ -> 301 redirect -> https://docs.sglang.io/ | Root page listed no PD page (navigation is JS-rendered). |
| PD Disaggregation page | https://docs.sglang.io/docs/advanced_features/pd_disaggregation (also reached from https://docs.sglang.io/advanced_features/pd_disaggregation.html and https://docs.sglang.ai/advanced_features/pd_disaggregation.html) | Fetched 2026-10-31 with curl; full page text read (sections: Why and What, Decode allocation policy, Profiling, Router Integration, Responses API, Mooncake [Requirements, AWS EFA, IB Device Configuration, Usage, Advanced Configuration incl. NVLink, Prefill/Decode Server Configuration, Heterogeneous TP with GPU Staging Buffer], NIXL [Requirements, Usage, NIXL Backend Selection, UCX device selection], ASCEND). The Mintlify page shows no last-updated date. The page's "design details" link points back to the same page. |
| Repo directory | https://api.github.com/repos/sgl-project/sglang/contents/python/sglang/srt/disaggregation and its subdirectories ascend, base, common, encoder, fake, mooncake, mori, nixl | Listing fetched 2026-10-31. |
| Latest commits | https://api.github.com/repos/sgl-project/sglang/commits?path=python/sglang/srt/disaggregation&per_page=3 ; https://api.github.com/repos/sgl-project/sglang/commits?per_page=1 | HEAD of main at fetch: fc32cbff69, 2026-10-31T23:13:12Z. |
| Source files read (raw, main) | https://raw.githubusercontent.com/sgl-project/sglang/main/python/sglang/srt/disaggregation/{utils.py, prefill.py, decode.py, base/conn.py, common/conn.py, mooncake/conn.py, nixl/conn.py, fake/conn.py} | Grepped for layerwise, chunk, staging, batch_transfer, QUEUE_SIZE, early-send, same-node handling; relevant regions read. |
| Issue/PR search | https://api.github.com/search/issues?q=repo:sgl-project/sglang+... for "layerwise KV transfer", "layer-wise transfer disaggregation", "chunked KV transfer disaggregation", "batch transfer disaggregation mooncake", "same node PD disaggregation", "nixl disaggregation in:title" | Fetched 2026-10-31. |
| PR details | https://api.github.com/repos/sgl-project/sglang/pulls/{19931, 34905, 23515, 38309, 47025, 44615} | States at fetch: #19931 closed, not merged (2026-03-05 to 2026-10-09); #34905 open; #23515 open; #38309 open; #47025 open (created 2026-10-28, updated 2026-10-31); #44615 open. Full bodies of #47025 and #23515 read. |

## Model configs (Hugging Face)

| Repo | URL | Result |
|---|---|---|
| NousResearch/Meta-Llama-3-8B | https://huggingface.co/NousResearch/Meta-Llama-3-8B/raw/main/config.json | HTTP 200 |
| NousResearch/Meta-Llama-3-70B | https://huggingface.co/NousResearch/Meta-Llama-3-70B/raw/main/config.json | HTTP 200 |
| Qwen/Qwen2.5-0.5B-Instruct | https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/raw/main/config.json | HTTP 200 |
| unsloth/Llama-3.2-1B-Instruct | https://huggingface.co/unsloth/Llama-3.2-1B-Instruct/raw/main/config.json | HTTP 200 (used because the meta-llama repo is gated) |
| meta-llama/Llama-3.2-1B | https://huggingface.co/meta-llama/Llama-3.2-1B/raw/main/config.json | HTTP 401, gated ("You must have access to it and be authenticated") |

## Searches run (WebSearch) and other lookups

- "KVDirect distributed disaggregated LLM inference arXiv" (extended) -> arXiv:2501.14743.
- "NetKV KV cache LLM serving network paper" (extended) -> arXiv:2606.03910 (plus non-matching candidates listed above).
- Five D3 searches listed under "Choice of D3".
- "Hong Caesar Godfrey Finishing Flows Quickly with Preemptive Scheduling PDQ SIGCOMM 2012 pdf" -> arXiv:1206.2057 and SIGCOMM PDF.
- "Wilson Ballani Karagiannis Rowstron Better Never than Late D3 SIGCOMM 2011 pdf" -> MSR PDF URL (WebFetch could not parse it) and the SIGCOMM PDF used.
- https://api.semanticscholar.org/graph/v1/paper/search (D3 queries; empty) and http://export.arxiv.org/api/query (D3 title query; empty).

## Failures and caveats

- WebFetch returns model summaries limited to 125-character quotes; it was used only for abstract pages and venue/version metadata. All claims in the ledger come from texts I downloaded and read directly.
- No pdftotext on the node; pypdf was installed into the scratchpad from the PyPI wheel. D3 page 9 could not be extracted (see above). All other PDFs extracted fully.
- The SGLang docs site exposes no revision date; the repository HEAD commit timestamp is used as the "most recent commit date" instead.
- The arXiv pages for Splitwise and FairBatching/FairInference do not state a venue; ISCA 2024 for Splitwise is from general knowledge, not from the fetched page.

## Added 2026-11-24

Sources for five additional notes in `papers/` (delta_fair_sharing.md, vtc.md, tent.md, kairos.md, amazon_bedrock_workload_management.md) and for ledger rows 69-100 (32 rows, each tagged "[added 2026-11-24]" in the paper cell). All fetches on 2026-11-24 from the Adroit login node with `curl -L`; every HTTP status below is the final status after redirects. Neither project venv has pypdf, so no PDF was parsed: papers were read from arXiv HTML converted to text with a stdlib HTML parser, which means **figures were not read** (only text, captions and tables). "Full text read" has the same meaning as above. Downloads and scripts were kept outside the repository, in the session scratchpad (ephemeral); nothing was run on GPUs or through SLURM.

### Papers

| Source | URL(s) fetched | Venue / version | Status |
|---|---|---|---|
| Delta Fair Sharing: Performance Isolation for Multi-Tenant Storage Systems (Griggs, Ponnapalli, Bali, Ma, DeLoye, Cheng, Hong, Crooks, Shenker, Stoica, Zaharia) | https://arxiv.org/abs/2601.20030 (200) ; https://arxiv.org/html/2601.20030 (200) | arXiv cs.DB, v1 2026-01-27 (only version); no venue on the page | Full text read (HTML, Secs. 1-10, Tables 1-6). |
| VTC: Fairness in Serving Large Language Models (Sheng, Cao, Li, Zhu, Li, Zhuo, Gonzalez, Stoica) | https://arxiv.org/abs/2401.00588 (200) ; https://arxiv.org/html/2401.00588 (200, serves v2) ; https://www.usenix.org/conference/osdi24/presentation/sheng (200) | OSDI 2024, pp. 965-988 (from the USENIX page); arXiv v2 2024-06-05 | Full text read (HTML): Secs. 1-7, Appendix B, C; Appendix A proofs skimmed. |
| TENT: A Declarative Slice Spraying Engine for Performant and Resilient Data Movement in Disaggregated LLM Serving (Ren, Qin, Ma, Cai, Liu, Lei, Zhu, et al., 19 authors) | https://arxiv.org/abs/2604.00368 (200) ; https://arxiv.org/html/2604.00368 (200, serves v2) ; https://madsys.cs.tsinghua.edu.cn/publication/tent-a-declarative-slice-spraying-engine-for-performant-and-resilient-data-movement-in-disaggregated-llm-serving/ (200) | arXiv cs.DC, v1 2026-04-01, v2 2026-07-24; no venue on arXiv. The MadSys page lists a November 2025 version at "The 1st Frontier AI Systems Workshop" with a different author list | Full text of arXiv v2 read (HTML, Secs. 1-7, Tables 1-4). v1 and the workshop PDF not read. |
| KAIROS: Stateful, Context-Aware Power-Efficient Agentic Inference Serving (Yuan, Chowdhury, Talati) | https://arxiv.org/abs/2604.16682 (200) ; https://arxiv.org/html/2604.16682 (200, serves v2) ; https://arxiv.org/html/2604.16682v1 (200) | arXiv cs.DC, v1 2026-04-17, v2 2026-11-10; no venue on the page | Full text of v2 read (HTML; Appendix A.2 and C skimmed). Of v1 only Appendix B was read. |
| FairInference (re-fetch, for its reference list and its statements about Delta Fair Sharing, VTC and KAIROS) | https://arxiv.org/html/2609.18112v1 (200) | as above | Secs. 1, 2.3, 2.4, 3, 8, 9, Tables 1/4/7 and the reference list re-read. |
| FairBatching (re-fetch, to check whether it cites any Kairos) | https://arxiv.org/html/2510.14392v1 (200) | as above | Full text searched for "kairos": no occurrence. |

### Mooncake (TENT documentation and code)

| Item | URL | Notes |
|---|---|---|
| Repository metadata, HEAD, file tree | https://api.github.com/repos/kvcache-ai/Mooncake (200) ; https://api.github.com/repos/kvcache-ai/Mooncake/commits?per_page=1 (200) ; https://api.github.com/repos/kvcache-ai/Mooncake/git/trees/main?recursive=1 (200) | HEAD of main at fetch: bf3b95a9c9311c479e6e296046c5f8e194a80d78, committed 2026-11-24T08:51:17Z. 3814 tree entries. |
| TENT design docs (raw, main) | https://raw.githubusercontent.com/kvcache-ai/Mooncake/main/docs/source/design/tent/{overview,qos,slice-spraying,deadline-scheduling,transport-selector,failover,metrics,hp-tcp,testing}.md (all 200) ; https://raw.githubusercontent.com/kvcache-ai/Mooncake/main/docs/source/api-reference/cpp/tent.md (200) | Read in full: overview, qos, slice-spraying, deadline-scheduling, transport-selector, failover. Grepped only: metrics, hp-tcp, testing, api-reference/cpp/tent.md. |
| TENT headers and sources (raw) | https://raw.githubusercontent.com/kvcache-ai/Mooncake/main/mooncake-transfer-engine/tent/include/tent/runtime/{qos_contract,admission_queue,receiver_credit,deadline_mlu}.h ; .../tent/include/tent/common/types.h ; .../tent/include/tent/transfer_engine.h ; and at the pinned commit https://raw.githubusercontent.com/kvcache-ai/Mooncake/bf3b95a9c9311c479e6e296046c5f8e194a80d78/mooncake-transfer-engine/tent/{src/runtime/qos_contract.cpp, src/runtime/admission_queue.cpp, src/runtime/transfer_engine_impl.cpp, src/runtime/transport_selector.cpp, src/runtime/receiver_credit.cpp, src/transfer_engine.cpp, src/transfer_engine_c.cpp, src/common/qos_metrics.cpp, src/transport/rdma/{quota,shared_quota,workers,rdma_transport}.cpp, include/tent/transport/rdma/{quota,shared_quota,bw_arbitration}.h, include/tent/runtime/{transfer_engine_impl,transport_selector}.h, include/tent/common/qos_metrics.h, tests/qos_contract_test.cpp, config/transfer-engine.json} (all 200) | Read: qos_contract.h/.cpp, types.h (Request, IntentType), shared_quota.h, qos_metrics.h and the metric computation in qos_metrics.cpp, part of qos_contract_test.cpp. The large engine files were searched with grep only. |
| Source tarball at the pinned commit | https://codeload.github.com/kvcache-ai/Mooncake/tar.gz/bf3b95a9c9311c479e6e296046c5f8e194a80d78 (200, 54.6 MB) | Used for repository-wide grep (the GitHub code-search API needs authentication and was not used). Extracted only mooncake-transfer-engine/, docs/source/, mooncake-store/include/ and mooncake-store-rs/. From it, additionally read: docs/source/performance/mooncake/tebench.md Sec. 4.1-4.2; docs/source/deployment/store-rs/multi-tenant.md (QoS parts); mooncake-store-rs/crates/mooncake-store-e2e/src/main.rs fn verify_rdma_bandwidth_isolation; tent/src/common/config_lifecycle.cpp (field table). Nothing was built or executed. |
| RFC issues | https://api.github.com/repos/kvcache-ai/Mooncake/issues/2519 (200) ; https://api.github.com/repos/kvcache-ai/Mooncake/issues/2792 (200) | #2519 "[RFC]: Deadline-aware admission & adaptive degradation for TENT transfers", created 2026-06-17, closed 2026-07-31. #2792 "[RFC]: Deadline-aware NIC bandwidth arbitration within a priority tier (horizontal QoS)", created 2026-07-08, closed 2026-07-31. Bodies read; comments not read. |

### SGLang (TENT backend)

| Item | URL | Notes |
|---|---|---|
| PR #47025 | https://api.github.com/repos/sgl-project/sglang/pulls/47025 (200) ; https://api.github.com/repos/sgl-project/sglang/pulls/47025/files?per_page=100 (200) | **State changed since 2026-10-31: closed and merged, merged_at 2026-11-13T23:20:26Z** (8 commits, +1107/-26, 8 files). Full body read; review comments not read. The README (section e) and ledger row 67, which call it open, were left untouched as instructed; ledger row 89 records the merge. |
| HEAD of main | https://api.github.com/repos/sgl-project/sglang/commits?per_page=1 (200) | d90d18da5123ba980c7932fce6e3288d5d8fc2b0, 2026-11-24T18:57:01Z (was fc32cbff69 on 2026-10-31). |
| Source files at that commit (raw) | https://raw.githubusercontent.com/sgl-project/sglang/d90d18da5123ba980c7932fce6e3288d5d8fc2b0/python/sglang/srt/{distributed/device_communicators/kv_transfer_engine.py, distributed/device_communicators/tent_transfer_engine.py, distributed/device_communicators/mooncake_transfer_engine.py, disaggregation/mooncake/conn.py, disaggregation/mooncake/transport.py, environ.py} (all 200) | kv_transfer_engine.py read in full; the others grepped for intent, priority, deadline, tenant and the relevant regions read. Since the merge, the FOREGROUND tagging moved from disaggregation/mooncake/conn.py (as in the PR diff) to disaggregation/mooncake/transport.py. |
| PD Disaggregation docs page | https://docs.sglang.io/docs/advanced_features/pd_disaggregation (200) | Searched for TENT: the page mentions `-DUSE_TENT=ON` / `MC_USE_TENT=1` only for Intel XPU builds; `SGLANG_MOONCAKE_TRANSFER_ENGINE` is not documented there (the PR's "Update documentation" box is unchecked). |

### Amazon Bedrock (vendor documentation, not peer-reviewed)

All HTTP 200. User Guide pages were fetched through their Markdown renderings (same path with `.md`):
https://docs.aws.amazon.com/bedrock/latest/userguide/{service-tiers-inference, capacity-limits-cost-optimization, scaling-throughput-best-practices, endpoints, quotas, quotas-runtime, quotas-mantle, quotas-token-burndown, quotas-increase, prov-throughput, cross-region-inference, global-cross-region-inference, latency-optimized-inference, inference, inference-how, inference-profiles, inference-profiles-support, batch-inference}.md
Other pages: https://aws.amazon.com/about-aws/whats-new/2025/11/amazon-bedrock-priority-flex-inference-service-tiers ; https://aws.amazon.com/blogs/aws/new-amazon-bedrock-service-tiers-help-you-match-ai-workload-performance-with-cost/ ; https://aws.amazon.com/bedrock/service-tiers/ ; https://aws.amazon.com/blogs/machine-learning/manage-multi-tenant-amazon-bedrock-costs-using-application-inference-profiles/ ; https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentrel08-bp03.md
Which of these were read in full and which in part is listed in the note's "Verification status". Not fetched: the pricing page, model cards, the AWS General Reference quota table, Provisioned Throughput sub-pages, the SLA, Projects/Workspaces and AgentCore documentation, builder.aws.com community posts surfaced by search.

### Disambiguation decisions

- **Delta Fair Sharing.** No search was needed: FairInference's reference list gives "Griggs et al. ... Delta fair sharing: performance isolation for multi-tenant storage systems. External Links: 2601.20030". FairInference has two bibliography entries (2026a, 2026b) with the same authors, title and arXiv id; they are treated as one paper. FairDB is the system described in that paper, not a separate publication.
- **KAIROS (judgment call).** FairInference's reference list resolves the name to arXiv:2604.16682 (Yuan, Chowdhury, Talati), so that paper was used. Caveat recorded in the note and in ledger row 90: FairInference describes KAIROS as a TTFT/TBT-deadline scheduler, which does not match this paper (a power-management system with a per-agent throughput SLO; "deadline" occurs in neither version). Candidates not chosen, from http://export.arxiv.org/api/query?search_query=ti:Kairos+AND+(all:LLM+OR+all:inference+OR+all:serving)&max_results=30 (200; abstracts only): arXiv:2508.06948 "Kairos: Low-latency Multi-Agent Serving with Shared LLMs and Excessive Loads in the Public Cloud" (not cited by FairInference or FairBatching); arXiv:2210.05889 "KAIROS: Building Cost-Efficient Machine Learning Inference Systems with Heterogeneous Cloud Resources" (pre-LLM cost/QoS); arXiv:2605.11381 "Kairos: A Scalable Serving System for Physical AI" (robotics); arXiv 2610.18457, 2510.02084, 2606.16533, 2607.26832 (unrelated). "Kairos: Preemptive Data Center Scheduling Without Runtime Estimates" (SoCC 2018) is known only from the task brief and was not fetched.
- **TENT.** Three layers are kept apart in the note and the ledger: (i) the arXiv paper v2; (ii) the Mooncake repository at commit bf3b95a9 (docs and code, which go beyond the paper: deadline scheduling, QP pools, intent policies, an un-wired tenant-keyed QoS contract, benchmark isolation metrics, and per-tenant shaping in the separate Store-RS component); (iii) SGLang PR #47025, now merged. The name is expanded as "Transfer Engine NEXT" in the Mooncake docs; the arXiv paper does not expand it.
- **Amazon Bedrock workload management.** No AWS feature, page or paper with this name was found; the phrase occurs on none of the 23 fetched AWS pages. The note documents the closest mechanisms (service tiers, quotas, Reserved tier and Provisioned Throughput, cross-Region inference, latency-optimized inference, the fair-share statements on the endpoints page). None of the papers read for this project mentions Bedrock.

### Searches run (WebSearch) and other lookups

- "TENT Mooncake transfer engine "slice spraying" declarative data movement arXiv" -> arXiv:2604.00368 and the MadSys page.
- "Amazon Bedrock service tiers Priority Standard Flex documentation" -> service-tiers User Guide page, What's New post, News Blog post.
- ""Amazon Bedrock" "workload management" inference multi-tenant" -> no item of that name; application inference profiles and scaling pages.
- "AWS blog Amazon Bedrock multi-tenant inference fairness noisy neighbor isolation how Bedrock schedules requests priority tier engineering" -> no engineering description; Well-Architected page.
- "Amazon Bedrock "workload management" LLM inference paper OR "Amazon Science" fairness scheduling tenants 2026" -> no AWS paper.
- arXiv API: http://export.arxiv.org/api/query?search_query=all:"Amazon Bedrock" AND (all:"workload management" OR all:multi-tenant OR all:fairness OR all:scheduling) (200; one unrelated hit) and search_query=abs:Bedrock AND abs:"workload management" (200; no hits).

### Failures and caveats

- No HTTP failure occurred. The limits are about depth, not access: no PDFs were parsed (no pypdf), so plots were not read; in particular TENT Fig. 13 (the only QoS isolation experiment) is known only through the text.
- WebSearch result summaries were used only to find URLs. Two of them were inaccurate against the fetched pages: one placed the Bedrock "fair-share" sentences on the scaling best-practices page (they are on the endpoints page on 2026-11-24), and one gave a partial TENT author list. All claims in the notes and ledger come from fetched pages.
- "Not referenced anywhere else" claims about Mooncake code (the QoS contract resolver) rest on a recursive grep of one commit's tarball, not on building or running the code.
- Pointers found but not read: "Multi-stage Flow Scheduling for LLM Serving" (MFS, arXiv:2603.17456), cited by Mooncake RFC #2519 as least-laxity-first scheduling across KV retrieval, collective communication and P2D transfer; Mooncake PRs/issues #1883, #2132, #2525, #2526, #2568, #2618, #2759, #2763, #2764 named in the RFCs; JITServe (NSDI 26), cited by KAIROS for TTLT. MFS in particular should be read before any novelty claim about SLO-aware transfer scheduling.
- Ledger integrity: the 68 original data rows are byte-identical to the file as found (sha256 of the first 96,471 bytes equals d8fe4385...5142 before and after); 32 rows were appended with the Python csv module, QUOTE_ALL, CRLF line endings, ASCII only. The file now has 100 data rows.

### Added by the coordinating session, 2026-11-24

| Item | URL | Status |
|---|---|---|
| Nuska: Stage-Aware Communication Scheduling for Disaggregated LLM Serving (arXiv:2603.17456v2) | https://export.arxiv.org/api/query?id_list=2603.17456 | metadata and abstract (2026-11-24, first session) |
| Nuska, full text, v2 PDF | https://arxiv.org/pdf/2603.17456v2 | **read in full on 2026-11-24 (Della session)**; text extracted with pypdf, figures not readable; note rewritten |
| arXiv identifier check for 2601.20030, 2401.00588, 2604.00368, 2604.16682, 2609.18112 | https://export.arxiv.org/api/query?id_list=<id> | titles match the notes |
| GitHub public profile lookup for the commit identity | https://api.github.com/users/sairajv | not a literature source |
| Princeton Research Computing, Della pages | https://researchcomputing.princeton.edu/systems/della and two knowledge-base pages | **HTTP 403 to automated fetch; not read** |
