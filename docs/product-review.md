# Ortida product review

Reviewed by Codex on 2026-11-05 against the running local application, public sources and the repository. The owner requested a coherent design, richer commercial evidence and periodic updates. The existing map supplied the visual baseline.

## Findings and implementation

| Priority | Finding | Resolution |
| --- | --- | --- |
| P0 | Coverage and methodology linked from real profiles described every example as fictional. | Preview-specific pages now describe the actual collection, source dates, check intervals and remaining coverage gaps. The separate fictional workflow retains its own labels. |
| P0 | A connection had a summary and URL but little evidence context. | Each imported record now includes its research check date, evidence basis and locator. Disclosures and historical offers are recorded when present. Source publication, content review and automatic availability checks have distinct labels. |
| P0 | Public Telegram reply markup repeats quoted material from earlier messages. | Parsing isolates the current message, skips quoted replies, identifies forwarding, and excludes counters from fingerprints. Discovery cannot publish a relationship. |
| P1 | Header, colors, spacing and bordered cards changed between map and profile/index pages. | A common dark workspace header, typography and flat rows now cover the public preview. Shared palettes also apply to existing fictional pages. Mobile content reflows without horizontal page overflow. |
| P1 | The index exposed creators but omitted brands and organizations. | `/index` searches creators and commercial targets. Organizations have dedicated pages, observed counterpart counts and dated records. Universities and schools have an organization classification. Legal operator/registry identities remain unestablished unless separately evidenced. |
| P1 | Repeated observations could overlap as separate graph lines. | Identical endpoints and relationship types form one edge. The inspector lists each occurrence separately. Node size reflects distinct neighbors, so recurring posts do not inflate degree. |
| P1 | Map filters dimmed records while the displayed counts stayed unchanged. | Relationship and source-date filters now change visible graph records, inspector lists and counts together. The evidence ledger uses the same date/type/text/focus semantics. URLs preserve filters, and browser Back restores them. |
| P1 | Search suggestions lacked arrow-key selection. | Arrow keys select a suggestion, Enter opens it, Escape closes it, and combobox state is exposed. Pointer interactions, focus controls and source links remain available. |
| P1 | Local data could become stale without any recorded check. | A persistent local worker checks four configured channels every 24 hours and supported record sources every 72 hours. Checks retain a baseline hash and history, retry failures with backoff, and flag changes. The coverage page shows attempts, next due times and candidates. |
| P1 | Caption keywords miss sponsorships credited in campaigns or shown in a clip. | Local content review adds rules for attributed cues and an optional capped Gemini pass on cleared clips. New map observations use checked public campaign evidence and publisher credits. |

## Collection

The local corpus contains **34 creator profiles, 56 targets, 99 observations and 65 distinct source URLs**. Thirty-one profiles have an imported connection. The first expansion focused on posts from Texnoplov, Axror Alixonov, Xushnudbek and Abdukarim Mirzayev. The second added campaign credits, publisher sponsorships and ads, with leads and map records linked to the source. This is a selected collection with uneven coverage. [Research evidence](ph0/creator-pilot.md#commercial-content-review)

Examples include Texnoplov's explicitly labeled Yandex Lavka advertisement, a Wolt discount code, a declared TAFU collaboration, Xushnudbek's labeled Ucell offer and Abdukarim Mirzayev's Rahimov School enrollment advertisement. Each local record identifies its publication date and exact post. Third-party allegations, inferred payments, personal contact details and unrelated sensitive content were excluded from this batch. [Yandex Lavka post](https://t.me/s/texnoplov/5872), [Wolt post](https://t.me/s/texnoplov/5290), [TAFU announcement](https://t.me/s/texnoplov/5456), [Ucell post](https://t.me/s/xushnudbek/34621), [Rahimov School post](https://t.me/s/abdukarim_mirzayev_tv/6913)

Scheduled collection uses deterministic parsing and bounded HTTPS requests. Local source-note analysis also uses deterministic rules by default. One Gemini call on fictional video verified timestamped visual extraction. The manifests and research captures remain under ignored `artifacts/`. New UI labels have authored Uzbek and Russian translations. Record summaries remain labeled English, with native-language editorial review still pending.

## Remaining priorities

1. **ORT-102** must finish per-field source-support checks in the canonical publication workflow. The real preview and immutable publication system still have separate data models. Institutional research needs attributable, reviewed revisions and reproducible historical queries before this can be treated as a production research system.
2. **ORT-103/108** must carry the local adapter lessons into authorized production intake, retention, jobs and source policies. The current worker operates on explicitly configured local preview URLs. Daily feed checks inspect the latest visible posts and can miss high-volume intervals, older material, images and videos without text. Candidate keywords can produce false positives, so candidates remain separate from graph observations.
3. **ORT-100** still needs hosted CI execution and isolated Railway staging. The loopback preview guards remain active. The local refresh process survives transient database failures while running, but requires the computer to be awake and the launcher to run after a restart.
4. **ORT-106/203/204** still need native-language review, accessible release testing and larger-corpus performance/graph budgets. A 65-node browser review does not establish large-scale performance or participant comprehension. The local records also need the canonical correction and review history before public release.

## Verification

The browser review covered desktop 1440 px and 320/390/768 px layouts in English, Uzbek and Russian. It exercised canvas selection, grouped occurrence navigation, keyboard suggestions, focus/reset, source-date and relationship filters, map/ledger count parity, browser Back, orbit/zoom/fit, and all 70 record-to-source links. Captures and the local harness are under `artifacts/review-nov05/`.

Regression checks cover legacy imports, grouped records, source status and dates, private-network/URL rejection, quoted replies and forwarded posts, changed baselines, soft 404s, redirects, rate limits, stale worker leases, idempotent candidate discovery and database-outage retry. The final suite/image results are recorded in [TRACKER](../TRACKER.md#ort-021).
