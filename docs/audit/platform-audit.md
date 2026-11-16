# Ortida platform audit — connection accuracy and automation

Date: 2026-11-16 · Scope: commit `316fefd` (main) · No code was changed.

Read: README, PLAN, DESIGN, TRACKER (ORT-018–024 and status), `ortida/core/models.py`, `pipeline.py`, `ai_router.py`, `scrapers.py`, `risk_watchlist.py`, `creator_map.py`, `tasks.py`, `preview_triage.py`, `preview_sources.py`, `import_creator_preview.py`, the request handler in `admin_dashboard.py`, the committed snapshot `ortida/core/snapshots/creator_network.json`, the local research manifests under `artifacts/creator-preview/` (not in git), and the live Railway site. 61 cited Telegram posts were fetched and compared with the stored records. Not read in full: the rest of `admin_dashboard.py`, `sync_deployed_preview.py`, `preview_refresh.py`, `preview_gemini.py`, frontend, `docs/product-review.md`, `docs/ph0/*`.

## 1. Summary

The platform has two systems that disagree. PLAN and DESIGN describe a reviewed, cited, typed assertion model with no automatic publication. The code that produces what the public sees (added 2026-11-14 in `f74a9ab` and `316fefd`, not described in PLAN, DESIGN or TRACKER) writes connections straight to the public map with no review step.

Most wrong connections come from five design decisions, not from bad individual records:

1. **Mentioning a name creates a relationship.** The rule extractor turns any known name or @handle in a post into an edge, defaulting to "promotion".
2. **The LLM cannot remove a rule-made edge.** Rule output is unioned with model output, and rule output is used alone whenever the model is skipped or fails.
3. **Unknown values are coerced, not rejected.** Unknown relation kinds become "promotion"; relation kinds are rewritten to fit the target's kind.
4. **Nothing checks that the source says what the record claims.** "Verified URL" means well-formed and not on a hand-kept blocklist. No record stores a quote.
5. **There is no review state.** Auto-made, hand-seeded and human-researched records are stored and shown identically, and several fields that signal checking are filled automatically.

The 229 public connections come from three layers of very different quality. 153 were researched by hand in ORT-019–024, 41 are hand-written seed specs in Python, and 35 were made by the automatic pipeline. Of the 34 pipeline records with a rule-template summary, 21 describe a relationship that does not exist, 9 have the wrong relation kind, and 4 are plausible. In a source check of the hand-researched layer, 47 of 55 Telegram-sourced records named the target in the cited post. The three layers are indistinguishable on the public site.

The clearest consequence, confirmed on the live site on 2026-11-16: the fintech analyst profile `kurbanoff-net` is publicly labelled "Investigated entity" and carries founder credits for Click, Payme and Uzum Bank. The source post is about another person leaving Uzum Bank.

LLM cost is not a constraint. The whole recorded history is 114 calls. A redesigned extract-then-verify pipeline for the current cohort is estimated at under USD 15 per month. Reviewer time is the real cost, so the recommendations aim to send only uncertain or sensitive records to a person.

## 2. Pipeline as built

`monitor → scrapers.fetch_and_parse_source → SocialPostIngest → ai_router.route_and_analyze (rules + optional Gemini) → pipeline.materialize_analysis → CreatorPreviewConnection / TargetConnection → creator_map.record_view → public map, ledger, profiles`

Parallel paths into the same tables: hand-written specs in `pipeline.seed_expanded_network`, artifact manifests via `_sync_artifact_rounds`, the manual `import_creator_preview` command, and the snapshot sync on deploy.

## 3. Evidence from the snapshot

Counts from `creator_network.json`: 41 profiles, 176 targets, 229 creator connections, 45 target-to-target connections, 169 ingested posts, 114 AI calls, 7 pipeline runs.

**Where the 229 connections come from** (snapshot compared with the local manifests by slug):

| Layer | Count | How it was made | Label in the snapshot |
| --- | --- | --- | --- |
| Hand-researched manifests (ORT-019–024) | 153 | Operator read the source, wrote summary and locator, imported with `import_creator_preview` | 121 no label; 32 labelled `gemini-3.5-flash-lite` at 0.94 although no model was involved |
| Seed specs (`exp-…` slugs) | 41 | Written as Python tuples in `seed_expanded_network` | All labelled with a Gemini model and a confidence typed into the tuple |
| Automatic pipeline | 35 | `run_pipeline` → rules and Gemini → `materialize_analysis` | 30 labelled with a Gemini model, 5 `rules-only` |

**Accuracy of the pipeline layer.** 34 of its 35 records carry a rule-template summary ("published … content connecting to X"). I judged each against the stored post text (one reader, no second opinion):

| Verdict | Count | Examples |
| --- | --- | --- |
| No such relationship | 21 | 18 `kurbanoff-net → click / payme / paynet / uzum-bank / uzum-market` from scam warnings, merger news and licence comparisons; `troll-uz → foydali`, `→ telegram`, `→ uzimei` |
| Relationship exists, wrong kind | 9 | The author's own projects labelled "promotion" or "credit" (`troll-uz → taps`, `kurbanoff-net → svetanet.uz`, `abdukarim-mirzayev → baraka-daftari`) |
| Plausible | 4 | `troll-uz → uzum`, which duplicates seed records and points at a duplicate target |

**Accuracy of the hand-researched layer.** For the 55 manifest records whose source is a Telegram post, I fetched the post and tested whether the target's name or handle appears in its text or links. This checks that the source is about the target, not that the relation kind is right.

| Result | Count |
| --- | --- |
| Target named in the post | 47 |
| Post is only a link to a video; the evidence is one hop away | 6 (4 of them cite `t.me/s/axror_alixonov/893`) |
| Post no longer on the page | 2 (both `t.me/s/Asialuxe/14936`, already recorded as unavailable in TRACKER) |
| Source date matches (of 53 found) | 52 |

The other 98 manifest records cite Instagram, YouTube, PDFs or news sites and were not checked.

**Other checks on the snapshot:**

| Check | Result |
| --- | --- |
| Connections labelled as model-found with no ingested post at that URL | 46 of 108 |
| Connections labelled `gemini-3.5-flash-lite` with confidence exactly 0.94 | 39: 32 manifest records and 7 seed records. The value is hardcoded (`pipeline.py:557-558`). |
| Human-entered entity types overwritten by seed code | Manifest `profsoyuz` (agency) and `foydali` (agency) became "promo network"; `pdp` (organization) became "learning center"; `click` (brand) became "company" with risk "watch" (`pipeline.py:155-158, 501-504, 678-680`) |
| Connections with empty locator / no source date | 71 / 57 of 229 |
| Connections whose source is an account root, not a post | 24 |
| Creator–target pairs with more than one relation kind | 18 of 169; 9 from the same URL |
| Profiles labelled "investigated" or "high_risk" | 7 of 41 |
| Monitors with status "available" and no content hash ever recorded | 63 of 63 |
| Near-duplicate targets | `uzum` vs `uzum-market`/`uzum-bank`/`uzum-group`/`uzum-karta`/`uzum-tezkor`; `taps`, `taps-blog`, `taps_blog`, `tapsuz` |
| Same entity as both profile and target | `subyektiv`; `muhammadjavohir-suratov` and `muhammadjavohir-educator` |
| Targets with no connection | 23 of 176 |

Examples checked against the live source:

- `t.me/s/kurbanoffnet/7740` — real text: "Сергей Гимадиев, CEO Apelsin и председатель правления Uzum Bank, покидает свою должность". Stored edges: kurbanoff-net **founding** click, payme, uzum-bank. The word "CEO" triggered a post-wide founder cue.
- `t.me/s/kurbanoffnet/8821` — text says the scammers "никакого отношения … к компании CLICK не имеют". Stored edge: **promotion** of Click.
- `t.me/s/trolluz/14033` — "Foydali suhbat bo'ldi" ("it was a useful conversation"). Stored edge: **promotion** of the promo network named Foydali.
- `t.me/s/trolluz/14014` — "Buni men reklama qilmayapman!" ("I am not advertising this"). Stored edge: **promotion** of Telegram.
- `t.me/s/trolluz/10733` — the stored `raw_text` is a one-line paraphrase written in the seed. The real post is a 1,000-character list of shop prices with uzum.uz links. The seeded summary says "sponsored"; the post does not.

## 4. Findings

Effort: S = under 2 days, M = up to 1 week, L = 2–3 weeks. Running cost is monthly and excludes labour. Cost assumptions are in section 5.

### A. Root causes of wrong connections

**F01 — Co-occurrence is treated as a relationship**
- Problem: any catalog name or handle found in a post produces an edge, default kind "promotion", fixed confidence 0.78.
- Evidence: `ai_router.py:683-738`; the 34 templated records above.
- Root cause: the extractor has no notion of stance (promotes, reports, criticises, denies) and no "no relationship" outcome. The older module `preview_triage.py` already had the right safeguards and the new extractor does not use them: it excludes ambiguous names (`AMBIGUOUS_NAMES` contains "click"), leaves collisions unresolved, keeps an excerpt and locator for every cue, and writes only review leads.
- Fix: rules only nominate candidates, using `preview_triage.local_cues` instead of the name loop in `ai_router`. A candidate becomes a connection only when a classifier returns a relation kind **and** a verbatim supporting quote. Add explicit outcomes `mention_only`, `news_coverage`, `criticism`, which are stored and never drawn as edges.
- Impact: very high. Effort: M. Cost: included in F05.

**F02 — Post-wide cues are applied to every mention**
- Problem: one "CEO" or "founder" anywhere in the text labels every matched entity as founded by the author.
- Evidence: `ai_router.py:586-588, 660, 718`; kurbanoff 7740.
- Root cause: cue and entity are matched independently, not within the same clause, and the subject is assumed to be the author.
- Fix: remove kind assignment from rules. Let the classifier assign kind per entity with a quote that contains both the cue and the entity.
- Impact: high. Effort: S (delete) plus F05.

**F03 — Model output cannot overrule rules, and failures fall back to rules silently**
- Problem: `_merge_with_rules` appends every rule edge the model did not produce. When the key is missing, a budget is exhausted or a call fails, rule output is auto-mapped alone.
- Evidence: `ai_router.py:903-940, 974-981, 996-1002`; 15 posts with `fallback_budget_exhausted`; run 1 mapped 5 connections with zero model calls.
- Root cause: the model is treated as an add-on to rules rather than the decision step.
- Fix: no model verdict means no connection. Leave the post queued for the next run.
- Impact: high. Effort: S.

**F04 — Invalid or unknown values are coerced into valid-looking claims**
- Problem: unknown relation kind → "promotion"; unknown target kind → "company"; "award" to a non-event → "campaign"; anything pointing at a media target → "credit".
- Evidence: `ai_router.py:386-457`; `pipeline.py:337-340`.
- Root cause: normalisation was written to satisfy model constraints, not to preserve meaning.
- Fix: use a strict enum in the response schema and drop any record that fails validation into a rejected log.
- Impact: high. Effort: S.

**F05 — The model is asked the wrong question with too little context**
- Problem: the prompt gets up to 6,000 characters of text and handles only. It does not get the entity catalog, is not asked for quotes, primes on named "investigated" companies, and returns a self-reported confidence that gates escalation at 0.75.
- Evidence: `ai_router.py:204-273, 348-383, 1079-1084`.
- Root cause: single-pass extraction with no grounding requirement.
- Fix: two steps. (1) Extract with a strict schema: entity as written, relation kind from the enum or `none`, verbatim quote, who the subject is. Code checks the quote is a substring of the stored text and discards the record otherwise. (2) An independent verify call sees only the quote, the two entities and the proposed kind and answers supported / not supported / unclear. Disagreement goes to review. Replace self-reported confidence with these two checks.
- Impact: very high. Effort: M. Cost: about USD 5–15.

**F06 — Risk labels are assigned to people by keyword**
- Problem: a post matching words such as "мошенничество", "прокуратура", "giveaway" or the name of a watchlisted company marks the **author** as high-risk or investigated. The level can only go up.
- Evidence: `risk_watchlist.py:96-136`; `pipeline.py:308-314`, `_upgrade_risk`; three kurbanoff posts matched "мошенничество"; live profile shows "Investigated entity". `xushnudbek` and `troll-uz` carry high-risk "Corporate affiliation" edges to Imarat Development for commenting on the case.
- The model also assigns risk to companies. The schema asks for a `risk_level` per entity and `_ensure_target` writes it to the shared target record. In the snapshot Click and Uzum carry "watch" from a merger announcement, and Binance has a high-risk "promotion" edge from a post reporting that it was hacked (`ai_router.py:204-225`; `pipeline.py:184-198, 277-289`).
- No audit trail. The model's `risk_assessment` is not saved; only the rule signals are (`pipeline.py:428-430`). Four hand-researched profiles (`dili-me`, `jahongir-latipov`, `jamshidxon-ziyoxonov`, `saidazim-saidikromov`) are labelled "investigated". The manifests set no risk level, their stored posts show no risk signal, and the only code that raises a profile's risk is `pipeline.py:308-314`. The label therefore came from a model answer that was not kept, and cannot be explained or reproduced.
- Root cause: risk is a property copied from text to author and to any entity named, and reporting on a subject is not separated from being tied to it.
- Fix: remove `risk_level` from the model schema and remove automatic writes to profile risk, target risk and `is_high_risk`. A risk label requires a cited official or news source and a named reviewer. Coverage of a case is `news_coverage`, not `affiliated_with`.
- Impact: very high (accuracy and legal exposure under PLAN §4.4). Effort: S to disable, M for the reviewed workflow.

**F07 — "Verified source" does not mean the source was checked**
- Problem: `is_verified_source_url` tests URL shape and a blocklist. The blocklist entries (`_REJECTED_SOURCE_PATH_PREFIXES`, `_LEGACY_UNVERIFIED_TARGET_URLS`, `_SYNTHETIC_IG_CODE_RE`) show that invented URLs reached the dataset earlier and were removed by pattern.
- Evidence: `scrapers.py:578-654`; `pipeline.py:600-612, 750-771`.
- Root cause: no fetch-and-compare step between a claim and its source.
- The manual importer has the same gap: `check_source` in `import_creator_preview.py:71-77` tests URL syntax and date order only. It also accepts `discovered_by_model`, `confidence_score`, `is_high_risk` and profile `risk_level` from the manifest without any check.
- Fix: before a connection is stored, fetch the URL through the existing bounded fetcher, store the text hash and capture time, and require the supporting quote to appear in the fetched text. Apply the same check to manual imports. Sources that cannot be fetched (Instagram, video) are marked "not machine-checkable" and go to review.
- Impact: very high. Effort: M. Cost: none (HTTP only).

**F08 — Hand-written seed data is stored as machine findings and as checked coverage**
- Problem: `seed_expanded_network` holds about 500 lines of profiles, targets, connections and paraphrased post text, with model names and confidence values passed in by hand. It also creates monitors with status "available" and a "checked" review covering 2021–2026 with `items_checked=64` for any profile without one.
- Evidence: `pipeline.py:778-1271` (notably 557-558, 1139, 1161-1189, 1218-1269); 63 monitors with no hash; 3 fabricated reviews in the snapshot; `isomtv-prodakshn-course` has parent `rahimov-school`; `aziz-estet → uzcard` "award" for an award from a ceremony Uzcard sponsored.
- Root cause: seed code was used to repair and extend production data.
- Fix: move seed records to a manifest that goes through the same extract-verify-review path as everything else. Record true provenance (`seed`, `manifest`, `rules`, `model`, `human`). Delete the default coverage review and the pre-set monitor status.
- Impact: high. Effort: M.

**F09 — No review state, and automatic fields look like human checks**
- Problem: there is no status on a connection. `reviewed_on` is set to today by the pipeline and shown as "Evidence checked". Model name and confidence are stored but not shown; the live pages contain neither.
- Evidence: `models.py:178-219`; `pipeline.py:221, 376`; `creator_map.py:55`; `i18n.py:51`; no approve or reject path in `admin_dashboard.py` (grep only).
- Root cause: the preview tables were built for hand-checked imports and then reused for automatic output.
- Fix: add `status` (`candidate`, `auto_accepted`, `reviewed`, `rejected`), `provenance`, `reviewed_by`, and a nullable `reviewed_on` set only by a person. Public pages show the status. Only `reviewed` and, if the owner accepts it, `auto_accepted` are drawn.
- Impact: very high. Effort: M.

**F10 — Entities are resolved by slug string**
- Problem: a target is found by exact slug or case-insensitive name, otherwise created. Aliases live in two hardcoded dictionaries. Common words collide with names.
- Evidence: `pipeline.py:36-44, 137-199, 646-654`; `ai_router.py:46-100`; duplicate and collision rows in section 3; `sergeli.city` aliased to the "investigated" developer.
- Root cause: no alias table, no type separation (person, brand, legal entity, product, account), no ambiguity state. The canonical `Entity`/`Alias`/`SocialAccount` models in DESIGN §6 exist but the preview does not use them.
- Fix: one `handles` + `aliases` table per entity with platform and source. Resolve in order: exact platform handle, exact alias, then an LLM choice among the top fuzzy candidates with "none of these" allowed. New entities are created as `unresolved` and are not drawn. Flag aliases that are ordinary words (Foydali, Click, Humans) as requiring a handle or link match.
- Impact: high. Effort: L. Cost: under USD 2.

**F11 — Authorship is assumed from the monitor**
- Problem: every post from a monitored URL is attributed to the monitor's creator. Unknown authors become new public profiles titled from the handle.
- Evidence: `scrapers.py:745, 758-760`; `pipeline.py:225-251`; seeded posts whose platform, author and URL disagree (`pipeline.py:1223-1224`).
- Forwarded posts are treated as the channel's own. The Telegram parser sets `forwarded=True` (`preview_sources.py:64-65`) and excludes quoted replies, and the older refresh worker skips forwards (`preview_refresh.py:109`). `scrapers.parse_telegram_channel` (lines 139-171) never reads the flag, so a forwarded advertisement or news item is analysed as the creator's statement.
- Root cause: no account-to-person attribution record, and the new scraper dropped a safeguard the old one had.
- Fix: skip or separately label forwarded posts. Use attribution rows (account, entity, valid dates, source). Do not auto-create profiles.
- Impact: medium. Effort: M.

**F12 — One relation vocabulary mixes facts of different strength**
- Problem: "promotion", "founding", "affiliated_with" and "high_risk_promo" share a table and the same evidence bar. The canonical rules in PLAN §5.1 and DESIGN §6.2 are not applied.
- Evidence: `models.py:179-192`; seeded summaries that say "sponsored" with no disclosure.
- Root cause: the taxonomy grew by adding kinds, with no per-kind evidence requirement.
- Fix: a per-kind rule table enforced in code: allowed subject and object types, required evidence type, whether review is mandatory. Founding, ownership, affiliation and anything risk-related always require review and a non-social source or an explicit first-person statement.
- Impact: high. Effort: M.

**F13 — Edits and deletions at the source are not detected**
- Problem: posts are stored once per URL; `content_hash` is never compared. Deploy sync prunes records not in the snapshot.
- Evidence: `scrapers.py:754-761`; `sync_deployed_preview.py:297-301`.
- Fix: re-fetch on the existing monitor schedule, compare hashes, and reopen affected connections for review.
- Impact: medium. Effort: S.

### B. Manual or fragile steps

**F14 — Corrections are made by editing Python**
- Evidence: `_NOISY_TARGET_SLUGS`, `NON_COMMERCIAL_MENTION_STOPWORDS`, `_DUPLICATE_TARGET_MERGES`, `PROFILE_METADATA_CATALOG`, `KNOWN_TARGET_ALIASES`, `CANONICAL_TARGET_SLUG_MAP`, deletions in `_cleanup_and_merge_seed_data`.
- Fix: a review queue with accept, reject, merge and "not an entity" actions. Each decision is stored as data and reused: rejections become negative examples, merges become aliases.
- Impact: high. Effort: M.

**F15 — Publishing depends on exporting a local database into a committed JSON file**
- Evidence: `sync_deployed_preview.py`; 19,432-line snapshot in git. The Dockerfile only starts Gunicorn and README documents a pre-deploy command without the sync, so the sync must be set in Railway's service settings, which are not in the repository. The admin dashboard offers two actions, "seed expanded network" and "run pipeline" (`admin_dashboard.py:487-511`); it has no way to review, correct or remove a record.
- Fix: run the pipeline against the hosted database and keep the snapshot as a backup only. Record the deploy command in the repository.
- Impact: medium. Effort: M.

**F16 — The scheduler is not bounded for growth and its cost log is wrong**
- Evidence: `pipeline.py:1305-1307` takes the first 30 monitors with no ordering by due date; `1336-1341` hardcodes four archive queries; `MODEL_PRICING` in `ai_router.py:22-43` lists USD 0.075/0.30 for Flash-Lite and 0.30/1.20 for 3.8 Flash. Google's pricing page on 2026-11-16 lists 0.30/2.50 and 0.75/3.75.
- Fix: order by `next_check_at`, drop hardcoded queries, load prices from settings with a checked date. Logged costs are 4–8 times too low.
- Impact: low now, medium later. Effort: S.

**F17 — Instagram and video content have no working automatic path**
- Evidence: 43 Instagram monitors never produced a hash; Instagram records come from seeds and manual manifests; TRACKER ORT-024 lists Reel access as open. Where the scraper did fetch an Instagram profile, the stored text is only the page's meta description, for example "2M Followers, 159 Following, 309 Posts - See Instagram photos and videos from …", with no bio or captions. Seed records that cite the same profile URL describe bio content the pipeline never saw. PLAN §4.3 rules out unauthenticated Instagram collection and Telegram-derived AI processing without a documented basis, yet `scrapers.py:18-21` allows the Instagram host and the pipeline sends Telegram text to Gemini.
- Fix: decide the access route first (ORT-012). Until then keep Instagram as operator-supplied material with a faster intake form, and use advertiser-side and publisher sources, which already supply the best-documented records.
- Impact: high for coverage. Effort: depends on access. Cost: if media review is approved, roughly USD 0.01–0.03 per short clip on Flash-Lite. This figure is an estimate; the pricing page gives no video token rate.

**F18 — Tests check plumbing, not correctness**
- Evidence: `tests/test_ai_routing_pipeline.py` has six tests on routing, parsing and seeding with mocked model output. No labelled set, no precision or recall measurement anywhere in `tests/` or `tools/`.
- Fix: section 6.
- Impact: high. Effort: M.

### C. Usefulness for journalists and researchers

**F19 — A record cannot be cited as proof.** No stored quote, 71 records without a locator, no capture of the source at the time of reading. In 6 of 55 checked hand-researched records the cited URL is a Telegram post that only links to a video, so a reader following the link does not find the claim. Fix: store the verbatim quote, capture time and text hash (F07), cite the item that contains the evidence (the video and timestamp) with the announcing post as a secondary link, and show these on the record page with an archive link where the source's terms allow.

**F20 — Readers cannot tell what kind of checking a record had.** Fix: show status and provenance (F09) and let the ledger filter on them.

**F21 — No export or stable citation for the real data.** The versioned API and exports in DESIGN §8 serve only the fictional dataset. Fix: CSV/JSON export of the ledger with record ID, both entities, kind, quote, URL, dates and status, plus a "cite this record" permalink.

**F22 — Search by name is unreliable while duplicates exist.** Fix: F10, then search over aliases in Latin and Cyrillic.

**F23 — Questions researchers ask need two hops and time.** Examples: all creators who promoted a brand in a period; brands sharing creators; agency → creator → brand. Fix: brand and agency pages with dated lists, a shared-creator view, and a date filter on every list, each line linking to its record. Label paths as separate records, as DESIGN §4.4 requires.

**F24 — Coverage statements cannot be trusted yet.** Fabricated coverage rows (F08) make "no record" indistinguishable from "not checked". Fix: derive coverage only from actual fetch history.

**F25 — No correction route on the real data.** The correction flow exists only for the fictional explorer. Fix: a "report a problem" link on every preview record that feeds the review queue.

Effort for F19–F25 after section A: M each, no running cost.

## 5. Running cost

Measured: 114 calls averaged 396 input and 170 output tokens. At the listed prices that is about USD 0.0006 per Flash-Lite call and USD 0.0009 per 3.8 Flash call, roughly USD 0.07 for the whole recorded history (the internal log says USD 0.0175).

Assumptions for the proposed design, not measured: 60 monitored accounts, 3 posts per account per day (about 5,400 posts a month), 1,500 input and 300 output tokens for extraction with a catalog excerpt, 15% of posts producing a candidate.

| Step | Model | Per month |
| --- | --- | --- |
| Extraction, all posts | gemini-3.5-flash-lite, USD 0.30 / 2.50 per 1M | about USD 6.50; about USD 3.30 with Batch |
| Verification, candidates only | gemini-3.8-flash, USD 0.75 / 3.75 per 1M (doubles on 2027-01-01) | about USD 2–4 |
| Entity resolution, new names only | gemini-3.5-flash-lite | under USD 2 |
| Source fetch and quote check | none | 0 |

Total: under USD 15 a month at this volume, and it scales linearly. Using the stronger model for every post would cost about three times the extraction line and is not needed if verification is a separate step. Compare the two models on the labelled set (section 6) before choosing; pick the cheaper one if precision is within two points.

## 6. How to measure connection accuracy

1. **Build a labelled set once.** Sample 300 ingested posts stratified by creator and platform, including posts where the pipeline found nothing. For each, one person records every true relationship (subject, object, kind, quote) or "none". A second person labels 60 of them independently; report agreement. Keep this set out of prompts and rules.
2. **Score every pipeline version against it.** Report, per relation kind:
   - precision: correct edges / edges produced. A wrong kind counts as wrong.
   - recall: correct edges / labelled edges.
   - entity accuracy: edges whose endpoints are the right entities.
   - false-relationship rate on posts labelled "none".
3. **Automatic invariants, run in CI on the snapshot** (all currently fail):
   - every connection has a quote that is a substring of the stored source text;
   - every source URL has a successful fetch record;
   - no connection or profile has a risk label without a named reviewer;
   - no two targets share a normalised name or handle;
   - no creator–target–URL triple has more than one kind;
   - `reviewed_on` is null unless `reviewed_by` is set.
4. **Ongoing sample.** Each week draw 30 newly accepted connections at random and check them by hand. Track precision over time and stop automatic acceptance for any kind that drops below target.
5. **Targets to agree with the owner.** Suggested: precision at least 95% for promotion and collaboration before any automatic acceptance; 100% human review for founding, affiliation, ownership and risk; false-relationship rate under 2% on "none" posts.

Baseline today: no labelled set exists. The figures in section 3 are the only measurements: for the pipeline layer, 4 of 34 records plausible (about 12% precision, one reader); for the hand-researched layer, 47 of 55 Telegram-sourced records name the target in the cited post. Recall is unknown for every layer. A proper baseline needs step 1.

The two scripts used for these counts are simple enough to keep: compare the snapshot with the manifests by slug to find each record's layer, and fetch each `t.me/s/<channel>/<id>` source and test for the target name and date. Turning them into a management command gives invariant 2 above for Telegram sources at no running cost.

## 7. Recommended order of work

1. **Stop the harm (1–2 days).** Disable automatic risk labels on profiles, targets and connections, and `high_risk_promo` creation (F06). Stop mapping rule-only output (F03). Skip forwarded posts (F11). Hide or remove the 35 pipeline-made connections, and reset the seven profile risk labels and the model-assigned target labels (Click, Uzum, Binance and others) pending review. Remove the fabricated coverage reviews and monitor statuses (F08).
2. **Add status and provenance (F09)** and backfill honestly from the manifests: the 153 manifest records as `human` with their real review date and the false model label removed, the 41 seed records as `seed` awaiting review, pipeline output as `candidate`. Restore the entity types the manifests assigned.
3. **Build the labelled set and the invariant checks (F18, section 6).** Everything after this is measured.
4. **Replace extraction (F01, F02, F04, F05) and add the fetch-and-quote check (F07).**
5. **Per-kind evidence rules (F12) and the review queue (F14).**
6. **Entity resolution and attribution (F10, F11),** then merge existing duplicates through the queue.
7. **Researcher features (F19–F25),** starting with quotes on record pages and export.
8. **Operations (F13, F15, F16)** and the Instagram access decision (F17).

Also update PLAN, DESIGN and TRACKER to describe the automated pipeline, since PLAN §3.4 ("no automatic publication") and §4.3 currently contradict the deployed behaviour.

## 8. Not verified

- The exact model answers behind the "investigated" label on four hand-researched profiles. The write path is identified (F06) but the answers were not stored. `shahzoda-muhammedova` is set to "high_risk" by the seed catalog. `nozim-safari` is "watch" in the seed catalog and "investigated" in the snapshot with no ingested posts left to explain the change.
- The Railway service settings, including what runs the snapshot sync (F15).
- Relation kinds in the hand-researched layer. The source check tested only whether the cited Telegram post names the target. The 98 manifest records citing Instagram, YouTube, PDFs or news sites were not checked.
- The 41 seed records, apart from the six whose sources were fetched.
- The verdicts on the 34 pipeline records are one reader's judgement of the stored text.
- Video token rates and therefore media-review cost (F17).
- Post volume assumptions in section 5.
