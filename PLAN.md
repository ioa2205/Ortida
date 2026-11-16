# Ortida — Product and Delivery Plan

Version: 2.3 · Research baseline: 2026-11-05 · Status: local map, index, content review and account coverage available for owner review. Phase acceptance remains open.

Ortida documents commercial relationships connected to Uzbekistan. Its basic unit is a reviewable, dated assertion supported by identifiable evidence. The map is one way to explore those assertions; it is never evidence by itself.

Read [DESIGN.md](DESIGN.md) for product behavior and technical contracts and [TRACKER.md](TRACKER.md) for execution. `PH0`–`PH5` identify phases; `ORT-nnn` identifies permanent tasks. In case of disagreement, this file governs scope and policy, DESIGN governs implementation details, and TRACKER governs actual status. Resolve disagreements by updating the affected documents together.

## 1. Analysis before commitment

### 1.1 The opportunity

Consumers can encounter repeated endorsements without a usable history of who promoted what. Journalists and researchers must reconstruct relationships from scattered posts, corporate disclosures, and procurement records. Creators and companies need a fair way to explain or correct the resulting records.

Ortida should answer three questions well: **What connection was observed or documented? When does the evidence place it? What can the reader verify?** A useful first release is a trustworthy, bounded collection with effective search, not the largest possible network.

The market need and willingness to contribute or pay remain hypotheses. The repository has no recorded interview results, demand survey, production access agreement, or representative collection pilot. [ORT-010](TRACKER.md#ort-010) and [ORT-015](TRACKER.md#ort-015) define the validation for a public launch commitment.

### 1.2 Assumptions to challenge

| Weak assumption | Product decision | Validation |
| --- | --- | --- |
| A promotion proves a payment. | Keep observed promotion, commercial disclosure, fee agreement, and recorded payment separate. | Editors classify adversarial examples; readers explain the differences. |
| A public page grants unrestricted collection and republication rights. | Approve access, storage, display, export, and analytics separately for each source. | Legal/access register and deletion drill. |
| A dense graph is inherently informative. | Start with a search or focal entity; bound neighborhoods; keep a complete list alternative. | Mobile and keyboard task testing. |
| A connected path proves common control or wrongdoing. | Show each directed step with its own meaning; never turn proximity into an allegation. | Multi-hop interpretation tests. |
| More records mean more influence. | Publish dataset counts with coverage; omit influence, integrity, and reputation scores. | Analytics review against deliberately uneven samples. |
| Registered shareholders reveal ultimate beneficial owners. | Distinguish documented shareholding, documented beneficial ownership, and unknown ownership. | Registry and editorial pilot. |
| Old posts and Stories can be recovered reliably. | Show collection windows and gaps; make no comprehensive historical promise. | Source-by-source pilot. |
| Automation is the bottleneck. | Measure review time, rights clearance, and correction workload first. | Capacity gate in PH0. |

### 1.3 Working assumptions

- Initial audience: people researching commercial promotion connected to Uzbekistan, in Uzbek, Russian, and English. Launch UI uses Uzbek Latin (`uz-Latn`), Russian (`ru`), and English (`en`); Uzbek Cyrillic content and queries are supported. A full Cyrillic UI is a later, separately estimated option.
- Proposed pilot cohort: 30 adult creators/accounts, 15 brands, up to 30 products, and their documented organizations; two consumer categories selected after interviews. Select across platforms, languages, and regions, record the method, and disclose that this is a purposive sample.
- The initial creator preview has a user-requested floor of 20. [ORT-018](TRACKER.md#ort-018) prepared a public-reference shortlist and a 20-creator fictional rehearsal. [ORT-019](TRACKER.md#ort-019) adds a local directory of 26 public creator profiles for UI feedback. The public release cohort and evidence floors remain subject to the PH0 decision.
- Initial observation window: a clearly stated 90-day period. Older records are exceptional, evidence-led additions and must not imply equal historical coverage.
- Proposed launch content floor: 200 reviewed promotion occurrences and 100% compliance with publication requirements. If lawful access cannot support this, reduce scope explicitly or remain in private alpha; never lower the evidence standard to hit a count.
- Delivery capacity assumption: two full-time engineers, one full-time editor/researcher, a second independent reviewer available at least half-time, a designer half-time during discovery/alpha, and retained Uzbek counsel/security support. Names, funding, and availability are unconfirmed.
- Initial engineering envelope: 10,000 entities, 100,000 published assertion revisions, 50,000 evidence items, 100 concurrent readers, and 20 API requests/second sustained. These are test workloads, not forecasts.
- Financial planning envelope: USD 400–1,200/month for production, staging, storage, backups, monitoring, and transactional mail, excluding labor, legal work, source licensing, and taxes. This is an internal allowance, not a researched vendor quote. Obtain actual local quotes in PH0.

## 2. Goals, users, and success measures

### 2.1 Primary users and jobs

| User | Job | Successful outcome |
| --- | --- | --- |
| Reader/consumer | Find products promoted by a creator and inspect the evidence. | Reaches the original source or approved excerpt and understands whether payment is known. |
| Journalist/researcher | Trace a brand to creators, agencies, organizations, and dated records. | Builds a cited, reproducible comparison without overstating coverage. |
| Creator/company representative | Check a record, respond, or request correction. | Can submit a response without purchasing access or controlling editorial approval. |
| Contributor | Submit a public source or authorized document. | Receives a private receipt and a clear decision/status. |
| Editor/reviewer | Resolve identity, assess evidence, publish, and correct. | Can explain every material field and preserve a safe revision history. |
| Operator | Maintain lawful collection, access controls, and recoverability. | Detects failures and can restore service without republishing removed material. |

### 2.2 Acceptance metrics

These are proposed release gates, not achieved measurements.

| Measure | Gate and method |
| --- | --- |
| Evidence completeness | 100% of published assertions have typed endpoints, date semantics including explicit unknowns, at least one qualifying public source/excerpt, source access dates, and independent approval. Automatic validation plus editorial sample. |
| Meaning comprehension | At least 10 of 12 moderated test participants correctly distinguish promotion, disclosed partnership, fee agreement, and payment on four examples. Include at least four users per UI language and six primarily mobile users. |
| Evidence discovery | At least 10 of 12 participants find a qualifying source from a supplied profile within 90 seconds without assistance. |
| Identity quality | Zero known wrong-person merges in the launch audit; every suggested person merge reviewed. A 100-case fixture set includes aliases, homonyms, Cyrillic/Latin variants, and reused handles. |
| Search quality | Intended entity in the top five for at least 90% of 100 curated multilingual queries, with exact identifiers first and ambiguity visibly preserved. |
| Cross-view consistency | Map, list, timeline, comparison, and exports use the same filter definition and dataset version; contract tests cover 20 mixed temporal/rights scenarios. Graph truncation is explicit. |
| Accessibility | WCAG 2.2 AA target; zero unresolved critical/serious automated findings and no blocking manual keyboard/screen-reader issues on core journeys. Automated scores alone do not establish conformance. |
| Performance | At the stated workload, p95 search/list ≤500 ms and bounded graph API ≤800 ms server time. Mobile lab LCP ≤2.5 s, CLS ≤0.1; after sufficient traffic, field p75 INP ≤200 ms. Use a named mid-range Android device and documented 4G test profile. |
| Operations | 99.5% monthly public-read availability target; DB/evidence recovery point ≤24 hours, DB target ≤15 minutes with WAL; full service recovery ≤8 hours in a measured drill. |
| Editorial service | Acknowledge correction requests within two business days; triage credible privacy/safety incidents immediately through the on-call route; routine decision target ten business days with reasoned updates. Binding legal deadlines override service targets. |

Do not optimize for raw edge count, sensational engagement, or a low correction count. Publish corrections and reasons; measure response time, re-review quality, and repeated failure modes. Never retain a known false assertion simply to preserve metrics.

## 3. Scope and release boundaries

### 3.1 Public beta (PH0–PH3)

Include connected map, timeline, and searchable list; profiles for all four entity kinds; promotion and commercial-engagement records; product/brand/operator links; source and evidence pages; filters; two/three-entity comparisons; coverage-aware descriptive analytics; private saved lists; opt-in daily email/in-app alerts; shareable records and saved-view links; rights-filtered CSV/JSON export; a documented read API; submissions; moderation; responses; corrections; public revision history; and all three UI languages.

Support typed agency, ownership, media sponsorship, and public-contract records in the foundational schema. Their publication workflows and meaningful populated collections ship in PH4. The product is not described as covering these areas comprehensively before that gate.

### 3.2 Expansion (PH4)

Add documented agency representation and brand campaign services, sponsorship of media organizations/programs, dated company ownership records, and public advertising/procurement contracts. Treat contracts as records with lifecycle and line items, not just financial edges. Connect a supplier contract to a creator only when separate evidence explicitly does so.

### 3.3 Conditional later work (PH5)

Approved social APIs, consented account imports, broader datasets, better entity resolution, advanced path comparison, and larger search infrastructure follow demonstrated access and workload needs. PH5 is not part of the beta promise.

### 3.4 Exclusions

No secret-payment inference, accusations derived from graph proximity, automatic publication, facial recognition, private-message ingestion, private contact directories, personal identifiers such as passport/PINFL numbers, family-relationship mapping, child creator profiles in the pilot, unrestricted scraping, advertiser lead scoring, estimated influencer fees, audience surveillance, native mobile apps, or blockchain provenance. Anonymous allegations and leaked material do not become publishable merely because they were submitted. The beta is not a secure whistleblower service; explain that before upload.

### 3.5 Requirement traceability

| Requirement | Delivery tasks |
| --- | --- |
| R01 Typed, dated, sourced, reviewed connections | [ORT-102](TRACKER.md#ort-102), [ORT-200](TRACKER.md#ort-200) |
| R02 Map, timeline, list and shared filters | [ORT-202](TRACKER.md#ort-202), [ORT-204](TRACKER.md#ort-204), [ORT-205](TRACKER.md#ort-205) |
| R03 Four profile kinds and shareable records | [ORT-101](TRACKER.md#ort-101), [ORT-203](TRACKER.md#ort-203), [ORT-303](TRACKER.md#ort-303) |
| R04 Comparisons and defensible analytics | [ORT-301](TRACKER.md#ort-301) |
| R05 Saved lists and alerts | [ORT-300](TRACKER.md#ort-300), [ORT-302](TRACKER.md#ort-302) |
| R06 Submissions, moderation, responses and corrections | [ORT-103](TRACKER.md#ort-103), [ORT-200](TRACKER.md#ort-200), [ORT-201](TRACKER.md#ort-201) |
| R07 Evidence navigation and revision history | [ORT-102](TRACKER.md#ort-102), [ORT-203](TRACKER.md#ort-203), [ORT-206](TRACKER.md#ort-206) |
| R08 Mobile, accessibility and three languages | [ORT-106](TRACKER.md#ort-106), [ORT-208](TRACKER.md#ort-208), [ORT-307](TRACKER.md#ort-307) |
| R09 Collection, normalization and deduplication | [ORT-012](TRACKER.md#ort-012), [ORT-101](TRACKER.md#ort-101), [ORT-108](TRACKER.md#ort-108) |
| R10 Search, APIs and permissions | [ORT-104](TRACKER.md#ort-104), [ORT-105](TRACKER.md#ort-105), [ORT-202](TRACKER.md#ort-202) |
| R11 Security, monitoring and backups | [ORT-107](TRACKER.md#ort-107), [ORT-305](TRACKER.md#ort-305), [ORT-306](TRACKER.md#ort-306) |
| R12 Coverage and uncertainty | [ORT-207](TRACKER.md#ort-207), [ORT-301](TRACKER.md#ort-301) |
| R13 Agencies and media sponsorship | [ORT-400](TRACKER.md#ort-400) |
| R14 Documented ownership | [ORT-401](TRACKER.md#ort-401) |
| R15 Public advertising contracts | [ORT-402](TRACKER.md#ort-402) |
| R16 Sustainable editorial operation | [ORT-013](TRACKER.md#ort-013), [ORT-304](TRACKER.md#ort-304), [ORT-308](TRACKER.md#ort-308) |

## 4. Research findings and their implications

### 4.1 Evidence labels used in this plan

**Verified** means a cited primary publication or directly observed interface supports the narrow statement. It does not mean the provider has granted Ortida access. **Inference** is a conclusion for this product. **Decision** is a proposed operating/design rule. **Unresolved** requires a named follow-up before dependent work. Sources were consulted on 2026-11-05. Recheck changeable terms and law before integration and launch.

### 4.2 Reference and comparable products

| Source | What was established | Ortida response |
| --- | --- | --- |
| [BL00D.MONEY](https://bl00d.money/) — direct browser inspection | Observed a dark full-viewport network, a left filter rail, top search and map/index navigation, and a right inspector for entities, relationships and external sources. Selection changes the URL hash. Layout and name controls stay on the canvas. | Make the network the map entry point and keep the entity → relationship → source path in view. Use Ortida’s own labels, evidence scope, colors and typography. |
| [OCCRP Aleph documentation](https://docs.aleph.occrp.org/) | Verified documentation describes document search, network diagrams, name comparison, and event timelines for investigations. | Use linked evidence and focused investigations. A full Aleph installation is not the proposed public product or initial infrastructure. |
| [OpenSanctions statement model](https://www.opensanctions.org/docs/statements/) | Verified documentation explains attribute provenance, temporal tracking, and merge/unmerge. Its data has separate licensing conditions. | Keep per-assertion provenance and reversible identity decisions. Learn the pattern without importing its dataset or risk labels. |

### 4.3 Data-access feasibility

| Source family | Verified facts and limitations | Initial collection decision |
| --- | --- | --- |
| Instagram/Facebook | Meta's [official Instagram collection](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api) describes professional-account access and excludes consumer accounts from the Facebook Login API. [Meta's scraping explanation](https://about.fb.com/news/2021/04/how-we-combat-scraping/) states that automated collection requires permission. Direct Business Discovery/Content Library documentation returned rate limits during research. Exact app-review scopes, eligible accounts, and Uzbekistan coverage are unresolved. | Public URLs and rights-cleared submissions/manual research first. OAuth/API work only after a successful authorized spike. Do not promise whole-platform search, historical Stories, or complete paid-partnership discovery. Ad-library absence is not evidence of no payment. |
| TikTok | [Research Tools eligibility](https://developers.tiktok.com/products/research-api/) limits access to qualifying regions/organizations and non-commercial public-interest research. Uzbekistan is not a listed applicant region. The [commercial API supported-country list](https://developers.tiktok.com/docs/en/commercial-content-api-supported-countries), updated September 2026, lists European jurisdictions, not Uzbekistan; the [product overview](https://developers.tiktok.com/products/commercial-content-api) still describes an EU-only phase. | No Research API dependency. Record the documentation mismatch and confirm scope with the provider before using commercial access. Limited lawful source links/submissions are the fallback; worldwide content availability must not be inferred from applicant eligibility. |
| YouTube | The [quota documentation](https://developers.google.com/youtube/data/determine_quota_cost) currently separates search/upload buckets from other requests. The [developer policies](https://developers.google.com/youtube/terms/developer-policies) impose refresh/deletion requirements on many stored fields and restrict derived data/metrics; special analytics permissions have conditions. | Prefer permitted channel/video lookups over broad discovery, after access review. Configure observed project quotas rather than hard-code old quota advice. Keep API fields under their retention rules. Disable derived analytics/export for restricted provenance unless expressly permitted. No permanent raw API archive by default. |
| Telegram | [Bot documentation](https://core.telegram.org/bots/faq) says bots receive messages in channels where they are members. [Content licensing terms](https://telegram.org/tos/content-licensing) restrict non-ordinary content use and AI-related use; [API terms](https://core.telegram.org/api/terms) incorporate these conditions. Technical access is not a blanket reuse license. | No general public-channel crawler. Assess owner-supplied originals and specifically authorized bot workflows case by case. Channel-owner consent alone may not satisfy all relevant rights. No Telegram-derived AI/OCR processing until the exact use has a documented lawful and contractual basis. |
| Corporate records | [Openinfo](https://openinfo.uz/ru) exposes issuer disclosures and categories including shareholding/affiliate changes; it requires attribution. [State Asset Management Agency](https://gov.uz/en/davaktiv/sections/view/6406) lists state-participation registers. The [my.gov service result](https://my.gov.uz/ru/service/get/77) was indexed with an authorization requirement, but the direct route returned 404 during research. | Start with dated issuer filings and official public documents. Validate current registry access in PH0/PH4. These sources do not establish a complete, open beneficial-ownership register or a reusable bulk API. |
| Public procurement | An [official government procurement page](https://gov.uz/ru/shakhrisabzgov/pages/tenderlar-va-kimosdi-savdolari) identifies the special portal and UZEX systems. [UZEX](https://xarid.uzex.uz/) was reachable as an application shell; usable contract data/API access was not established. | Pilot specific advertising-related notices, awards, and signed contracts. Retain lot/contract IDs and lifecycle. Public access, export rights, completeness, and attachment stability require testing; do not invent API endpoints. |
| Open data and agency disclosures | Government [open-data pages](https://gov.uz/en/uzcaa/pages/ochiq-ma-lumotlar) list downloadable procurement disclosures. The [open-data portal user guide](https://data.egov.uz/user.pdf) describes API integration. The portal itself returned an error during this research. | Test actual datasets for license, field coverage, dates, stable IDs, and downloads. Portal/API documentation is not proof that an advertising dataset exists or is current. |
| Creators, brands, agencies, media | Their own public announcements, sponsorship credits, directories, and authorized source documents can provide direct evidence; reliability and rights vary per record. | Accept source URLs and contributor-supplied originals under explicit conditions. A first-party claim may document a disclosure while leaving its financial terms unknown. |

No authenticated API calls, bulk-download permissions, complete registry extraction, or production collection were tested in this planning task. A 403/429/CAPTCHA/login barrier pauses a connector; it does not trigger proxy rotation, credential sharing, or access-control circumvention.

### 4.4 Legal findings and launch gates

This is a requirements analysis, not legal clearance. Counsel must review the operator, actual sources, product language, retention, and publication use cases in Uzbek law. Public availability alone is not the legal basis for processing personal data.

| Area | Primary-source finding | Required product/operating consequence |
| --- | --- | --- |
| Personal data | The [current official Uzbek Personal Data Law](https://lex.uz/ru/docs/4396419), particularly Articles 18, 20, 27¹ and 29, governs processing and public personal data. The March 2026 amendment changed storage rules: specified biometric, genetic, and telecom-user data categories require local storage; other data may qualify for foreign processing under stated conditions. The Russian version flags later translation updates. [Cabinet Resolution 415](https://lex.uz/docs/8369688) establishes an adequacy-country list. | Counsel determines the applicable basis, category, registration, subject-rights handling, and transfer mechanism. Do not use the superseded blanket-localization rule or assume an exception applies. Keep the initial deployment in Uzbekistan as an operational default pending that determination. |
| Advertising and sponsorship | The [Advertising Law, ZRU-776](https://lex.uz/ru/docs/6052633), covers language, identification, sponsorship, internet advertising, and restricted categories. Article 18 includes an integrated-advertising exception to its general identification rule. | Record the wording actually observed. Do not label a missing hashtag an illegal ad. Counsel decides how excerpts, outbound links, restricted-product records, and any Ortida monetization should be presented. |
| Reputation and remedies | [Civil Code Article 100](https://lex.uz/ru/docs/111181) addresses reputation, refutation, and remedies. LexUZ can display future effective editions; counsel must select the edition effective on the relevant date. | Require precise factual wording, substantiation, responses, rapid correction, and legal escalation. No speculative corruption or secret-payment labels. |
| Website duties | [Informatization Law Article 12¹](https://lex.uz/ru/docs/82956) includes duties to check public information and remove it when established as unreliable. | Independent review before publication, monitored reporting channels, immediate withdrawal capability, and propagation to search, previews, alerts, and downloads. |
| Media classification | The [Mass Media Law text](https://www.lex.uz/mact/1106875) includes registration and reply/refutation provisions. | Counsel determines whether Ortida's publishing operation qualifies and what registration, response procedure, and deadlines apply. Do not assume a database is exempt. |
| Copyright | The [Copyright Law, ZRU-42](https://lex.uz/ru/docs/1023494), permits certain purpose-limited quotation subject to conditions including attribution; it is not a general full-content republication permission. | Prefer source links and necessary excerpts. Record rights per asset and derivative, exclude private/irrelevant content, and implement copyright requests. Do not call a full video copy a quotation. |
| Contracts and other regimes | Procurement records sit within Uzbekistan's procurement framework; applicability of cybersecurity, consumer protection, cross-border services, criminal/administrative publication liability, and any foreign privacy law depends on the actual operator/use. | Counsel's written scope review must cover these areas and incident/deadline obligations. No unsupported assertion that GDPR or another foreign regime automatically applies or cannot apply. |

The legal gate [ORT-011](TRACKER.md#ort-011) produces a concrete decision record: permitted data fields/use cases; operator and jurisdiction; source permissions; registration requirements; hosting/subprocessors; retention/deletion; subject and copyright requests; restricted categories; incident obligations; and publication escalation rules. Synthetic prototyping can continue while this gate is open. Public ingestion/publication cannot.

## 5. Evidence and editorial policy

### 5.1 Non-negotiable semantics

1. **Observed promotion:** a public item contains affirmative recommendation, sales invitation, discount/affiliate call to action, or explicit advertising presentation. An incidental logo, ordinary mention, tag, or personal association is insufficient.
2. **Commercial disclosure:** the publisher/platform explicitly describes an advertising, partnership, affiliate, or gifted arrangement. Preserve the exact label and its scope. It does not automatically prove a cash fee, payer, amount, or completed payment.
3. **Documented engagement:** identifiable parties and terms are supported by an authenticated agreement or explicit attributable confirmation. A fee agreement supports “fee agreement documented”; payment completion remains unknown without payment evidence.
4. **Recorded payment:** evidence explicitly supports a payment between identified parties for a defined scope/date. Only this state permits “payment recorded.” Redact financial identifiers and unrelated details.
5. Promotion occurrences and commercial engagements remain separate records linked by explicit scope evidence. Never upgrade every post by a creator because one engagement was paid.
6. Ownership, representation, sponsorship, and procurement are distinct directed predicates. No generic public `connected_to` edge. A director/founder label is not automatically current ownership; an award is not a paid invoice.
7. Reviewed means an editorial process was completed for the stated claim. It is not a guarantee of ultimate truth. Show evidence basis, dispute status, and source availability separately.
8. Unknown dates, amounts, ownership shares, payer identities, and compensation remain explicit unknowns. No invented precision, zero values, or numeric confidence percentages.

DESIGN defines the canonical vocabulary, temporal model, and publication rules. Policy changes require a version, editor training, and re-review of affected assertions.

### 5.2 Review and corrections

- A researcher prepares a draft. An independent reviewer checks identity, proposition, evidence locators, date interpretation, rights, redaction, and wording. The author cannot approve their own revision.
- Paid engagements, recorded payments, ownership, public contracts, and sensitive disputes require an additional senior approval. Technical administrators receive no automatic publishing authority. Record conflicts of interest and reassign.
- Offer a response before sensitive publication when appropriate, normally five business days; record the actual opportunity and reason for any urgent exception. Silence never confirms a claim. No outreach is performed by this planning task.
- A response verifies who is speaking, not whether their account is true. Display attributed responses beside affected records; editors evaluate corrections independently. Do not demand government identity documents by default.
- Credible challenges open a case and a visible “Review reopened” notice. If substantiation or safe publication is in doubt, withdraw/restrict immediately pending review. A disputed fact is not automatically deleted merely because a subject dislikes accurate reporting.
- Corrections supersede a revision with a reason, affected fields, and publication time. Withdrawal creates a safe tombstone. Legally restricted/deleted content must not remain recoverable through public history, evidence URLs, export snapshots, or caches. Public history is transparent but not an unconditional archive.
- Never charge to submit corrections or suppress accurate records. Publish Ortida's funders, conflicts policy, inclusion method, and aggregate moderation statistics.

## 6. Collection and normalization strategy

### 6.1 Source register before connectors

Each source has an owner, canonical domain, source class, access method, permission/terms version, jurisdiction, permitted fields and uses, quota, refresh interval, deletion obligations, historical window, known gaps, last success, and next review date. Separate `can_fetch`, `can_store_original`, `can_publish_excerpt`, `can_export`, `can_derive_analytics`, and `can_process_with_ml`. Unknown permissions default to disabled. A policy change can suspend affected processing without deleting editorial audit metadata that may lawfully remain.

### 6.2 Incremental collection

Begin with manual URL intake and documented file imports. After PH0 approval, one small permitted feed/API adapter can exercise the pipeline. Fetch only allowlisted hosts through an isolated worker. Validate content type/size, detect changes, store allowed artifacts with checksums, and keep capture time distinct from the event date. Retain cursors and replayable import manifests; failures cannot produce missing records disguised as zero activity.

Scheduled checks are configurable per source: proposed daily feed checks, weekly priority-link rechecks, monthly remaining-link checks, and monthly terms review. Respect tighter source requirements and pause collection on access revocation. Historical backfill is a separate, visibly labeled batch; it must not trigger “new promotion today” alerts.

### 6.3 Identity and duplicate policy

Use opaque internal IDs. Preserve legal names, display names, original scripts, aliases, name validity dates, and source-specific identifiers. Organization tax/registry IDs require jurisdiction and source. Handles are dated attributes of accounts and can be reused; they are not person IDs. Preserve apostrophes in display names while generating normalized search keys for Uzbek variants.

Exact platform IDs can identify the same source item. Exact authorized registry IDs can suggest an organization match. Names, transliteration, visual similarity, and copied creative are candidate signals only. Human approval is required for person merges and conflicting organization identifiers. Merges retain provenance, redirects, and an undo operation. Multiple screenshots of one post do not create multiple promotions; distinct cross-platform posts remain distinct occurrences unless an explicit grouping is reviewed.

### 6.4 Coverage accounting

Store a monitored account/source window, collection method, expected checks, completed checks, failures, exclusions, and review backlog. Distinguish **not monitored**, **monitoring gap**, **collected awaiting review**, and **no matching published records**. The denominator is the declared sample and checked time window, never all Uzbek creators or the whole market. Publish freshness and coverage notes on profiles, results, charts, and exports.

## 7. Architecture and stack decisions

### 7.1 Proposed architecture

A modular Django application serves public HTML, a versioned JSON API, editorial workflows, and account features. Background workers use the same domain services. PostgreSQL is the source of truth for entities, assertions, provenance, permissions, revisions, and job/publication state. An object store holds permitted evidence assets. A queue schedules work; it is never the only copy of a pending publication or deletion event.

```mermaid
flowchart LR
    Reader[Public reader / contributor] --> Web[Same-origin Django web + REST API]
    Editor[Authenticated editorial workspace] --> Web
    Web --> DB[(PostgreSQL)]
    Web --> Objects[Private evidence object store]
    DB --> Outbox[Transactional outbox dispatcher]
    Outbox --> Queue[Redis / Celery]
    Queue --> Worker[Isolated workers]
    Worker --> Sources[Approved sources]
    Worker --> DB
    Worker --> Objects
    Worker --> Mail[Approved mail provider]
    DB --> Backup[Encrypted recovery storage]
    Objects --> Backup
```

### 7.2 Choices and rationale

| Layer | Choice | Why / constraints |
| --- | --- | --- |
| Application | Python 3.13; Django 5.2 LTS on its current security patch; Django REST Framework with a tested compatible release. | Mature transactions, migrations, auth, internationalization, and admin. [Django lists 5.2 LTS support through April 2028](https://www.djangoproject.com/download/). Plan its supported upgrade before that date; do not start on a release candidate. |
| Public UI | Django server-rendered templates, semantic HTML, CSS tokens, and small TypeScript modules; Vite for build-time bundling. | Indexable, usable without heavy JavaScript, one production app. Map/timeline enhance the same data contract; avoid a second server-rendering stack. |
| Network | Lazy-loaded [Cytoscape.js](https://js.cytoscape.org/) with bounded neighborhoods and a separate accessible DOM list. | Established graph interactions; no graph rendering framework invented in-house. Canvas is not the accessibility interface. |
| Data/search | PostgreSQL 17, current minor; relational tables, JSONB only for bounded source payloads/typed extras; FTS + `pg_trgm`. | Transactions and indexed adjacency fit initial scale. [PostgreSQL support](https://www.postgresql.org/support/versioning/) and [Django search integration](https://docs.djangoproject.com/en/5.2/ref/contrib/postgres/search/) support this baseline. Test Uzbek search rather than claim built-in Uzbek linguistic quality. |
| Jobs | Celery with Redis, supported pinned versions; one scheduler and separate fetch/process queues. | Established retry/concurrency tooling. [Celery documents Redis delivery caveats](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html); idempotency, DB job records, and reconciliation handle redelivery/loss. |
| Files | S3-compatible storage with separate private originals, quarantined uploads, and approved derivatives; explicit retention classes. | Provider-neutral object API; signed short-lived access and encrypted backups. Specific vendor/residency/contract remain a PH0 decision. |
| Deploy/ops | Linux containers, reverse proxy/TLS, two isolated environments, CI, managed services where suitable and legally approved. | Start with one app/worker host and a separate DB host plus independent recovery storage; accept documented single-host downtime within the SLO. No Kubernetes requirement. |
| Quality | Backend domain/API tests, browser journey tests, accessibility checks, dependency/secret scans, structured logs and metrics. | Verify semantic, security, and operational risks instead of chasing a coverage percentage. |

No Neo4j, Elasticsearch, vector database, event-stream platform, microservice fleet, or generative extraction is required initially. Add a read replica or indexed projections when measured queries exceed budgets. Consider a dedicated search engine only if tuning cannot meet relevance/latency at the test scale; a graph database requires demonstrated multi-hop workloads, not merely a graph UI. Keep a migration/export path independent of a hosting vendor.

### 7.3 Hosting, security, and recoverability

Default to Uzbekistan-resident application data, evidence, private user data, logs containing personal data, and recovery copies until [ORT-011](TRACKER.md#ort-011) resolves alternatives. Location is a provisional product decision, not a claim that every category is legally required to remain local. Approve subprocessors separately; a foreign CDN, mail provider, crash reporter, or AI endpoint can transfer data even when the main database is local.

Require TLS, least-privilege credentials, staff MFA, object-level authorization, CSRF protection, private-by-default submissions, upload scanning, SSRF defenses, rate limits, and a publication audit log. No tokens, raw documents, contributor identities, or search queries in routine telemetry. See DESIGN for the threat model and controls.

The local runtime smoke test uses a disposable PostgreSQL instance on an internal Docker network. Use that test while the hosted staging decision is open. The staging acceptance criterion in [ORT-100](TRACKER.md#ort-100) still requires the isolated hosted environment and observed CI results.

Back up the database nightly with continuous WAL where supported; retain recovery copies for 35 days, encrypted under separate credentials. Back up evidence/version manifests daily. Keep a second failure domain and offline-accessible restoration instructions. Test full restoration quarterly and before beta. Reapply the deletion/restriction ledger before a restored system serves traffic. Recheck source-specific deletion requirements for backup handling; the 35-day default cannot override them.

## 8. Operating model and sustainability

- **Product owner:** cohort, usability, priority, budget, and scope decisions. **Managing editor:** taxonomy, publication standards, appeals, and conflicts. **Researcher/reviewer:** separate preparation and approval. **Counsel/privacy lead:** legal gates and requests. **Engineering/on-call:** security, reliability, and incident response.
- Begin at a sustainable review limit measured in PH0. Planning assumption: 10–15 accepted straightforward records per editor/day; sensitive ownership/contract reviews may take hours. Track actual preparation and independent-review time separately.
- Monitor queue age, incomplete evidence, duplicates, source freshness, deletion jobs, and open cases. Pause new imports when the oldest normal review exceeds ten business days or urgent requests lack an owner. Resume when capacity is restored.
- Weekly editorial quality review; monthly source/terms and access review; quarterly access recertification and recovery drill. Sample at least 10% of newly published records or 20 records, whichever is larger, for second-pass quality review, subject to the whole monthly batch size.
- Routine requests follow the service targets in section 2.2; security/privacy emergencies have an on-call contact before beta. Publish actual service hours and a safe status channel. Separate legal notices from general suggestions.
- Start with funded operations rather than an untested subscription assumption. Keep basic records/evidence/corrections public. Analyst features or institutional subscriptions may fund later work, but access to correction, editorial outcomes, and ranking cannot be sold. Validate willingness to pay in PH5.
- Publish methodology version, source coverage, funding, aggregate correction outcomes, and a change log. Analytics use first-party aggregate events without private queries or behavioral advertising.

## 9. Phases, dependencies, and release gates

Durations below are estimates for the assumed team, not commitments. PH0–PH3 suggests 12–16 weeks if access and staffing are available. PH4 adds roughly 4–6 weeks. Waiting for permissions/counsel may extend elapsed time; engineering progress does not waive a gate.

<a id="phase-ph0"></a>
### PH0 — Validate feasibility (2–3 weeks)

Tasks: [ORT-010](TRACKER.md#ort-010) through [ORT-016](TRACKER.md#ort-016). Dependencies: completed planning baseline.

[ORT-017](TRACKER.md#ort-017) adds the [PH0 fieldwork and decision packet](docs/ph0/README.md): discovery protocol/empty results, counsel brief, documentation-only source register, draft editorial handbook/ten synthetic cases, and local integrity checks. It prepares ORT-010–013 without moving or weakening their acceptance criteria. The gate still requires actual interviews, professional/legal and editorial decisions, authorized access outcomes, usability testing, lawful pilot evidence and operating commitments from ORT-010–016. Packet checks establish structural consistency only; they do not authenticate external evidence or authorize the next phase.

[ORT-018](TRACKER.md#ort-018) prepares a [creator research queue and synthetic rehearsal](docs/ph0/creator-pilot.md). Verified identity, eligibility, source permission and editorial evidence remain required for the real-data pilot in ORT-015.

The owner authorized [ORT-019](TRACKER.md#ort-019) on 2026-11-05 and reported project approvals held privately. The local UI preview may use public account display names, handles and source links without uploading proof of the interviews or approvals. It runs on loopback with its own directory table. The public relationship release still follows the recorded phase acceptance and uses separately reviewed evidence.

[ORT-020](TRACKER.md#ort-020) applies the owner’s map feedback. The local preview starts on the network and adds dated or explicitly undated public records for promotions, campaigns, collaboration listings, credits, award listings and advertising contacts. The [source notes](docs/ph0/creator-pilot.md#local-map-records) describe the corpus and its scope. The public release continues through the existing phase gates.

On 2026-11-06 the owner requested the collected corpus and existing source refresh on Railway and authorized anonymous viewing. The hosted preview under [ORT-100](TRACKER.md#ort-100) uses the same map, directory and evidence ledger. Its database receives a scoped snapshot of the preview tables. The public pages show sourced observations and coverage, while candidate leads remain operator research. The preview is separate from formal public launch and canonical publication.

[ORT-021](TRACKER.md#ort-021) applies the subsequent product review across the index, profiles, organization pages, evidence ledger, coverage and methodology. It expands the local corpus to 70 dated or explicitly undated observations and preserves shared filter semantics. [ORT-022](TRACKER.md#ort-022) adds bounded local source checks and commercial-candidate discovery at configurable 24–168 hour intervals. The initial schedule uses daily channel checks and three-day record checks. Candidate discovery requires review before it adds a map observation. These are owner-authorized local improvements. Canonical publication, independently reviewed revisions, production intake and hosted operations retain their existing task dependencies. The [product review](docs/product-review.md) records the remaining priorities.

[ORT-023](TRACKER.md#ort-023) broadens local evidence through campaign submissions, publisher credits and coverage from outlets including Kun.uz. It adds rules-first triage of captions, visible or spoken cues and source notes. Gemini is an optional, capped second pass for cleared originals. Both passes write review leads, and scoped human-checked evidence goes through the existing preview import. Live social-platform collection requires source-specific access and permission under [ORT-012](TRACKER.md#ort-012), [ORT-103](TRACKER.md#ort-103) and [ORT-108](TRACKER.md#ort-108).

[ORT-024](TRACKER.md#ort-024) tracks a local pilot across the creator directory. The local worklist and source review ledger record account-level query windows and gaps. Direct post review includes creator-linked advertising accounts when the profiles establish attribution. The pilot will compare direct post evidence with public advertiser and agency credits, then measure evidence yield and review cost before expanding paid analysis. [Cohort coverage](docs/product-review.md#cohort-coverage)

The first pass now records a partial check for all 26 Instagram profiles. Original hyperlinks remain authoritative for handle attribution, including suffixes omitted from display labels. The local cue queue accepts bio roles, co-author credits and linked accounts, and supports creator and priority filters. Partial checks keep the missing history on the worklist. [ORT-024 second pass](docs/product-review.md#directory-review-and-identity-correction)

The next pass links all 34 preview profiles to sourced observations and gives caption-only visual posts their own media review worklist. Reviews record the scope reached. Broader recall measurement requires a sample of independently labeled post media, including posts the text rules did not flag. [Caption and media coverage](docs/product-review.md#caption-and-media-coverage)

Advertiser case studies, publisher credits and scoped profile disclosures supplement post review. The local preview labels founder credits separately from promotions and campaign roles. Current ownership and management each require separate evidence. Historical credits keep the event or role named by the source, with publication dates left unknown when unavailable. They add context without filling missing Instagram coverage. [Campaign and founder credits](docs/product-review.md#campaign-and-founder-credits)

For backfill, prioritize creators with the fewest sourced promotions and campaign roles. Use the end of each actually covered period to schedule the next account review. Historical placements can establish specific roles while current account gaps stay open. [Archived creator and advertiser posts](docs/product-review.md#archived-creator-and-advertiser-posts)

[ORT-025](TRACKER.md#ort-025) hardens the automated pipeline so unreviewed extractions never appear as verified public claims. Connections carry explicit `status` (`candidate`, `accepted`, `reviewed`, `rejected`) and `provenance` (`human`, `model`, `rules`, `seed`), with public views limited to `reviewed` and `accepted`. Automated extraction requires a attributed profile author, an active Gemini verdict, a resolved catalog target without runtime profile/target creation, and a verbatim normalized `quote` inside the post text before a second-pass verification check runs. Auto-accept (`status="accepted"`) applies only to `promotion` and `collaboration` when verification succeeds and `ORTIDA_AUTO_ACCEPT=1` (off by default); all other extracted rows stay `candidate` in the staff review queue on `admin_dashboard`.

Deliver interviews, permission/retention matrix, legal decision, editorial handbook, synthetic prototype, and a 50-candidate source pilot. At least 30 pilot candidates must be legally usable and independently reviewable across at least two source classes, with recorded rejection reasons and review time. The final go/no-go records achievable cohort size, launch content budget, named staffing, and sustainable cost. If access is insufficient, narrow the sample or keep the service private.

<a id="phase-ph1"></a>
### PH1 — Build the trustworthy foundation (3–4 weeks)

Tasks: [ORT-100](TRACKER.md#ort-100) through [ORT-108](TRACKER.md#ort-108), then [ORT-190](TRACKER.md#ort-190). Phase acceptance depends on PH0 go/no-go. Following the user's 2026-11-05 authorization for autonomous implementation, synthetic-only engineering and local/private technical verification may proceed before external PH0 decisions, including dependent interface work needed to exercise the foundation. Task dependencies and all phase acceptance criteria still apply before DONE; engineering progress cannot establish interviews, professional opinions, independent editorial approvals, source rights or operational commitments. This execution allowance does not narrow the final scope or waive a gate.

Deliver migrations, canonical schema, revisions, permissions, private evidence handling, source policies, API contract, and retry-safe jobs. Gate: 25 domain fixtures demonstrate unknown dates, duplicate evidence, wrong-person ambiguity, compensation distinctions, source-policy denial, supersession, and withdrawal; unauthorized users cannot retrieve originals or drafts; a repeated import produces no duplicate assertion.

ORT-102's synthetic verification covers all nine relationship predicates, per-field support after source loss, current policy and reviewer revocation, sealed citations and concurrent publication. Record pages expose all citations and applicable typed details. The real creator preview remains a separate local corpus; its migration into reviewed canonical records and formal foundation acceptance are still pending.

<a id="phase-ph2"></a>
### PH2 — Deliver an evidence-led private alpha (4–5 weeks)

Tasks: [ORT-200](TRACKER.md#ort-200) through [ORT-209](TRACKER.md#ort-209). Depends on PH1.

Deliver search/list, four profile kinds, record/source pages, map, timeline, moderation, responses/corrections, coverage, and three-language accessible journeys. Gate: 50 approved records in a private alpha; all publication invariants hold; map/list/timeline match the same versioned query; no critical mobile/keyboard blockers; users meet comprehension/evidence-discovery targets or the design is revised.

<a id="phase-ph3"></a>
### PH3 — Public beta and reliable daily operation (3–4 weeks)

Tasks: [ORT-300](TRACKER.md#ort-300) through [ORT-308](TRACKER.md#ort-308). Depends on PH2.

Deliver lists, opt-in alerts, comparisons, analytics, exports/read API, seed cohort, security/performance validation, monitoring, and recovery. Gate: the proposed 200-occurrence floor or an explicitly revised PH0 scope; 100% publication validation; source-policy compliance; zero unresolved critical/high exploitable findings; successful restore/deletion propagation drills; named editor and on-call coverage; all section 2 launch checks passed. Publish limitations and operate a two-week monitored beta before broad promotion. Field-only metrics are reported when enough traffic exists, not fabricated at launch.

<a id="phase-ph4"></a>
### PH4 — Agencies, ownership, media, and public contracts (4–6 weeks)

Tasks: [ORT-400](TRACKER.md#ort-400) through [ORT-404](TRACKER.md#ort-404). Depends on a stable PH3 beta and source-specific legal/access clearance.

Gate: at least ten independently reviewed examples each of agency representation/services, media sponsorship, ownership snapshots/changes, and public advertising contracts. Include a cancelled/amended contract, unknown share, disputed source, and uncertain date in tests. Distinguish award/contract/payment and registered/beneficial ownership throughout UI/API/analytics. If ten lawful examples in a category cannot be obtained, keep that category in limited pilot with an explicit coverage label; do not mark the full phase complete.

<a id="phase-ph5"></a>
### PH5 — Expand only on evidence

Tasks: [ORT-500](TRACKER.md#ort-500) through [ORT-504](TRACKER.md#ort-504). Depends on the relevant published workflow and measured demand.

Each adapter needs a current permission record and replay/deletion tests. Each scale change needs a failing benchmark and a successful replacement benchmark. Advanced paths must pass interpretation tests; business features require at least five institutional discovery conversations and an editorial-independence review. These tasks are intentionally not scheduled or represented as beta blockers.

## 10. Risks and unresolved decisions

### 10.1 Risk register

| Risk | Impact / likelihood assumption | Mitigation, trigger, owner |
| --- | --- | --- |
| False identity or overstated payment | Severe / medium | Human merges, typed assertions, field provenance, second approval. Any confirmed wrong-person publication triggers immediate withdrawal and batch review. Editor. |
| Law/terms conflict with aggregation | Severe / high | Source use matrix and local counsel. Permission unclear/revoked → pause source and affected display/derivation. Counsel + engineering. |
| Skewed or incomplete coverage misread as market truth | High / high | Declared cohort/windows, gaps, denominators, no influence ranking. Any comparative chart lacks denominator → block release. Product/editor. |
| Evidence disappears or changes | High / high | Permitted excerpts/captures, hashes, rechecks, availability state. Lost sole support → re-review, withdraw if no longer substantiated. Editor. |
| Doxxing, malicious submissions, harassment | Severe / medium | Data minimization, private intake, scanning/redaction, rate controls, emergency restriction. Security/editor. |
| Source compromise or forged document | High / medium | Authenticity checks, provenance, independent corroboration where necessary, incident-linked re-review. Editor. |
| Editorial backlog or staff conflict | High / high | Capacity measurement, independent reviewer, pause intake, recusal. Managing editor. |
| Publication leaks through a secondary surface | Severe / medium | Shared visibility service, current restriction overlay, signed asset access, withdrawal tests across search/API/exports. Engineering. |
| Data loss or ransomware | Severe / medium | Separate encrypted backups/credentials and measured restore. Backup age >24 h pages on-call. Operations. |
| Trilingual meaning drifts | High / medium | Controlled glossary, versioned translations, native review, fallbacks clearly marked. Design/editor. |
| Costs exceed funding | High / medium | Monthly review of storage, license, staff, and queue cost; caps on fetches/uploads; no scale services without a benchmark. Product. |

### 10.2 Decision register

| ID | Open decision / proposed default | Owner and closing task |
| --- | --- | --- |
| D01 | Legal operator, media classification, governing jurisdictions, and lawful basis for named public profiles. No production publication until settled. | Counsel, [ORT-011](TRACKER.md#ort-011) |
| D02 | Hosting/backup vendors and subprocessors. Default local deployment; foreign processing requires a documented applicable route. | Engineering + counsel, [ORT-011](TRACKER.md#ort-011), [ORT-107](TRACKER.md#ort-107) |
| D03 | Precise source rights, API eligibility, quotas, retention, analytics/export permissions. Defaults are restrictive, not assumed grants. | Data lead, [ORT-012](TRACKER.md#ort-012) |
| D04 | Cohort/categories, feasible 90-day coverage, review capacity, and seed count. Proposed numbers remain assumptions. | Product/editor, [ORT-015](TRACKER.md#ort-015), [ORT-016](TRACKER.md#ort-016) |
| D05 | Funding, team availability, budget, and longer-term commercial model. | Product, [ORT-016](TRACKER.md#ort-016), [ORT-504](TRACKER.md#ort-504) |
| D06 | Final Uzbek/Russian terminology and content translation capacity. Draft labels in DESIGN require native review. | Design/editor, [ORT-106](TRACKER.md#ort-106) |
| D07 | Ortida domain, trademark/name clearance, operator contacts, and public notices. No domain or name clearance was performed. | Product/counsel, [ORT-016](TRACKER.md#ort-016) |

## 11. Maintaining this baseline

Keep requirements, policy, task IDs, and enum meanings stable. A scope change records its rationale, affected task IDs, migration/re-review impact, and revised acceptance criteria before implementation. Revalidate platform terms monthly and at connector activation; revalidate applicable law before launch and on notified amendments. Research completion is distinct from permission, legal approval, usability validation, or working software. TRACKER must preserve that distinction.
