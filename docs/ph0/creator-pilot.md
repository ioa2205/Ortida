# Creator pilot preparation

Reviewed on 2026-11-05 for [ORT-018](../../TRACKER.md#ort-018).

## Public discovery

The private research queue contains 22 distinct Instagram handle references from the 2025 TEHNIKUM Bloggers Awards results. The sampling rule takes the listed creator handles after excluding the mini-blogger category. The report is labeled partner material. This is a convenience sample from one event. Its entries still need current account attribution, adult eligibility, source-use review and evidence for any commercial claim. Sponsor and award listings do not establish a payment or promotion by a creator. [Published results](https://uznews.uz/ru/news/105536), [Organizer event page](https://award.tehnikum.school/)

The source references and generated review queue are local files under `artifacts/creator-pilot/`. The Git and Docker build inputs exclude that directory. Each observation preserves the dated source URL, listed account and source category. The queue contains zero profiles cleared for the public release and zero commercial assertions. The public relationship pilot uses [the access spike protocol](source-access.md#authorized-access-spike-protocol-not-executed) and the applicable editorial checks.

## Repeat the preparation

Add dated evidence references to a local JSON object with `schema_version: 1` and a `sources` list. Each source has `platform`, `url`, `published_on`, `observed_on`, and an `accounts` list of `handle` and `category` pairs. The script groups matching platform handles and retains the individual observations. A reviewer still checks whether the same handle refers to the same person at the relevant date.

```powershell
uv run --frozen python tools/prepare_creator_pilot.py `
  artifacts/creator-pilot/public-source-references.json `
  artifacts/creator-pilot/review-queue.json
```

The default minimum is 20 distinct account leads. The command works offline and writes a review queue. Automated provider collection requires a scoped source policy and actual permission for the intended action. The separate synthetic rehearsal runs through the editorial services with `python manage.py seed_demo --creator-cohort` and creates 20 fictional creator profiles and 26 fixture records.

## Local profile preview

Under [ORT-019](../../TRACKER.md#ort-019), the owner authorized a local preview with public creator profiles on 2026-11-05. The directory contains 26 distinct accounts across Instagram (18), YouTube (6) and Telegram (2). Selection used public channels, recognition in the TEHNIKUM 2025 results, and Uzbek audience and creator lists. The mix favors recognizable creators and multiple platforms. Each source supports the displayed account reference, with a date of review. The award and audience lists describe the accounts at the time of their observations. Directory cards are alphabetical. [Award results](https://uznews.uz/ru/news/105536), [Hafi audience list](https://hafi.pro/top/most-followed-instagram/uzbekistan), [Influence Lab selection](https://influencelab.uz/blog-post.html?id=23&lang=en), [Sample creator channel](https://www.youtube.com/@Ziyokhonov)

The import uses `schema_version: 1` and a `profiles` array. Each row supplies `slug`, `display_name`, `platform`, `handle` without `@`, `source_title`, `source_url` (HTTPS) and `checked_on` (calendar date). The importer checks the shape, rejects duplicate accounts and applies the entire batch in one transaction. The manifest, database rows and preview routes are local. Collection used public page reads. The manifest stores only public display identifiers and links. Sponsor lists, view counts, contact details, media and relationship claims are outside the directory's scope. See [local setup](../../README.md#local-creator-preview).

## Local map records

[ORT-020](../../TRACKER.md#ort-020) adds 34 source-linked records involving 19 of the 26 creators and 16 brands, agencies, events or shows. The 12 source URLs include creator posts, creator and brand disclosures, episode credits and event results. Promotion, a named campaign role, a collaboration listing, an episode credit, an award listing and an advertising contact each have their own label. The summaries scope the connection to the cited event, offer, description or listing. Compensation is shown as unestablished on the commercial records. The graph retains all 26 profiles, with unlinked profiles visible as individual points.

The campaign and collaboration sources include the TBC Bank rules on page 1 (§1.4 and §1.6.1), Elmakon’s 2023 influencer slide on page 12 and the partner section of Abdukarim Mirzayev’s website. The dated creator posts include the Uzum Tezkor and Frame offers. The award edges connect listed creators to the event. [TBC Bank rules](https://minio.tbcbank.uz/web-tbcbank-uz-strapi-admin-cms/uploads/TBC%20Bank%20x%20Texnoplov%20konkurs%20UZ.pdf#page=1), [Elmakon presentation](https://marketing.uz/brend-goda-2022/uz/uploads/works/pdf/fd7388db85504cb622cf97fdb2414220.pdf#page=12), [Abdukarim Mirzayev’s partners](https://abdukarimmirzayev.uz/#partners), [Axror Alixonov’s post](https://t.me/s/axror_alixonov/886), [Texnoplov’s post](https://t.me/s/texnoplov/5718), [TEHNIKUM results](https://uznews.uz/ru/news/105536)

The optional `--connections` manifest uses `schema_version: 1` and arrays for `targets` and `connections`. A target has `slug`, `display_name` and `kind`. A connection has `slug`, `creator_id`, `target_id`, `kind`, `summary`, `source_title`, `source_url` and `source_date`. Use `null` for an unknown source publication date. The import validates the endpoint types and source links, then saves profiles, targets and connections atomically. The preview manifests are under ignored `artifacts/creator-preview/`. [Local preview setup](../../README.md#local-creator-preview)

A `founding` record additionally requires `evidence_basis`, `reviewed_on` and `source_locator`. Record the exact founder credit and retain the original source URL. Reuse the stored slug to correct a record. The importer rejects duplicates with a second slug when the creator, target, kind and normalized source are already present.

## Product-review expansion

ORT-021 expands the local corpus to 70 observations, 39 targets and 48 source URLs. The map groups these into 60 distinct typed connections across 65 nodes. Source research added 36 public commercial observations. Optional manifest fields now include `reviewed_on`, `source_locator`, `evidence_basis`, `disclosure` and `offer`; earlier manifests remain valid. Organization targets distinguish schools and universities from brand identities. The [product audit](../product-review.md) records scope and remaining gaps.

ORT-022 enables 46 explicitly configured local source monitors, with daily checks for four public channel feeds and three-day checks for supported record references. All 46 returned available in actual checks. One new commercial candidate awaits review. Websites and embedded video descriptions remain manually checked. The local worker and restart instructions are in the [README](../../README.md#local-source-refresh). No model API was used.

## Commercial content review

[ORT-023](../../TRACKER.md#ort-023) adds 29 manually researched observations, eight creator profiles and 17 targets. The preview contains 99 observations from 65 distinct source URLs, with links for 31 of 34 creators. Five named NRG-BI ambassadors have independently linked account references. The same deck separately credits three Instagram integrations on pages 7–8. The map points to the campaign source and exact page. [NRG-BI campaign entry](https://taf26.marketing.uz/case/77.htm), [Ambassadors and integration slides](https://taf26.marketing.uz/uploads/TAF26/NRG-BI%20%28RU%29.pdf#page=3)

Additional observations come from a founder interview about an OZBE barter promotion, the Click FacePay campaign entry, named Infinix ambassador roles at two events, an agency's portfolio and publisher episode credits. The Infinix festival article carries its own advertising disclosure. Episode partner roles apply to the credited episode. Dates in the preview refer to publication and review. An unknown publication date stays empty. [OZBE founder interview](https://www.spot.uz/oz/2025/05/30/ozbe-kamron-nodirbekov/), [Click campaign](https://taf25.marketing.uz/case/257.htm), [Kun.uz Infinix festival](https://kun.uz/news/2023/08/12/infinix-va-pubg-mobile-hamkorligida-festival-kongilochar-dasturlar-va-innovatsiya-bitta-note-30da-jam), [Subyektiv episode](https://www.youtube.com/watch?v=AhGAiIsRSlE)

The local rules pass produced 41 review cues from 23 public-source inputs without a model call. A separate live Gemini 3.1 Flash-Lite call on a six-second fictional video with no caption located the on-screen brand at 00:02 and offer code at 00:03. The workflow keeps those findings as leads for source verification. Direct Instagram collection requires authorized access. The optional model pass takes only cleared originals from the operator, with a request cap and results cached by exact input. [Local workflow](../../README.md#local-commercial-content-review), [Meta Instagram API](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api), [Gemini model](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite), [Telegram content licensing](https://telegram.org/tos/content-licensing)
