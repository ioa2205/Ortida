# Ortida 2.0 — Product, Editorial Redesign & Execution Masterplan

> **Core thesis:** Stop building an internal research tool dressed up like a cyberpunk graph. Turn **Ortida** (*"behind it"*) into **Uzbekistan’s searchable public memory of who promoted what, when, whether they disclosed it, and whether the post is still online.**
>
> **Audience sequence:** Win **everyday Uzbek consumers first** (viral Telegram utility + search traffic), then convert that authority into **journalist & newsroom adoption** (Kun.uz, Gazeta.uz, Spot.uz, Daryo).

---

## 1. Strategic Repositioning: Why People Will Actually Use & Share Ortida

Right now Ortida drops visitors onto a dark network graph where 82% of targets are isolated single-creator leaves, 0 of 153 public records display a quote, summaries are English-only, and two of six dossier buttons return zero results.

To earn organic attention in Uzbekistan, Ortida must answer **four questions ordinary people actually ask before spending money**:

1. **"Before I buy / invest / enroll — who pushed this?"**
   Installment apartments, "halal" investment apps, IT/IELTS bootcamps, and skincare lines rely heavily on coordinated blogger waves. A consumer searches a brand or creator and gets a plain-language **Receipt Page** in Uzbek or Russian — not a hairball graph.
2. **"Did 8 bloggers push this exact same brand in the same week?"**
   One ad post is trivia. **Coordinated campaign waves** (*NRG-BI — 8 creators*, *Elmakon — 6 creators*, *Asialuxe — 3 creators*) and **brand/creator overlaps** are immediately interesting and endlessly shareable in Telegram chats.
3. **"Does this blogger actually own the business they’re promoting, and did they mark it as an ad?"**
   Separating **own/founder businesses** (e.g., Englify, Sariqbola Pizza, ONE23, Pure by Liil, Gōsht Group) from paid/third-party promotions, and showing strictly factual **disclosure counts** (*"9 of 21 documented promotions carried an explicit `#reklama` / ad label"*), gives consumers real clarity without making illegal-ad accusations.
4. **"Did they quietly delete the post after the controversy started?"**
   Your hash-based source monitoring (`source_changed`, `source_check="not_found"`) is a hidden superpower. Surfacing a public **"Changed & Vanished Posts"** feed makes Ortida unforgettable the moment any promoted developer or financial scheme runs into trouble.

### Go Deep on 3 High-Stakes Verticals First
Thinly tracking 41 entertainment vloggers with 2–3 records each feels incomplete. Instead, anchor launch coverage on **3 consumer-money sectors** while keeping top general creators:

| Vertical | Why everyday Uzbek consumers care | Why Kun.uz / Gazeta.uz / Spot.uz care |
| --- | --- | --- |
| **1. Ko‘chmas mulk (Real Estate & Developers)** | High-ticket installment housing deals promoted heavily by bloggers | Buyer disputes, developer waves, deleted promo trails |
| **2. Moliya, Bank & Investitsiya (Fintech & Apps)** | Banks, wallets,BNPL, investment apps, promo offers | Market-share ad pushes (Uzum vs Yandex vs Click vs Payme vs TBC) |
| **3. Ta’lim & Kurslar (EdTech, IT & IELTS)** | Expensive bootcamps & English schools marketed via influencer founders/instructors | Founder self-promotion vs paid endorsements, course-center webs |

---

## 2. Anti-AI Visual & Editorial Design System ("Tashkent Archival Gazette")

To make Ortida look unmistakably crafted by human designers and editors—never like a generated AI SaaS template—adopt an **editorial newspaper & archival ledger** language inspired by classic print gazettes, Swiss index tables, and serious civic registries.

### Strictly Banned "AI Slop" Checklist
Every agent working on this repo must obey these hard bans:
- **No neon cyberpunk dark mode** (`#020306` void black, `#e2ff00` neon lime, `#00f0ff` cyan, `#ff2a2a` laser red).
- **No purple/indigo/blue gradients**, glowing orbs, animated pulse dots, or `backdrop-filter: blur(...)` glassmorphism cards.
- **No fake spy/terminal cosplay**: remove `FILES // 01`, `CRE-0001`, `SCANDAL & WATCHLIST`, all-caps monospace shouty chrome.
- **No rounded-2xl SaaS bento cards** with generic Lucide icon badges in pastel circles or heavy drop shadows.
- **No AI copywriting clichés**: never use *"Unlock"*, *"Empower"*, *"Seamless"*, *"Dive deep"*, *"Comprehensive"*, *"Cutting-edge"*, *"AI-powered"*, *"Transparent ecosystem"*, or *"Actionable insights"*. Write short, dry, concrete journalism.

### The Visual Identity Tokens

| Token | Value | Role |
| --- | --- | --- |
| `--paper` | `#F6F3EC` | Primary page background — warm archival newsprint, easy to read on bright phone screens in Tashkent |
| `--surface` | `#FFFDF9` | Card/table/dossier sheet background |
| `--surface-tint` | `#ECE7DC` | Subtle band shading, table headers, quote well |
| `--ink` | `#161614` | Primary typography & strong borders |
| `--ink-muted` | `#5C584F` | Metadata, dates, footnotes, secondary labels |
| `--rule` | `#D7D0C2` | Crisp `1px` ledger dividers (prefer `1px` rules over shadows or boxes) |
| `--cobalt` | `#1B436E` | Editorial accent: links, active tabs, focal map nodes (deep archival blue) |
| `--vermilion` | `#B53D24` | Rubber-stamp alert: vanished/changed source, missing disclosure notice, disputed item |
| `--botanical` | `#1F5E3B` | Positive verification: explicit `#reklama` disclosure, live quote confirmed in source |
| `--ochre` | `#8F6214` | Founder/ownership credit & historical promo offers |

### Typography & Geometry
- **Headlines & Pull-Quotes:** `IBM Plex Serif` (self-hosted `.woff2` — full support for **Uzbek Cyrillic, Russian, and Uzbek Latin `o‘`/`g‘`**, zero Inter/Space Grotesk cliché).
- **UI & Body Copy:** `IBM Plex Sans` (clean, legible at 14–16px on mid-range Android phones).
- **Ledger Metadata (Dates, Promo Codes, URLs, Counts):** `IBM Plex Mono` with `font-variant-numeric: tabular-nums`.
- **Corners & Elevation:** `border-radius: 2px` max (sharp ledger sheets), `box-shadow: none`, hierarchy built with **typographic scale, whitespace, `2px solid #161614` top masthead rules, and `1px solid #D7D0C2` row separators**.
- **Rubber-Stamp Badges:** Thin `1px solid` bordered uppercase micro-stamps (`REKLAMA BELGISI BOR`, `MANBA O‘CHIRILGAN`, `ASOSCHI`) — restrained, factual, unmistakable.

### Voice & Copy (Uzbek First, Then Russian & English)
Write directly in plain Uzbek first so the site doesn't read like awkward translated English:

| Placement | Uzbek (`uz`, default) | Russian (`ru`) | English (`en`) |
| --- | --- | --- | --- |
| Homepage headline | **Reklama ortida kim turibdi?** | **Кто стоит за рекламой?** | **Who is behind the ad?** |
| Homepage subhead | O‘zbekistondagi blogerlar, brendlar, promokodlar va ochiq manbalar arxivi. | Открытый архив рекламных постов, промокодов и связей блогеров в Узбекистане. | Public archive of creator promotions, promo codes, and business ties in Uzbekistan. |
| Search placeholder | Bloger, brend, kurs yoki promokod qidiring… | Ищите блогера, бренд, курс или промокод… | Search a creator, brand, course, or promo code… |
| Source button | Asl postni ochish ↗ | Открыть источник ↗ | Open original post ↗ |
| Footer line | Har bir yozuv — ochiq manbaga tayangan fakt. Xulosa o‘zingizdan. | Каждая запись опирается на открытый источник. Выводы за вами. | Every entry links to its primary source. Read the evidence before judging. |

---

## 3. Target Information Architecture & User Experience

```mermaid
flowchart TD
    Home["/uz/ — Search-First Lookup & Briefing"]
    Home --> Search["Instant Search (UZ Latin/Cyrillic, RU, @handles, Promo Codes)"]
    Home --> Waves["Campaign Waves (Brands pushed by 3+ creators)"]
    Home --> Vanished["/uz/changes — Changed & Vanished Posts"]
    Home --> Verticals["Sector Pages (Real Estate · Fintech · EdTech)"]

    Search --> Creator["/uz/creators/{slug} — Creator Dossier"]
    Search --> Brand["/uz/brands/{slug} — Brand & Campaign Dossier"]
    Search --> Offer["/uz/offers — Promo Code & Offer Index"]

    Creator --> Record["/uz/records/{slug} — Evidence Receipt + Verbatim Quote"]
    Brand --> Record
    Brand --> Compare["/uz/compare — Side-by-Side Comparison"]
    Creator --> Compare
    Creator --> Map["/uz/map — Interactive Network Map (Companion Tool)"]
    Brand --> Map

    Record --> Reply["Report Error / Official Creator or Brand Reply"]
    Home --> Tip["/uz/submit — Submit a Public Post Link"]
    Tip --> Queue["/uz/admin/review — Unified Staff Review Queue"]
    Reply --> Queue
```

### The 7 Core Public Pages

1. **Homepage (`/{locale}/`) — Lookup & Live Briefing**
   - Bold editorial masthead + single high-contrast search bar (live autocomplete across creators, brands, aliases, and promo codes).
   - **Row 1 — Active Campaign Waves:** Top brands promoted by multiple creators, showing creator avatars/initials, count, date window, and disclosure ratio (`e.g. 2/8 disclosed`).
   - **Row 2 — Sector Directory:** Direct entry into Real Estate, Fintech, EdTech, Retail, Auto/Travel.
   - **Row 3 — Recent Verified Receipts & Vanished Posts Split:** Left column = latest verified observations with verbatim quotes; Right column = posts that changed or disappeared since capture.
   - Compact strip at bottom linking to the **Interactive Map**, **Compare Tool**, **Promo Code Index**, and **Submit a Post**.

2. **Creator Dossier (`/{locale}/creators/{slug}`)**
   - **Fact Strip (4 numbers, zero ratings):** Documented ads/campaigns · Explicit ad labels recorded · Own businesses / founder ties · Unavailable/changed posts.
   - **Own Ventures Block:** Clearly highlights `founding` / `affiliated_with` ties at the top so consumers know what the creator *owns* before reading what they promoted.
   - **Honest Coverage Bar:** Exact platforms & date windows reviewed (*"Telegram checked through 2026-11; Instagram Stories not monitored"*).
   - **Embedded 1-Hop Ego-Map (collapsible)** + **Receipt Ledger** (filterable by relationship kind, year, disclosure status) where every row shows date, brand, **original quote**, localized summary, promo code pill, and source status stamp.

3. **Brand / Organization Dossier (`/{locale}/brands/{slug}`)** *(301 redirect from legacy `/organizations/{slug}`)*
   - **Campaign Timeline:** Monthly bar/strip showing when creator pushes clustered.
   - **Creator Table:** Every creator who promoted/partnered with this brand, date, disclosure stamp, offer/promo code, quote, and live source link.
   - **Corporate / Ecosystem Links:** Parent company, sub-brands, and courses (`parent_target` + reviewed `TargetConnection` rows, e.g. *Uzum → Uzum Bank / Market / Tezkor*; *PDP Academy → Frontend Course → Instructors*).
   - **"Also Promoted By These Creators" (2-hop overlap):** Automatic SQL query showing the top 5 other brands sharing creators with this one + one-click **"Compare →"** button.

4. **Record Receipt Page (`/{locale}/records/{slug}`)** *(301 redirect from `/connections/{slug}`)*
   - Designed to be **screenshotted and forwarded on Telegram**.
   - Shows: Subject → Relationship → Target, **verbatim quote in original script**, localized summary (`uz`/`ru`/`en`), exact publication date, locator, disclosure status, offer/promo code, live source-check stamp (`Quote confirmed in source on YYYY-MM-DD` or `Source unavailable since YYYY-MM-DD`), **"Copy citation"** button (for journalists), **"Open original post ↗"** CTA, and **"Report an error / Add official response"** expandable form.
   - Displays any approved **Official Response** from the creator or brand cleanly beneath the record.

5. **Side-by-Side Comparison (`/{locale}/compare?a=...&b=...`)**
   - Compare any two Creators or any two Brands.
   - Displays shared counterparts, unique counterparts, disclosure ratio, active years, and sector breakdown. Shareable permalink.

6. **Promo Codes & Offers Index (`/{locale}/offers`)**
   - Searchable table of every documented promo code, discount, or referral offer tied to its creator, brand, date, and source link. Built for organic search traffic (`"Wolt promokod"`, `"Uzum promokod"`, etc.) that funnels everyday shoppers straight into Ortida.

7. **Interactive Network Map (`/{locale}/map`) — Redesigned as an Archival Cartography View**
   - Same solid Cytoscape mechanics you already built (zoom lerp, neighborhood focus, URL state sync), restyled onto **warm archival paper (`#F6F3EC`)** with crisp ink nodes, muted domain colors (cobalt creators, ochre brands, botanical courses, vermilion unavailable/flagged), zero neon glow, **zero disconnected degree-0 nodes**, and **dynamic filter pills** (never showing empty 0-count dossiers).

### Distribution Engine: Telegram & Newsroom Sharing
- **Dynamic Open Graph PNG Cards (`/og/{kind}/{slug}.png`)** built with **`Pillow`** (already in `pyproject.toml`, zero headless-browser cost!), cached with ETags/filesystem cache:
  - Warm paper card (`1200×630`), bold `IBM Plex Serif` headline (`Texnoplov → Wolt`), quote excerpt, date, disclosure stamp, and `ortida.uz` footer.
  - Every link pasted into Telegram channels/groups renders an instant, unmistakable visual receipt.
- **Public Read API (`/api/v1/`)** serving the **real public records** (creators, brands, records, offers, changed posts) + filtered CSV/JSON export on `/records`.

---

## 4. Surgical Demolition & Architecture Consolidation

Before adding features, **cut the split-brain codebase in half.** You currently maintain two parallel apps and three ingestion pipelines.

### Target Unified Architecture

```mermaid
flowchart LR
    subgraph Sources ["Lawful High-Yield Sources"]
        TG["Telegram Creator & Brand Channels"]
        YT["YouTube Atom RSS Feeds"]
        Press["TAF / Marketing.uz / Spot.uz / Press"]
        Tips["Public 'Submit a Link' Form"]
    end

    subgraph Engine ["Single Unified Pipeline"]
        Ingest["PostIngest (1 table)"]
        Extract["Gemini 3.5 Flash-Lite: Extract + Quote + UZ/RU/EN Draft"]
        Verify["Gemini 3.8 Flash: Independent Quote Verification"]
        FetchCheck["Bounded HTTP Source & Hash Check"]
    end

    subgraph Review ["Single Staff Workspace (/admin/review)"]
        Queue["Keyboard Bulk Review + Target Merge + Reply Moderation"]
    end

    subgraph Public ["Single Public App (PostgreSQL)"]
        DB["Profile · Organization · Connection · PublicReply · SourceCheck"]
        Web["Search Home · Dossiers · Compare · Offers · Map · OG PNGs · /api/v1/"]
    end

    TG --> Ingest
    YT --> Ingest
    Press --> Ingest
    Tips --> Queue
    Ingest --> Extract --> Verify --> Queue
    FetchCheck --> DB
    Queue --> DB --> Web
```

### Exact Demolition Manifest (Phase 0)

| Action | Exact Files / Components | Why |
| --- | --- | --- |
| **DELETE** | `ortida/core/demo.py`, `ortida/core/services.py`, `ortida/core/query.py`, `ortida/core/graph.py`, `ortida/core/presentation.py`, `ortida/core/merges.py`, `ortida/core/staff.py`, `ortida/core/evidence.py`, `ortida/core/evidence_checks.py`, `ortida/core/evidence_intake.py`, `ortida/domain/taxonomy.py`, `ortida/domain/temporal.py` | Entire parallel fictional/synthetic canonical app never shown to public users |
| **DELETE** | `ortida/core/management/commands/seed_demo.py`, `ortida/core/management/commands/evidence_intake.py` | Fictional demo seeder + unused ClamAV quarantine command |
| **DELETE** | `templates/explore.html`, `templates/profile.html`, `templates/record.html`, `templates/source.html`, `templates/coverage.html`, `templates/methodology.html`, `templates/correction.html`, `templates/receipt.html`, `templates/restricted.html`, `templates/staff_drafts.html`, `templates/staff_login.html`, `templates/creators.html`, `templates/components/record_card.html`, `templates/components/record_evidence.html`, `templates/components/spotlight.html` | Dead templates for the retired synthetic explorer & duplicate `/creators` list |
| **DELETE** | `tests/test_assertion_integrity.py`, `tests/test_editorial.py`, `tests/test_evidence_intake.py`, `tests/test_exploration.py`, `tests/test_identity.py`, `tests/test_identity_merges.py`, `tests/test_staff.py`, `tests/test_temporal.py`, `tests/test_verify_ph0.py`, `tools/verify_ph0.py`, `tools/prepare_creator_pilot.py` | Tests/tools bound exclusively to the synthetic PH0/canonical stack |
| **DELETE / RETIRE** | `ortida/core/preview_refresh.py`, `ortida/core/preview_triage.py` (keep only `clean_text`, `canonical_post_url`, `AMBIGUOUS_NAMES` moved into `scrapers.py`), `ortida/core/preview_gemini.py`, `templates/creator_content_leads.html`, `tools/start_preview_refresh.ps1`, `manage.py analyze_creator_posts`, `manage.py refresh_creator_sources` | Eliminates the 2nd & 3rd competing ingestion queues (`CreatorPreviewCandidate`, `CreatorPreviewLead`, `CreatorPreviewInference`) — consolidate source-hash checking into `check_connection_sources` + `run_social_pipeline` |
| **GUT & KEEP** | `ortida/core/identity.py` → keep `search_key()` (Uzbek Latin/Cyrillic normalizer); remove synthetic `Entity` queries | `search_key()` is clean and essential for Uzbek search |
| **GUT & CLEAN** | `ortida/core/models.py` → drop `SyntheticModel`, `Entity`, `Alias`, `RegistryIdentifier`, `SocialAccount`, `AccountAttribution`, `SourcePolicy`, `SourceItem`, `EvidenceAsset`, `IdentityMerge`, `Assertion`, `AssertionRevision`, `Citation`, `ReviewDecision`, `PublicationClock`, `DatasetPublication`, `AuditEvent`, `OutboxEvent`, `CoverageWindow`, `CorrectionCase`, `CreatorPreviewCandidate`, `CreatorPreviewLead`, `CreatorPreviewInference` | Cuts [models.py](file:///d:/Salom2205/Projects/Ortida/ortida/core/models.py) from 941 lines to ~350 clean lines |
| **GUT & CLEAN** | `ortida/core/pipeline.py` → delete the 500+ lines of hardcoded `seed_expanded_network` tuples & `_DUPLICATE_TARGET_MERGES`; move alias/merge resolution to database tables | Stops maintaining production data inside Python code |
| **CLEAN DEPS** | `pyproject.toml` → remove `pikepdf` (unused once evidence quarantine is removed); keep `pillow` (for OG image generation!) and `django-otp` (wire TOTP onto the single real `/admin-dashboard/sign-in`!) | Leaner Docker image + stronger security on the real review queue |
| **REMOVE FLAGS** | `ORTIDA_MODE=synthetic`, `ORTIDA_CREATOR_PREVIEW`, `ORTIDA_HOSTED_CREATOR_PREVIEW` guards in `settings.py` & `i18n.py` | There is now ONE real application, not a gated preview inside a synthetic shell |

> [!IMPORTANT]
> **Preserve production data during consolidation!** Keep the existing `CreatorPreviewProfile`, `CreatorPreviewTarget`, `CreatorPreviewConnection`, `TargetConnection`, `CreatorPreviewMonitor`, `CreatorPreviewSourceReview`, `SocialPostIngest`, `AIUsageLog`, `PipelineRunLog`, and `AnalyticsEvent` tables in place (extend them with additive migrations rather than dropping and recreating them), so all **153 reviewed connections, 121 queued candidates, and reviewer decisions survive seamlessly.**

---

## 5. Schema Additions (Clean Additive Migrations)

Extend the surviving models cleanly rather than over-engineering:

1. **Multilingual & Consumer Metadata on `CreatorPreviewConnection` & `TargetConnection`:**
   - `summary_uz`, `summary_ru`, `summary_en` (`TextField`, blank=True; fall back gracefully to `summary` until backfilled).
   - `promo_code` (`CharField(max_length=64, blank=True, db_index=True)`) extracted separately from `offer` for the `/offers` index & search.
   - `source_baseline_hash`, `source_latest_hash`, `source_changed_at` (or join cleanly via `source_check` + `source_status_changed_at`) to power the **Changed & Vanished Posts** feed directly.
   - Add `"tip"` to `provenance` choices for crowdsourced public submissions.
2. **Sectors & Alias Redirects on `CreatorPreviewTarget`:**
   - `sector` (`CharField`, choices: `real_estate`, `fintech`, `edtech`, `retail`, `telecom`, `auto_travel`, `food`, `beauty`, `media`, `other`).
   - `merged_into` (`ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)`) so merging `uzum-market` / `taps-blog` into a canonical target automatically **301-redirects** old URLs and moves all aliases + connections atomically!
3. **New Public Engagement Models (2 tiny tables):**
   - `PublicSubmission`: `source_url`, `note`, `creator_hint`, `brand_hint`, `submitter_session_hash`, `status` (`pending` / `converted` / `dismissed`), `created_at` → appears in `/admin-dashboard/review` as a tab.
   - `RecordResponse`: `connection` (or `target_connection`), `kind` (`correction` / `official_reply`), `author_name`, `author_role`, `body`, `evidence_url`, `status` (`pending` / `published` / `rejected`), `reviewed_by`, `published_at`.

---

## 6. Six-Phase Implementation Roadmap

Each phase is self-contained, leaves the test suite green, and can be handed directly to **Claude Code**, **Antigravity**, or **Codex**.

### Phase 0 — Surgical Demolition & Single-App Consolidation (1–2 days)
- **Goal:** Delete the dead synthetic explorer, redundant ingestion queues, fake monitors (`UCsubyektivdemo`, swapped TG/YT monitors), and hardcoded `seed_expanded_network` Python catalog. Remove `ORTIDA_MODE=synthetic` / `HOSTED_CREATOR_PREVIEW` dual-mode branching so Ortida runs as one clean Django app.
- **Keep:** All surviving real tables, `audit_preview` invariants `A1`–`A9`, `check_connection_sources`, `review_queue.py`, `admin_dashboard.py`, `analytics.py`, and `sync_deployed_preview` (as an optional backup/export tool, no longer mandatory for publishing).
- **Security upgrade:** Require Django staff/editor login (+ optional TOTP) on `/admin-dashboard` in production.
- **Done when:** `uv run pytest` passes with zero synthetic-app dead code, `manage.py check` & `ruff` pass, Docker builds cleanly, and `/healthz` checks the real DB directly.

### Phase 1 — Schema Upgrades, Data Hygiene & Trilingual Backfill (2–3 days)
- **Goal:** Upgrade the real dataset from "thin English preview" to **verified, quoted, trilingual public records**.
- **Tasks:**
  1. Add `summary_uz`, `summary_ru`, `summary_en`, `promo_code`, `source_status_changed_at` to connections; `sector` and `merged_into` to targets; create `PublicSubmission` and `RecordResponse`.
  2. Add a **Target Merge action** inside `/admin-dashboard/review` (re-points connections, copies aliases, sets `merged_into` for 301 redirects) and merge the existing `uzum*` (6 slugs) and `taps*` (4 slugs) duplicates.
  3. Build `manage.py backfill_quotes_and_translations`:
     - Fetches public Telegram/web URLs via `source_check` to populate `evidence_quote` on existing public records where possible.
     - Calls **Gemini 3.5 Flash-Lite** (budget-capped) to draft crisp, neutral `summary_uz` and `summary_ru` from the existing verified English summary + quote, plus classify `sector` and extract `promo_code`.
  4. Triage the **121 existing candidates** (76 creator + 45 org→org) in `/admin-dashboard/review` so legitimate EdTech, Fintech, and `org → org` relationships go live.
- **Done when:** `audit_preview` exits `0`, ≥95% of public records have `summary_uz` + `summary_ru` + `summary_en`, all public targets have a `sector`, duplicate `uzum*`/`taps*` targets are merged, and valid `TargetConnection` rows are public.

### Phase 2 — Anti-AI Editorial Redesign & Consumer-First Homepage (3–4 days)
- **Goal:** Replace the entire CSS/template layer with the **"Tashkent Archival Gazette"** design system and launch the Search-First Homepage.
- **Tasks:**
  1. Self-host `IBM Plex Serif`, `IBM Plex Sans`, and `IBM Plex Mono` WOFF2 subsets (Latin + Cyrillic) in `static/fonts/`.
  2. Delete `frontend/styles.css`, `frontend/workspace.css`, and the neon rules in `frontend/creator-map.css`. Write one clean, modular token-driven stylesheet (`frontend/tokens.css`, `frontend/editorial.css`, `frontend/map.css`, `frontend/admin.css`).
  3. Build the new **Homepage (`/{locale}/`)**:
     - Instant multilingual search with live dropdown (creators, brands, aliases, promo codes).
     - **Campaign Waves** shelf (auto-queried targets with ≥3 distinct creators, showing disclosure ratio).
     - **Sector Quick-Browse** (`Real Estate`, `Fintech`, `EdTech`, `Retail`, `Auto & Travel`).
     - **Recent Receipts** + **Changed & Vanished Posts** (`/{locale}/changes`) split.
  4. Redesign `/map` onto warm archival paper (`#F6F3EC`): remove `FILES //` hardcoded buttons, remove `CRE-0001` codes, hide degree-0 nodes, dynamically render only populated filter pills, localize 100% of labels.
  5. Audit every page at `390px` mobile and `1440px` desktop in `uz`, `ru`, and `en`.
- **Done when:** Zero hardcoded English strings in `uz`/`ru` views, zero 0-result filter buttons, WCAG AA contrast across all paper/ink combinations, Lighthouse mobile LCP ≤ 2.0s.

### Phase 3 — Consumer Dossiers, Compare Tool & Promo Code Index (3–4 days)
- **Goal:** Make every Creator, Brand, and Record page genuinely informative and worth bookmarking.
- **Tasks:**
  1. **Creator Dossier (`/{locale}/creators/{slug}`):** 4-fact header strip (ads, explicit disclosure ratio, own/founder ties, unavailable posts), dedicated "Own businesses / Founder ties" callout, honest coverage window bar, collapsible 1-hop ego-map, quote-forward receipt list.
  2. **Brand Dossier (`/{locale}/brands/{slug}`)** (+ 301 redirect from `/organizations/{slug}`): Monthly campaign timeline strip, creator table with disclosure stamps & promo codes, corporate/ecosystem links (`parent_target` + `TargetConnection`), **"Creators who promoted this also promoted..."** 2-hop overlap module.
  3. **Compare Tool (`/{locale}/compare`):** Side-by-side comparison for any 2 creators or 2 brands with Venn overlap list and disclosure comparison.
  4. **Promo Code & Offer Index (`/{locale}/offers`):** Searchable archive of documented promo codes and historical offers linking back to their receipts.
- **Done when:** All 4 views are backed by indexed SQL queries (<150ms), full test coverage, and zero N+1 queries.

### Phase 4 — Telegram Distribution Engine, Community Loop & Newsroom API (2–3 days)
- **Goal:** Make Ortida spread organically on Telegram and give journalists & subjects everything they need.
- **Tasks:**
  1. **Dynamic Open Graph PNG Cards** using `Pillow` (`ortida/core/og_cards.py`):
     - `/og/record/{slug}.png`, `/og/creator/{slug}.png`, `/og/brand/{slug}.png`
     - Archival paper layout with bundled `IBM Plex Serif` / `IBM Plex Sans` `.ttf` fonts, cached by content hash, wired into `<meta property="og:image">` / `og:title` / `og:description` / `twitter:card` in `base.html`.
  2. **Journalist Citation Helper:** One-click "Copy citation" button on `/records/{slug}` (formatted in active locale with source URL, access date, and Ortida permalink).
  3. **Public Read API (`/api/v1/`):** Expose real public `creators`, `brands`, `records`, `offers`, and `changes` endpoints + JSON & CSV download on `/records`.
  4. **Public Community Loop:**
     - `/{locale}/submit` — rate-limited "Submit a public post link" form feeding `PublicSubmission` inside `/admin-dashboard/review`.
     - Per-record **"Report an error / Add official response"** form on `/records/{slug}` feeding `RecordResponse` inside `/admin-dashboard/review`; published responses render transparently on the record page.
- **Done when:** Pasting any Ortida URL into a Telegram/OG debugger renders a sharp, localized 1200×630 receipt card; submissions and replies round-trip cleanly through staff review without ever auto-publishing.

### Phase 5 — High-Yield Ingestion Engine & 3-Vertical Data Launch (Ongoing / 3–4 days setup)
- **Goal:** Replace broken Instagram scraping with reliable, lawful automated intake so Ortida stays alive every week.
- **Tasks:**
  1. **Fix YouTube Monitoring:** Resolve real `channel_id`s for all Uzbek YouTube creators and switch monitors to `https://www.youtube.com/feeds/videos.xml?channel_id=...` (already supported by `parse_youtube_source`!).
  2. **Expand Telegram Creator + Brand Monitors:** Add 25–40 high-reach Uzbek Telegram channels across **Real Estate developers, Fintech/Banks, EdTech schools, and top tech/finance/news creators**. Brand channels openly announce influencer collaborations.
  3. **Update AI Extraction Prompt (`ai_router.py`):** Extract verbatim quote + relation kind + `promo_code` + `disclosure` + draft `summary_uz`/`summary_ru`/`summary_en` in a single Flash-Lite pass, verified by Flash 3.8 before entering the review queue.
  4. **Scheduled Vanished-Post Watch:** Run `check_connection_sources` daily via Railway cron; whenever a previously live `quote_found`/`target_named` source flips to `not_found` or its text hash changes, stamp `source_status_changed_at` so it surfaces on `/{locale}/changes`.
  5. **Retire Git-Snapshot Publishing:** Run Railway directly on PostgreSQL + cron workers; keep `sync_deployed_preview --export` strictly as an offline backup command.

---

## 7. Which Tool & Which Model to Use for Each Phase

Use each tool and model where it is strongest, and **never let the same model that wrote a major phase be its only reviewer.**

| Phase | Primary Tool & Model | Why This Model Wins Here | Secondary Reviewer / Verifier |
| --- | --- | --- | --- |
| **Phase 0: Demolition & Consolidation** | **Claude Code** w/ **Claude Opus 5.5** *(or Codex w/ **GPT-6 Astra**)* | Best at careful multi-file deletions, surgical Django migration hygiene, untangling import graphs, and keeping tests green without breaking live tables | **Claude Fable 5.2** (diff & migration safety audit before merging) |
| **Phase 1: Schema, Merge Tool & Backfill** | **Claude Code** w/ **Claude Opus 5.5** *(or Codex w/ **GPT-6.1 Sol**)* | Clean Django ORM queries, atomic target-merge logic, idempotent management commands, invariant tests | **GPT-6.1 Sol** (edge-case & constraint review) |
| **Phase 2: Anti-AI Editorial Redesign & Map** | **Antigravity** w/ **Gemini 4 Neon (XHigh)** | Strongest taste for bespoke non-AI editorial typography, CSS layout craft, and Cytoscape styling — **plus Antigravity’s built-in browser subagent can visually inspect every desktop & 390px mobile screen in UZ/RU/EN** | **Claude Sonnet 5.5** (HTML semantics, WCAG accessibility & i18n sweep) |
| **Phase 3: Dossiers, Compare & Offers** | **Antigravity** w/ **Gemini 4 Neon (XHigh)** for UI + **Claude Sonnet 5.5** for SQL/views | Fast division of labor: crisp editorial UI layouts paired with clean N+1-free Django queries & tests | **GPT-6.1 Sol** (query performance & URL redirect review) |
| **Phase 4: Pillow OG Cards, API & Forms** | **Claude Code** w/ **Claude Sonnet 5.5** *(or Codex w/ **GPT-6.1 Sol**)* | Fast, reliable TDD execution for Pillow image rendering, DRF endpoints, CSRF/rate-limited public forms | **Antigravity browser check** (actually open rendered `/og/*.png` cards and inspect typography/wrapping!) |
| **Phase 5: Ingestion & Prompt Tuning** | **Claude Code** w/ **Claude Opus 5.5** *(or Codex w/ **GPT-6 Astra**)* | Strongest at adversarial scraper/parser edge cases, SSRF/host allowlists, and golden-set prompt evaluation | Run your own `tests/test_extraction_golden.py` + `audit_preview` |

### Runtime Models Inside Ortida’s Own Production Pipeline
Keep your two-stage architecture — it is cheap, fast, and auditable:
- **Stage 1 (Extraction + Promo Code + UZ/RU/EN Draft Summary):** `gemini-3.5-flash-lite` (~$0.30 / $2.50 per 1M tokens)
- **Stage 2 (Independent Quote Verification — Candidates Only):** `gemini-3.8-flash` (~$0.75 / $3.75 per 1M tokens)
- **Estimated monthly cost** for ~100 monitored Telegram/YouTube feeds: **under \$15–20/month**.

---

## 8. One Small File to Create First (`CLAUDE.md` / Agent Contract)

Before kicking off Phase 0 in Claude Code, Codex, or Antigravity, drop a short **`CLAUDE.md`** (and mirror for Codex/Antigravity) at the repo root containing:
1. **The Visual Constitution** (exact warm-paper hex tokens, `IBM Plex` font stack, 2px max radius, zero shadows/gradients/neon, banned AI words).
2. **The Evidentiary Rules** (never auto-publish; never auto-assign risk labels; every public model record requires a verbatim quote; unknown payment stays unknown; preserve `audit_preview` invariants `A1`–`A9`).
3. **The Verification Gate** (`.\tools\check.ps1` + `manage.py audit_preview` + visual check in UZ/RU/EN at 390px and 1440px before any phase is marked done).

That single contract prevents coding agents from drifting back into generic AI templates or breaking your editorial standards across sessions.

---

## Key Decisions Needed Before Starting

1. **Name & domain tone:** Keep **Ortida** with warm editorial light-paper styling (`#F6F3EC` + Bukhara cobalt `#1B436E` + vermilion stamps), or do you prefer a calm warm-charcoal dark editorial palette?
2. **First vertical push:** Which of the 3 launch verticals (**Real Estate**, **Fintech/Banks**, **EdTech/Courses**) do you want populated deeply first right after Phase 1?
3. **How do you want to kick off?** I can either save this plan + an agent contract (`CLAUDE.md`) directly into the repo so Claude Code / Codex can execute it right away, or start implementing **Phase 0 (Demolition & Consolidation)** here right now.
