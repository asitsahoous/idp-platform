# InSight DXP: IDP Strategy 2027

**Own the error budget.**

**Front matter — 13 November 2026.** The executive frame is **Adoption / IP / Trust**. Goal: one measurable win in each pillar by December 2026. This document remains the strategy thesis (north star, non-goals, H1 cycles). It is not a second strategy.

Canonical map: [READ FIRST — Three pillars mapped to the 2027 execution plan](https://docs.google.com/document/d/1QTA7TLfdpvMWKDQ8xX7HIKqfYaFS7_L6IevJDqZ62mc/edit). Build plan with the same frame: [Strategy and Execution (three-pillar frame)](https://docs.google.com/document/d/1O6RaOY57y4ehm3NZg-PaUBM_i0kegDTElORvIdWLYdE/edit). October original (unchanged archive): [Own the Error Budget](https://docs.google.com/document/d/1fcaiI7okz_Wyq2eda5fO89j0mov4qjE00X9Wz3LtpaI/edit).

| Executive pillar | October thesis (the how) |
|---|---|
| Adoption | Outcome pricing and SI terms (old Pillar 3); API as distribution (old Enabler 1) |
| IP | Closed loop (old Pillar 1); vertical selection as a gate (old Enabler 2); Trade Finance as the product-build proving path |
| Trust | Governed records / reproducibility (old Pillar 2); integrity layer; forensics bake-off (still not a native engine) |

Resolutions baked into this edition: Tax is GTM reuse of IRS capability, not a second harness. Trade Finance is the product-build proving path. Claims stays behind that baseline. Studio/API is Adoption enablement; governed delivery stays contract-only. December is the executive scoreboard; H1 2027 remains the engineering sequence.

Where the October body says "three pillars" meaning closed loop / governed records / outcome pricing, read those as the **how** under Adoption / IP / Trust. The north star is unchanged: **cost per accepted page, review included**.

Prepared by Asit Kumar Sahoo, AI Strategy & Infrastructure Lead (Product), Iron Mountain InSight DXP. October 2026 thesis; this framed edition 13 November 2026.

This document sets the product vision, mission, and areas of work for product and engineering for the IDP platform through 2027. It was built from the document-AI investment thesis and company learnings (Extend, Reducto, and 40+ others), a first-principles review of document forensics, and three independent pressure tests (two with ChatGPT in deepest reasoning mode, one with Claude).

# 1. Vision

Enterprise document processing becomes a measured, auditable exception-management capability. Iron Mountain processes defined classes of enterprise documents at lower total cost and with fewer consequential errors than the process they replace, and proves it with numbers.

# 2. Mission

Turn Iron Mountain's custody, regulated trust, and SI partnerships into an IDP platform where every extraction will carry a measured error budget: cost per accepted page, review included, with evidence behind every value.

# 3. Where we stand

Today the IDP stack is OCR, then Docling, then prompt optimization, with hyperscaler/vendor models (Gemini, Claude, OpenAI, Amazon Nova) selected per project. There are no small language models and no self-hosted or private models in production. There are no benchmarks: accuracy has not been measured against public benchmarks for tables, checkboxes, long-array documents, or anything else. Delivery is project by project.

Three market facts shape what comes next. Company names below carry their category from the competitive landscape document: challenger, hyperscaler/data platform, vertical specialist, scale player, or platform.

First, the price ladder is splitting into parse and extraction, and the two are not the same line item. Open weights parse at roughly $0.18 per 1,000 pages. Mistral (challenger) lists OCR at $2 (v3, $1 batch) to $4 (v4.1) per 1,000. Reducto (challenger) prices r-1 parse at $10 per 1,000 pages, but its Extract product is $20 and Deep Extract is $40. Extend (challenger) extraction on pay-as-you-go runs about $50. These are the market anchors we price against; we do not publish an internal cost figure.

Second, the hyperscalers are absorbing basic parsing. Only AWS's default text parser is free; Bedrock Data Automation is billed per page and foundation-model parsers by token. The direction is the same either way: commodity parsing flows into infrastructure, and it is not where we win.

Third, specialists get absorbed into workflows. Rossum (vertical specialist) went to Coupa in May 2026. Klippa (vertical specialist) went to SER Group. Instabase (vertical specialist) renamed itself SuperApp and moved away from unstructured processing. Value accrues to whoever owns the workflow. That favors DXP and warns against a standalone headless API.

The honest starting point: we have no measured baseline. Delivery is project by project, so there is no cross-project denominator. We do not have today's exception rate by document type. We are about to sell an error budget we cannot yet measure. The first job of 2027 is to measure it.

# 4. The strategic frame (executive: Adoption / IP / Trust)

Buyers do not buy parse accuracy. They buy exception-rate reduction: how many documents sail through untouched, and what the failures cost to review.

The math decides where we invest. A reviewer at $36 an hour spending 2 to 5 minutes per exception costs $1.20 to $3.00 per exception. One point of exception rate on 1,000 pages is worth $12 to $30. Against that, even cutting model spend in half (say $20 to $10 per 1,000 pages on market pricing) saves $10. Exception rate outweighs cost per page.

The north star metric is **cost per accepted page, review included**. Every executive pillar serves it. Every October workstream is measured against it.

**Adoption** is how the platform is implemented and scaled: internal enterprise implementations, design-partner FDEs, Studio / API / SI sandbox, agents as first-class consumers, outcome pricing and SI terms. The October "Pillar 3" and "Enabler 1" live here.

**IP** is how we turn proven IDP into market opportunities: Tax GTM pack (reuse IRS capability), Trade Finance product-build pack (this is the proving path), continual learning. The October closed loop (measure, route, review, compound) and vertical-selection gate live here.

**Trust** is how results stay reliable and verifiable: operational trust (pins, hashes, provenance, HITL), sector trust (UCP 600 / ISBP / ICC on the TF pack), forensic trust (partner bake-off only). The October governed-records pillar and integrity layer live here. Native pixel forensics is still not a pillar and still not a 2027 build.

Two enablers still support the work: API as distribution (now under Adoption), and workflow selection as a gate (now under IP). One gate still decides forensics (under Trust).

December 2026 is the executive scoreboard: one evidenceable win in each pillar. H1 2027 remains the engineering sequence in the execution document.

# 5. What we will not do

1. We will not train a foundation model in 2027. We use hyperscaler/vendor models and own everything above them.
2. We will not run public developer land as a product line. Studio / API / SI sandbox is Adoption enablement. The API is a distribution surface. Governed delivery, HITL, outcome pricing, and SLAs stay contract-only. A self-serve run must never present itself as governed.
3. We will not launch three verticals in parallel. Tax is GTM reuse. Trade Finance is the product-build proving path. Claims stays behind that baseline. One workflow is measured from baseline data; we do not treat three packets as three equal product launches.
4. We will not publish a public benchmark from custodied customer corpora without legal, security, and customer approval of the data release. A benchmark is not a moat because it is open.
5. We will not build pixel-level forensics. That decision is final for 2027 (see section 11). Trust is still a pillar; the engine is not native.
6. We will not promise exception-rate SLAs before we have a baseline. Selling a number we do not have is the likeliest failure mode.
7. We will not embed a direct competitor's models in our parsing path. A partnership was considered in October 2026 and declined: depending on a rival for the foundation layer hands them our volumes, document types, and roadmap, and it lets them claim the quality that is supposed to be ours. The relationship stays warm for benchmarking and diligence, never for technology dependence.
8. We will not build our own parser. We extend Docling for our scan-heavy content instead of building or buying a proprietary parser.

# 6. IP how: the closed loop (October Pillar 1)

Measure, route, review, compound. One system, one KPI: cost per accepted page, review included.

Straight-through processing has a precise meaning in this strategy. A page is straight-through only when it is accepted without intervention. High STP means that share rising inside a consequence class while cost per accepted page stays flat or falls. A blended rate that counts human-accepted pages as straight-through is never quoted, internally or externally.

The loop works like this. The harness measures exception rate and cost per accepted page by document type on the current pipeline. The router sends easy pages down a cheap path and hard pages down an expensive one. Uncertain and consequential cases route to review with source evidence. Corrections flow back as labels that feed the harness and recalibrate the router. Each cycle, the second customer costs less to serve than the first.

This is the IP workstream in `idp-platform`: Trade Finance product-build plus the continual learning path (correction → golden snapshot → eval → dual-admin promotion, no silent runtime mutation).

## Product track

* Define the exception taxonomy: omission, fabrication, wrong value, missing evidence, suspected tampering. Score omission and fabrication separately.
* Set exception budgets per customer and per document type, tied to error consequence. A wrong invoice total and an omitted contract clause are different failures with different budgets.
* Own the review queue as the surface of the loop: field-level review, source-region evidence next to each proposed value, reason codes, reviewer disagreement handling, median and p95 review time.
* Instrument five metrics from day one: percent accepted without intervention, percent routed to review, critical errors escaping review, median/p95 review time, total cost per accepted page.
* Attach reviewer labor where we have it. TELUS sells annotation and review capacity. If we have captive review capacity, we sell the queue with labor attached, priced per accepted page. Reducto and Extend cannot.
* Feed corrections into the eval corpus only under proper customer permissions and quality controls.
* Publish a customer improvement report for every deployment. Per document type, it shows the auto-accepted share, the exception rate, and cost per accepted page across cycles, with each movement attributed to platform learning, a vendor model change, or a shift in document mix. The report is descriptive until a baseline exists. It never promises a slope.

## Engineering track

* Build the evaluation harness first. It scores field correctness, source grounding, document completeness, and downstream decision correctness separately. It adds calibration and abstention metrics: when does the system correctly recognize it does not know.
* Build the router. The product is the router and the calibration, not the model. Reasoning runs only on flagged pages. A model-generated confidence number is not calibrated because it is a number; logprobs or self-consistency multiply cost and fight the cost target.
* Compare three approaches on the same test set: the current pipeline, a cheap single-pass model, and a hybrid verification pipeline. The calibrated router ships only if it beats the baseline in the harness.
* Keep the model a replaceable component. We own routing, evidence preservation, and verification. Every model update passes the same evaluation gates. Material regressions trigger rollback or rerouting.
* Keep a deterministic fallback and a version-pinning policy for every deployment.
* Build the proprietary layer above the models: codified business rules and domain knowledge, versioned as rule packs and domain packs. Extraction models alone plateau. The layer is what finds extraction errors after the model runs and checks whether the documents in a set tie across to each other. The trade finance discrepancy checks are its first build.

# 7. Trust how: governed records, narrowed to reproducibility (October Pillar 2)

Custody is the real edge, and reproducible audit is unserved. But zero-training and zero-retention no longer differentiate; Reducto publishes SOC 2 Type II, HIPAA with BAA, zero data retention, and no training on Growth tier and above. Table-stakes hygiene does not become a moat by being listed.

So this workstream narrows to one promise: reproducibility. For every extraction, a pinned model, prompt, and config, plus retained evidence. A customer can re-run the same extraction a year later and get the same answer, or see exactly what changed.

The Trust Package is the bundled evidence SKU of this work (pins, hashes, HITL, decision trace), not a rewrite of it. Sector trust ships inside vertical packs (UCP 600 / ISBP / ICC on the LC packet). Forensic trust is the bake-off in section 11.

## Product track

* Promise version pinning, immutable source hashes linking source to values to corrections, and separate records for source evidence, model inference, reviewer changes, and final acceptance.
* Set tenant isolation, access control, retention enforcement, and deletion verification as baseline requirements for extraction and review, not as a paid add-on.
* Treat verified redaction as a separately tested security capability with explicit acceptance tests and a measured recall. A miss is a breach. The wording "verified destructive redaction" is dangerous; redaction can fail by leaving recoverable data in file layers or metadata. Tests run on visible output and underlying file structure.
* Write a model-freeze strategy. We cannot promise pinning on vendor API models that deprecate on a vendor's schedule.

## Engineering track

* Implement immutable hashing at ingestion, per-extraction provenance records, and full versioning of model, prompt, schema, rules, and config.
* Use lineage-gated, self-hosted open weights for the governed tier and the easy pages. This is a direction, not current state: today there are no self-hosted models in production, only hyperscaler/vendor models. The governed tier is where self-hosting earns its place first, because pinning is impossible on vendor APIs that deprecate on a vendor's schedule.
* Build the redaction test suite: visible output and file structure, with measured recall published internally.
* Negotiate partner terms for any hyperscaler/vendor model: explicit data-use and retention terms, no training on customer content by default, model and API version visibility, defined deprecation and migration policies, commercial protections at production volumes, exportable outputs, reproducible evaluation, multi-provider routing, compliance evidence. If a partner cannot meet these conditions, reject the integration regardless of benchmark scores.

# 8. Adoption how: outcome pricing and SI terms (October Pillar 3)

All of this builds capability. None of it says how we get paid for what the strategy says buyers buy. This workstream closes that gap: price per accepted page with a guaranteed exception ceiling, and SI terms that fix the incentive problem.

The incentive problem is real. SI economics run on hours and review headcount. An error budget that cuts review labor cuts TCS and HCL revenue. SIs are also multi-vendor and will commoditize us. A joint center of excellence without commercial terms is a press release. The fix: pay SIs on accepted pages or shared savings.

Studio, API, MCP, and the SI sandbox are Adoption enablement sitting in front of this commercial motion. They are not a separate product line.

## Product track

* Define the commercial unit: price per accepted page with a guaranteed exception ceiling, backed by SLA credits. Experiment first: the H1 pilot runs shadow-priced, and the ceiling becomes contractual only in H2.
* Write contract language that lets us use reviewed corrections for evaluation and improvement. Without it, the loop has no fuel.
* Replace the generic CoE with a TCS-led lighthouse program tied to two or three named customer opportunities. Certify a small initial cohort. Build only the accelerators those opportunities need. Track time to production.
* Set the expansion rule: the academy grows only after deployments prove repeatable. The test is whether an SI can sell and deploy the same outcome multiple times, not certification headcount.
* Feed implementation failures into the roadmap on a fixed cadence.

## Engineering track

* Build metering for accepted pages and SLA instrumentation: exception rate, escape rate, and cost per accepted page, reported per deployment.
* Ship deployment units an SI can execute without bespoke engineering: standard ingestion and connector patterns, versioned schemas, model configs, deployment templates, monitoring for quality drift, volume spikes, failed jobs, and downstream exceptions, safe rollback, reproducible reprocessing.
* Publish reference architectures and deployment automation for the lighthouse workflows. Define clear support boundaries.

# 9. Adoption enablement: the API as distribution surface (October Enabler 1)

The headless API stays demoted from pillar to enabler, now under Adoption. Per-page APIs are where Reducto, Mistral, and the hyperscalers fight, and we lose that fight on price and distribution. But demoted cannot mean hidden. SIs integrate through it, and every response will carry confidence, provenance, and review state.

Product owns the integration story: the pitch is extract data with evidence, route uncertain records to review, preserve an auditable trail, not another way to parse a PDF. Engineering owns the surface: APIs, SDKs, MCP server, playground, and migration tooling used selectively to land larger DXP and regulated-workflow contracts.

A review on 2026-10-29 first settled this surface as public proof in front of gated access. On 2026-11-03 the IDP lead reversed that call: the surface is now a self-serve developer motion. Anyone with a verified work email can sign up, receive API keys, spend a free credit grant, and run Parse, Classify, Split, and Extract in a playground that accepts their own documents, at published credit rates. The governed contract remains the enterprise product: human review by consequence class, governed-complete delivery, outcome pricing per accepted page, SLAs, and custom retention and residency terms exist only under a signed platform contract, and a self-serve run can never present itself as governed. SI partners are protected with attributed workspaces, partner economics on attributed spend, and shared evaluation workspaces. The full record is in the companion document IDP 2027 Developer Surface.

# 10. IP gate: workflow selection (October Enabler 2)

Financial services is the provisional anchor: measurable exception economics and regulated workflows that fit the trust story. But it is also the most crowded IDP vertical. Claims or healthcare records may beat finance on the numbers.

So the focus is not a fourth pillar. It is a gate. The baseline built in the first cycle picks the exact workflow: existing access, document volume, measurable pain, time to production. Legal and insurance stay opportunity areas until the numbers say otherwise. Engineering drawings (construction, mechanical CAD, electrical schematics, P&IDs, PCB layouts) stay a gated opportunity, not a 2027 build: contextual drawing understanding needs domain vision models we will not train, so any move here is partner-only through the same bake-off gate as forensics, triggered only by a concrete customer need. The moat is the validated workflow plus the domain eval plus the production deployment, not the vertical label.

Three pre-built vertical packets are already designed on this gate: Tax, Claims, and Trade Finance. Each packet is a domain pack plus its document-type lanes, priced per accepted packet. Their status today is designed. A packet earns the word excels only when its own harness has a measured baseline behind it.

**Resolution, 13 November 2026 (aligned with 4 November CTO/CPO):** Tax is GTM validation of existing IRS capability — personas and packaging, not a second harness in `idp-platform`. Trade Finance is the product-build proving path: specialized harness, golden datasets, UCP/ISBP packet checks, FS appetite. Claims sequences behind the Trade Finance baseline. The mortgage workflow stays the provisional *platform* baseline candidate that measures the stack; before it is treated as the automation target, establish why its verification is near fully manual today. The cause decides whether it is an automation opportunity or a process problem.

The shelf for the drawings gate already exists. An October 2026 landscape scan named the candidates by drawing type. IndustrialMind.ai reads mechanical CAD drawings and extracts features, bills of materials, and routings for manufacturing quotes. Drawer AI reads electrical schematics, panel schedules, and single-line diagrams for electrical contractors. Structured AI runs quality and code-compliance checks on MEP drawings with a vision model trained on engineering symbols. Handoff exposes a blueprint-takeoff model through an API. Alkali Engineering checks process schematics (P&IDs) for design errors. PCB layouts have no funded US specialist yet, so that category stays watch-only. None of these companies compete with the core IDP platform. Each one sells drawing understanding we have decided not to build.

How a partnership would work, if a customer need triggers the gate: the partner's model runs behind our API, inside the workflow the customer already buys from us. We keep custody, the eval, the review queue, and the customer relationship. The partner supplies the drawing model and carries its maintenance. Entry is a paid pilot attached to the triggering customer deal, priced per drawing or per project, under the contract terms the forensics gate requires: signed before any document moves, no training on submitted content, deletion on exit, and a termination right we can exercise by configuration. The Reducto rule holds in spirit: dependence is acceptable outside the core parsing path and never inside it, and drawings sit outside that path.

# 11. Trust gate: forensics as bake-off, not a native engine

Forensics does not earn a fourth pillar in 2027, even though Trust is now an executive pillar. The base-rate math kills it as a general capability: at 96.3% recall and 4% false-positive rate with 0.5% fraud prevalence, per 1,000 documents you catch about 4.8 frauds and flag about 40 clean ones. Precision is about 11%. Most flags are false, and the queue floods.

Three more facts close the case. Extend reports 96.3% recall at a 4.0% false-positive rate, but both numbers come from a private internal benchmark that outsiders cannot reproduce. Extend's Verify is the only live forensics product from an IDP vendor, and its numbers are vendor-run. And our scanning operation produces screenshots, rescans, and compression, which weaken pixel-forensic signal. Pixel forensics is weakest on our core content.

Custody gives us the better native answer: a hash at ingestion and tamper evidence afterward. Forensics matters for inbound, un-custodied documents.

The decision: a partner integration gated by a blind bake-off. We run candidate vendors against our own documents at realistic prevalence, with contractual exit terms, and we build no forensics engine natively. Semantic consistency checks fold into the router in the IP closed loop. The checks we do build natively have a name: the integrity layer. Presence checks, format and completeness checks, cross-document consistency under versioned rules, the custody hash, and duplicate flags. That layer is ours, and it is claimable today as design. If a vendor ever clears the bake-off, its score enters under one routing rule: it appears as a signal on the review queue item, it cannot change an acceptance state, and it never renders a verdict. A reviewer disposes of every flag. One rule on partner choice: buying from Extend routes customer documents to a direct rival. The bake-off decides whether any vendor earns the integration. If no vendor clears it, forensics waits.

# 12. Sequencing: December scoreboard and H1 2027

Ship means a working capability with acceptance criteria.

**December 2026 executive wins (one per pillar):**

| Pillar | Measurable win |
|---|---|
| Adoption | Two internal enterprise implementations in flight, or a design-partner use case run through Studio/API that is not scan-and-manage |
| IP | Trade Finance package extracts the modeled types, runs cited UCP/ISBP checks, and publishes a held-out score; plus a closed learning path (correction → golden snapshot → eval → dual-admin promotion). Tax GTM: at least one persona / reusable packaging conversation using IRS capability |
| Trust | Trust Package evidence export (pins, hashes, HITL, decision trace) on a real TF run; sector checks on an LC packet; bake-off criteria written; no native engine |

**H1 2027 engineering sequence (unchanged from October):**

**Cycles 1-2: Harness and baseline.** Instrument existing human review to capture corrections from day one. Output is exception rate and cost per accepted page by document type for today's OCR, Docling, and prompt pipeline. This also picks the workflow. Acceptance: a reproducible baseline, agreed error tolerances, and a customer-approved path to production on one workflow.

**Cycles 2-3: Calibrated router with selective verification.** A reasoning model runs only on flagged pages. It ships only if it beats the baseline in the harness. Acceptance: quality meets the agreed risk threshold with a validated cost improvement on the selected workload.

**Cycles 3-4: Review queue with the correction loop and per-extraction provenance record.** End with one design-partner pilot on SLA pricing. Acceptance: lower review cost or higher straight-through processing without more escaped critical errors.

Do not ship the queue first. Without a router it floods, and without a baseline we cannot show it helped. The TCS lighthouse design runs in parallel but is not counted as a shipped deliverable. Forensics stays a limited partner integration only if a customer has a concrete need. The public benchmark, the developer marketing campaign, and any second product-build vertical all wait.

# 13. What success looks like

The 2027 objective is one measurable promise: prove Iron Mountain can process a defined class of enterprise documents at lower total cost and with fewer consequential errors than the current process.

The December 2026 executive question: do we have one evidenceable win in Adoption, one in IP, and one in Trust?

The decision gate at year end: can we demonstrate the cost-and-error promise in one workflow? If yes, the results justify expansion. If not, the strategy was too broad. That is the question for the 2027 plan review.

The board-level question behind it: does the second customer cost less to serve than the first. Everything in this strategy exists to make that answer yes.

# Appendix: Corrections and provenance

This strategy corrected its own inputs during research. The record:

9. "K1Bench" does not exist. The 85.20 figure is Mistral OCR 4's self-reported OlmOCRBench score. Any plan referencing K1Bench is invalid.
10. The premise that Reducto concedes customers build their own evals and publishes no benchmarks is likely false. They open-sourced RD-TableBench and commissioned LongExtractionBench (only 50 of 225 documents public).
11. JMail was originally built with Google's Gemini, not Reducto. The "3 million pages" figure is unverified. The redaction failure was the DOJ's, not Reducto's.
12. Reducto's verified trust posture is stronger than first reported: SOC 2 Type II, HIPAA with BAA, zero data retention, no training on Growth tier and above. The gaps that stand: no ISO 27001 found, broad ToS content license (unverified by one of three reviewers), 4-week model deprecation (unverified by one of three reviewers).
13. The price ladder must separate parse from extraction. Reducto r-1 at $10 per 1,000 pages is parse; Extract is $20 and Deep Extract is $40. Mistral's price depends on the version: OCR 3 lists $2 ($1 batch), OCR 4.1 lists $4. No internal Iron Mountain per-page cost is cited; market pricing is the reference.
14. Bedrock's free parse covers only the default text parser. Bedrock Data Automation is billed per page.
15. Extend's 99.3% headline is on its own LongArray benchmark. Its Verify 96.3% recall at a 4.0% false-positive rate is vendor-run on a private benchmark that outsiders cannot reproduce. The independent grounding measurement (F1 0.0 on medium and long documents) predates Operator-1 and measures the old product.
16. Instabase was not an exit. It renamed to SuperApp and moved away from unstructured processing. Rossum to Coupa and Klippa to SER Group were platform owners buying IDP.
17. Current-state corrections from the IDP lead (2026-10-22): the stack is OCR, Docling, prompt optimization, plus hyperscaler/vendor models (Gemini, Claude, OpenAI, Amazon Nova) chosen per project. No SLMs and no self-hosted or private models are in production. No internal per-page cost figure is published; market pricing is the reference. Accuracy has not been benchmarked against public benchmarks for tables, checkboxes, or long-array documents. There are no foundation models.

# Appendix: SLMs and fine-tuning — explore, don't bet the core

The team has already started fine-tuning small language models. That work continues as an exploratory track. It is not the core of the 2027 strategy, and optimization is not its goal.

The core stays: measure the baseline, ship the calibrated router on hyperscaler/vendor models, build the review queue, run the design-partner pilot. None of that depends on the SLM exploration succeeding. No cost target rides on it.

The exploration has one sharpened question: on our highest-volume document types, does a fine-tuned SLM beat the hyperscaler/vendor cheap path on cost per accepted page? Time-box the work, score every experiment in the harness, define kill criteria upfront, and let the evidence promote it from exploration to core. Along the way the team builds its training muscle and learns where small models genuinely beat hyperscaler/vendor models (specific document types, latency needs, data-control requirements).

The market says this direction is right. Every serious IDP player ended up owning a model: Hyperscience built specialized models, Rossum its transactional LLM, Reducto r-1, Extend its own specialized models. Nobody who survived stayed a pure wrapper over vendor APIs. The likely end state is vendor models for the long tail, own the high-volume core. Running everything on vendor models while owning routing is the right 2027 starting point, not the finish line.

The honest caveat stands: while fine-tuning stays out of production, the flywheel's compounding claim is narrower than the strategy's language sometimes implies. Labels improve routing and calibration; they do not improve the hyperscaler/vendor extractor.

On parsers: we do not build one. Reducto, Unstructured, and Extend are vendors; selling the parser is their business, so they must own one. Ours is custody and measured outcomes. The parse layer is already commoditized (Mistral at $2 per 1,000 pages, Docling free and open source). What we do instead is parser adaptation: extend Docling for our actual content distribution (scans, rescans, screenshots, compression artifacts), where off-the-shelf parsers tuned on clean PDFs underperform. If the SLM exploration succeeds, a fine-tuned small model doing parse and extract jointly on high-volume document types may obsolete the parser question entirely.

Domain specificity in 2027 lives in measurement and routing, not in weights: per-document-type gold sets in the harness, consequence classes on every field, semantic checks defined per document type. We specialize per domain in what we measure and how we route.

Three triggers move SLMs from exploration to core: (1) the baseline shows model spend, not review labor, is the binding constraint on cost per accepted page; (2) a fine-tuned SLM beats the hyperscaler/vendor cheap path in the harness on the selected workflow; (3) a hyperscaler/vendor-model deprecation or price change breaks a governed workflow and no compliant hyperscaler/vendor alternative passes the vendor scorecard.

A triangulated review on 2026-10-26 (ChatGPT and Claude independently, plus the collected materials) reaffirmed this position with three refinements, recorded in full in the companion document IDP 2027 Model Posture. Deployment topology is a separate decision from model ownership: a fourth trigger, qualified boundary demand, gates any customer VPC or on-prem deployment on a named customer paying a deployment fee with a minimum volume. The gates are numeric and fixed before experiments run: a cost screen near 20% of cost per accepted page, and a promotion hurdle of at least 20% fully loaded advantage over the hyperscaler/vendor cheap path, with quality and reproducibility held. Customer-owned fine-tunes remain outside Epic 11 as written and stay closed in 2027.

Sources: Extend and Reducto research memos, document-forensics first-principles memo, and three independent pressure tests, all filed with the working papers for this strategy.
