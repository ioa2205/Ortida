# Ortida — Delivery Tracker

Version: 2.9 · Initialized: 2026-11-05 · Updated: 2026-11-06 · Baseline: [PLAN.md](PLAN.md) and [DESIGN.md](DESIGN.md).

**Current state.** The [Railway map](https://web-production-42da4.up.railway.app/en/map) serves 34 creator profiles, 92 targets, 154 source-linked observations and 112 source URLs. Profiles, evidence and coverage are available without an account. The snapshot preserves 63 scoped reviews and 78 research leads. Public pages exclude the unreviewed queue and operator notes. Railway checks 50 enabled monitors, including four daily feeds and supported record sources on a three-day interval. The local web server, worker and Compose services have stopped at the owner's request. The local database volume is preserved. Hosted GitHub CI and formal phase acceptance remain open.

Current inventory: **57 tasks — 9 DONE, 37 TODO, 2 IN_PROGRESS, 4 IN_REVIEW, 5 BLOCKED, 0 DEFERRED.** Update this summary whenever statuses change. A task waiting only for planned dependencies remains TODO.

**Resume point.** The collected creator dataset and refresh service are live on Railway under [ORT-100](#ort-100) and [ORT-022](#ort-022). Domain setup is documented in the [deployment instructions](README.md#railway-preview). Continue [ORT-024](#ort-024) with `--fewest-commercial-records` and inspect a representative sample when playable Reel access returns. Four profiles have yet to gain a promotion or campaign observation. [ORT-102](#ort-102) and [ORT-103](#ort-103) remain in engineering review. Formal phase status is recorded in the [PH0 ledger](docs/ph0/gate-evidence.json).

## 1. How to maintain progress

| Status | Meaning / evidence required |
| --- | --- |
| TODO | Acceptance work is queued. An inherited synthetic prototype may cover part of the scope. |
| IN_PROGRESS | A named owner is actively working; record start date and next step. |
| IN_REVIEW | Implementation/deliverable and relevant verification evidence are available; acceptance is not yet confirmed. |
| BLOCKED | Work cannot proceed because of a specific external or unresolved condition; record blocker, owner, next action, and review date. |
| DONE | All task acceptance criteria are met and evidence/reviewer are recorded. Check the box only now. |
| DEFERRED | Explicit scope/schedule decision with reason and reconsideration trigger. Not equivalent to DONE. |

**Priority:** P0 = required for correctness/safety or the phase gate; P1 = committed feature/work within that phase; P2 = conditional later investment. P1 tasks listed in a gate are still required to complete that gate. Priority is not a claim that PH4 work precedes beta work.

Each task retains its `ORT-nnn` ID permanently; do not renumber after insertion. Phase membership maps to the corresponding anchor in PLAN. Dependencies reference IDs, not vague “backend complete” conditions. Split a task by adding new IDs and explicitly recording which acceptance criteria move; do not silently weaken criteria or recycle completed IDs.

For every status change, append a dated activity entry with: task ID, previous/new status, named owner, artifact/PR/test/research evidence, result, outstanding issue, and next action. Keep evidence in the task's evidence field or a linked issue. A PR merge alone does not prove acceptance. For non-code work, a dated decision memo, approved source register, interview synthesis, or measured drill is appropriate evidence.

Before DONE: verify dependencies, review acceptance, record the verifier, update related PLAN/DESIGN sections if behavior changed, and add release/migration/re-review impact where relevant. After a failure or changed requirement, reopen the task and explain why. Never mark legal/access gates complete based on this research summary alone.

## 2. Completed planning baseline

<a id="ort-000"></a>
### ORT-000 — Produce the planning package

- [x] **DONE · P0 · Planning · Owner: planning author**
- Dependencies: none.
- Acceptance: three Markdown files define product analysis, bounded research, design/technical contracts, phased scope, stable task IDs, dependencies, and measurable gates; implementation is excluded.
- Evidence: [PLAN.md](PLAN.md), [DESIGN.md](DESIGN.md), this tracker; document consistency checks performed on 2026-11-05. This records document completion, not stakeholder sign-off or implementation validation.

<a id="ort-001"></a>
### ORT-001 — Establish a cited desk-research baseline

- [x] **DONE · P0 · Planning · Owner: planning author**
- Dependencies: none.
- Acceptance: directly inspect the requested reference's exploration/evidence flow; research comparable products, official platform access constraints, Uzbek public-record sources, relevant law, and baseline stack; distinguish verified facts, inference, and unresolved access.
- Evidence: [PLAN §4](PLAN.md#4-research-findings-and-their-implications), including dated primary-source links and inspection limitations. No authenticated API/registry access or legal opinion was obtained.

## 3. PH0 — Feasibility and product validation

Plan gate: [PH0](PLAN.md#phase-ph0). The owner authorized local previews of public profiles and sourced connections under ORT-019 and ORT-020. The versioned publication workflow uses fictional data for rehearsal.

<a id="ort-010"></a>
### ORT-010 — Validate users, use cases, and cohort selection

- [ ] **BLOCKED · P0 · PH0 · Owner: product researcher (unassigned; Codex prepared materials)**
- Dependencies: [ORT-000](#ort-000), [ORT-001](#ort-001).
- Acceptance: interview at least 12 people covering consumers, journalists/researchers, creators/brands, and editorial contributors; include Uzbek/Russian speakers and mobile users. Rank the three strongest jobs, record contrary evidence, and define a transparent cohort/category selection method and measurable demand signals.
- Evidence: [discovery protocol](docs/ph0/discovery.md) and [empty results](docs/ph0/discovery-results.json) prepared 2026-11-05 under ORT-017. The ledger has 0 recorded interviews and no synthesis or selection decision for formal acceptance.
- Blocker: no assigned researcher/recruitment access or actual consenting participants. User/product lead must assign a researcher and enable recruitment of 12 adults across the required segments/languages/mobile mix; no outreach or participant results were invented. Next: conduct interviews, record private evidence references and synthesize. Review: 2026-11-12 or when input arrives.

<a id="ort-011"></a>
### ORT-011 — Resolve legal basis, publication, residency, and retention

- [ ] **BLOCKED · P0 · PH0 · Owner: Uzbek counsel + privacy lead (unassigned)**
- Dependencies: [ORT-000](#ort-000), [ORT-001](#ort-001).
- Acceptance: obtain a written, current-law review of operator/media status, named profiles, lawful processing, registration, source reuse, advertising/copyright/reputation duties, restricted categories/minors, subject rights, incident deadlines, hosting/transfers/subprocessors, and backup/deletion rules. Review the effective Uzbek texts and 2026 amendments; produce allowed/prohibited use cases and publication escalation criteria.
- Evidence: [counsel brief and decision template](docs/ph0/legal-review.md) prepared 2026-11-05 under ORT-017; actual opinion, effective-law assessment and operational checklist approvals absent. D01 and legal portions of D02 remain open; no production personal-data publication before completion.
- Blocker: operator/vendor facts and retained Uzbek counsel/privacy lead are not supplied. User/product lead must identify the operator and engage the reviewers for the written decisions. Next: resolve L01–L13, permitted/prohibited uses and retention/vendor/deadline rules; reconcile source and editorial policy. Review: 2026-11-12 or when input arrives.

<a id="ort-012"></a>
### ORT-012 — Build and verify the source-access register

- [ ] **BLOCKED · P0 · PH0 · Owner: data lead + counsel (unassigned)**
- Dependencies: [ORT-001](#ort-001).
- Acceptance: evaluate Instagram/Meta, TikTok, YouTube, Telegram, official corporate records, procurement, open data, and direct submissions. For each, record actual access results, permitted fetch/store/display/export/analytics/ML uses, terms version, quotas, refresh/deletion, coverage, and fallback. Test only authorized endpoints; mark ungranted/unavailable access explicitly. Do not infer broad API permission from public visibility.
- Evidence: [eight-family register](docs/ph0/source-register.json) and [documentation/access report](docs/ph0/source-access.md), 2026-11-05. Twelve observations (eleven web documentation/landing-page reads and one repository inventory); no authenticated API calls, dataset/filing downloads or grants. All six uses unknown and all eight sources disabled. D03 remains open; this is documentation review, not a successful authorized access pilot.
- Blocker: no accountable data/counsel owner, selected pilot-source decisions or evidenced source-specific access/reuse grants. User/product lead must assign reviewers and supply/obtain access evidence through a private approved channel where needed; no secrets should enter this repository. Next: execute the bounded authorized spike protocol for selected sources, populate actual results/rights/clocks, or explicitly keep unavailable sources disabled. Review: 2026-11-12 or on new evidence.

<a id="ort-013"></a>
### ORT-013 — Establish editorial rules and accountable staffing

- [ ] **BLOCKED · P0 · PH0 · Owner: managing editor (unassigned)**
- Dependencies: [ORT-000](#ort-000), [ORT-001](#ort-001).
- Acceptance: approve taxonomy, evidence thresholds, financial-stage wording, independent/senior review, conflicts/recusal, response/correction/appeal process, emergency restrictions, and escalation. Assign an editor and independent reviewer; tabletop-test ten misleading/ambiguous cases. Reconcile handbook with ORT-011 before PH0 exit.
- Evidence: [draft handbook v0.1](docs/ph0/editorial-handbook.md) and [ten synthetic tabletop cases](docs/ph0/editorial-cases.json), prepared and desk-reviewed by Codex 2026-11-05 against PLAN/DESIGN. Human results: 0; handbook approval, staffing commitments, legal reconciliation and escalation contacts absent.
- Blocker: no named managing editor, independent/additional senior reviewer, independent appeal coverage or counsel reconciliation. User/product lead must assign actual staff with availability and review the draft. Next: moderate all ten cases, resolve disagreements, approve the policy/version and record staffing/escalation evidence. Review: 2026-11-12 or when input arrives.

<a id="ort-014"></a>
### ORT-014 — Prototype and test core exploration journeys

- [ ] **TODO · P0 · PH0 · Owner: product designer**
- Dependencies: [ORT-010](#ort-010), [ORT-013](#ort-013).
- Acceptance: create a synthetic clickable prototype of search → profile → record → evidence, list/map/timeline switching, and correction intake at mobile/desktop widths. Test 12 participants with at least four per UI language and six primarily mobile; meet PLAN comprehension/evidence-discovery targets or iterate and retest affected journeys.
- Evidence: the existing synthetic [explorer and record journeys](README.md#local-setup-windows-powershell) provide a runnable starting point. Automated route and container checks are available under ORT-100. Participant testing and manual accessibility observations remain pending.

<a id="ort-015"></a>
### ORT-015 — Run a lawful evidence and editorial-capacity pilot

- [ ] **TODO · P0 · PH0 · Owner: data lead + editor**
- Dependencies: [ORT-011](#ort-011), [ORT-012](#ort-012), [ORT-013](#ort-013).
- Acceptance: process 50 candidate records across at least two permitted source classes; obtain at least 30 independently reviewable, legally usable examples. Measure prep/review time, source loss, duplicates, date/identity ambiguity, rights exclusions, and gaps. Record rejected candidates and validate whether the proposed 90-day cohort/200-occurrence beta floor is realistic.
- Evidence: pending private pilot register, rights records, quality audit, and capacity calculation. No pilot publication is assumed.

<a id="ort-016"></a>
### ORT-016 — Record the PH0 go/no-go and operating commitment

- [ ] **TODO · P0 · PH0 · Owner: product lead + managing editor**
- Dependencies: [ORT-010](#ort-010), [ORT-011](#ort-011), [ORT-012](#ort-012), [ORT-013](#ort-013), [ORT-014](#ort-014), [ORT-015](#ort-015).
- Acceptance: approve or explicitly narrow cohort, sources, budget, timeline, staffing, response coverage, and launch floor based on evidence. Obtain hosting/backup/mail quotes and legal vendor decisions, check Ortida name/domain, and record funding/runway. List any disabled source/category. Resolve D04/D07 and initial D05; no unresolved critical legal/access gate may be waived implicitly.
- Evidence: pending signed decision, named owners, revised assumptions, and concrete next-phase budget.

<a id="ort-017"></a>
### ORT-017 — Prepare and verify the PH0 fieldwork and decision packet

- [x] **DONE · P0 · PH0 · Owner: Codex (preparation only)**
- Dependencies: [ORT-000](#ort-000), [ORT-001](#ort-001).
- Started: 2026-11-05. This is additive preparation for ORT-010–013; no acceptance criterion moves out of those tasks and no phase gate is waived.
- Acceptance: deliver a 12-person discovery protocol and empty result templates; a counsel-ready decision checklist; an eight-family source register separating documentation observations from access/permissions; a draft editorial handbook and ten synthetic tabletop cases with unfilled human results; and reproducible checks for packet integrity, denied/unknown permissions, tracker dependencies, and the open PH0 gate. Keep personal data and secrets out of repository fixtures. Review the packet against PLAN/DESIGN and record actual verification and remaining external work.
- Evidence: [packet](docs/ph0/README.md), [validator](tools/verify_ph0.py), [regression checks](tests/test_verify_ph0.py), [empty external-evidence ledger](docs/ph0/gate-evidence.json), and [verification record](docs/ph0/verification.md). Verifier: Codex, 2026-11-05; all preparation criteria reviewed against PLAN/DESIGN. Integrity checks and 30 regression tests pass; strict PH0 readiness correctly reports NOT_READY with native Python exit 2. This task makes no claim of interviews, legal clearance, source grants, editorial approval, or a passed PH0 gate.
- Next action: use these materials to unblock ORT-010–013 with actual accountable people/evidence; no runtime migration or publication impact. Draft handbook/wording must be re-reviewed against counsel and human tabletop results before approval.

<a id="ort-018"></a>
### ORT-018 — Prepare the initial creator research queue and rehearsal

- [x] **DONE · P0 · PH0 · Owner: Codex (research and synthetic rehearsal)**
- Dependencies: [ORT-001](#ort-001), [ORT-017](#ort-017).
- Acceptance: record at least 20 distinct dated public account references for local review, with source context and pending eligibility and rights. Automate preparation from a local manifest while preserving observations and keeping real leads out of deployment inputs. Seed at least 20 clearly fictional creators idempotently for rehearsal. This preparation is additive to ORT-015 and does not change its acceptance.
- Evidence (Codex, 2026-11-05): [pilot notes and source](docs/ph0/creator-pilot.md), [offline preparation command](tools/prepare_creator_pilot.py), [queue regressions](tests/test_prepare_creator_pilot.py), and local ignored `artifacts/creator-pilot/review-queue.json`. The command produced 22 distinct leads, each pending review. `git check-ignore` confirmed the source and output files are excluded. The PostgreSQL test and isolated image rehearsal verified 20 fictional creators and 26 fixture records, including repeat seeding on the existing baseline.
- Next: confirm current attribution, eligibility, permitted use and relevant primary evidence for selected leads under ORT-012/015. Enable any provider or model processing only for an approved source scope.

<a id="ort-019"></a>
### ORT-019 — Run a local directory of public creator profiles for UI review

- [x] **DONE · P0 · PH0 · Owner and verifier: Codex (local preview)**
- Dependencies: [ORT-001](#ort-001), [ORT-018](#ort-018).
- Acceptance: import at least 20 distinct, recognizable creator or agency profiles using public display identifiers and dated source references. Provide local search, a platform filter and source links in all three UI languages. Verify repeat import, isolation from fictional relationship records and disabled hosted routes. Leave the local app running for the owner's review.
- Evidence (2026-11-05): [source selection and import](docs/ph0/creator-pilot.md#local-profile-preview), [import command](ortida/core/management/commands/import_creator_preview.py), [migration 0007](ortida/core/migrations/0007_creator_preview_profile.py), and [regression tests](tests/test_creator_preview.py). Two imports left exactly 26 profiles (18 Instagram, 6 YouTube, 2 Telegram) and preserved 26 fictional records. The manifest and browser captures are under ignored `artifacts/`. The full PostgreSQL suite passed 221 tests and 4 subtests. Chrome verified 26 profile pages, English/Uzbek/Russian rendering, form navigation, linked sources, and desktop and mobile widths. The isolated deployment image passed readiness after migration and returned 404 for the preview route. The [local directory](http://127.0.0.1:8000/en/creators) is running.
- Next: the owner’s map and directory feedback is implemented under ORT-020.

<a id="ort-020"></a>
### ORT-020 — Open the local preview on a sourced relationship map

- [x] **DONE · P0 · PH0 · Owner and verifier: Codex (local preview)**
- Dependencies: [ORT-001](#ort-001), [ORT-019](#ort-019).
- Acceptance: use the owner’s reference for the dark network workspace, with map/index navigation, filters, zoom, an in-place source inspector and shareable selection. Replace the bordered directory grid with an index. Import real connections with explicit relationship types, sources and a narrow claim. Verify pointer and keyboard access to records, repeat imports, mobile layouts and local preview isolation.
- Evidence (2026-11-05): [source notes](docs/ph0/creator-pilot.md#local-map-records), [migration 0008](ortida/core/migrations/0008_creator_preview_connections.py), [map](http://127.0.0.1:8000/en/map) and [route and import tests](tests/test_creator_preview.py). Imported 34 connections twice with 19 linked creators, 16 targets and 12 sources. The map has 42 nodes including 7 creators without an imported connection. Chrome verified canvas point and line selection, hash navigation, filters, search, layouts and zoom across desktop and mobile widths in the three UI languages. Real manifests and browser captures stay in ignored `artifacts/`.
- Follow-up (2026-11-06): outbound profile and evidence links open in a new tab. Both header search variants use the same focus treatment and retain the slash shortcut. Frontend build and nine targeted PostgreSQL tests passed.
- **Favicon (2026-11-06).** The shared layout uses a [map-inspired SVG](ortida/core/static/ortida/favicon.svg). Static collection fingerprinted the file, and a production-style request returned the SVG with its image content type.
- Next: continue real-source coverage under ORT-024. The separate Railway preview is recorded under ORT-100.

<a id="ort-021"></a>
### ORT-021 — Unify the preview and deepen sourced connections

- [x] **DONE · P0 · PH0 · Owner and verifier: Codex (local preview)**
- Dependencies: [ORT-019](#ort-019), [ORT-020](#ort-020).
- Acceptance: audit the running product, align preview pages with the map design without outlined cards, expose creator and organization profiles in one index, add a filtered evidence ledger, group recurring observations on the graph, preserve date/type/focus filters between views, expand verified public commercial evidence, and correct misleading methodology/coverage content. Verify existing URLs, three-language controls, keyboard and mobile access, graph-to-source navigation and local isolation.
- Evidence (2026-11-05): [audit](docs/product-review.md), [shared page styles](frontend/workspace.css), [map and ledger representation](ortida/core/creator_map.py), and additive migrations `0009`–`0011`. Imported 70 observations, 39 targets and 26 creator profiles with 48 distinct source URLs. The 36 new observations were checked against public posts, with no model API calls. The corpus still has 19 linked creators and 7 unlinked profiles. Chrome verified 65 nodes, a ten-occurrence grouped connection, keyboard search, focus/reset, date and relationship filters, map/ledger parity for a 12-record query, browser Back, canvas selection, layouts/zoom, and all 70 source links. Desktop and 320/390/768 px layouts were checked in the three UI languages.
- Verification (Codex, 2026-11-05): full checks passed **237 PostgreSQL tests and 4 subtests**, lock/build/catalog/system/migration checks, Ruff and mypy. The isolated image applied migrations through `0011` and passed readiness, HTTPS, static assets, non-root execution, and 404 checks on all local-preview route families. Final filter normalization received a rebuilt frontend and **23 passing focused PostgreSQL tests**. The graph has 65 nodes and 60 grouped connections. Local manifests/captures remain ignored; native/editorial release acceptance remains open.
- Next: carry canonical current-source support into ORT-102. The preview's source observations are separate from independently reviewed publication records.

<a id="ort-022"></a>
### ORT-022 — Refresh configured public sources in the local preview

- [x] **DONE · P1 · PH0 · Owner and verifier: Codex (local preview)**
- Dependencies: [ORT-019](#ort-019), [ORT-021](#ort-021).
- Acceptance: run bounded, deterministic checks on explicitly configured public sources, preserve dates and baseline/change status, discover commercial candidates without automatic publication, deduplicate work, handle source and database failures, and show actual check state in coverage. Provide a runnable local schedule and operator controls. This task adds local preview capability and does not replace ORT-108's production acceptance.
- Evidence (2026-11-05): [refresh command](ortida/core/management/commands/refresh_creator_sources.py), [worker](ortida/core/preview_refresh.py), [bounded fetch/parser](ortida/core/preview_sources.py), [launcher](tools/start_preview_refresh.ps1) and [regression cases](tests/test_preview_refresh.py). Four feeds use 24-hour intervals. Supported post/PDF references use 72 hours. Initial run checked 47 configured URLs and found one new candidate. A 10.5 MB PDF initially exceeded the HTML-sized limit and passed after adding the documented 20 MB PDF bound. One URL whose claims depend on an embedded video description was placed on manual review, leaving 46 enabled monitors. Check history starts with migration `0011`; earlier attempts retain their original monitor timestamps, without invented history rows.
- Verification (Codex, 2026-11-05): the final suite and 23 focused PostgreSQL tests passed. All **46 enabled monitors** reported available after actual bounded checks. Rechecking one known post wrote the first actual `CreatorPreviewCheck` history row and created no duplicate candidate. The local queue held one candidate. Worker start, stop and repeat-start were exercised. Latest-message discovery has documented history/media coverage gaps.
- **Railway follow-up (2026-11-06).** The hourly `source-refresh` service uses the same management command and PostgreSQL database as the hosted map. The first on-demand cron run exited without error. No enabled monitors were due at that time. Configured source intervals remain 24 hours for four feeds and 72 hours for supported record sources, with backoff. The job makes zero Gemini calls.
- Next: review discovery candidates and carry the tested approach into permission-scoped production jobs under ORT-103/108.

<a id="ort-023"></a>
### ORT-023 — Deepen commercial evidence and triage caption and media cues

- [x] **DONE · P0 · PH0 · Owner and verifier: Codex (local preview)**
- Dependencies: [ORT-021](#ort-021), [ORT-022](#ort-022).
- Acceptance requires traceable public-source observations beyond caption keywords, source and timestamp-linked cues from local text rules and bounded optional Gemini review of cleared originals, plus repeatability, budget controls, local access, localization and hosted isolation.
- The 2026-11-05 import added 29 observations and eight profiles, reaching 99 observations on 87 typed edges, 34 creators (31 linked), 56 targets and 65 distinct source URLs. The rules pass saved 23 lead rows and 41 cues from public-source notes with zero Gemini requests. One live Gemini 3.1 Flash-Lite request found visible brand text at 00:02 and a code at 00:03 in a six-second fictional clip. [Source notes](docs/ph0/creator-pilot.md#commercial-content-review), [local command and manifest](README.md#local-commercial-content-review), [migration 0012](ortida/core/migrations/0012_creator_content_leads.py)
- **248 PostgreSQL tests and 4 subtests passed**, alongside the build, system and migration checks, Ruff and mypy. Repeat imports preserved profile, observation and lead counts. Chrome verified 90 nodes, 87 typed edges, HTTPS links on all 99 map records, the Kun.uz source in the inspector and the lead queue in three languages at 1440, 390 and 320 px. The isolated Docker image applied `0012`, passed readiness and returned 404 for the local lead route. [Regression cases](tests/test_preview_triage.py), [container smoke](tools/smoke_container.py)
- Public campaign credits and screenshots document Instagram integrations. Direct automated Instagram media collection requires authorized access. Model analysis of real clips requires cleared originals and a billing-enabled project. Credentials use ignored `.env`. Websites and publisher descriptions in this batch were manually reviewed.
- Continue ORT-102. Production access and scheduled intake remain tracked under ORT-012/103/108.

<a id="ort-024"></a>
### ORT-024 — Pilot commercial coverage across the creator directory

- [ ] **IN_PROGRESS · P0 · PH0 · Owner: Codex (local preview)**
- Dependencies: [ORT-022](#ort-022), [ORT-023](#ort-023).
- Acceptance requires a verified account and source inventory for each existing creator, coverage through a stated date with explicit gaps, a deduplicated review queue with post or campaign evidence, and a measured backfill and repeat-check pilot for reachable sources. Evaluate the share of known ads recovered in a hand-reviewed sample, reviewer time and model spend per verified observation. Keep collection and relationship approval separate.
- Started 2026-11-05. The initial database audit found 26 Instagram profiles out of 34 and zero direct Instagram references among 99 observations. The 34-profile worklist now includes identity sources, review status and due dates. Eight scoped reviews across six creators capture the Meta queries, partial public-profile reads and a creator-linked advertising account. Two Meta queries returned zero labeled items, including one 90-day window. [Coverage audit](docs/product-review.md#cohort-coverage), [account roster](http://127.0.0.1:8000/en/coverage/accounts)
- The initial direct Instagram batch added 11 records and eight targets, including two named promotions, three co-published Reels, five self-disclosed ambassador roles and one product reference. Thirty-three creators now have a sourced observation. The six-item cue pilot prioritized the two manually identified promotions, marked three co-authored Reels as possible cues and found no cue in the remaining caption. Zero Gemini calls. A timed check of two profiles and three selected Reel captions took 128 seconds wall clock, including navigation and analysis. [Pilot evidence](docs/product-review.md#direct-instagram-pilot)
- Verified the local schema through `0014`, repeat imports, worklist and cue regression cases, and isolated container access controls. The full run passed **262 PostgreSQL tests and 4 subtests**, Django and migration checks, frontend build, Ruff and mypy. Chrome checked all three locales, the two roster pages, the mobile profile and direct Instagram navigation from a 98-node, 97-edge map. The final coverage navigation change passed 33 focused PostgreSQL tests and a loopback response check. [Coverage tests](tests/test_preview_coverage.py), [container smoke](tools/smoke_container.py)
- The second pass added 12 Instagram observations and seven targets. The map now has 105 nodes and 106 typed edges. Thirty source checks include a partial review of every Instagram profile, and the lead queue has 53 rows. Source research corrected Seraphena's account to `@seraphena____` using the award article's hyperlink. The rules now retain stated roles, unknown handles and co-author evidence with zero Gemini requests. The worklist keeps partial history due, and the queue filters by creator and priority. [Second pass and identity evidence](docs/product-review.md#directory-review-and-identity-correction)
- The second-pass full run passed **264 PostgreSQL tests and 4 subtests**, build, Django/migration checks, Ruff and mypy. Final cue and filtering changes passed 35 focused PostgreSQL tests, followed by a passing recovery-link test. The refreshed frontend passed browser checks at 390 px in all three locales. Form submission and language changes preserved the creator/priority filters. The map opened the original Colgate source, and the corrected Seraphena profile opened the verified account. The isolated image passed migration, readiness, runtime and route-isolation checks. [Cue regressions](tests/test_preview_triage.py), [backfill regression](tests/test_preview_coverage.py)
- Continue the 90-day backfill for reachable public posts and brand-side sources. The worklist has 34 unresolved account windows, including partial checks. Founder and management cues remain available for corroboration. A representative recall sample, sustained repeat checks and authorized unattended Meta access remain open. Handle API permissions under ORT-012. [Source-access task](#ort-012)
- On 2026-11-06, Codex inspected nine primary profiles and a linked advertising account. The pass checked 39 selected captions or co-author lists and 12 advertising account tiles. It added three promotions (Dr. Althea, BLACK RUSSIA and iTV) and three separately labeled co-publications (ONE23, Yunga and Belbal). The graph has 111 nodes, 112 edges and 128 observations. Bek Vines gains his first map records. The import took 29 supplied materials into a queue of 78 distinct leads and added ten scoped reviews. Repeat imports preserved counts and used zero Gemini calls. [Source findings](docs/product-review.md#caption-and-media-coverage)
- Caption-only visual posts and supplied clips stay in the media review worklist. Observed frame or speech notes count as partial review. Scoped decisions survive identical input and reset for changed material. Migration `0015` classified old leads. Current states are 40 pending, one partial, 22 unrecorded and 15 text sources. The rules match Uzbek case endings on brand names and leave collisions unresolved. All three selected promotions reached “Review first.” A representative estimate of advertisement recall remains open. [Regressions](tests/test_preview_triage.py)
- Verification (Codex, 2026-11-06). The full PostgreSQL run passed 333 tests and 4 subtests with build, migration, lint and type checks. After tightening the default for supplied clips, 38 focused PostgreSQL tests and the final isolated container smoke passed. Browser checks verified the new map inspector link and combined filters across English, Russian and Uzbek, including a 390 px viewport. Next, sample flagged and unflagged posts from several creators and time direct media inspection. Record unavailable media separately and measure how many confirmed commercial cues caption rules missed. Continue original post and advertiser-side backfill in parallel.
- On 2026-11-06, public advertiser, publisher and profile sources added five named campaign roles and seven founder credits across eight creators. The map has 119 nodes, 123 typed edges and 140 observations, and the account ledger has 49 scoped reviews. Migration `0016` adds the separate founder type. Repeat imports preserve the earlier records and reject a duplicate source under a second slug, including alternate forms of the same Reel URL. The full run passed 335 PostgreSQL tests and 4 subtests with build, migration, lint and type checks. Local HTTP checks verified the 12 original links and locators, founder filters, profile navigation and localized labels. The isolated image applied `0016`, passed readiness after migration and kept the local routes unavailable in hosted mode. [Evidence and limits](docs/product-review.md#campaign-and-founder-credits)
- The selected media sample remained pending. Work settings disabled the local browser and the public lookup could not retrieve the three sampled Reels. The queue retains 38 Reels awaiting media inspection. This pass used zero Gemini calls. Next, measure a timed sample when playable access is available and continue backfill on reachable public sites. Authorized unattended Meta access remains under [ORT-012](#ort-012).
- The next pass searched the eight profiles without local promotion or campaign observations. It added five named campaign roles and three promotions across Dili.me, ISOMTV and Seviwa, with eight scoped checks. Repeat import preserved prior rows. Local HTTP checks confirmed the eight record pages, locators and links, the three profiles and a map of 124 nodes and 131 typed edges. The worklist can prioritize the fewest recorded promotions and campaigns. Repeat dates now follow the end of the covered window for primary and advertising accounts. [Archived posts](docs/product-review.md#archived-creator-and-advertiser-posts)
- The bounded refresh registered four supported exact Telegram URLs under the existing configuration. Three were available and the Asialuxe permalink had no matching post in its live HTTP 200 response. The Asialuxe credits cite the caption seen in a cached public archive and carry the unavailable status for the original. The authorized process check confirmed the worker was already running. The text pass used zero Gemini calls. Next, investigate Aziz Estet, Modumami, Momin Live, Shoxrux AC and Yunka A through original creator and advertiser sources. Reel access and representative recall remain open.
- The final local check passed 337 PostgreSQL tests and 4 subtests, build, migration, lint and type checks. The new tests cover overdue primary and linked advertising windows and preserve alphabetical order by default. The isolated runtime image passed readiness, migration, HTTPS and preview-route isolation checks. An immediate refresh replay made zero new source checks. Strict phase readiness remains open.
- The next data pass added Momin Live's UZCARD promotion, his Aroma Parfum collaboration and four participant credits for two Artel episodes. The bounded check found all four exact posts and matched the captions. Local HTTP checks verified the six record pages and a 126-node, 136-edge map. Replay preserved 148 earlier observations and kept the total at 154. Work settings still disable browser access for the Reel sample. The pass used zero Gemini calls. [Advertiser captions](docs/product-review.md#advertiser-posts-and-episode-credits)

<a id="ort-025"></a>
### ORT-025 — Connection accuracy fixes

- [ ] **IN_REVIEW · P0 · PH0 · Owner: Codex (local preview)**
- Dependencies: [ORT-022](#ort-022), [ORT-024](#ort-024).
- Acceptance: separate connection `status` and `provenance`; hide `candidate` and `rejected` records from public pages; backfill legacy snapshot data (`backfill_review_state`); remove automatic risk labels and type coercion; require attributed author, verbatim normalized `evidence_quote`, resolved catalog target, and second-pass verification in automated extraction with `ORTIDA_AUTO_ACCEPT` off by default; keep `seed_expanded_network` non-public; provide a staff review queue, `audit_preview` invariant check, offline-tested `check_connection_sources`, due-order monitoring, updated `MODEL_PRICING`, and CSV export at `/{locale}/connections.csv`.
- Evidence: schema migration `0019_connection_review_state`, regenerated v2 snapshot (`ortida/core/snapshots/creator_network.json`), 16 golden extraction cases (`tests/test_extraction_golden.py`), `audit_preview` (exits 0 on v2 snapshot), and summary in [fix-report.md](docs/audit/fix-report.md). Pending owner review of remaining watchlisted targets, candidate backlog in the review queue, and duplicate target merges.

## 4. PH1 — Foundation

Plan gate: [PH1](PLAN.md#phase-ph1). PLAN allows local synthetic implementation and testing while ORT-016 remains open. Task dependencies still govern acceptance.

<a id="ort-100"></a>
### ORT-100 — Establish the application, environments, and CI

- [ ] **BLOCKED · P0 · PH1 · Owner: Codex (engineering)**
- Dependencies: [ORT-016](#ort-016).
- Acceptance: scaffold the modular Django/DRF application, templates and TypeScript build with supported locked dependencies; document local setup; provision isolated staging; CI runs lint/type/domain tests, migration checks, dependency/secret checks, and build. No production secrets or real private evidence in fixtures; record supported upgrade dates.
- Started: 2026-11-05 under the early synthetic-engineering exception; ORT-016 is not passed. User authorized autonomous implementation/review, public-source research, Railway as the deployment target, and final user review before live deployment.
- Evidence (Codex, 2026-11-05): verified the existing synthetic app, fixtures, correction receipts, and shared list, map and timeline query. Local Compose reported PostgreSQL 17.11 and Redis 7.4.9 healthy. [Local checks](tools/check.ps1) passed the lock, frontend build, catalog compilation, Django and migration checks, Ruff, mypy and **195 tests plus 4 subtests** on PostgreSQL. Packet integrity passed and strict readiness returned exit 2.
- Runtime evidence: [Docker build](Dockerfile) and [isolated smoke test](tools/smoke_container.py) passed on the Linux image. The readiness probe returned 503 before migration and 200 afterward. Verified additive migration `0004`, `check --deploy`, non-root execution, host validation, HTTPS redirects, localized HTML, fingerprinted CSS and access logs without query strings. Fixed the OpenAPI operation-ID collision detected by the deploy check. Runtime Python is 3.13.18 and the Linux server is locked to Gunicorn 26.2.0.
- Latest local verification: **222 PostgreSQL tests and 4 subtests passed**, along with lock, build, system and migration checks, Ruff and mypy. The development database applied `0008` and imported 34 sourced records separately. The isolated image applied all migrations, loaded 26 fixture records and returned 404 for local preview routes.
- Supply-chain evidence: `actionlint` accepted the [CI workflow](.github/workflows/check.yml). Pinned Gitleaks found zero leaks in the initial two-commit Git history and rejected a fabricated credential fixture in a separate check. Windows Python and Linux runtime Python audits reported no known vulnerabilities, and npm audit reported zero. [Maintenance dates and local setup](README.md#runtime-maintenance) are recorded.
- Hosted evidence (Codex, 2026-11-05): created the [private GitHub repository](https://github.com/ioa2205/Ortida), pushed `main` and verified Actions is enabled. The [initial run](https://github.com/ioa2205/Ortida/actions/runs/41988982558), [manual run](https://github.com/ioa2205/Ortida/actions/runs/41992079346) and [directory push](https://github.com/ioa2205/Ortida/actions/runs/41997298197) concluded `startup_failure` before jobs started. The run API returned no jobs or check details. Railway CLI sign-in succeeded and the workspace has no linked project.
- The [coverage run](https://github.com/ioa2205/Ortida/actions/runs/42064079002) also returned `startup_failure`, with `path: BuildFailed`. A fresh diagnostic read found zero jobs, zero check-run annotations, Actions enabled with all actions permitted and read-only workflow defaults. The available API response supplies no specific failure cause. Local verification remains available.
- On 2026-11-06 the [founder-credit run](https://github.com/ioa2205/Ortida/actions/runs/42099154067) again returned `startup_failure` with `path: BuildFailed` and zero jobs. `railway status --json` confirmed the checkout still has no linked project.
- Railway evidence (2026-11-06): provisioned the [Ortida project](https://railway.com/project/c8e52663-00a7-40b7-aff0-7410fcd7232e), linked `ioa2205/Ortida` on `main` and deployed `84ef00d` successfully. PostgreSQL has a persistent volume and no public TCP proxy. The initial pre-deploy command applied migrations and seeded 26 fictional records. Public HTTPS readiness, explorer, focused map and the fingerprinted search stylesheet returned 200.
- **Collected data and open access (2026-11-06).** Imported 34 creators, 92 targets, 154 observations, 51 monitors, one candidate, five check-history rows, 63 scoped reviews and 78 research leads from a checked snapshot. Restored the regular pre-deploy command and removed the transfer variables. `b0e45b3` passed 42 focused PostgreSQL tests and deployed successfully. Readiness, the anonymous map and six other public page requests returned 200. The map had 136 edges and all 154 observations. Staff and lead routes returned 404. The preview password variables were removed. The Gemini key matches the ignored local `.env` and authenticated a Flash-Lite model metadata request. Paid model analysis remains opt-in.
- **Domain handoff (2026-11-06).** Added `ortida.uz` to the Railway web service and Django's host and origin lists. Railway is waiting for the apex route and the ownership TXT record. The owner can copy the exact values from the service's Public Networking settings and complete DNS at aHOST or Cloudflare.
- **Blocker.** The [hosted preview CI run](https://github.com/ioa2205/Ortida/actions/runs/42117325048) concluded `startup_failure`. Successful GitHub Actions execution and ORT-016 remain acceptance dependencies. Diagnose hosted CI startup separately. Review 2026-11-12 or on new evidence.

<a id="ort-101"></a>
### ORT-101 — Implement entities, identity provenance, and reversible matching

- [ ] **IN_REVIEW · P0 · PH1 · Owner: Codex (synthetic engineering)**
- Dependencies: [ORT-100](#ort-100), [ORT-013](#ort-013).
- Acceptance: implement four entity kinds, organization roles, aliases, jurisdictional IDs, dated social-account attribution, and candidate/approved merge-unmerge. A 100-case multilingual/homonym/reused-handle fixture set has no automatic wrong-person merge; redirects and provenance survive undo.
- Started: 2026-11-05 under the local synthetic engineering allowance. ORT-100 and ORT-013 remain dependencies for acceptance.
- Evidence (Codex, 2026-11-05): four entity kinds and organization roles were present. Added a private, sourced organization registry ID model and additive [migration](ortida/core/migrations/0004_registry_identifier.py). [Candidate lookups](ortida/core/identity.py) preserve homonyms, registry conflicts and overlapping dated account attributions. Explorer search reuses name and alias normalization. [Identity tests](tests/test_identity.py) passed on SQLite and PostgreSQL, including 60 multilingual homonym cases, 20 scoped registry cases and 20 dated account cases. No candidate lookup wrote a merge.
- Merge evidence (Codex, 2026-11-05): [review transitions](ortida/core/merges.py) and additive migrations `0005`/`0006` cover proposals, independent approval, undo, dated aliases and audit/outbox records. [Merge tests](tests/test_identity_merges.py) exercised temporary redirects, list/map/timeline and historical reads, current restrictions, competing PostgreSQL approvals, conflicting registry IDs and overlapping promotions. The original revisions and provenance remain intact after undo.
- Next: complete dependency acceptance and editorial review of mapping and conflict policy. ORT-108 will consume identity outbox events for downstream jobs.

<a id="ort-102"></a>
### ORT-102 — Implement assertions, temporal semantics, and revisions

- [ ] **IN_REVIEW · P0 · PH1 · Owner: Codex (synthetic engineering) + editor (unassigned)**
- Dependencies: [ORT-101](#ort-101), [ORT-013](#ort-013).
- Acceptance: implement every DESIGN predicate, compatible endpoints, DateValue/event/interval/snapshot/unknown modes, financial-stage separation, citations to material fields, immutable submitted/public revisions, dataset versions, and restriction overlay. Fixtures reject unsupported paid/ownership claims and reproduce historical publication without revealing restricted content.
- Started: 2026-11-05 under the synthetic engineering allowance. [Publication services](ortida/core/services.py) now require inspectable support for each new material field and reject incidental-only promotion signals, unsupported compensation and attempts to duplicate restricted current promotions. [Editorial regressions](tests/test_editorial.py) passed on PostgreSQL. Existing published rows retain their recorded evidence.
- Engineering review (Codex, 2026-11-05): all nine predicates publish in synthetic cases. [Shared field-support rules](ortida/core/evidence.py) now apply to every public surface and historical version. Losing sole support for scope, money, ownership share or contract identifier hides the record; a permitted retained excerpt preserves it. Current policy references, user activity and reviewer roles are rechecked. Citation reparenting, cached drafts, malformed field lists, unsupported cash claims, non-snapshot ownership and ambiguous calendar dates are rejected. [Integrity regressions](tests/test_assertion_integrity.py) include simultaneous retry and duplicate-promotion publication with one version/outbox/audit result.
- Presentation review: applicable structured amounts, compensation, share and contract attributes appear through an allowlist, preserving decimal zero and unknown nulls. Every citation is visible with stance and locator. Browser checks verified the desktop record, 390 px mobile layout in Russian/Uzbek, localized facts and evidence navigation. The server was restarted; all 34 real profiles, 71 targets and 122 observations remain. One legacy fictional gifted record lacked its disclosure field citation; a new synthetic revision corrected it at dataset version 27, preserving the original. There are 26 current fictional records.
- Verification: **323 PostgreSQL tests and 4 subtests passed**, along with lock, TypeScript/build, catalogs, static collection, Django/migration checks, Ruff, mypy and packet integrity. The final SQLite compatibility run passed **79 tests**, with the two PostgreSQL row-lock cases explicitly skipped. The isolated Linux image passed migrations through `0014`, 503-before-migration/200-after readiness, non-root operation, HTTPS/static/localization checks and local-route isolation. An initial overlapping test invocation collided on `test_ortida`; the recorded full result is the subsequent serial run. No new runtime migration or paid model call was needed.
- Next: complete ORT-101/013 dependency and editorial acceptance; keep PH4 procurement lifecycle work separate. Continue independent roster-wide coverage under ORT-024. Formal phase acceptance remains open.

<a id="ort-103"></a>
### ORT-103 — Implement secure evidence storage and intake primitives

- [ ] **IN_REVIEW · P0 · PH1 · Owner: Codex (synthetic engineering)**
- Dependencies: [ORT-100](#ort-100), [ORT-011](#ort-011), [ORT-012](#ort-012).
- Acceptance: quarantine uploads, enforce PDF/JPEG/PNG and 20 MB/file/five-file limits, scan before parsing, separate originals/derivatives, preserve hashes/locators/rights, and implement redaction/retention metadata. Verify denied original access and refusal of active/oversized/malicious files; public assets require explicit approval.
- On 2026-11-06, migration `0017` and the local `evidence_intake` command added quarantine, bounded file validation, private originals and derivatives, expiry and cleanup. Six focused tests exercised file limits, retry, rights revocation, derivative storage and denial of HTTP file access. A live loopback ClamAV test cleared the generated PNG, detected the EICAR signature, rejected the active PDF and removed expired fixtures. Hosted storage and scanner isolation remain under ORT-107. Public intake and approved preview access remain under ORT-200/206. [Local command](README.md#local-evidence-intake), [intake tests](tests/test_evidence_intake.py)
- The full local build and PostgreSQL run passed 343 tests and 4 subtests. The isolated container applied `0017` and passed its startup and route checks. The refreshed local preview preserved 154 observations across 34 creators.

<a id="ort-104"></a>
### ORT-104 — Implement authentication, authorization, and audit

- [ ] **IN_PROGRESS · P0 · PH1 · Owner: Codex (synthetic engineering)**
- Dependencies: [ORT-100](#ort-100), [ORT-013](#ort-013).
- Acceptance: implement DESIGN role/object permissions, staff MFA, secure sessions/CSRF, revocation, private cases/lists, audit events, and logged break-glass access. Automated permission matrix verifies no IDOR and no author self-approval; technical admin alone cannot publish.
- The inherited [editorial tests](tests/test_editorial.py) verify independent approval and the lack of implicit publisher rights for technical admins. The synthetic slice also checks receipt ownership and CSRF.
- The local staff workspace now uses password and TOTP sign-in, a rotated one-hour session, current editorial-role and device checks, scoped draft access, and audited reads and submission. Focused tests cover token replay, CSRF, another author's draft, role and device revocation, technical admin and hosted denial. Private case/list access, role administration and break-glass remain open. [Staff tests](tests/test_staff.py)
- Full local verification passed 348 PostgreSQL tests and 4 subtests. The isolated container denied staff routes in hosted mode. The refreshed local preview preserved 154 records across 34 creators, and staff sign-in rendered with a CSRF token in English and with localized headings in Uzbek and Russian.

<a id="ort-105"></a>
### ORT-105 — Implement the shared query and versioned API contract

- [ ] **TODO · P0 · PH1 · Owner: backend engineer**
- Dependencies: [ORT-102](#ort-102), [ORT-104](#ort-104).
- Acceptance: define OpenAPI, ExplorerQuery, normalized filters, version/restriction metadata, cursor binding, typed errors, limits, and optimistic concurrency. Contract tests cover at least 20 visibility/time/filter cases. All public serializers use the common visibility service; drafts cannot affect facets or counts.
- Evidence: inherited [query and visibility tests](tests/test_exploration.py) cover view parity, filter validation, cursor binding and denied history/source access. ORT-100's deploy check now passes OpenAPI generation with distinct list/detail operation IDs. Full contract coverage and optimistic concurrency remain pending.

<a id="ort-106"></a>
### ORT-106 — Establish visual components and three-language vocabulary

- [ ] **TODO · P0 · PH1 · Owner: designer + native-language editors**
- Dependencies: [ORT-014](#ort-014), [ORT-013](#ort-013).
- Acceptance: implement design tokens, semantic controls, focus/error/status components, locale routing/catalogs, typography licenses, and reviewed Uzbek/Russian/English glossary. Verify long strings, Uzbek apostrophes/Cyrillic content, fallback language labeling, and distinct promotion/fee/payment wording. Closes D06 for beta vocabulary.
- Evidence: pending component review, native-editor sign-off, contrast checks, and locale fixtures.

<a id="ort-107"></a>
### ORT-107 — Design and provision the secure operating environment

- [ ] **TODO · P0 · PH1 · Owner: engineering/operations lead**
- Dependencies: [ORT-100](#ort-100), [ORT-011](#ort-011), [ORT-012](#ort-012).
- Acceptance: document threat/data-flow model; provision approved app/DB/queue/storage/recovery services with isolation, TLS, least privilege, encryption, secrets, and source egress controls. Confirm physical residency/subprocessors against D02 and establish incident/rollback/recovery runbooks and owners.
- Evidence: pending architecture review, provider agreements/configuration evidence, and threat-control checklist.

<a id="ort-108"></a>
### ORT-108 — Implement imports, jobs, rights clocks, and safe source checks

- [ ] **TODO · P0 · PH1 · Owner: data/backend engineer**
- Dependencies: [ORT-103](#ort-103), [ORT-104](#ort-104), [ORT-107](#ort-107).
- Acceptance: support manual imports plus one permitted pilot adapter, SourcePolicy action checks, DB outbox/JobRun, idempotency, cursor checkpoints, bounded retries/dead-letter, rechecks, deletion clocks, and pause/replay. Demonstrate queue loss, duplicate delivery, 429, authorization failure, changed source, SSRF rejection, and retention expiry without data loss/duplicate publication.
- Evidence: pending adapter manifest, failure/replay results, permission-denial cases, and operator instructions.

<a id="ort-190"></a>
### ORT-190 — Pass the PH1 foundation gate

- [ ] **TODO · P0 · PH1 · Owner: engineering lead + editor**
- Dependencies: [ORT-101](#ort-101), [ORT-102](#ort-102), [ORT-103](#ort-103), [ORT-104](#ort-104), [ORT-105](#ort-105), [ORT-106](#ort-106), [ORT-107](#ort-107), [ORT-108](#ort-108).
- Acceptance: exercise at least 25 mixed domain fixtures and a full intake → review-ready draft flow; prove missing evidence/wrong role blocks publication, private originals remain inaccessible, repeat import is idempotent, and migrations restore cleanly. Resolve all foundation correctness/security blockers before alpha work is accepted.
- Evidence: pending phase review, fixture results, and issue disposition.

## 5. PH2 — Private alpha

Plan gate: [PH2](PLAN.md#phase-ph2).

<a id="ort-200"></a>
### ORT-200 — Deliver submissions and the independent review workspace

- [ ] **TODO · P0 · PH2 · Owner: full-stack engineer + editor**
- Dependencies: [ORT-190](#ort-190).
- Acceptance: complete three-step intake/receipt, unresolved-identity handling, source/claim split review UI, required checklist, changes/reject/escalate actions, independent and senior approvals, and atomic publication. Verify concurrent reviews, author conflicts, private contact separation, and failure rollback.
- Evidence: pending browser/domain tests and an editor-observed end-to-end publication drill.

<a id="ort-201"></a>
### ORT-201 — Deliver responses, corrections, appeals, and withdrawal

- [ ] **TODO · P0 · PH2 · Owner: full-stack engineer + managing editor**
- Dependencies: [ORT-200](#ort-200), [ORT-203](#ort-203), [ORT-206](#ort-206).
- Acceptance: implement public request forms, verified representative attribution without profile ownership, private cases/deadlines, independent appeal, superseding revisions, public-safe change history, and immediate restriction. Verify current and historical UI/API/evidence cannot retrieve restricted material; preserve only lawful tombstone/history content.
- Evidence: pending correction/appeal drill, concurrent restriction tests, and service-hours/escalation page draft.

<a id="ort-202"></a>
### ORT-202 — Deliver multilingual search, lists, and filters

- [ ] **TODO · P0 · PH2 · Owner: full-stack engineer**
- Dependencies: [ORT-190](#ort-190).
- Acceptance: implement exact/alias/trigram/FTS search, disambiguation, URL-preserved filters, pagination, loading/empty/gap/error states, and accessible mobile cards. Intended entities appear top-five in ≥90% of 100 reviewed multilingual queries; query language/transliteration never merges identities.
- Evidence: pending relevance benchmark, browser/keyboard tests, and shared-query parity results.

<a id="ort-203"></a>
### ORT-203 — Deliver profiles and canonical record/history pages

- [ ] **TODO · P0 · PH2 · Owner: full-stack engineer + designer**
- Dependencies: [ORT-202](#ort-202), [ORT-200](#ort-200).
- Acceptance: implement all four profile kinds, account/brand/operator distinctions, relationship prose, dates/unknowns/statuses, original-language source context, revision links, correction actions, canonical locale links and redirects. Evidence is one action from a record and two from a profile; no unsupported auto-generated biography.
- Evidence: pending route/browser tests and editorial content review.

<a id="ort-204"></a>
### ORT-204 — Deliver bounded, accessible network exploration

- [ ] **TODO · P1 · PH2 · Owner: frontend engineer**
- Dependencies: [ORT-202](#ort-202), [ORT-203](#ort-203).
- Acceptance: implement lazy Cytoscape one-hop exploration, node kinds, direction/predicate labels, aggregation membership, 75/150 default and 200/400 hard budgets, explicit truncation, stable layout, inspector/deep links, and equivalent keyboard/DOM neighbor lists. Map membership agrees with the query; aggregation cannot overstate evidence strength.
- Evidence: the separate local map under [ORT-020](#ort-020) exercises the overview, layout controls, source inspector and deep links. The versioned query integration, full acceptance and load measurements remain pending.

<a id="ort-205"></a>
### ORT-205 — Deliver the temporal explorer

- [ ] **TODO · P1 · PH2 · Owner: frontend/backend engineer**
- Dependencies: [ORT-202](#ort-202), [ORT-203](#ort-203).
- Acceptance: implement event versus publication axes, exact/uncertain/undated events, interval/as-of/snapshot treatments, accessible date inputs, gap labels, and record drill-down. Timeline/list/map filters and dataset version stay synchronized; a capture date never silently becomes an event date.
- Evidence: pending temporal fixtures, cross-view tests, and mobile/screen-reader checks.

<a id="ort-206"></a>
### ORT-206 — Deliver safe evidence navigation and previews

- [ ] **TODO · P0 · PH2 · Owner: full-stack/security engineer**
- Dependencies: [ORT-103](#ort-103), [ORT-203](#ort-203), [ORT-200](#ort-200).
- Acceptance: display citations, supported fields, source/capture dates, locators, original links, permitted excerpts/derivatives, redaction explanations, and availability states. Verify source HTML cannot execute, prohibited originals are inaccessible, derivatives respect revocation, and previews have text equivalents.
- Evidence: pending browser/security tests and evidence-rights/redaction audit.

<a id="ort-207"></a>
### ORT-207 — Publish coverage and methodology surfaces

- [ ] **TODO · P0 · PH2 · Owner: editor + full-stack engineer**
- Dependencies: [ORT-108](#ort-108), [ORT-202](#ort-202).
- Acceptance: expose cohort/windows/checks/gaps/freshness/backlog and methodology version on coverage page, profiles, results, and API metadata. Distinguish unmonitored, collection failure, awaiting review, and no matching published records. Verify deliberate connector outages never appear as observed zero activity.
- Evidence: pending coverage fixtures, content review, and source-failure demonstration.

<a id="ort-208"></a>
### ORT-208 — Validate alpha mobile, accessibility, and localization

- [ ] **TODO · P0 · PH2 · Owner: designer + QA + language editors**
- Dependencies: [ORT-106](#ort-106), [ORT-201](#ort-201), [ORT-204](#ort-204), [ORT-205](#ort-205), [ORT-206](#ort-206), [ORT-207](#ort-207).
- Acceptance: test core journeys at 320/360/768/1280 px, 200% zoom, keyboard, reduced motion, and the named desktop/mobile screen readers. Review all critical UI strings in three languages. Zero blocking manual issues and no unresolved critical/serious automated findings; document lower-severity limitations and owners.
- Evidence: pending device/assistive-tech matrix, findings, native review, and resolved issues.

<a id="ort-209"></a>
### ORT-209 — Pass the private-alpha gate

- [ ] **TODO · P0 · PH2 · Owner: product lead + managing editor**
- Dependencies: [ORT-208](#ort-208), [ORT-014](#ort-014), [ORT-015](#ort-015).
- Acceptance: operate 50 lawful independently approved records in private alpha; verify all publication invariants and 20 cross-view cases. Run user comprehension/source-discovery tasks against the actual application and meet PLAN thresholds; fix failures before exit. Confirm the handbook matches actual behavior.
- Evidence: pending alpha audit, usability report, and phase acceptance record.

## 6. PH3 — Public beta

Plan gate: [PH3](PLAN.md#phase-ph3).

<a id="ort-300"></a>
### ORT-300 — Deliver private saved lists and query persistence

- [ ] **TODO · P1 · PH3 · Owner: full-stack engineer**
- Dependencies: [ORT-209](#ort-209), [ORT-104](#ort-104).
- Acceptance: authenticated users can create/rename/delete lists, save records/entities/queries, and keep private notes. Enforce ownership and stable query-schema migration; deleted/merged/restricted items show safe states. Another user or public endpoint cannot enumerate notes/list contents.
- Evidence: pending account journey and authorization tests.

<a id="ort-301"></a>
### ORT-301 — Deliver comparisons and coverage-aware analytics

- [ ] **TODO · P1 · PH3 · Owner: data/full-stack engineer + editor**
- Dependencies: [ORT-209](#ort-209), [ORT-207](#ort-207).
- Acceptance: compare 2–3 same-kind entities with common filters; implement DESIGN metric definitions, provenance-use exclusions, denominators, unknowns, uncertain-date buckets, and contributing-record drill-down. Fixtures prove product/brand and post/evidence deduplication and avoid misleading totals from unequal coverage. No unsupported spend/influence metrics.
- Evidence: pending metric unit/contract tests, editorial math review, and comparison usability check.

<a id="ort-302"></a>
### ORT-302 — Deliver opt-in digests and corrective notifications

- [ ] **TODO · P1 · PH3 · Owner: backend/full-stack engineer**
- Dependencies: [ORT-300](#ort-300), [ORT-201](#ort-201), [ORT-108](#ort-108).
- Acceptance: implement verified email opt-in, in-app notices, locale/timezone daily digest, unsubscribe, idempotent notification ledger, and new/historical/material-change/correction categories. Recheck permissions before send; retries do not duplicate notifications. A previously notified correction reaches affected subscribers without repeating restricted content.
- Evidence: pending delivery sandbox, retry/unsubscribe/timezone tests, and correction-after-filter-change test.

<a id="ort-303"></a>
### ORT-303 — Deliver sharing, safe exports, and the public read API

- [ ] **TODO · P1 · PH3 · Owner: full-stack/backend engineer**
- Dependencies: [ORT-209](#ort-209), [ORT-301](#ort-301), [ORT-300](#ort-300).
- Acceptance: implement public filter links, explicit list/view projection preview/revocation, dataset-version snapshots with current restrictions, sanitized social metadata, rights-filtered CSV/JSON, expiring/revocable downloads, public schema/docs and change feed. Verify no private notes/contacts/originals leak; exports include methodology/coverage/version and CSV injection is neutralized.
- Evidence: pending export fixtures, public API contract tests, and share/restriction review.

<a id="ort-304"></a>
### ORT-304 — Populate and audit the beta cohort

- [ ] **TODO · P0 · PH3 · Owner: managing editor + research team**
- Dependencies: [ORT-209](#ort-209), [ORT-015](#ort-015), [ORT-013](#ort-013).
- Acceptance: meet the approved PH0 content floor (proposed 200 promotion occurrences), collection window and source mix without weakening evidence rules. Validate 100% publication fields; independently audit at least 10% for identity/support/rights and review all financial claims. Publish sample selection, gaps, correction channel, funding and conflict policy.
- Evidence: pending cohort manifest, audit report, measured review throughput, and public policy pages.

<a id="ort-305"></a>
### ORT-305 — Verify monitoring, incident response, and recovery

- [ ] **TODO · P0 · PH3 · Owner: operations engineer**
- Dependencies: [ORT-209](#ort-209), [ORT-108](#ort-108), [ORT-107](#ort-107).
- Acceptance: activate privacy-safe service/source/queue/editorial/deletion metrics and alert routing; demonstrate external probe failure detection. Restore DB and evidence into isolation with ≤24 h service RPO, target ≤15 min DB RPO, and ≤8 h RTO; apply deletion/restriction ledger before serving. Test backup credential separation and document a quarterly schedule and named on-call.
- Evidence: pending measured restore/incident drill, monitoring screenshots/reports, and updated runbooks.

<a id="ort-306"></a>
### ORT-306 — Complete security and propagation validation

- [ ] **TODO · P0 · PH3 · Owner: security reviewer + engineering lead**
- Dependencies: [ORT-201](#ort-201), [ORT-302](#ort-302), [ORT-303](#ort-303), [ORT-305](#ort-305).
- Acceptance: test authorization/IDOR, CSRF/XSS, SSRF, upload abuse, sessions/MFA, role escalation, API limits, and dependency exposure. Exercise restriction while indexing/export/digest jobs run and after restore. No unresolved critical/high exploitable findings; current restrictions hold on every public/history/download surface and projections converge within 60 seconds.
- Evidence: pending security findings/disposition and end-to-end withdrawal/deletion report.

<a id="ort-307"></a>
### ORT-307 — Meet beta performance and experience budgets

- [ ] **TODO · P0 · PH3 · Owner: QA/performance engineer + designer**
- Dependencies: [ORT-208](#ort-208), [ORT-204](#ort-204), [ORT-205](#ort-205), [ORT-301](#ort-301), [ORT-303](#ort-303).
- Acceptance: benchmark 10k entities/100k assertion revisions at 20 req/s and 100 concurrent readers; p95 list/search ≤500 ms and bounded graph API ≤800 ms. Meet mobile lab LCP/CLS targets on documented device/network; rerun core accessibility/locale journeys after PH3 features. Configure field INP collection without claiming prelaunch field results.
- Evidence: pending benchmark script/results, bundle budgets, device report, and final accessibility/localization review.

<a id="ort-308"></a>
### ORT-308 — Authorize and operate the public beta gate

- [ ] **TODO · P0 · PH3 · Owner: product lead + managing editor + operations**
- Dependencies: [ORT-304](#ort-304), [ORT-305](#ort-305), [ORT-306](#ort-306), [ORT-307](#ort-307), [ORT-302](#ort-302).
- Acceptance: revalidate law/source terms, close all PH3 gate criteria, publish contact/privacy/terms/accessibility/coverage/funding/correction pages, assign editorial/on-call coverage, and record a concrete release approval. Deploy with rollback readiness and operate a two-week monitored beta; resolve incidents and report actual availability/field metrics where sample size permits before broad promotion.
- Evidence: pending release checklist, launch record, two-week operating report, and residual-risk acceptance. This task is not authorization to deploy during the planning-only request.

## 7. PH4 — Broader commercial relationships

Plan gate: [PH4](PLAN.md#phase-ph4). Foundational schema is already planned; these tasks supply specialized workflows, evidence, and content coverage.

<a id="ort-400"></a>
### ORT-400 — Deliver agency and media-sponsorship collections

- [ ] **TODO · P1 · PH4 · Owner: editor + full-stack engineer**
- Dependencies: [ORT-308](#ort-308), [ORT-012](#ort-012).
- Acceptance: validate permitted rosters/credits/agreements, implement representation/campaign-service/sponsorship scope UI, and publish at least ten agency and ten media-sponsorship examples after required review. Distinguish dated listing from exclusive representation and sponsorship from ownership/editorial control; uncertain compensation stays unknown.
- Evidence: pending source clearance, collection audit, UI/API fixtures, and coverage statement.

<a id="ort-401"></a>
### ORT-401 — Deliver documented ownership workflows

- [ ] **TODO · P0 · PH4 · Owner: corporate-data editor + backend engineer**
- Dependencies: [ORT-308](#ort-308), [ORT-012](#ort-012), [ORT-101](#ort-101).
- Acceptance: validate authoritative extracts/filings and identifiers; implement registered versus beneficial ownership, shares/class/jurisdiction/as-of dates, change history, unknown shares, and senior approval. Publish at least ten reviewed examples; tests prevent founder/director/current-owner confusion and unsupported interpolation or ultimate-owner inference.
- Evidence: pending source-rights/access record, ownership fixtures, and editorial audit.

<a id="ort-402"></a>
### ORT-402 — Deliver public advertising-contract workflows

- [ ] **TODO · P0 · PH4 · Owner: procurement-data editor + backend engineer**
- Dependencies: [ORT-308](#ort-308), [ORT-012](#ort-012), [ORT-102](#ort-102).
- Acceptance: validate real advertising-related source records and reuse rights; implement notice/award/execution/amendment/cancellation/payment states, line items, identifiers, money/VAT semantics, attachments and senior review. Publish at least ten reviewed contract examples and test amended/cancelled/unknown-value cases without double-counting or invented creator links.
- Evidence: pending contract access pilot, lifecycle fixtures, and financial-total audit.

<a id="ort-403"></a>
### ORT-403 — Add permitted registry/procurement import adapters

- [ ] **TODO · P1 · PH4 · Owner: data engineer**
- Dependencies: [ORT-400](#ort-400), [ORT-401](#ort-401), [ORT-402](#ort-402), [ORT-108](#ort-108).
- Acceptance: automate only cleared feeds/downloads; retain source IDs, version dates, licenses, cursors, and coverage. Demonstrate schema change, unavailable attachment, duplicate batch, amendment replay, and access revocation. Where bulk permission is unavailable, document the deliberate manual-import alternative and achievable capacity; do not imply automated coverage.
- Evidence: pending adapter/access records, replay tests, and runbook.

<a id="ort-404"></a>
### ORT-404 — Pass the expanded-coverage release gate

- [ ] **TODO · P0 · PH4 · Owner: managing editor + product lead**
- Dependencies: [ORT-400](#ort-400), [ORT-401](#ort-401), [ORT-402](#ort-402), [ORT-403](#ort-403), [ORT-301](#ort-301).
- Acceptance: verify ten examples in each of the four categories, specialized source requirements, all temporal/financial distinctions, no analytics double-counting, and updated accessible three-language screens/methodology. Reassess editorial capacity and security; categories lacking sufficient lawful evidence stay labeled limited pilots and the full phase remains incomplete.
- Evidence: pending expansion review, coverage update, and release decision.

## 8. PH5 — Conditional improvements

Plan gate: [PH5](PLAN.md#phase-ph5). These tasks are TODO but unscheduled; no external access, demand, or performance need is assumed.

<a id="ort-500"></a>
### ORT-500 — Add authorized social-platform connectors

- [ ] **TODO · P2 · PH5 · Owner: data engineer + access owner**
- Dependencies: [ORT-308](#ort-308), [ORT-012](#ort-012), [ORT-108](#ort-108).
- Acceptance: for each selected provider, obtain actual app/access approval, verify current scopes/quotas/region/data-use rights and historical limits, then demonstrate replay, refresh/deletion, revoked access, and permitted publication/analytics. Keep unapproved sources disabled; do not bypass platform restrictions to meet scope.
- Evidence: pending provider approvals, source-policy changes, and connector tests.

<a id="ort-501"></a>
### ORT-501 — Add consented account imports and self-service attribution

- [ ] **TODO · P2 · PH5 · Owner: full-stack engineer + privacy lead**
- Dependencies: [ORT-500](#ort-500), [ORT-104](#ort-104).
- Acceptance: implement minimal-scope OAuth/consent, attribution review, revoke/delete controls, and token security for an approved provider. Account control does not permit editing approved facts or represent payment confirmation. Verify consent expiry and withdrawal through every data derivative.
- Evidence: pending consent/security review, provider tests, and revocation drill.

<a id="ort-502"></a>
### ORT-502 — Test advanced relationship-path exploration

- [ ] **TODO · P2 · PH5 · Owner: product designer + frontend engineer**
- Dependencies: [ORT-404](#ort-404), [ORT-204](#ort-204).
- Acceptance: test a bounded two-hop/path comparison with per-step predicates/dates/sources and accessible narrative. At least 10 of 12 participants must correctly reject unsupported direct-control/payment conclusions from example paths; add the feature only if it improves a validated research task within performance budgets.
- Evidence: pending prototype, interpretation study, and benchmark.

<a id="ort-503"></a>
### ORT-503 — Scale search/storage only after measured need

- [ ] **TODO · P2 · PH5 · Owner: engineering lead**
- Dependencies: [ORT-308](#ort-308), [ORT-202](#ort-202).
- Acceptance: record a reproducible workload/relevance failure after PostgreSQL/query tuning; evaluate the smallest remedy (indexes/projections/replica before new services). Any new engine must preserve rights/restriction/version semantics, demonstrate improvement, include cost/operations and rollback, and pass deletion/restore tests.
- Evidence: pending trigger benchmark and architecture decision. No dedicated graph/search/vector service is pre-approved.

<a id="ort-504"></a>
### ORT-504 — Validate sustainable institutional features

- [ ] **TODO · P2 · PH5 · Owner: product lead + managing editor**
- Dependencies: [ORT-308](#ort-308), [ORT-010](#ort-010).
- Acceptance: interview at least five institutions about concrete analyst needs and willingness to fund them; model staffing/license/hosting costs and conflicts. Approve only a business model preserving public basic evidence, free corrections, and editorial independence. Update scope/tasks before implementing billing or paywalls.
- Evidence: pending demand synthesis, operating budget, and independence review.

## 9. Release checklist and change log

Every phase gate verifies its complete dependency set, not just its final UI. Before a public release, confirm current source/legal decisions, named operational owners, complete evidence/review validation, accessibility/localization, semantic/security tests, performance, tested backups, correction propagation, known limitations, and rollback. Record any scope reduction in PLAN and the corresponding task acceptance criteria; never represent an unimplemented feature as DONE.

| Date | Task(s) | Change | Evidence / next action |
| --- | --- | --- | --- |
| 2026-11-05 | ORT-000, ORT-001 | Planning baseline and cited desk research completed. | Three planning files and source-linked research; next: assign PH0 owners and start ORT-010/011/012/013. |
| 2026-11-05 | All remaining tasks | Initialized as TODO; no implementation or validation claimed. | Dependencies and measurable acceptance criteria recorded above. |
| 2026-11-05 | ORT-017 | Added → IN_PROGRESS. Owner: Codex (preparation only). | Repository inventory found only PLAN/DESIGN/TRACKER, no application, Git metadata, or applicable AGENTS.md. Prepare independent PH0 materials; ORT-010–016 acceptance and PH1 dependencies remain intact. |
| 2026-11-05 | ORT-010 | TODO → BLOCKED. Accountable researcher unassigned; Codex completed preparation. | Protocol and empty results available; 0 real interviews. Next: assign researcher/recruit actual consenting participants, then synthesize. Review 2026-11-12. |
| 2026-11-05 | ORT-011 | TODO → BLOCKED. Accountable counsel/privacy lead unassigned; Codex completed preparation. | L01–L13 decision brief ready; actual operator facts and written legal review absent. Next: engage reviewers and obtain scoped decisions. Review 2026-11-12. |
| 2026-11-05 | ORT-012 | TODO → BLOCKED. Accountable data/counsel owners unassigned; Codex performed documentation checks. | Eight-family register, 12 observations, all sources disabled. No authorized content access/grants established. Next: select and review specific pilot sources, then run authorized checks. Review 2026-11-12. |
| 2026-11-05 | ORT-013 | TODO → BLOCKED. Accountable managing editor unassigned; Codex completed draft/desk review. | Handbook and ten synthetic cases available, no human results or staff commitments. Next: assign unconflicted staff, run tabletop and reconcile counsel decisions. Review 2026-11-12. |
| 2026-11-05 | ORT-017 | IN_PROGRESS → IN_REVIEW. Owner/verifier: Codex, preparation only. | Packet implemented; first integrity run and 27 regression tests passed. Review fixed missing-evidence-key validation, malformed rule handling, and retention of last-success metadata after a failed access check. Final three added regressions and gate exit-code verification pending at this point. |
| 2026-11-05 | ORT-017 | IN_REVIEW → DONE. Owner/verifier: Codex, preparation only. | Final 30 regression tests pass; packet/link/inventory/dependency checks pass; native Python readiness exit 2 confirmed through subprocess capture. Acceptance review and limits recorded in docs/ph0/verification.md. PLAN/DESIGN updated additively to v1.1; no original acceptance moved or weakened. Next: actual ORT-010 interviews, alongside unblocking ORT-011/012/013. |
| 2026-11-05 | ORT-100 | IN_PROGRESS → BLOCKED. Owner/verifier: Codex (engineering). | Reconciled existing app progress, verified local builds, dependency and secret checks, and fixed readiness, runtime packaging and OpenAPI validation. The local smoke and PostgreSQL suite pass. Hosted staging and observed remote CI remain open. Next: linked environment and canonical checkout after the required decisions. |
| 2026-11-05 | ORT-101 | TODO → IN_PROGRESS. Owner/verifier: Codex (synthetic engineering). | Additive organization identifier migration and read-only candidate matching verified with 100 synthetic cases plus validation and explorer regression checks. Next: reviewed versioned merge and undo with redirects and provenance. |
| 2026-11-05 | ORT-018 | Added → DONE. Owner/verifier: Codex. | 22 sourced account leads in a local review queue and idempotent 20-creator synthetic rehearsal verified. Next: source and eligibility review for ORT-015. |
| 2026-11-05 | ORT-100 | BLOCKED. Owner/verifier: Codex. | Private GitHub repository initialized and baseline pushed. Hosted Actions returned startup_failure before any job; staging awaits a linked approved environment. |
| 2026-11-05 | ORT-101 | IN_PROGRESS → IN_REVIEW. Owner/verifier: Codex. | Merge and undo tests passed on PostgreSQL, including concurrent approvals, stable redirects, historical visibility, current restrictions and unchanged original provenance. |
| 2026-11-05 | ORT-102 | TODO → IN_PROGRESS. Owner: Codex (synthetic engineering). | Tightened promotion signal, disclosure and public field-support validation. Next: predicate and current source-support audit. |
| 2026-11-05 | ORT-019 | Added → DONE. Owner and verifier: Codex. | Imported 26 public creator profiles and verified the local directory, repeat import, mobile rendering and isolated container. The user will review the UI before Railway staging. |
| 2026-11-05 | ORT-020 | Added → DONE. Owner and verifier: Codex. | Made the sourced map the local entry point, replaced directory cards with rows, and verified 34 records and canvas-to-source navigation. Next: owner review and staging verification. |

| 2026-11-05 | ORT-021, ORT-022 | Added → IN_REVIEW. Owner and verifier: Codex. | Audited navigation/data inconsistencies, unified the workspace, expanded sourced observations and implemented periodic local source checks. Browser and initial regression checks passed; final deployment verification is running. |

| 2026-11-05 | ORT-021, ORT-022 | IN_REVIEW → DONE. Owner and verifier: Codex. | 237 tests and 4 subtests, build/lint/type/migration checks and isolated image passed. Final filter adjustments passed 23 focused tests. Browser verified all 70 evidence links, grouping, shared filters and responsive pages. All 46 active source monitors available; worker running with one new review candidate. Next: ORT-102 current source support and canonical record history. |
| 2026-11-05 | ORT-023 | Added → DONE. Codex implemented and verified the local preview. | 29 new sourced observations, rules-first review, one live Gemini test on fictional video, 248 PostgreSQL tests and 4 subtests, browser and isolated image checks passed. Continue ORT-102. |
| 2026-11-05 | ORT-024 | Added as TODO. Owner Codex. | Database audit verified the Instagram coverage gap across the current cohort. Public branded content search recognized a sample account. Next is a no-model baseline and an authorized API access test. |
| 2026-11-05 | ORT-024 | TODO → IN_PROGRESS. Owner Codex. | Implemented the account worklist and review ledger. Added 11 observations from original Instagram sources, including two captioned promotions and the first Dili.me connection. The pilot used zero Gemini calls. Continue cohort backfill and authorized access evaluation. |
| 2026-11-05 | ORT-024 | IN_PROGRESS. Owner and verifier Codex. | Added 12 original Instagram observations, corrected a handle using the source hyperlink and recorded partial checks for every Instagram profile. Added bio/role/co-author cues and creator filters. The full suite passed 264 tests and 4 subtests. Backfill and representative recall remain open. |
| 2026-11-05 | ORT-102 | IN_PROGRESS → IN_REVIEW. Owner/verifier Codex, synthetic engineering. | Closed per-field source-loss and sealed-citation bypasses, tightened predicate/date/authority validation and exposed all citations and typed details. 323 PostgreSQL tests and 4 subtests, full build/static checks, responsive three-language browser review and isolated Linux smoke passed. Dependency/editorial acceptance remains open. Next: ORT-024 directory-wide backfill. |
| 2026-11-06 | ORT-024 | IN_PROGRESS. Owner and verifier Codex. | Added six original Instagram observations, the first sourced links for Bek Vines, ten scoped checks and a separate media worklist. Verified 128 observations, repeat imports, 333 full-suite tests plus 4 subtests, 38 final focused tests, the map, mobile filters and container isolation. Next is timed media review of flagged and unflagged posts. |
| 2026-11-06 | ORT-024 | IN_PROGRESS. Owner and verifier Codex. | Added 12 campaign and founder records across eight creators, bringing the local preview to 140 observations. Verified 335 PostgreSQL tests and 4 subtests, replay, record links, localized founder filters and isolated image startup. Continue publisher and advertiser backfill. Time a Reel sample when media access is restored. |
| 2026-11-06 | ORT-024 | IN_PROGRESS. Owner and verifier Codex. | Added eight observations across three under-covered creators. Verified 148 records, replay, coverage ordering and scoped rechecks. Three newly monitored post URLs were available and one was unavailable. 337 PostgreSQL tests, 4 subtests and isolated container smoke passed. Continue the five remaining coverage gaps and time the Reel sample when playable access is restored. |
| 2026-11-06 | ORT-024 | IN_PROGRESS. Owner and verifier Codex. | Added six observations across three creators from four exact advertiser posts. Verified captions, replay and the 154-observation map. Four creators still lack promotion or campaign records. Next, advance local secure intake under ORT-103 and hosted readiness under ORT-100 while source backfill continues. |
| 2026-11-06 | ORT-103 | TODO → IN_REVIEW. Owner and verifier Codex, synthetic engineering. | Implemented private quarantine, malware and format checks, original/derivative storage and expiry. 343 PostgreSQL tests, 4 subtests, the live local scanner rehearsal and the container smoke passed. Next is owner review of the local version before linking Railway under ORT-100. |
| 2026-11-06 | ORT-104 | TODO → IN_PROGRESS. Owner and verifier Codex, synthetic engineering. | Added local TOTP sign-in, role-scoped draft access and audited submission. 348 PostgreSQL tests, 4 subtests and the container smoke passed. Owner review remains the next step before linking Railway. |
| 2026-11-06 | ORT-020, ORT-100 | UI follow-up and hosted engineering verification. | Updated search and outbound links, passed nine PostgreSQL tests and the frontend build, and verified the GitHub-linked Railway demo on HTTPS. GitHub Actions startup and phase acceptance remain open. |
| 2026-11-06 | ORT-020, ORT-022, ORT-100 | Collected preview and refresh deployed. | Verified all 154 observations on the anonymous Railway map, hourly source refresh, Gemini configuration and 42 focused tests. Stopped local services and preserved the database volume. Next is ORT-024 coverage and hosted CI diagnosis. |
| 2026-11-17 | ORT-025 | Added → IN_REVIEW. Owner/verifier: Codex. | Completed 11-step connection accuracy fix plan: review status/provenance separation, v2 snapshot backfill, public visibility filtering, removal of automatic risk labels and relation coercion, verbatim-quote + two-pass extraction (`ORTIDA_AUTO_ACCEPT` off by default), seed cleanup, staff review queue, `audit_preview` invariant checker (A1-A9), `check_connection_sources` re-checker, due-order monitor scheduling, updated pricing, and `connections.csv` export. Full `check.ps1` and `audit_preview` pass locally; owner review of candidates, watchlisted targets, and duplicate targets remains open. |
