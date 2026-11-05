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

## Optional extraction model

Google lists `gemini-3.5-flash-lite` as stable and supports structured output. The published standard paid rate at review was USD 0.30 per million input tokens and USD 2.50 per million output tokens. The unpaid tier's terms prohibit submitting personal information. This batch used deterministic preparation with no API calls. Any future model integration requires an approved provider, source-level ML permission, a reviewed redaction policy and human review of every proposed assertion. [Model documentation](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite), [Pricing](https://ai.google.dev/gemini-api/docs/pricing), [Additional terms](https://ai.google.dev/gemini-api/terms)
