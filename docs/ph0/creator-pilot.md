# Creator pilot preparation

Reviewed on 2026-11-05 for [ORT-018](../../TRACKER.md#ort-018).

## Public discovery

The private research queue contains 22 distinct Instagram handle references from the 2025 TEHNIKUM Bloggers Awards results. The sampling rule takes the listed creator handles after excluding the mini-blogger category. The report is labeled partner material. This is a convenience sample from one event. Its entries still need current account attribution, adult eligibility, source-use review and evidence for any commercial claim. Sponsor and award listings do not establish a payment or promotion by a creator. [Published results](https://uznews.uz/ru/news/105536), [Organizer event page](https://award.tehnikum.school/)

The source references and generated review queue are local files under `artifacts/creator-pilot/`. The Git and Docker build inputs exclude that directory. Each observation preserves the dated source URL, listed account and source category. The queue contains zero cleared creator profiles and zero commercial assertions. Use [the access spike protocol](source-access.md#authorized-access-spike-protocol-not-executed) and the applicable legal and editorial checks before using cleared material in the application.

## Repeat the preparation

Add dated evidence references to a local JSON object with `schema_version: 1` and a `sources` list. Each source has `platform`, `url`, `published_on`, `observed_on`, and an `accounts` list of `handle` and `category` pairs. The script groups matching platform handles and retains the individual observations. A reviewer still checks whether the same handle refers to the same person at the relevant date.

```powershell
uv run --frozen python tools/prepare_creator_pilot.py `
  artifacts/creator-pilot/public-source-references.json `
  artifacts/creator-pilot/review-queue.json
```

The default minimum is 20 distinct account leads. The command works offline and writes a review queue. Automated provider collection requires a scoped source policy and actual permission for the intended action. The separate synthetic rehearsal runs through the editorial services with `python manage.py seed_demo --creator-cohort` and creates 20 fictional creator profiles and 26 fixture records.

## Optional extraction model

Google lists `gemini-3.5-flash-lite` as stable and supports structured output. The published standard paid rate at review was USD 0.30 per million input tokens and USD 2.50 per million output tokens. The unpaid tier's terms prohibit submitting personal information. This batch used deterministic preparation with no API calls. Any future model integration requires an approved provider, source-level ML permission, a reviewed redaction policy and human review of every proposed assertion. [Model documentation](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite), [Pricing](https://ai.google.dev/gemini-api/docs/pricing), [Additional terms](https://ai.google.dev/gemini-api/terms)
