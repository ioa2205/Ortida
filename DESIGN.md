# Ortida — Product and Technical Design

Version: 2.5 · Date: 2026-11-06 · Status: implementation specification with PH0 preparation, local creator research and a fictional application slice.

Scope, research, and policy are in [PLAN.md](PLAN.md). Execution and gates are in [TRACKER.md](TRACKER.md). This specification uses the same PH0–PH5 phases and ORT task IDs. All example people, products, brands, records, and numbers below are fictional design fixtures.

The [PH0 packet](docs/ph0/README.md) supplies draft fieldwork and decision materials and a local validator under ORT-017. Its source-register decisions use `allowed`/`denied`/`unknown` per action. Only a scoped, evidenced `allowed` decision can become a runtime permission. Unknown remains disabled. Documentation observations are separate from successful authorized access tests, and synthetic tabletop expectations are separate from human results. The [tracker](TRACKER.md) records which runtime contracts have been exercised on synthetic data.

## 1. Design principles

1. A reader should understand a relationship before interpreting its visual pattern.
2. Evidence is reachable from every public assertion in one action; a profile can reach evidence in two.
3. Uncertainty, limited coverage, review, and commercial terms are separate concepts, with separate labels.
4. A useful mobile list is a first-class exploration surface. The graph adds spatial exploration without being required for comprehension or keyboard access.
5. Corrections are part of the normal product, not a footer-only escape route.
6. A person, their account, a brand, a product, and a legal organization are different records. Identity shortcuts must not create unsupported relationships.

The interaction research in [PLAN §4.2](PLAN.md#42-reference-and-comparable-products) informs entity → relationship → evidence navigation. Ortida uses its own visual language, components, and editorial model.

## 2. Information architecture

### 2.1 Public routes

Locale prefixes are `/uz/`, `/ru/`, and `/en/`; `/uz/` emits `lang="uz-Latn"`. Opaque IDs are authoritative; optional slugs aid readability and redirect when renamed. Canonical/hreflang tags identify equivalent localized pages. Preserve locale, filters, and selected record on navigation.

| Route | Purpose and release |
| --- | --- |
| `/{locale}/` | Search-led introduction, examples, methodology and coverage summary. PH2. |
| `/{locale}/explore` | Synchronized list/map/timeline and filter controls. PH2. |
| `/{locale}/entities/{id}/{slug?}` | Person, brand, product, or organization profile. PH2. |
| `/{locale}/records/{id}` | Canonical relationship/contract assertion and current status. PH2; expanded predicates in PH4. |
| `/{locale}/records/{id}/revisions/{number}` | Safe public historical revision with current-status warning. PH2. |
| `/{locale}/sources/{id}` | Source metadata, allowed evidence, availability, and supported assertions. PH2. |
| `/{locale}/compare?ids=...` | Two or three comparable profiles over shared filters. PH3. |
| `/{locale}/coverage`, `/methodology`, `/corrections` | Collection scope, editorial definitions, and public changes. PH2. |
| `/{locale}/submit`, `/requests/{opaque_receipt}` | Evidence intake and private receipt. PH2. Receipt URL alone does not expose documents. |
| `/{locale}/records/{id}/respond`, `/correct` | Structured response/correction routes; no account required to initiate. PH2. |
| `/{locale}/lists`, `/alerts`, `/account` | Private account tools. PH3. |
| `/{locale}/views/{token}` | Explicitly shared, read-only query snapshot with current restrictions applied. PH3. |
| `/{locale}/about`, `/funding`, `/privacy`, `/terms`, `/contact`, `/accessibility` | Accountability and service information. PH3 gate. |
| `/api/v1/...`, `/api/schema`, `/api/docs` | Published read contracts and authorized write endpoints. Internal use PH1; public documentation PH3. |

Editorial routes under `/staff/` have separate navigation: Inbox, Review, Entities, Sources, Cases, Jobs, and Audit. Robots/noindex are supplementary; authorization protects every route and file. No private resource is made public simply because its ID can be guessed.

The creator preview opens on `/{locale}/map` under ORT-020. `/{locale}/creators` is the flat creator index and `/{locale}/creators/{slug}` links to the account, source and relevant connection records. `/{locale}/connections/{slug}` provides a standalone text version of each map record. The local debug flag, database host and loopback request address gate local access. The [Railway preview](README.md#railway-preview) uses an explicit hosted flag, runs with debug disabled, and serves sourced records and coverage over HTTPS without accounts. Coverage on Railway excludes the unreviewed discovery queue and internal review notes. The versioned relationship explorer and API use the separate fictional dataset.

ORT-021 adds `/{locale}/index` for creators and organizations, `/{locale}/organizations/{slug}` for target profiles, and `/{locale}/connections` for the evidence ledger. The earlier creator-only URLs continue to work. Every preview page uses the shared dark header, typography, type colors and flat rows. Coverage and methodology render the actual local collection context. Labels are localized; English source summaries carry their language attribute.

ORT-022 adds local `CreatorPreviewMonitor`, `CreatorPreviewCandidate` and `CreatorPreviewCheck` records. Monitors hold an explicit URL/attribution, interval, lease, last attempt/success, next due date and baseline/latest hashes. Checks preserve actual attempt metadata. Candidates keep minimal source identifiers and matched commercial signals, with no automatic graph mutation. Source rechecking and evidence-content review have separate dates. Public host allowlists, DNS pinning, TLS validation, bounds and redirect refusal apply before parsing. The first baseline is retained across changes and failed checks. The local schedule is 24 hours for configured feeds and 72 hours for supported posts/PDFs, with bounded retry backoff. Current feed parsing separates quoted replies and forwards, and ignores view counters. Unsupported pages and embedded video descriptions use manual review. Production adapters continue through ORT-103/108.

ORT-023 adds a loopback-only `/{locale}/coverage/leads` view. A `CreatorPreviewLead` keeps a creator, normalized source URL, date when supplied, input fingerprint and cues with channel and locator. Rules surface disclosures, codes, offers, calls to action, named campaign roles and known brand mentions. `CreatorPreviewInference` reserves a request by model and payload hash so concurrent runs share the same attempt. The optional Gemini pass takes bounded text, image or short video inputs from a permission-scoped operator manifest. Text findings must point to supplied text, and media findings must point to a supplied asset and in-range time. Reviewers can see which pass produced each cue. Source media and full captions stay outside the database. The queue has no write path to preview or canonical relationships.

ORT-024 adds `CreatorPreviewSourceReview` and the `/{locale}/coverage/accounts` roster. A review records an exact surface and URL, query dates, actual check date, outcome and observed count when available. Profile attribution and source availability retain their own dates. The creator's primary account, a linked advertising account and the Meta disclosure library can each have distinct review windows. A limited source stores a gap with an unknown count. A successful empty query stores zero. The worklist and imports operate on preview metadata, and a covered query supplies no automatic map assertion. Records keep their original evidence links. The importer uses normalized source identity within and across batches, including short and account-prefixed links to the same Reel. A duplicate creator, target, type and source under a different record slug rejects the batch atomically.

Source-note channels also distinguish profile bios, post co-authors and linked accounts. The rules retain literal account mentions and stated founder or management roles even when the referenced target is new. These cues remain in the local review queue. Creator and priority filters persist through pagination and language changes, and each profile links to its own cues. The worklist includes incomplete backfills immediately and exposes a `backfill_needed` flag alongside the next check date. A checked window must cover the requested start date. Primary and linked advertising accounts become due three days after the end of the covered period. The worklist can sort by the count of sourced promotions and campaign roles, with ties in name order.

Each lead also has a separate `media_review=unknown|pending|partial|complete|none` and a bounded scope note. Caption analysis of a known visual post leaves its media pending, including when the rules find no cue. Supplied media alone also stays pending. Notes from observed frames or speech establish partial review. Explicit partial, complete and text-only decisions require a scope note. Known visual posts cannot become text-only. Model output leaves the review state unchanged. Reimporting identical material preserves a recorded review. Changed input resets it unless a new scoped decision accompanies it. Migration `0015` classifies existing inputs conservatively. The queue combines media, creator and cue priority filters and retains them through navigation. The review state describes the supplied material and the recorded scope.

Candidate matching recognizes common Uzbek case endings attached to known names in Latin and Cyrillic, such as `iTVda`. Expanded forms shared by different targets remain ambiguous, and common ambiguous words retain their exclusions. Post co-author lists and image tags can yield review cues independently of captions. Co-publication and promotion use distinct relationship types. Image tags enter the review queue as cues. Source dates come from the post's publication footer, and conflicting thumbnail dates are recorded in the locator.

Migration `0016` adds the local `founding` type for a source that explicitly credits a creator with founding a brand, agency or organization. The import requires an evidence basis, review date and precise locator. Map edges and ledger filters use a localized founder label with a gold accent. The record states the scope of the credit. Ownership shares and current management require separate evidence. A source's explicit disclosure can appear on any record type. Canonical publication retains its own taxonomy and workflow.

ORT-025 separates review `status` (`candidate`, `accepted`, `reviewed`, `rejected`) and `provenance` (`human`, `model`, `rules`, `seed`) across creator and target connections and exports the filtered public ledger at `/{locale}/connections.csv` with formula-trigger escaping (`=`, `+`, `-`, `@`). Public pages (`/{locale}/map`, `/{locale}/connections`, profiles, and feeds) include only `reviewed` and `accepted` rows and display the status label plus verbatim `evidence_quote` instead of internal model/confidence fields. In the automated pipeline (`ai_router` + `pipeline`), posts require an attributed author profile, structured model extraction with a verbatim normalized quote present in the stored post text, an existing catalog target (no automatic entity/profile/target-edge creation or `rules` fallback edges), and no automatic `is_high_risk` or profile `risk_level` writes. A separate second-pass verification check confirms support, `ORTIDA_AUTO_ACCEPT` is off by default (`status="candidate"`), and staff accept/reject candidates in the `admin_dashboard` review queue.

### 2.2 Navigation

Desktop header: Ortida wordmark, Explore, Coverage & methodology, Submit evidence, language menu, account. A compact global search opens from a visible control; `/` is an optional shortcut outside text inputs. Mobile header keeps search and language visible; a bottom navigation offers Explore, Saved, and Submit with text labels. Saved routes prompt sign-in only after explaining the benefit. Browsing, evidence, and corrections require no payment or account.

## 3. User journeys

### J01 — What has this creator promoted?

Search a name/handle → select a disambiguated result → view profile and collection window → filter promotions by product category/date/platform → select occurrence → read exact claim, source excerpt, and compensation boundary → open original. If no records match, show the relevant coverage/gap state rather than “never promoted.”

### J02 — Who promoted a brand, and when?

Search brand → distinguish it from legal operator and similarly named brands → choose creator relationships → switch list/map/timeline with filters preserved → select a time bucket or edge → inspect occurrences. Show product-linked brand results as derived paths with the supporting product-to-brand link; do not silently turn them into authored brand-promotion assertions.

### J03 — Compare two brands

Add two brands to comparison → choose a shared window/platform set → see reviewed promotion occurrences, distinct creators, commercial-disclosure counts, and coverage side by side → inspect each metric's included records. If cohort coverage differs, show that above the values. Export the permitted records with definitions, version, and exclusions. No “winner” or inferred spend.

### J04 — Follow a relationship

Save an entity/record to a private list → optionally save current filters → enable an explicit daily digest → verify email → receive only published additions/material changes matching the subscription. A newly discovered old post is labeled historical evidence newly added. Corrections to previously notified records generate a correction notice even if the record no longer matches the original filters.

### J05 — Submit evidence

Paste a public URL or upload an authorized file → see source restrictions and privacy warning → select subject/target or suggest unresolved names → state what the item shows and when → choose confidential/public attribution preferences → preview → submit → receive opaque receipt and status. The UI does not promise anonymity or guaranteed publication. An unresolved identity stays private until reviewed.

### J06 — Respond or correct

Open a record → choose “Respond” or “Request correction” → identify the disputed field and supply reasoning/evidence → receive a case receipt. A representative may verify control through a published business contact, domain, or account challenge. The editor confirms attribution, assesses evidence, and issues a reasoned outcome. Requesters can appeal to a reviewer not responsible for the original decision.

### J07 — Research a company or contract (PH4)

Open organization → inspect dated ownership snapshots and source authority → open a public contract → distinguish notice, award, execution, amendment, cancellation, and payment → follow supplier/agency links only where documented. A gap in ownership history or an unavailable contract attachment is explicit. A supplier's contract does not imply that every creator it represents participated.

## 4. Screens and interaction details

### 4.1 Home and search

Lead with “Explore documented commercial relationships in Uzbekistan,” a large search field, and examples such as “Find a creator” and “Explore a brand.” Follow with a concise explanation of observed promotions versus documented commercial terms and a dated coverage summary. Avoid dramatic total-money figures or a whole-country web of nodes.

Search results show entity kind, preferred name, matching alias, public platform handle or organization jurisdiction, and coverage recency. Show ambiguous people separately. Exact external identifiers/handles outrank fuzzy names; never turn the first fuzzy hit into an automatic redirect. Search provides keyboard suggestions with a standard combobox pattern; Enter also works as a normal form submission.

### 4.2 Explorer

One canonical query powers all views. Controls include text search, focal entity, entity kind, relationship type, date range, platform/source class, product category, evidence basis, commercial terms, dispute state, source availability, and inclusion of unknown dates. Only public approved records are discoverable; filters cannot expose pending/rejected submissions.

Desktop layout at ≥1,200 px: 256 px filter rail, flexible results area, and an optional 360–420 px inspector. At 768–1,199 px: filters in a drawer and inspector overlaid/stacked. Below 768 px: list default, full-width filters sheet with Apply/Clear, and full-screen record detail with a clear Back action. A map deep link still opens the map on mobile, with a prominent List button. Browser Back restores scroll, query, selection, and camera where possible.

```text
Ortida   Search names, brands, products…                  UZ / RU / EN
Explore   [List] [Map] [Timeline]   Save view   Compare   Share
Filters        42 matching records · version 318 · coverage summary
Date           ┌───────────────────────────┬─────────────────────┐
Relationship   │ List / focused network /  │ Selected record     │
Platform       │ dated events             │ Meaning and dates   │
Evidence       │                           │ Evidence + status   │
Coverage       │                           │ Respond / Correct   │
               └───────────────────────────┴─────────────────────┘
```

Filter state appears as removable chips with result count and clear-all. Desktop changes debounce for 250 ms; mobile changes apply together. Cancel stale requests and retain old results under a small updating indicator until the new result succeeds. Invalid URL filters receive field errors and a recoverable reset, not silent reinterpretation. A result count always identifies whether it counts assertions, occurrences, or entities.

### 4.3 List

Each relationship row reads as a sentence: **Example Creator → promoted → Example Product**, followed by event date/precision, platform, evidence basis, editorial status, and “Payment not established” when applicable. Show source count as distinct supporting source items, not screenshot count. Provide an explicit evidence action, source-availability warning, and correction marker.

Desktop supports sortable columns; mobile uses readable stacked cards. Sort choices are event date, recently added, recently corrected, and relevance. Unknown dates sort in a separate group. Default results are stable under pagination using a versioned cursor. Use accessible pagination/Load more with announced counts, not endless scrolling as the only option.

### 4.4 Map

Open on a bounded network overview. Select an entity to highlight one hop and show its connections in the inspector. The shared query contract has a default budget of 75 nodes and 150 aggregated edges and a hard cap of 200 nodes and 400 edges. A larger dataset shows what was omitted. The local map uses a curated 65-node dataset and opens the inspector in place with `#node=…`, `#connection=…` or `#record=…` links.

Node shape and visible text encode kind: person circle, brand rounded square, product hexagon, organization square. Color supplements these distinctions. Node size is fixed within a kind; no implied power or moral significance. Position reflects layout, not geography. Use directional arrows and plain-language labels on selection. Aggregate only identical subject/type/object edges; expose counts and an occurrence list on selection. Mixed evidence classes receive “Mixed evidence,” never the strongest badge.

Default edges are neutral. A selected edge is emphasized; reported-only context is not promoted into a documented ownership/payment edge. Do not encode payment and review in the same line style. Show status badges in the inspector. In PH5, a multi-step path is a sequence of independently explained assertions, with a notice that it does not establish a direct relationship between endpoints.

The local map uses a full-height dark canvas with type colors, a left filter rail, top search and map/index navigation, and a right inspector. Network and Orbit set stable positions. Zoom, fit and name controls stay on the canvas. Search and the record list provide a keyboard path to the same sources. On phones, filters scroll horizontally and details appear below the canvas. The graph overview uses distinct neighbor count for node size. Repeated observations of the same source/type/target form one selectable edge with individually dated source records. Date/type/text/focus parameters are shared with the evidence ledger. Source dates remain distinct from event dates. A selected record outside the filters is labeled explicitly.

### 4.5 Timeline

Use an accessible chronological list grouped by month, with an optional chart at larger widths. Events appear as points or uncertainty bands; engagements with supported intervals appear as bars; ownership snapshots are dated observations, not continuous ownership bands. Unknown dates sit in an “Undated” lane and are never placed at capture time.

A range selector updates the shared query; exact date inputs provide the same function without dragging. Selecting a bucket filters/opens the underlying records. Switch between **When it happened** and **When Ortida published it**; label the axis and do not combine those modes. Record revisions appear in the latter mode. Dashed uncertainty boundaries have text equivalents. Empty checked periods, collection gaps, and unmonitored periods use different labeled treatments.

### 4.6 Profiles

Header: entity kind, localized display name, original name and aliases, verified attribution to public accounts where available, scope/location relevant to business identity, and last reviewed time. Avoid unnecessary portraits; use permission-cleared assets or initials. Do not publish private addresses, dates of birth, phone numbers, or identifiers solely to disambiguate.

Tabs: Overview, Relationships, Timeline, Sources, Responses & changes. Each count is scoped to the dataset/window. A persistent coverage strip explains first/last monitored periods and gaps. The overview states documented facts, not automatically generated biographical claims.

| Kind | Specific content |
| --- | --- |
| Person | Public professional identity, dated accounts, promoted targets, disclosed/paid engagement records, documented agency representation. |
| Brand | Distinct creators/products, directly observed versus product-derived promotions, documented legal operator and relevant sponsorships. |
| Product | Product/category names, version/model where relevant, dated brand relationship, promotion occurrences. |
| Organization | Legal name, jurisdiction and permitted registry identifier, roles (agency/media/public body/company), dated ownership assertions and contract records. |

A claim to represent a profile creates a review request, not editing ownership. Editors retain publication authority. Profile merges show a safe redirect and retain old stable links; splits can restore separate identities.

### 4.7 Record and evidence inspector

The same content renders as desktop inspector and canonical full page. Order:

1. Plain-language proposition with clickable endpoints and predicate.
2. Event/validity date with precision and source basis; separately, first published/last revised.
3. Evidence basis, compensation details where relevant, editorial approval, open dispute, and source availability.
4. Evidence cards: publisher, source title, original language, source publication date, access/capture date, exact page/time/text locator, short permitted excerpt, and link to original.
5. “What this supports” and “What remains unknown,” linked to the exact fields.
6. Related records, attributed response, corrections, revision history, share/cite, and request-correction actions.

Example: “Example Creator promoted Example Product on 14 September 2026. The post contains a discount code. Payment is not established.” A separate engagement card may say “A fee agreement with Example Company is documented for September 2026; completion of payment is not established.” Never collapse these into a single “paid” badge.

Public previews use approved derivatives. Redacted files say what categories were removed and why, without exposing the removed content. Video/audio evidence has an accessible transcript excerpt and time range when permitted. An unavailable original can still have a lawful preserved excerpt; show both states. Checksums support integrity since capture, not authenticity of the original claim.

### 4.8 Comparisons and analytics

Compare two or three entities of the same kind. Use the same window, predicates, platforms, visibility, and dataset version. Put differences in coverage above the metrics. Offer an aligned view on common monitored windows and an all-available view with caveats. Public metric definitions are in section 10.

Use counts and small-multiple time charts with accessible data tables. Each value opens its contributing records. Distinguish missing, zero, not applicable, and excluded by rights. Do not sort people by an “influence score,” infer advertising spend, or equate monitoring intensity with commercial activity. Ratios with a zero denominator show “Not available.”

### 4.9 Lists, alerts, sharing, exports

Lists are private by default and can contain entities, records, and private notes. Sharing produces a public projection after a preview: selected public items and optionally the list title, never private notes, email, draft evidence, or contributor identity. The owner can revoke a shared link. Treat unlisted links as accessible to anyone holding them; do not describe them as confidential.

A shareable explorer URL serializes public filter values and selected IDs. A saved snapshot also records dataset version. Snapshot pages explain that later corrections/restrictions still apply; historical publication is not a right to recover deleted content. Social preview text is generic enough not to amplify uncertain allegations and is invalidated on correction.

Daily digest is the beta alert mode; user chooses locale/timezone and verifies email. Default timezone is Asia/Tashkent, proposed delivery 09:00 local time. In-app notices are available without email. Separate new observations, historical additions, material updates, and corrections. Immediate external alerts and messaging-platform bots are later integrations, not beta dependencies.

CSV/JSON exports include IDs, predicates, dates/precision, source links, review/dispute state, methodology version, dataset version, generated time, and exclusions. They contain no originals, private notes, emails, or hidden fields. Warn users that downloaded files cannot be remotely recalled; include a recheck URL and correction-feed link. Escape spreadsheet-formula prefixes in CSV text fields.

### 4.10 Submission and editorial screens

Public intake has a three-step flow: Source → Claim/context → Preview/submit. Show upload limits before selection. Accept PDF/JPEG/PNG and source URLs initially, maximum 20 MB per file and five files; short media files require a later policy/storage decision. Strip metadata only on public derivatives, never silently mutate an original used for verification. State that uploads remain private unless an editor approves a lawful public excerpt.

The staff review workspace places the claim form beside source/locator preview. Required checklist: identity, relationship meaning, scope, dates, support for each material field, contradicting evidence, rights, redaction, conflicts, and response opportunity where relevant. Actions are Request changes, Reject with reason, Approve, Escalate, and Restrict. Approval cannot occur while mandatory checks fail. Show concurrent-editor warnings and revision conflicts rather than overwrite another decision.

Cases expose receipt, status, owner, due target, requests for more information, decision reason, appeal, and linked revisions. Public users see only their own cases. Publication of a representative response requires moderation and an attribution check; it does not grant the representative access to other submissions.

## 5. Visual system, responsive design, and accessibility

### 5.1 Original visual direction

Use a dark workspace for the map and warm white for the index and record pages. Use spacing and horizontal rules to group content. Keep the directory, filters and evidence free of outlined cards. Map colors indicate the documented relation or entity type. Suggested tokens for the light pages (all combinations require contrast verification):

| Token | Initial value / use |
| --- | --- |
| Canvas / surface | `#F6F7F5` / `#FFFFFF` |
| Primary text / secondary text | `#172B35` / `#52616B` |
| Action / focus | `#006B61` / `#275DAD` |
| Border | `#CBD5D9` |
| Review warning | `#805400` text on `#FFF4D6` |
| Withdrawal/error | `#9C3030` text on `#FFF0EE` |
| Spacing | 4 px base with 8/12/16/24/32/48 px steps. |
| Typography | Self-hosted Noto Sans with Latin/Cyrillic coverage after license verification; system sans fallback. Body 16 px/1.5, evidence 16–18 px, supporting text ≥14 px. Tabular numerals for dates/counts. |

Give each panel one dominant action. Keep the proposition and locator visible in evidence. Use icons with labels and allow long Uzbek and Russian strings to wrap. Reserve uppercase text for short labels.

### 5.2 Accessibility contract

Target [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). Core journeys must work with keyboard and screen reader, at 200% zoom and a 320 CSS-pixel viewport. Text contrast is at least 4.5:1, large text/non-text controls at least the applicable 3:1 threshold. Aim for 44×44 px touch targets. Provide visible focus, skip links, logical landmarks, and reduced-motion behavior.

Dialogs trap focus appropriately, support Escape, and return focus to their trigger. Use real buttons/links/forms, labeled validation errors, live result-count announcements, accessible sorting, and non-drag alternatives. Graphs/charts have full DOM/table alternatives. Public evidence needs text equivalents; captions/transcripts must be reviewed, not treated as authoritative OCR. Manual tests include NVDA/Firefox or Chrome, VoiceOver/Safari, and TalkBack/Chrome. Automated testing supplements these checks.

### 5.3 Language and content rules

- UI strings use Django gettext catalogs; TypeScript receives the same versioned message catalog. Avoid sentence fragments concatenated around changing word order.
- Content translations are separate records keyed by source revision, locale, translator/reviewer, and status. Preserve original text alongside translations. Machine drafts, if ever permitted for the source, cannot silently replace the original or create published claims.
- Missing narrative translation shows the original with “Translation not yet available”; core navigation, status vocabulary, consent, correction, and legal notices cannot be missing at launch.
- Search normalization supports `Oʻ`, `O‘`, `O'`, `Gʻ` and common Cyrillic/Latin variants while retaining original spelling. Transliteration is many-to-one and never establishes identity by itself.
- Use locale-aware numbers/dates; display UZS explicitly. Retain original source time zone; account display uses Asia/Tashkent by default. Language choice persists without changing the underlying filter meaning.

Draft terminology, to be finalized by native editors in [ORT-106](TRACKER.md#ort-106):

| Concept | Uzbek Latin draft | Russian draft | English |
| --- | --- | --- | --- |
| Observed promotion | Reklama mazmunidagi chiqish kuzatilgan | Зафиксировано продвижение | Observed promotion |
| Payment unknown | To‘lov tasdiqlanmagan | Оплата не установлена | Payment not established |
| Fee agreement | Haq to‘lash kelishuvi hujjatlashtirilgan | Соглашение о вознаграждении подтверждено документом | Fee agreement documented |
| Editorial review | Tahririyat tekshirgan | Проверено редакцией | Editorially reviewed |
| Correction request | Tuzatish so‘rash | Запросить исправление | Request correction |

### 5.4 Loading, empty, partial, and error states

| State | Required presentation and recovery |
| --- | --- |
| First load | HTML heading, usable search/list, lightweight skeleton for enhancements; no fake counts. |
| Query updating | Keep previous results visibly marked “Updating”; announce completion; discard stale responses. |
| No matches | State active filters and coverage; offer clear filters and submit a source. Never assert no relationship exists. |
| Not monitored / gap | Explicit date/window and reason if safe; distinguish collection failure from observed zero. |
| No JavaScript / graph unsupported | Full list, profile, evidence and correction forms remain usable. |
| Graph cap reached | Show displayed/total counts and a refine/expand action; no silent omission. |
| Source deleted/private/unavailable | Preserve date of last check and permitted evidence; explain support/re-review state. |
| Partial source outage | Show successful data with coverage warning and retry time, not an empty market. |
| Rate limit | Explain retry time; preserve query or form; respect `Retry-After`. |
| Offline / server error | Preserve non-sensitive form state for the session, retry action, incident reference; do not persist uploaded documents in browser storage. |
| Unauthorized / expired sign-in | Return to the intended action after login; never leak whether a private object exists. |
| Revision conflict | Show a safe difference and require refresh/reconciliation; no last-write-wins approval. |
| Withdrawn / legally restricted | Safe tombstone, current status and permitted correction reason; historical endpoints obey the same restriction. |
| Missing translation | Labeled original-language content; fully localized surrounding controls. |

## 6. Domain model

### 6.1 Entity and record boundaries

Four primary entity kinds: `person`, `brand`, `product`, `organization`. Organization roles include `company`, `agency`, `media`, `public_body`, and `nonprofit`; roles do not replace legal identity. A brand is not a company. An account is not a person. A contract, source item, or campaign is a supporting record, not a fifth public profile kind.

Use UUID primary IDs and readable public references such as `REL-000123`; never encode names, tax numbers, or private information in IDs. Draft example IDs below are symbolic. PostgreSQL foreign keys/checks enforce referential integrity; application validators enforce predicate-specific rules.

| Table / object | Key fields and constraints |
| --- | --- |
| `Entity` | `id`, immutable `kind`, current public revision pointer, merge target, publication/restriction state. Kind changes require reviewed migration. |
| `EntityRevision` | `entity_id`, version, localized preferred names, short description, roles, creator, reviewed/published times. Material facts cite `EntityFact` records. |
| `EntityFact` / `Alias` | Entity, field/key, original value, normalized search key, language/script, valid date bounds, provenance, review status. Registry identifiers are `(scheme, jurisdiction, value)`, with conflicting matches quarantined. |
| `SocialAccount` | Platform + immutable platform account ID where available; current/historical URLs and handles. A dated, sourced attribution links account to entity; URL alone cannot establish authorship. |
| `SourcePolicy` | Domain/source, permitted actions, terms/license reference/version, legal basis record, retention/refresh rules, policy owner, review/expiry, active/paused. |
| `SourceItem` | Logical post/article/filing/document: source policy, canonical URL, platform external ID, publisher/account, original language/title, publication DateValue, provenance class. Unique `(source, external_id)` when provided. |
| `Capture` | Source item, capture/access time, capture method, content hash, HTTP outcome, changed/unavailable state, collector, policy version. One source item can have many captures. |
| `EvidenceAsset` | Capture/submission, object key, MIME/size/hash, original/derivative, parent asset, scan status, redaction manifest, visibility, rights/retention deadlines. Never expose object keys directly. |
| `Assertion` | Stable claim ID, current public revision pointer, optional duplicate/supersession links. Endpoints/predicate live on immutable submitted revisions. |
| `AssertionRevision` | Assertion + version, subject/object IDs, predicate, scope, date fields, evidence basis, compensation fields where applicable, structured attributes, proposer, policy version, editorial/publication states and timestamps. |
| `Citation` | Assertion revision + source item/capture, supported field paths, stance (`supports`, `contradicts`, `context`), exact locator, permitted excerpt/asset. Every material assertion field needs relevant support; a source count alone is insufficient. |
| `PromotionOccurrence` | Assertion revision detail: account attribution, source item, target, promotion signals, disclosure as observed, optional reviewed campaign/content grouping. Prevent duplicates on actor/source-item/target/scope among current published claims. |
| `EngagementDetail` | Assertion revision detail: contracting party, beneficiary/brand if documented, deliverables/scope, compensation kind, agreement/payment stage, optional amount/currency and event linkage. Unknown payer blocks a named payer edge. |
| `OwnershipDetail` | Assertion revision detail: registered/beneficial basis, share type, percentage or unknown, document effective/as-of date, jurisdiction, direct/indirect as explicitly documented. No inferred ultimate-owner flag. |
| `Contract` / `ContractVersion` / `ContractLine` | Procurement source/lot/contract IDs, buyer, supplier, tender/award/execution/cancellation states, dated versions, amount/currency/VAT semantics, scope/line items, attachments, linked assertion revisions. Unique authoritative source + contract ID; notice and award are not duplicates of a payment. |
| `ReviewDecision` | Revision, actor, role, checklist, decision, reason, conflict declaration, time. Append-only. Senior review required by predicate/risk policy. |
| `Submission` / `Case` / `Response` | Private contact reference, claim/evidence links, consent/attribution preferences, status, assignment, deadlines, decisions, appeal/response attribution. Public response text is a separately approved version. |
| `RevisionEvent` / `Restriction` | Change/correction/withdrawal reason, actor, effective time, affected IDs, public-safe summary; restriction overlay applies even to historical versions. |
| `CoverageWindow` / `CollectionRun` | Source/account/cohort, planned time bounds, observed checks, successful/failed checks, method, cursor, review backlog, last success. |
| `DatasetPublication` | Monotonic version, committed time, methodology version, published revision set/change log. No version issued for failed transactions. |
| `SavedList` / `ListItem` / `SavedQuery` / `Share` | Owner, private notes, item IDs, versioned query schema, explicitly shared public projection, token hash/revocation/expiry. |
| `Subscription` / `Notification` | User preferences, query/entity/list, consent time, last processed version, delivery key/status, locale/timezone, event category. |
| `JobRun` / `OutboxEvent` / `AuditEvent` | Durable task state, idempotency key, attempt/error/cursor; domain event payload; restricted audit actor/action/target metadata. |

### 6.2 Relationship taxonomy

No public free-form predicates. Taxonomy is versioned and translated. Free-text context supplements a typed predicate; it cannot replace it.

| Predicate and direction | Required meaning / evidence | Temporal and financial rules |
| --- | --- | --- |
| `promoted`: person or organization → product or brand | Attributed public content with affirmative promotional content. Capture the action/quote/locator and target identity. | An occurrence, normally an event. Payment unknown by default. Multiple posts can support multiple occurrences. |
| `commercial_engagement`: brand or organization → person or organization | Explicitly identified commissioning/contracting party and recipient, commercial scope, and disclosure or documentation. | Interval/event/snapshot as supported. Disclosure can leave consideration unspecified; cash fee agreement and recorded payment have separate stages. |
| `product_of_brand`: product → brand | Official product/catalog information or equivalent direct documentation. | Date/snapshot; brand changes need revisions. No commercial compensation fields. |
| `operated_by`: brand → organization | Document identifies the legal operator in a relevant jurisdiction/scope. | Dated fact; not synonymous with owning a trademark or all brand activities worldwide. |
| `represents`: organization with agency role → person/brand/organization | Current/dated roster, explicit party confirmation, or agreement with defined representation scope. | A roster proves listing as of its date, not an indefinite exclusive relationship. |
| `provides_campaign_services`: organization with agency role → brand/organization | Explicit campaign credit/agreement with documented services and scope. | No inference of agency representation, ownership, or payment unless separately documented. |
| `owns_equity_in`: person/organization → organization | Authoritative filing/registry record or otherwise sufficiently authenticated ownership documentation. | Registered shareholder and beneficial owner are distinct bases. Percent/share class/as-of date; unknown share remains null. Joint holders are modeled explicitly, not split evenly by guess. |
| `sponsors_media`: brand/organization → organization with media role | Explicit sponsorship credit/statement/agreement naming sponsor and outlet/program. | Program/campaign is scoped metadata. Sponsorship does not prove editorial control, cash payment, or ownership. |
| `public_ad_contract`: organization with public-body role → supplier organization | Identifiable advertising/media-related award or executed contract with document/lot ID and procurement lifecycle. | Award/execution/payment are distinct states. Tender-only notices may have records but no supplier relationship until identified. |

Media reports can be cited as context or contradicting evidence. A sole indirect report does not qualify as documented payment/ownership/contract evidence. If reporting is itself published as context, attribute the report explicitly in narrative; do not generate the stronger semantic edge. Evidence requirements are about what a source supports, not simply whether it is labeled primary.

The foundational ownership attributes are `ownership_basis`, nullable decimal-text `share` and optional `share_class`, attached to a dated snapshot. Public-contract attributes require `contract_id` and `procurement_stage=awarded|executed|amended|cancelled|payment_recorded`. These identify the documented relationship; PH4 still implements the full procurement lifecycle and line items. Product/brand, operator and public-contract assertions require primary documentation. A cash or mixed commercial engagement requires a documented financial stage.

### 6.3 Independent state dimensions

| Dimension | Values / use |
| --- | --- |
| Editorial state | `draft`, `queued`, `in_review`, `changes_requested`, `approved`, `rejected`. Public queries require approved revisions. |
| Publication state | `private`, `published`, `withdrawn`, `restricted`. Superseded revisions retain historical publication subject to current restrictions. |
| Evidence basis | `direct_observation`, `explicit_disclosure`, `primary_documentation`. Context/contradiction citations do not strengthen this field automatically. |
| Compensation kind | `unknown`, `unspecified_commercial`, `non_cash`, `cash`, `mixed`; only where relevant. |
| Financial stage | `not_established`, `fee_agreed`, `payment_recorded`; documentary basis mandatory for the latter two. |
| Dispute | `none`, `open`, `resolved`; open cases may require restriction but are not themselves a verdict. |
| Source availability | `available`, `changed`, `unavailable`, `access_restricted`, `not_rechecked`; retain last check time. |

“Editorially reviewed” is not displayed as “verified payment.” Paid-arrangement filters include documented cash/mixed fee agreements and payments, with their stage displayed. Only `payment_recorded` supports the phrase “payment recorded.” A platform partnership badge supports `explicit_disclosure` and normally `unspecified_commercial`, not an invented payer or fee.

### 6.4 Temporal model

Distinguish four clocks: the source's publication time, the observed/captured time, the relationship's event/valid time, and Ortida's recorded/published time. Store machine instants in UTC plus original offset/timezone when known. Business dates use DateValue objects rather than fabricated midnight timestamps.

`DateValue = {earliest: date|null, latest: date|null, precision: day|month|year|range|unknown, original_text, basis_citation_id}`. Bounds are inclusive calendar dates. A month maps to its first/last day for matching, but always displays as a month. Unknown means both bounds null. Validation enforces earliest ≤ latest.

Bounds and date filters accept `YYYY-MM-DD` calendar dates. ISO week dates are rejected. Snapshot `as_of_date` and interval `observed_as_of` cannot be supplied together or used for the wrong temporal kind. Unknown assertions have no interval end state.

Assertion `time_kind` is `event`, `interval`, `snapshot`, or `unknown`:

- Event: one `event_date` DateValue; it never implies an ongoing arrangement.
- Interval: `start_date` and optional `end_date` DateValues, with `end_state=known|ongoing_as_of|unknown` and a required `observed_as_of` for ongoing assertions. A null end alone never means continuing today.
- Snapshot: a required `as_of_date`, e.g. a filing's ownership snapshot; no automatic interpolation to previous/next filings.
- Unknown: retain explanation and source dates; exclude from time-filtered results unless “Include undated” is selected.

For an interval with uncertain start S=[Se,Sl] and known end E=[Ee,El], possible validity is [Se,El] and guaranteed validity, if non-empty, is [Sl,Ee]. For ongoing-as-of, cap supported validity at the documented as-of bound; do not extend it to today. For an unknown end, only the documented start/snapshot can match; it cannot prove later activity. Date filters default to records whose supported possible dates overlap the selected inclusive window, labeled where the overlap is only possible. A stricter “definite dates only” option excludes uncertain boundary matches. The SQL implementation converts inclusive dates to half-open ranges internally.

`dataset_version` answers “what had Ortida published?” independently of event date. Publication revisions are immutable, so an as-of-version read can reproduce then-published claims, except that current privacy/legal restrictions always take precedence. Date filter tests include leap years, month-only dates, unknown endpoints, backdated discoveries, cancellations, and timezone midnight boundaries.

### 6.5 Publication invariants

The publication service rejects a revision unless all applicable conditions hold:

- Allowed endpoint kinds/roles, unambiguous identity attribution, correct predicate and scope.
- Material fields supported by citations with usable locators; at least one qualifying publicly inspectable original or legally displayable redacted excerpt.
- A new promotion needs a recognized affirmative signal. A non-cash or unspecified commercial disclosure needs a citation for its observed wording and compensation kind. Submission and every current or historical public read require inspectable supporting citations for each material field, including stated money, ownership and procurement attributes. A retained permitted excerpt can preserve support after original-source loss; context and contradiction cannot replace supporting evidence.
- Temporal fields are consistent and uncertainty is explicit; source date is not substituted for event date without a stated supported basis.
- Source policy permits the intended storage/display; all public assets scanned and redacted; a restricted private original alone cannot substantiate a strong public claim with no inspectable support.
- Independent reviewer approval; an additional senior approval for financial documentation, ownership, public contracts, or escalated risk. Author is neither approver. Publication rechecks current active users and editorial roles; a revoked approval cannot authorize a new publication.
- Conflicts, required response opportunity, translation status, and applicable legal escalation resolved.
- No unresolved duplicate assertion; financial amount semantics/currency are valid; null is not represented as zero.

The same service controls publication from staff UI, API, imports, and admin. Direct model saves cannot bypass it. Approved record edits create a new submitted revision and new approval; they do not mutate a published body.

Citation writes check the persisted and proposed revision under row locks, so reparenting or a cached draft cannot bypass submission sealing. Draft revision edits serialize with submission. Current source-policy references and citation locators must contain non-whitespace text. Public presentation exposes a predicate-specific attribute allowlist, preserving decimal strings, zero and null; private extra attributes are omitted. Record evidence lists every citation with its stance, exact locator and source availability, alongside the supported fields.

Immutability is the ordinary editorial rule, not an exemption from erasure obligations. An authorized deletion may purge restricted personal/body content from revisions and derivatives, leaving only a lawful minimal tombstone and access-controlled deletion audit. Historical checksums or snapshots must not provide a way to reconstruct erased content.

## 7. Processing workflows

### 7.1 Intake to publication

```mermaid
flowchart TD
    Intake[URL / authorized upload / approved connector] --> Policy{Source and use permitted?}
    Policy -->|No or unknown| Hold[Private hold / reject with reason]
    Policy -->|Yes| Quarantine[Quarantine, scan, size/type checks]
    Quarantine --> Capture[Capture metadata and allowed original]
    Capture --> Normalize[Normalize identifiers and suggest matches]
    Normalize --> Draft[Researcher prepares claim + citations]
    Draft --> Review[Independent review and any senior approval]
    Review -->|Changes needed| Draft
    Review -->|Approved| Commit[Atomic publication + dataset version + outbox]
    Commit --> Views[Public views / search / allowed metrics]
    Commit --> Notices[Opted-in alerts and change feed]
```

Only a source-specific allowlisted connector may fetch content automatically. Uploaded files are quarantined before parsing. Processing runs in a constrained worker with time/memory limits and no broad network access. OCR, transcription, translation, perceptual similarity, and ML extraction are separate permission checks; default to manual examination if the source's terms are unclear. Any extracted text is a draft with a locator and method/version, never a publishable fact by itself.

ORT-103 implements the local synthetic `evidence_intake` command. A batch accepts up to five files of at most 20,000,000 bytes each. Each private asset records its source and policy, SHA-256, MIME, locator, rights reference and expiry. The check streams the quarantined bytes to a loopback ClamAV scanner and runs a time-limited format checker after a clean response. The checker verifies PDF structure and rejects active features, and verifies JPEG and PNG content and dimensions. Clean originals and separately prepared derivatives use distinct private paths. Derivatives require a cleared parent, current excerpt rights and a redaction note. The rehearsal expires assets within seven days or earlier at the policy or parent deadline. Public upload and approved preview access follow their existing PH2 tasks.

The fetcher validates DNS and destination IP on each connection and redirect; rejects loopback/private/link-local/metadata endpoints, non-HTTP(S) schemes, credentials in URLs, oversized/compressed bombs, and unsupported types. It uses an egress allowlist, request deadlines, and redirect limits. Source URLs displayed to readers are escaped and use safe external-link behavior.

### 7.2 Job reliability

- Persist a `JobRun` and source cursor in PostgreSQL before dispatch. Use keys such as `(connector, external_id, content_hash, parser_version)` for ingestion and `(assertion_id, revision, action)` for publication side effects.
- Celery delivery is at least once; handlers must be idempotent. Unique constraints and transactions prevent duplicate sources/assertions/notifications. The DB outbox is dispatched after commit and reconciled if Redis or a worker restarts.
- Retry transient errors at approximately 1, 5, 30, 120, and 360 minutes with jitter; honor longer provider `Retry-After`. Authorization/terms/schema failures pause and alert instead of endless retry.
- After five failed attempts, dead-letter the job with safe diagnostics and a manual replay action. Cursor advancement occurs only after the relevant batch commits. A partial failure does not lose the remaining source IDs.
- Notifications use a stable delivery key with a provider supporting idempotent sends or delivery-status reconciliation. If a send times out after possible acceptance, reconcile provider status or hold for review instead of blindly resending. Database deduplication alone does not prove exactly-once external delivery.
- Scheduled jobs include source checks, retention expiry, source-policy review, alert batching, backup verification, orphaned-upload cleanup, and index consistency checks. One scheduler holds the lease; duplicated scheduling is harmless because job keys are unique.

### 7.3 Entity resolution and deduplication

Generate candidates from exact allowed identifiers, verified account attribution, normalized aliases, and fuzzy matches. Show the original names, scripts, source, jurisdiction, dates, and conflicting evidence side by side. Do not publish an automatic cross-platform person match.

The synthetic candidate service keeps organization registry identifiers in a private `RegistryIdentifier` table keyed by scheme, jurisdiction, value and entity. Multiple claims to the same scoped ID stay separate for review. Dated account lookup returns every sourced attribution on the requested platform whose recorded interval covers the observed day. The explorer continues to search names and aliases without displaying registry or account provenance.

Merge approval records the survivor, aliases/identifiers moved, affected references, reviewer, reason, and reversible mapping. Existing public URLs redirect to the survivor; original provenance does not disappear. Unmerge restores identities and re-evaluates affected assertions, alerts, and metrics. A reused handle creates a new attribution interval rather than silently transferring old promotions.

The current implementation projects the approved mapping over immutable record endpoints and retains original alias and registry rows. Approval and undo allocate dataset versions on the publication clock and emit audit and outbox events. A merge is one hop. Resolve active chains, conflicting registry identifiers, self-relationships and overlapping published promotions before approval. Profile redirects are temporary so undo restores the original URL. Historical reads resolve mappings at their requested version and check current restrictions on both the recorded and resolved profiles.

Exact duplicate captures attach to the same source item. Duplicate promotion assertions are merged by reviewed subject/source-item/target/scope identity; their evidence accumulates. Identical media across different platforms stays separate occurrences, optionally in a reviewed content/campaign group. A syndicated news story is not independent corroboration merely because multiple domains republished it.

### 7.4 Publication transaction and read consistency

Publication locks the assertion and required identity/source records, revalidates permissions and approvals, creates the immutable public revision, advances the current pointer, allocates a monotonically increasing dataset version, and inserts outbox events in one transaction. A failed transaction exposes nothing. Protect version allocation so two concurrent commits cannot expose a higher version while an earlier one remains uncommitted.

The shared public query service selects revisions published at or before the requested version, resolves approved identity mappings for that version, and applies **current** restrictions and source-use rules. All public surfaces use this service; no feature can query draft tables directly. Search projections are rebuilt from eligible revisions and rechecked on read. Publication/restriction events invalidate local cache keys; caches include dataset version, locale, filter hash, and restriction-policy epoch.

The beta uses no external HTML/API/evidence CDN cache; cache only versioned static assets externally if approved. Dynamic responses revalidate. Restriction changes take effect in the primary read service immediately and queued projections within 60 seconds. Stale projections must still pass the current visibility check, preventing disclosure while reindexing catches up.

### 7.5 Response, correction, and withdrawal

`submitted → triaged → awaiting_information | under_review → decision → closed`, with `appealed` reopening under a different reviewer. A confidential contact and public response text are separate fields/tables. Staff-only evidence is never copied wholesale into the public decision.

A material correction creates a new assertion revision, links the case, summarizes changed fields, and publishes after the required independent approvals. The original revision is marked superseded, with a prominent current-status banner wherever history can lawfully remain visible. A withdrawal/restriction can be executed immediately by a designated editor/privacy responder; permanent deletion follows the applicable authorized process.

The same transaction updates visibility/restriction state and emits propagation events for search, graph projections, metrics, shared views, public preview metadata, export downloads, and alerts. Regenerate affected derivatives or revoke access. If a source's sole public support becomes unusable, reopen review and restrict as needed; a stale source warning alone does not excuse an unsupported public claim.

An export job rechecks restrictions both when generating and when serving the file. Download URLs expire after 24 hours, and the gateway can revoke them earlier. Previously downloaded files or delivered emails cannot be recalled; provide a correction feed and send a safe corrective notice to recipients who received the earlier claim. Do not repeat legally restricted content in that notice.

### 7.6 Retention and deletion

Proposed defaults require source/legal review in PH0. Each object carries a retention class, expiry/recheck time, and legal-hold state. More restrictive applicable rules take precedence.

| Data class | Default proposal |
| --- | --- |
| Abandoned uploads | Delete after 7 days if no submission references them. |
| Rejected submissions | Delete evidence/contact data 90 days after final decision unless a documented dispute/obligation requires limited retention; retain a minimal non-sensitive decision record if lawful. |
| Published supporting evidence | Keep only as permitted and needed; annual necessity review plus source-specific refresh/expiry. No indefinite-retention promise. |
| Private contributor contact | Segregated; delete 90 days after case closure unless explicitly needed for an active follow-up/obligation. |
| API-derived fields | Source-specific policy clocks and deletion/refresh jobs, including revocation obligations; no generic permanent historical copy. |
| Access/security logs | 30 days for operational request logs, 90 days for security events by default; minimize identifiers and restrict access. |
| Editorial/audit metadata | Proposed 24 months after final activity, subject to lawful retention and removal of unnecessary personal data. Public history retains only material that can lawfully remain public. |
| Recovery copies | 35-day rolling default with recorded expiry; source-specific deadlines may require shorter retention or deletion-key procedures. |

Deletion/restriction covers originals, derivatives, extracted text, job payloads, search documents, caches, notification content, exports, and backups according to the approved policy. A deletion ledger records only what is needed to prevent restoration; it must not become a hidden duplicate of deleted content. Before restoring traffic after recovery, apply current restrictions/deletions and reconcile retention clocks. Legal holds are scoped and access-controlled, never an automatic reason to keep everything.

## 8. API and query contracts

### 8.1 Shared query

The server validates one `ExplorerQuery` schema for HTML, API, graph, timeline, comparison, and exports. Supported fields:

```text
q, focus, entity_kind[], predicate[], platform[], source_class[], category[]
from, to, date_mode=event|published, date_match=possible|definite
include_undated=false, include_product_paths=false
evidence_basis[], compensation_kind[], financial_stage[], dispute[]
source_availability[], dataset_version=latest, locale=uz|ru|en
timezone=Asia/Tashkent, sort, cursor, limit
```

Arrays use repeated query parameters. Values within a facet are OR; facets are AND. Date bounds are inclusive calendar days in the selected timezone; event DateValues retain their original date precision. `date_mode=published` filters Ortida publication/revision events, not source publication. `focus` limits matching relationships to the requested entity and explicitly enabled derived paths; it never silently expands to arbitrary two-hop neighborhoods.

In publication-date mode, a record matches when at least one eligible publication/revision event falls in the window at or before the requested dataset version. The list/map display its latest eligible revision at that version, with current restrictions applied. The timeline can show several matching revision events for one record; label event counts separately from distinct-record totals. This prevents a later correction from silently removing the record from a query for its original publication period.

`view=map|list|timeline` and `selected` are UI state, not changes to the matching predicate. The server returns normalized filters and a query hash. Every response identifies dataset version, methodology version, current restriction epoch, generated time, coverage summary, and applicable warnings. When records become restricted, even historical result totals can change; report the applied restriction overlay rather than claiming immutable full reproduction.

Default pagination is 50, maximum 100. Cursors bind query hash, sort key, and dataset version. Invalid/tampered/mismatched cursors return a recoverable error. Facet counts use the same eligible base query with their own facet removed; document this behavior. Restricted/draft values never contribute to public counts or autocomplete.

### 8.2 Endpoint inventory

| Method / route | Behavior and access |
| --- | --- |
| `GET /api/v1/search` | Entity/record search, aliases and disambiguation; public fields only. |
| `GET /api/v1/entities/{id}` | Published profile, permitted facts, coverage, related record summary. |
| `GET /api/v1/assertions` | Cursor-paginated shared-query results. |
| `GET /api/v1/assertions/{id}` | Current public record, citations, unknowns, response, current status. |
| `GET /api/v1/assertions/{id}/revisions` | Safe published revisions and correction summaries; current restriction overlay. |
| `GET /api/v1/sources/{id}` | Public metadata and permitted evidence; never private source payload. |
| `GET /api/v1/evidence/{id}/preview` | Authorization/rights gateway, safe derivative only, no-store; no raw object-store listing. |
| `GET /api/v1/graph` | Shared query + required focus, depth 1 at beta, bounded nodes/edges, truncation and aggregate membership IDs. |
| `GET /api/v1/timeline` | Dated/undated groups, uncertainty and gap information from the same query. |
| `GET /api/v1/compare`, `/metrics` | Shared query and 2–3 entity IDs; definitions, denominators, rights exclusions, contributing record links. |
| `GET /api/v1/coverage`, `/changes` | Coverage windows and cursor-based publication/correction feed. |
| `POST /api/v1/submissions` | Rate-limited public intake; returns receipt/status, not publication. Idempotency key required. |
| `POST /api/v1/uploads` | Scoped, time/size/type-limited quarantine upload session; intake CSRF/session/abuse controls apply. |
| `POST /api/v1/cases` | Correction/response request; private receipt. Verification before disclosing private case details. |
| `GET /api/v1/my/cases/{id}` | Requester-owned case status; verified access/session, no public enumeration. |
| `GET/POST/PATCH/DELETE /api/v1/my/lists...` | Owner-only lists/items/private notes and explicit sharing/revocation. |
| `GET/POST/PATCH/DELETE /api/v1/my/subscriptions...` | Owner-only consent, digest preferences, unsubscribe; one-click signed unsubscribe for email. |
| `POST /api/v1/shares` | Authenticated owner creates a public projection after preview; no private fields. |
| `POST /api/v1/exports`, `GET /api/v1/exports/{id}` | Rights-filtered async CSV/JSON; verified account for larger exports, scoped download access. |
| `POST /api/v1/staff/assertions/{id}/revisions` | Editor creates a draft revision; source/field permissions enforced. |
| `POST /api/v1/staff/revisions/{id}/review`, `/publish` | Separate review/publication actions with immutable decisions and required roles. |
| `POST /api/v1/staff/assertions/{id}/restrict` | Designated editor/privacy role; reason required; immediate visibility change. |
| `POST /api/v1/staff/entities/merge`, `/unmerge` | Reviewed reversible identity operations; affected assertions re-evaluated. |

Further write routes are described in generated OpenAPI before implementation; they must use the same services and permission matrix. Browser account/staff traffic uses same-origin secure HttpOnly sessions and CSRF protection. Optional public read tokens for higher quotas are revocable, hashed at rest, and never authorize private data. No external arbitrary write API or GraphQL in beta.

### 8.3 Representative response

Abbreviated fictional response; IDs are illustrative, not real records:

```json
{
  "id": "REL-DEMO-001",
  "revision": 2,
  "predicate": "promoted",
  "subject": {"id": "ENT-DEMO-001", "kind": "person", "name": "Example Creator"},
  "object": {"id": "ENT-DEMO-002", "kind": "product", "name": "Example Product"},
  "time": {
    "kind": "event",
    "event_date": {"earliest": "2026-09-14", "latest": "2026-09-14", "precision": "day"}
  },
  "evidence_basis": "direct_observation",
  "compensation_kind": "unknown",
  "financial_stage": "not_established",
  "editorial_state": "approved",
  "publication_state": "published",
  "dispute": "none",
  "citations": [{"source_id": "SRC-DEMO-001", "stance": "supports", "fields": ["predicate", "object", "time"], "locator": {"type": "timecode", "start_seconds": 42, "end_seconds": 58}}],
  "unknowns": ["Whether compensation was received"],
  "meta": {"dataset_version": 318, "methodology_version": "1.0", "restriction_epoch": 4, "coverage_id": "COV-DEMO-001"}
}
```

Use stable machine enums and localized labels in separate fields. Do not export UI wording as the only semantic value. Amounts use decimal strings plus ISO currency, value type, and VAT inclusion state, never floats. Share percentages use decimal bounds or null; validation rejects negative values and individual shares above 100%, but incomplete ownership coverage is not forced to sum to 100%.

### 8.4 Errors, limits, and compatibility

Use structured problem responses with HTTP status, stable error code, public-safe detail, request ID, field errors, and retry information. Distinguish validation (400/422), unauthenticated (401), forbidden (403 where safe), missing/private indistinguishable (404), revision conflict (409/412), known public withdrawn tombstone (410), rate limit (429), and temporary dependency failure (503). Never return provider tokens or raw parser traces.

Write/edit requests use ETag/`If-Match` for optimistic concurrency. Mutating retriable actions accept idempotency keys bound to caller and payload hash. Initial public limits: 60 read requests/minute per IP with burst 20, 10 graph requests/minute, 5 anonymous submissions/hour, and 3 export jobs/day per verified account; tune from abuse/load evidence and avoid unfairly locking shared networks out of ordinary reading. Automated server clients identify themselves and get separately agreed quotas.

Public schema is `/v1`; additive changes are documented and consumers can ignore unknown fields. Breaking field semantics require a new major version, migration notes, and a proposed 90-day overlap unless safety requires faster restriction. OpenAPI examples and contract tests are generated/checked in CI.

## 9. Search, indexes, and persistence

Use PostgreSQL adjacency indexes on subject/type/object and object/type/subject, published/version indexes, date-range indexes, and citation/source foreign-key indexes. Unique indexes protect source IDs and idempotency keys. Query plans are checked at the 100,000-revision workload. Public read projections contain only publishable fields; private evidence/contact tables have separate DB privileges where practical.

Search combines exact identifiers, verified handles, aliases, phrase matching, and trigram similarity. Russian/English FTS configurations and a `simple` configuration for Uzbek/identifiers are explicit per field. Transliteration keys are supplemental; preserve display scripts and original tokens. Weight exact IDs > exact names/handles > aliases > reviewed descriptions; uncertain fuzzy candidates receive no identity merge side effect. Search-source snippets obey rights/redaction policy.

PostgreSQL remains authoritative for public reads at beta scale. Background projections speed expensive queries but cannot bypass visibility checks. Index rebuilds run into a new version and switch atomically; monitor lag and fall back to primary queries if required. Run migrations with additive schema changes first, backfill in bounded jobs, then switch reads and remove obsolete fields in a later release. Document DB-compatible rollback rather than assuming a destructive migration can be undone.

## 10. Metric definitions and bias controls

Only eligible reviewed data with permitted analytical use contributes. Every metric response/chart states window, query hash, dataset/methodology versions, cohort/coverage, date uncertainty, excluded-by-rights count, and a link to contributing records. Unknowns are not zero.

| Metric | Exact definition / safeguards |
| --- | --- |
| Promotion occurrences | Distinct `(actor, source_item)` among matching published `promoted` assertions. A post promoting two matching products counts once in the total. Target-level rows may overlap; do not sum them as a disjoint total. |
| Distinct promoted targets | Distinct canonical product/brand IDs in matching direct assertions; derived brand paths are separately labeled. Entity identity is resolved for the requested version, with current restrictions. |
| Brand-associated occurrences | Direct brand occurrences union product occurrences whose reviewed product-to-brand mapping is valid for the event. Deduplicate by `(actor, source_item)`. If the mapping/date cannot support association, exclude from this derived total and show why. |
| Distinct creators | Distinct reviewed actor entities in the occurrence set; never deduce unique humans from handles alone. |
| Disclosure count/rate | Occurrences with an explicit captured commercial disclosure; rate denominator is occurrences whose relevant disclosure region was inspectable. Show numerator, denominator, uninspectable count, and wording definition. Not a legal-compliance rate. |
| Documented paid arrangements | Distinct engagement IDs with cash/mixed consideration and fee-agreed/payment-recorded documentary basis. Split the two stages; do not count linked posts as separate arrangements. |
| Common creators | Intersection of creator sets for compared brands under the same filters; show both set sizes and coverage. An overlap implies no collusion/exclusivity. |
| Change over time | Counts by supported event-date buckets; uncertain cross-bucket dates are reported separately rather than counted in every bucket. Publication-time additions are a different chart. |
| Public contract value (PH4) | Sum distinct contract IDs at a selected lifecycle stage using the latest eligible version as of the dataset version. Display totals per currency and value type; identify cancelled/excluded contracts and unknown values. Never add tender estimate + award + payment. |
| Coverage | Completed scheduled checks / expected checks within the declared cohort/window, plus monitored account count and gaps. It estimates our collection execution, not market completeness or platform-wide recall. |

No automatic fee estimates, follower-derived influence scores, total advertising-spend estimates, or public entity risk scores. Imported platform statistics remain outside derived analytics unless the source policy explicitly permits the operation. Independently authored editorial counts are not a loophole to reclassify prohibited API-derived data; provenance propagates to each derivative.

## 11. Permissions, security, and operations

### 11.1 Permission matrix

| Role | Public data | Private submissions | Drafts/review | Publish/restrict | User tools / admin |
| --- | --- | --- | --- | --- | --- |
| Visitor | Read allowed records/sources | Submit; access only verified own case status | None | None | No private lists |
| Registered user | Read | Own submissions/cases | None | None | Own lists/alerts/exports |
| Verified representative | Read | Own response/case | No edit access to subject profile | None | Same user tools; verification is scoped/time-limited |
| Researcher | Read | Assigned cases only | Prepare drafts | Cannot approve own work or publish | No role grants |
| Reviewer/editor | Read | Assigned/needed cases | Independent review | Publish after policy gates; designated restriction authority | No infrastructure secrets |
| Senior editor/privacy responder | Read | Need-to-know | Escalation/appeal with recusal | High-risk approval and emergency restriction | No unreviewed role changes |
| Technical administrator | Operational access as necessary | Break-glass only, logged | No editorial approval by default | No publishing authority by default | Infrastructure and role administration with audit |

Roles compose only deliberately. Enforce object-level access in the service and serializer layers, not just hidden buttons. Staff MFA is mandatory; sessions expire and are revocable. Require reauthentication for role grants and sensitive exports. Log break-glass access and review it promptly. Separate contributor identity from public editorial data and avoid exposing reviewer personal names where staff safety requires a public role label.

The local staff rehearsal is under `/{locale}/staff`. Sign-in requires an explicit active editorial role, a password and a code from one confirmed TOTP device. The session rotates at sign-in and expires after one hour. Staff requests recheck the role and device. Preparers see their own drafts, reviewers see submitted drafts and senior-only reviewers see submitted high-risk predicates. A preparer submits an owned draft through the existing domain service and a CSRF-protected form. Private reads and submissions log actor and revision IDs. The rehearsal exposes draft text and keeps evidence bytes on the private intake path.

### 11.2 Threats and controls

| Threat | Design control / verification |
| --- | --- |
| Forged source or malicious claim | Private intake, authenticity assessment, field citations, independent review, no automatic publishing. |
| Private-data leak / IDOR | Default deny, per-object authorization, minimized public serializers, authorization-matrix tests including original/derivative/download URLs. |
| SSRF / parser exploit / upload malware | Isolated allowlisted fetcher, IP/redirect checks, quarantine scanner, sandboxed parsing, strict size/type/time limits, inert previews. |
| Stored XSS / dangerous links | Escape source text, sanitize permitted markup, disallow active HTML/SVG uploads, restrictive CSP, no direct rendering of source HTML. |
| Account takeover / privilege abuse | Staff MFA, secure sessions, rate limits, least privilege, recusal, immutable decision log, periodic access review. |
| Spam / denial of service | Per-route limits, adaptive abuse controls with accessible alternatives, upload quotas, bounded graph/query complexity and worker concurrency. |
| Source credential compromise | Secret manager or encrypted host secrets, no client exposure/logging, narrowly scoped read tokens, rotation/revocation runbook. |
| Ransomware / accidental deletion | Independent encrypted backups, separate credentials, restore tests and deletion-ledger replay. |
| CSV injection / notification leakage | Escape export cells; sanitized templates; no private evidence in alerts; recheck visibility immediately before send/download. |
| Supply-chain compromise | Locked dependencies/images, SBOM/license review, dependency/secret scans, prompt security patches, staged rollout. |

Use TLS, secure headers, protected database networks, encryption at rest, and separate production/staging credentials. Production data does not enter development by default; use synthetic fixtures. No advertising trackers or third-party embeds load automatically on evidence pages. An optional permitted embed requires user activation and a clear external-data notice.

### 11.3 Observability and recovery

The local runtime uses PostgreSQL outside debug. Its readiness endpoint checks the publication clock and returns an uncached 503 when it cannot read that state. The Railway probe uses its allowed hostname over HTTP for that endpoint. The runtime access log records method, status and duration.

Track availability/latency/error rate by route; DB saturation; queue depth/oldest job; connector error/last-success/quota; review backlog/age; source-policy expiry; publication-to-projection lag; evidence-check failures; deletion queue deadlines; alert failures; and backup/restore status. Use structured request/job IDs without raw queries, tokens, contacts, or documents.

Page on-call for public-read outage >5 minutes, repeated authorization failures indicating a vulnerability, deletion deadlines at risk, missing successful daily backups, or restriction propagation failing visibility checks. Source failures alert the data owner and update coverage, not necessarily page everyone. An external synthetic probe verifies search → record → permitted preview, using synthetic/non-sensitive fixtures.

Proposed recovery objectives match PLAN: DB target RPO 15 minutes via WAL, service/evidence maximum RPO 24 hours, full RTO 8 hours. Nightly backups and daily evidence manifests go to a separate failure domain; quarterly drills verify files, permissions, restoration, source-policy clocks, and suppression of withdrawn records. Recovery includes secrets/configuration and object manifests, not just SQL. A current documented runbook identifies the incident commander, editor, privacy/legal contact, and communications owner.

Reconcile restored database references with evidence manifests before opening public reads. Use a consistent publication checkpoint within the service RPO; newer database records whose required assets are missing remain unavailable pending recovery/re-review. A successful SQL restore with broken evidence links does not pass the recovery gate.

## 12. Validation fixtures and implementation handoff

Before coding a feature, its task acceptance criteria and related API/state definitions must agree. The minimum fixture set includes:

1. Promotion with no payment evidence; incidental logo rejected; gifted disclosure without cash inference.
2. Fee agreement without payment evidence; actual documented payment; unknown payer; unrelated posts outside engagement scope.
3. Two identical screenshots of one source; two distinct cross-platform posts; copied article not independent corroboration.
4. Two people with identical names; Cyrillic/Latin aliases; reused handle; incorrect merge and undo.
5. Product changes brand; brand/operator mismatch; uncertain dates do not invent a brand association.
6. Month-only event; unknown event date; ongoing-as-of engagement; unknown end; ownership snapshot versus interval.
7. Supplier award, signed contract, amendment, cancellation and payment with different amounts/currencies and no double-counting.
8. Removed source with lawful retained excerpt; expired right; lost sole support; confidential submission with no public evidence.
9. Correction and restriction while export, digest and index jobs are in flight; historical snapshot cannot reveal removed content.
10. Retry after commit, duplicate job delivery, DB/queue outage, cursor replay, concurrent approvals and restore from backup.

Acceptance uses these fixtures plus real, lawfully obtained pilot data after PH0. Security and semantic tests cover successful and rejected cases. Performance uses the declared scale, accessibility uses real keyboards, screen readers and mobile devices, and language review uses native reviewers. The tracker distinguishes completed checks from pending permission, usability and legal evidence.
