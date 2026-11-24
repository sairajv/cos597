# Amazon Bedrock workload management — Amazon Bedrock service tiers, quotas and capacity options (vendor documentation; no publication of this name was found)
- **Citation:** Amazon Web Services. Amazon Bedrock User Guide pages "Service tiers for optimizing performance and cost", "Capacity and Performance", "Scaling and throughput best practices", "Inference endpoints supported by Amazon Bedrock", "Quotas for Amazon Bedrock" (with "Quotas for the bedrock-runtime endpoint", "Quotas for the bedrock-mantle endpoint", "How tokens are counted in Amazon Bedrock"), "Increase model invocation capacity with Provisioned Throughput", "Route model inference requests across AWS Regions with cross-Region inference", "Optimize model inference for latency", "Set up a model invocation resource using inference profiles"; AWS What's New, "Amazon Bedrock introduces Priority and Flex inference service tiers" (18 Nov 2025); AWS News Blog, S. Stormacq, "New Amazon Bedrock service tiers help you match AI workload performance with cost" (18 Nov 2025); AWS product page "Amazon Bedrock service tiers"; AWS Machine Learning Blog, Mazzoni et al., "Manage multi-tenant Amazon Bedrock costs using application inference profiles" (18 Jul 2025); AWS Well-Architected Agentic AI Lens, AGENTREL08-BP03. **This is vendor documentation and marketing material, not peer-reviewed research.** The pages carry no version numbers; all were fetched on 2026-11-24 and may change.
- **Links:**
  - https://docs.aws.amazon.com/bedrock/latest/userguide/service-tiers-inference.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/capacity-limits-cost-optimization.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/scaling-throughput-best-practices.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/endpoints.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/quotas.html ; .../quotas-runtime.html ; .../quotas-mantle.html ; .../quotas-token-burndown.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/prov-throughput.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/latency-optimized-inference.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles.html
  - https://aws.amazon.com/about-aws/whats-new/2025/11/amazon-bedrock-priority-flex-inference-service-tiers
  - https://aws.amazon.com/blogs/aws/new-amazon-bedrock-service-tiers-help-you-match-ai-workload-performance-with-cost/
  - https://aws.amazon.com/bedrock/service-tiers/
  - https://aws.amazon.com/blogs/machine-learning/manage-multi-tenant-amazon-bedrock-costs-using-application-inference-profiles/
  - https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentrel08-bp03.html
- **Verification status:** Documentation only; there is no paper. Fetched 2026-11-24 (User Guide pages through their ".md" renderings, the others as HTML converted to text). Read in full: service tiers, capacity and performance, scaling best practices, the three quota pages and token-burndown page, provisioned throughput overview, cross-Region inference overview, latency-optimized inference, the What's New post, the News Blog post, the product page. Read in part: endpoints page (the "Throughput and quota approach" and "When to choose" parts), inference profiles page (overview), the multi-tenant cost blog (introduction and solution overview), Well-Architected AGENTREL08-BP03 (guidance and steps), global cross-Region inference (quota paragraphs). Not read: the pricing page, the per-model cards (which tiers each model supports), the AWS General Reference quota table, the Provisioned Throughput sub-pages, the SLA document, Projects/Workspaces pages, AgentCore documentation.
  - **Identification.** I could not find an AWS feature, document or paper named "workload management" for Amazon Bedrock; the phrase does not occur on any of the fetched pages (searched all of them for "workload management": no occurrence). (UNVERIFIED, from general knowledge and not from a fetched page: "workload management (WLM)" is the name of an Amazon Redshift feature, which may be where the phrase comes from.) Searches: WebSearch "Amazon Bedrock" "workload management" inference multi-tenant; WebSearch for an AWS engineering blog on Bedrock multi-tenant fairness / noisy-neighbor isolation / request scheduling; WebSearch for an Amazon Science or academic paper; arXiv API queries for "Amazon Bedrock" with "workload management", multi-tenant, fairness or scheduling (one unrelated hit). None of the papers read for this project (FairInference, FairBatching, VTC, Delta Fair Sharing, KAIROS, TENT) mentions Bedrock (searched their texts for "bedrock"). This note therefore documents the closest documented mechanisms: service tiers, quotas, reserved/provisioned capacity, cross-Region routing, latency-optimized inference, and the vendor's statements about fair-share scheduling.

## Problem it solves
From the customer's side: choosing how much to pay for how much latency and availability on a shared, multi-tenant inference service, and staying within per-account limits. From the provider's side (stated only in one sentence, see below): managing "fair-share access to shared resources" across accounts. The documentation is written for the first purpose; the provider-side mechanism is not described.

## Main abstraction
The unit of isolation is the **AWS account** (per model, per Region), not an end user of the customer's application. Three kinds of knob are documented:

1. **Service tier per request** (`service_tier` = "reserved" | "priority" | "default" | "flex"): a priority class the caller attaches to each API call.
2. **Quotas per account**: token-per-minute (TPM), token-per-day (TPD) and, for some models, request-per-minute (RPM) limits.
3. **Capacity products**: Reserved tier, Provisioned Throughput, batch, cross-Region inference profiles, latency-optimized inference.

## Mechanism
### Documented
- **Service tiers (service tiers page).** "Amazon Bedrock offers four service tiers for model inference: Reserved, Priority, Standard, and Flex."
  - Priority: "delivers the fastest response times for a price premium ... Priority tier does not require prior reservation. You can simply set the "service_tier" optional parameter to "priority" to avail request level prioritization. Priority tier requests are prioritized over Standard and Flex tier requests."
  - Standard: "By default all inference requests are routed to the Standard tier when the "service_tier" parameter is missing."
  - Flex: "For workloads that can handle longer processing times ... for a pricing discount."
  - Reserved: "the ability to reserve prioritized compute capacity"; separate input and output TPM reservations with minimums of 100,000 input TPM and 10,000 output TPM; "When your application needs more tokens-per-minute capacity than what you reserved, the service automatically overflows to the Standard tier"; "targets 99.5% uptime for model response"; 1- or 3-month terms.
  - "Your on-demand quota for a model is shared across the "priority", "default", and "flex" service tiers. Your "reserved" tier capacity reservation is separate from your on-demand quota." The tier that actually served a request is visible as `ResolvedServiceTier` in CloudWatch.
- **Ordering under load (What's New, 18 Nov 2025).** "During periods of high demand, Flex requests receive lower priority relative to the Standard tier." "During periods of high demand, Priority requests receive processing priority, at a premium price, over other service tiers." Product page: "Priority requests receive preferential treatment in the processing queue, moving ahead of standard requests"; "During high traffic, Flex tier requests are processed after Standard tier requests"; "Priority tier requests receive access to more compute resources and processing priority over other tiers".
- **Quotas, bedrock-runtime endpoint (quotas-runtime page).** Per model and Region: on-demand TPM and cross-Region TPM, each counting "input + output, combined"; a per-account "Cross-Model Max Tokens Per Day"; RPM "enforced for some models ... and not others".
- **Token accounting (token-burndown page).** At request start the quota is charged "Total input tokens + max_tokens" and "The request is throttled if you exceed a quota"; it is adjusted during processing and settled at the end as InputTokenCount + CacheWriteInputTokenCount + (OutputTokenCount x burndown rate), with unused tokens replenished. Output tokens of some models burn quota at a multiple (the page lists model-specific rates such as 5x; others 1:1). Cache-read tokens do not count.
- **Quotas, bedrock-mantle endpoint (quotas-mantle page).** Separate input-TPM and output-TPM quotas per model and Region; no RPM quota; admission checks input tokens + max_tokens against the input quota (HTTP 429 otherwise); if the output quota is hit during generation "generation stops"; "The endpoint may apply additional internal rate limiting that is not exposed in Service Quotas."
- **Quota values are not fixed (quotas page).** Default quotas "might be updated depending on regional factors, account age, usage history, payment history, fraudulent usage, and/or approval of a quota increase request".
- **Quotas are not guarantees (scaling best-practices page).** "A quota is an upper bound, not a guarantee that every on-demand request will be served immediately. During periods of high demand, requests can be queued or receive transient capacity errors." HTTP 429 = not admitted (quota or service rate limit); 503 = "temporarily unable to handle the request because of high demand or a capacity constraint. It does not indicate that you exceeded an account quota"; 529 = model overloaded. Customers are told to use "bounded client-side concurrency, rate limiting, and request queues" and to "Defer or shed lower-priority requests until capacity recovers."
- **Provisioned Throughput (prov-throughput page).** Purchased in Model Units, each of which "delivers a specific throughput level" in input and output tokens per minute; billed hourly; no-commitment, 1-month or 6-month terms.
- **Batch (capacity page).** "On-demand requests are prioritized over batch jobs; jobs run as capacity is available"; "Best-effort completion".
- **Cross-Region inference (cross-Region page).** An inference profile routes a request to one of several Regions in a geography, or globally; Bedrock "automatically selects" the Region; no extra routing cost; global profiles "Approximately 10% savings".
- **Latency-optimized inference (preview).** `performanceConfig: {latency: "standard" | "optimized"}` for a short list of models and Regions; "Once you reach the usage quota for latency optimization for a model, we will attempt to serve the request with Standard latency."
- **Per-tenant attribution, not isolation (inference-profiles page; ML blog).** Application inference profiles are "Inference profiles that a user creates to track costs and model usage"; the blog uses them with tags such as TenantID to "systematically track which tenant is responsible for each API call". They are for metering and chargeback.
- **The only fair-share statements (endpoints page, "Throughput and quota approach").** For bedrock-runtime: "In many traditional multi-tenant services, the architecture is designed around per-account quotas to manage fair-share access to shared resources. This is the approach used with bedrock-runtime." For bedrock-mantle: "This endpoint is architected with advanced scheduling and work-queueing mechanisms that deliver fair-share distribution while supporting higher initial throughput limits ... In most cases, requests are served immediately. In some cases, a request may be briefly queued while in-flight workloads complete and throughput becomes available."
- **Customer-side isolation guidance (Well-Architected AGENTREL08-BP03).** "Shared resource pools let one noisy agent starve the rest"; "Amazon Bedrock inference capacity is shared across the account"; recommends separate runtimes per priority tier, per-agent token tracking, Provisioned Throughput for latency-sensitive agents. This is advice to customers about isolating their own agents from one another.

### Only implied, or not documented
- **How** priority is implemented: whether tiers are strict priority queues, weighted shares or separate capacity pools; whether lower tiers can be starved; how long a Flex request may wait. The pages say "prioritized over", "processed after", "access to more compute resources", nothing more.
- **What "fair-share distribution" means** on bedrock-mantle: fair over what quantity (requests, tokens, compute time), over what horizon, with what bound. No definition is given.
- **Any isolation between accounts within the same tier**, other than each account's quota. Since a quota is "an upper bound, not a guarantee", the documentation does not promise that one account's in-quota traffic is unaffected by another account's in-quota traffic.
- **Whether and how the serving stack is prefill/decode-disaggregated**, and anything about KV-cache transfer or internal networking. I searched every fetched Bedrock page for "prefill", "decode", "KV", "disaggreg", "RDMA": no occurrences.

## Evaluation
There is no evaluation in the research sense: no hardware, workload, baseline or methodology is described anywhere.
- The single quantitative performance claim: "For most models that support Priority Tier, customers can realize up to 25% better output tokens per second (OTPS) latency compared to standard tier" (What's New post; repeated on the News Blog and product page). No measurement conditions are given.
- Availability target: Reserved tier "targets 99.5% uptime for model response" (service tiers page).
- The "Capacity and Performance" page tabulates on-demand limits by tier (Flex 10-100 RPM / 5K-50K TPM, "High" throttling risk; Standard 100-500 RPM / 50K-150K TPM, "Medium"; Priority 500-1000+ RPM / 150K-300K+ TPM, "Low") and states "Actual limits vary by foundation model". This sits uneasily with the service tiers page, which says the on-demand quota "is shared across the priority, default, and flex service tiers"; I treat the tabulated ranges as illustrative, not as documented per-tier quotas. The same page calls Flex "No SLA", Standard "Standard SLA" and Priority "Enhanced SLA" without defining them.

## Relation to our work
Bedrock is useful to us as evidence of what a large commercial multi-tenant LLM service exposes, and therefore of what "practice" currently means by workload isolation:

1. **Isolation is by rate limit and by priority class, in absolute terms.** A token-rate quota per account is admission control on a token count, the same service measure VTC uses, applied as a cap rather than as a work-conserving fair scheduler; VTC's criticism of RPM limits (under-utilisation when there is spare capacity) is about exactly this kind of mechanism, with requests replaced by tokens. Service tiers are a three-level priority class, comparable to TENT's HIGH/MEDIUM/LOW or SGLang's FOREGROUND/BACKGROUND intents at a different layer.
2. **Nothing is promised relative to an isolated execution.** The documented position is the opposite of a delta-style bound: "A quota is an upper bound, not a guarantee". The closest thing to delta = 0 (a static reserved share) is the Reserved tier or Provisioned Throughput, sold as capacity; the closest thing to delta = infinity is on-demand Standard. No intermediate, bounded-delay option is described.
3. **The latency metric the vendor quotes is output tokens per second**, an average rate, not TTFT or a tail bound.
4. **The interference source we study is invisible at this layer.** Whatever happens on Bedrock's internal transfer paths is not documented, so Bedrock neither supports nor contradicts our hypothesis about communication-path interference. It does show that a deployed service can attach a tier to every request; if such a tier were propagated down to a transfer engine's priority (as SGLang now does for FOREGROUND/BACKGROUND), tier-based isolation on the transfer path would follow from existing mechanisms. Tenant-relative isolation *within* a tier would not.

I would cite Bedrock only as motivation ("deployed services isolate by quota and priority tier and document no latency isolation guarantee"), with the fetch date, and not as related research.

## What it already solves — do NOT claim as novel
- Per-request priority tiers on a multi-tenant LLM service, with requests of a higher tier served ahead of lower tiers under load, and price differentiation between tiers.
- Per-account token-rate and request-rate admission control, including charging a reservation of input + max_tokens at admission and settling at completion, and weighting output tokens more heavily than input tokens.
- Reserved capacity with overflow to the shared tier; provisioned capacity; best-effort batch behind on-demand traffic.
- Cross-Region request routing for availability.
- Per-tenant usage and cost attribution through tagged inference profiles.
- The practitioner guidance that shared pools let a "noisy" workload starve others and that priority tiers plus dedicated capacity are the remedy.

## What remains unanswered (relative to our question)
- Whether any latency isolation between accounts exists, how it would be measured, and against what baseline. No page defines an isolated or fair-share execution.
- What the "advanced scheduling and work-queueing mechanisms that deliver fair-share distribution" on bedrock-mantle actually do.
- Whether tiers and quotas are enforced only at admission or also inside the engine (batching order, KV-cache eviction) and on internal data movement.
- Anything about P/D disaggregation or transfer-path contention inside the service.
- Whether a well-behaved account's TTFT or inter-token latency is bounded when another account in the same tier raises its demand within its own quota. The documentation's wording ("requests can be queued or receive transient capacity errors") suggests it is not guaranteed, but that is our reading, not a documented statement.

## Relevant sections and figures
- Service tiers page: sections "Reserved Tier", "Priority Tier", "Standard Tier", "Flex Tier", "Using the service tier capability".
- Capacity and Performance page: tables "Capacity Options", "On-Demand Limits (by tier)", "Decision Framework".
- Scaling and throughput best practices: "Why the two endpoints behave differently", "bedrock-mantle endpoint: throughput and quotas", "bedrock-runtime endpoint: throughput and quotas", "Understanding HTTP error responses", "Sustained capacity errors", "Ramping up throughput".
- Endpoints page: "Throughput and quota approach".
- Quotas pages: "Quota types" tables (runtime, mantle); "How requests are evaluated against quotas" (mantle); "Understanding token quota management" (burndown).
- What's New post of 18 Nov 2025; News Blog post table "Choosing the right tier for your workload"; product page FAQ ("How does preferential processing work?", "What kind of delays can I expect with Flex?").
- Well-Architected Agentic AI Lens AGENTREL08-BP03, "Implementation guidance".

## Claims that still require verification
- UNVERIFIED: that no AWS item named "Amazon Bedrock workload management" exists. I ran four searches and found none; a re:Invent talk, a non-indexed whitepaper or a feature launched under another name could have been missed. If the term came from a specific source (a slide, a paper's related-work section), that source should be checked.
- UNVERIFIED: every implementation detail behind "prioritized", "queue" and "fair-share"; these are vendor statements with no mechanism, and I found no AWS engineering blog or paper describing the scheduler.
- UNVERIFIED: the "up to 25% better OTPS" claim (no methodology given) and the meaning of "Standard SLA" / "Enhanced SLA" (the SLA document was not read).
- UNVERIFIED: which models and Regions support Priority, Flex and Reserved today (model cards not read), current prices, and current default quota values.
- UNVERIFIED: whether the per-tier RPM/TPM ranges on the "Capacity and Performance" page are real per-tier limits; they conflict with the statement that on-demand quota is shared across tiers.
- A WebSearch result summary attributed the "fair-share" sentences to the scaling best-practices page; on 2026-11-24 they are on the endpoints page, not on the scaling page. Pages may have been reorganised; quote from the URL given above and re-check before citing.
- Our reading, not documented: the mapping of Reserved/Provisioned to "delta = 0" and on-demand to "delta = infinity"; it is an analogy for exposition only.
