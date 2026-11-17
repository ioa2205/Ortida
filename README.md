# Ortida

An evidence-led research application for commercial relationships connected to Uzbekistan. The local creator preview has a network map and index with public profiles and sourced connections. The versioned explorer exercises the publication workflow with fictional examples. The full scope is in [PLAN](PLAN.md), the contracts are in [DESIGN](DESIGN.md), and current status is in [TRACKER](TRACKER.md).

The local slice includes a shared list/map/timeline query, four profile kinds, record/history/source pages, Uzbek Latin/Russian/English navigation, private session-owned correction receipts, and atomic editorial services. Source-use permissions, independent/senior approval, immutable submitted revisions, dataset versions, and current restrictions are enforced for this slice. This is unfinished software; it is not an approved public beta or a verified implementation of the entire plan.

## Local setup (Windows PowerShell)

Requirements: Docker Desktop, uv, Node 22.12+ (Node 24 used locally). The project pins Python 3.13 through uv; both dependency lockfiles are committed as source artifacts. Commands run from this folder.

```powershell
$env:UV_CACHE_DIR = Join-Path $PWD '.cache\uv'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $PWD '.python'
uv sync --frozen
npm ci --no-fund --no-audit
docker compose up -d --wait db redis
$env:DATABASE_URL = 'postgresql://ortida:ortida-local-only@127.0.0.1:55432/ortida'
uv run python tools/compile_catalogs.py
npm run build
uv run python manage.py migrate --noinput
uv run python manage.py seed_demo --creator-cohort
uv run python manage.py runserver 127.0.0.1:8000
```

Open [the English explorer](http://127.0.0.1:8000/en/explore), [Uzbek explorer](http://127.0.0.1:8000/uz/explore), or [Russian explorer](http://127.0.0.1:8000/ru/explore). The map requires a focal entity; use a profile's “Explore connections” link. Filters survive switching views. Evidence is one action from a record and two from a profile. Correction receipts require the submitting browser session; their URL alone is insufficient.

`seed_demo --creator-cohort` extends the default demo to 20 fictional creators and 26 fixture records. The command is idempotent and preserves existing work. Synthetic review actors have unusable passwords. Their automated decisions exercise the editorial workflow. Keep real-source credentials, evidence, contacts and production secrets outside repository fixtures. Build static assets and compile catalogs again after changing frontend or catalog inputs. The [creator pilot notes](docs/ph0/creator-pilot.md) cover the separate local public-reference research queue.

The optional `.env.example` documents local variables. uv can load a private local copy using `uv run --env-file .env ...`; Django does not silently load it. The public local database password is for loopback-bound disposable development only. `docker compose stop` stops this project's services while preserving its volume; never remove unrelated Docker resources. Keep Docker running while using PostgreSQL/Redis tests.

## Local creator preview

After the local setup and migrations, enable the map and load the checked manifests. Repeating the import updates the same profiles and connection records. The data files stay in the local workspace. [Source selection and import format](docs/ph0/creator-pilot.md#local-map-records)

```powershell
$env:ORTIDA_CREATOR_PREVIEW = '1'
uv run --frozen python manage.py import_creator_preview artifacts/creator-preview/profiles.json `
  --connections artifacts/creator-preview/connections.json
uv run --frozen python manage.py runserver 127.0.0.1:8000
```

Open the map in [Uzbek](http://127.0.0.1:8000/uz/map), [Russian](http://127.0.0.1:8000/ru/map), or [English](http://127.0.0.1:8000/en/map). Select a point or line to inspect dated observations and sources. The [index](http://127.0.0.1:8000/en/index) includes creators and organizations. The [evidence ledger](http://127.0.0.1:8000/en/connections) shares source-date and relationship filters with the map and provides a filtered CSV download at `/{locale}/connections.csv`. The preview requires local debug settings, a local database and a loopback request address.

### Pipeline accuracy controls and maintenance commands

Automated pipeline runs leave newly extracted connections in `candidate` state for staff triage in the `admin_dashboard` review queue unless explicit opt-in is enabled.

- `ORTIDA_AUTO_ACCEPT`: Set `ORTIDA_AUTO_ACCEPT=1` to allow verified `promotion` and `collaboration` extractions that pass verbatim quote validation to enter `status="accepted"` automatically. It is off (`0`/unset) by default.
- `uv run --frozen python manage.py backfill_review_state`: Backfills connection `status` and `provenance` from pre-0019 heuristics, strips unreviewed risk labels, removes legacy multi-year synthetic reviews, and resets unhashed monitors to `unchecked`.
- `uv run --frozen python manage.py sync_deployed_preview`: Loads the committed snapshot `ortida/core/snapshots/creator_network.json` into the database on each deploy. A decision a reviewer already recorded (a row with `reviewed_by`) keeps its status, reviewer and date, even when the snapshot still lists the row as a candidate. Rows missing from the snapshot are deleted, except `model` and `rules` rows from the pipeline, rows a reviewer decided, and the profiles and organizations those rows use. To remove a kept row, reject it on the dashboard. `--export` writes the current database back to the snapshot.
- `uv run --frozen python manage.py audit_preview`: Checks invariants `A1`–`A9` across preview connections, profiles, source reviews, and monitors, exiting `1` if any violation is present.
- `uv run --frozen python manage.py check_connection_sources [--limit 50]`: Re-fetches public `https://t.me/s/<channel>/<id>` URLs oldest-first, records `source_check` (`quote_found`, `target_named`, `not_found`, `unsupported`) and `source_checked_at`, and demotes missing public `model` rows back to `candidate` without altering `human` rows.

### Local source refresh

The owner-authorized local configuration is `artifacts/creator-preview/refresh.json`. Its schema has `schema_version: 1` and a `feeds` array. Each feed supplies a public `https://t.me/s/channel` URL, an already reviewed `creator_id` and `interval_hours` from 24 to 168. The current four feeds use 24 hours. Supported imported post references and PDFs use 72 hours. The configuration is local and excluded from the image.

```powershell
$env:ORTIDA_CREATOR_PREVIEW = '1'
uv run --frozen python manage.py refresh_creator_sources `
  --configure artifacts/creator-preview/refresh.json
.\tools\start_preview_refresh.ps1
```

The first command registers the configured feeds and supported record sources, then checks due URLs. Repeating it preserves the schedule and deduplicates candidates. The launcher starts one hidden local worker and records its PID under `artifacts/local-preview/`. Run `./tools/start_preview_refresh.ps1 -Stop` to stop that worker. Run the launcher again after restarting the computer. It requires the local PostgreSQL service. A terminal can instead run `python manage.py refresh_creator_sources --watch` with the same environment.

The worker checks due jobs each minute and recovers expired five-minute leases. It uses fixed permitted hosts, public DNS addresses pinned to the connection, TLS hostname validation, 15-second socket timeouts, 2 MB HTML and 20 MB PDF bounds, and refuses redirects. HTTP denials and rate limits remain visible with bounded retry backoff. Successful reads preserve a first-check baseline and record subsequent changes. Check history stores outcomes and hashes. New commercial candidates store a post URL, date, matched keywords and fingerprint. The worker does not retain full feed text or publish candidates. A changed source remains flagged against its initial baseline until reviewed.

The [coverage page](http://127.0.0.1:8000/en/coverage) shows source state, next due dates and discovery candidates. Automatic availability checks and manual content review have different dates. Websites, video descriptions and unsupported evidence stay on manual review. The [product review](docs/product-review.md) records known coverage and release gaps.

### Creator account coverage

The [account roster](http://127.0.0.1:8000/en/coverage/accounts) and creator profiles show which sources were reviewed and their date windows. The worklist includes every profile and the public source for its identity. `--due` includes unresolved backfills and accounts due for a repeat check three days after the last covered date. A verified advertising account has its own date. Add `--fewest-commercial-records` to start with profiles that have fewer promotion and campaign observations in Ortida. Each worklist row includes that local count.

```powershell
$env:ORTIDA_CREATOR_PREVIEW = '1'
uv run --frozen python manage.py review_creator_sources --days 90 --due --fewest-commercial-records
uv run --frozen python manage.py review_creator_sources --import artifacts/creator-preview/source-reviews.json
```

A `schema_version: 1` manifest contains a `reviews` array. Each entry has `creator_id`, `surface`, `source_url`, `from_on`, `through_on`, `checked_on`, `status` and `items_checked`. Dates use `YYYY-MM-DD`. Surfaces are `instagram`, `instagram_ads`, `branded_content`, `telegram`, `youtube`, `publisher` and `submitted`. Use `checked` for the named query you completed, `partial` for selected items, or `blocked` with `items_checked: null` for an access failure. A short `note` is required for partial or blocked results and for the attribution of an advertising account. An observed zero from the branded content service applies to that search. The import is atomic and a newer dated review survives re-import of an older one. The command reads local metadata and saves coverage evidence independently of map records.

### Local commercial content review

Collect the original post link, caption or short notes from a named source. Record where each cue appears, such as a timestamp, a disclosure label or a campaign-deck page. The manifest uses `schema_version: 1` and a `posts` array with `creator_id`, `source_url`, optional `source_date`, `caption` and `notes`. A note has `channel`, `locator` and `text`. Supported channels are `disclosure`, `on_screen`, `speech`, `publisher`, `bio`, `coauthor` and `profile_link`. Bio and linked-profile notes can use an account URL. The optional `aliases` object maps existing target slugs to literal names. Put input manifests in ignored `artifacts/`.

```powershell
$env:ORTIDA_CREATOR_PREVIEW = '1'
uv run --frozen --env-file .env python manage.py analyze_creator_posts artifacts/creator-preview/review.json
```

The default pass uses deterministic rules and known names, including common Uzbek case endings in Latin and Cyrillic. Ambiguous names and collisions remain unresolved. It also retains account mentions and stated roles when a target is still unknown. It puts cues in [Content review](http://127.0.0.1:8000/en/coverage/leads), where creator, priority and media-review filters preserve the query through pagination and language changes. Creator profiles link to their own queue. A mention or visible product is a lead. Verify the exact relationship and its evidence before importing a map record.

Instagram posts and YouTube videos enter the media review worklist even when their captions have no cue. Supplied frames and clips stay pending. Notes from observed frames or speech mark the media partly reviewed. Optional `media_review` values are `unknown`, `pending`, `partial`, `complete` and `none`. An explicit partial, complete or text-only decision needs a `media_review_note` describing the material and scope. Visual posts cannot be marked text-only. Gemini output leaves the review state unchanged. Reimporting identical input preserves a recorded review. Changed material resets it unless a new scoped decision accompanies it. Migration `0015` classifies older leads from their recorded input. The status applies to the supplied material as reviewed.

For creator-supplied originals cleared for this use, set `origin` to `creator_original` and supply a `permission_ref` in the manifest. Keep the permission reference with the operator's source materials. Media entries use `file` and optional `offset_seconds` relative to the original video. Supply up to four local JPEGs, PNGs or MP4 clips, at most 8 MB and 45 total video seconds per post. FFprobe checks video inputs. The command reads files alongside the manifest and makes no media downloads.

Put `GEMINI_API_KEY` in the same ignored `.env` as the other local credentials. Set `ORTIDA_GEMINI_PAID=1` for an enabled billing project before sending cleared originals. Add `--gemini --max-calls 1` to the command to allow one new Gemini 3.1 Flash-Lite request. The command skips clear text matches, caches exact requests, reserves each request before sending it and stops new calls after a provider error. Check model timestamps against the original. Keep the key out of hosted web settings for this preview. [Gemini model](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite), [Gemini terms](https://ai.google.dev/gemini-api/terms)

## Local evidence intake

Use a synthetic source with a policy that permits original storage. Stage up to five PDF, JPEG or PNG fixtures of at most 20 MB each. Use one `--locator` per file. The stage command returns an asset ID for each item. Run a local `clamd` server before checking assets. [ClamAV setup](https://docs.clamav.net/manual/Usage/Scanning.html)

```powershell
uv run --frozen python manage.py evidence_intake stage $OrtidaSourceId .\artifacts\fixture.png --locator 'Frame 1' --rights-ref 'Synthetic fixture'
uv run --frozen python manage.py evidence_intake check $OrtidaAssetId --scanner-port 3310
uv run --frozen python manage.py evidence_intake purge-expired
```

The check moves only clean, valid files into private storage. A scanner outage keeps the file in quarantine. To stage a separately prepared derivative, supply `--parent` with the cleared original's ID and `--redaction-note` with what was removed. The original bytes are preserved and intake files have no HTTP download route.

## Local staff rehearsal

Open [staff sign-in](http://127.0.0.1:8000/en/staff/sign-in) on the local preview. Use an existing synthetic account with an explicit editorial role, a password set with `manage.py changepassword` and one confirmed six-digit TOTP device enrolled by the local operator. The demo seed leaves fixture passwords unusable. Authors can submit their drafts for review from this workspace. [TOTP device setup](https://django-otp-official.readthedocs.io/en/stable/overview.html)

## Verification

```powershell
.\tools\check.ps1
uv run --frozen pip-audit --local
npm audit --ignore-scripts
docker build --pull -t ortida:verified .
uv run --frozen python tools/smoke_container.py ortida:verified
```

The checks use a separate `test_ortida` PostgreSQL database. They test field support, identity ambiguity in search, temporal precision, independent review, financial-stage separation, current restrictions on history/evidence, query consistency, cursor binding, CSRF and receipt ownership. The [CI workflow](.github/workflows/check.yml) also scans Git history with pinned Gitleaks and redacts findings. See [TRACKER](TRACKER.md#ort-100) for executed runs and outstanding acceptance work.

The container smoke test creates its own internal Docker network and disposable PostgreSQL database. It verifies migration and readiness, the non-root runtime, allowed hosts and HTTPS redirects, a localized page and fingerprinted assets, and query redaction from Gunicorn access logs. It cleans up its containers and network after each run.

For the original standalone PH0 checker tests without application dependencies, run `python -m unittest discover -s tests -p test_verify_ph0.py -v`. `python tools/verify_ph0.py --require-ready` intentionally returns native process exit 2 while PH0 is open. The standard integrity command returns 0 for consistent records even when a phase remains open.

## Railway preview

[Dockerfile](Dockerfile) builds assets, installs the frozen runtime lockfile, compiles gettext catalogs, collects static files and runs Gunicorn as a non-root user. The local smoke test reads the migration command and readiness path from the [legacy configuration](railway.toml). Railway has closed Config as Code to new services and lists December 1, 2026 as the cutoff for existing services. [Railway's migration notice](https://docs.railway.com/config-as-code)

The [hosted creator map](https://web-production-42da4.up.railway.app/en/map) deploys the root `Dockerfile` from the private GitHub repository's `main` branch. Railway enables the public, read-only map, directory, evidence and coverage with `ORTIDA_HOSTED_CREATOR_PREVIEW=1` and `DJANGO_DEBUG=0`. The web service has a private PostgreSQL `DATABASE_URL`, a unique `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and `ORTIDA_MODE=synthetic` for the separate fictional explorer.

The `web` service uses `/healthz` with a 60-second timeout and the idempotent pre-deploy command `sh -c "python manage.py migrate --noinput && python manage.py seed_demo --creator-cohort"`. Railway supplies `PORT`. Readiness checks the publication clock and, in hosted preview mode, the presence of imported creator connections. The private database stores the preview snapshot, including source-check history and review leads. The public interface excludes unreviewed leads and operator notes. Staff authentication data, original media and credentials are separate from the snapshot. [Pre-deploy command](https://docs.railway.com/deployments/pre-deploy-command), [Healthchecks](https://docs.railway.com/deployments/healthchecks)

The `source-refresh` service runs `python manage.py refresh_creator_sources` once an hour against the same database. Each configured Telegram feed has a 24-hour interval and supported post or PDF sources have a 72-hour interval, with backoff after failures. Discovered posts enter the review queue. The optional analysis command reads `GEMINI_API_KEY` from the web service's Variables and requires an explicit paid opt-in. Scheduled checks use deterministic parsing and make zero model calls. [Railway cron jobs](https://docs.railway.com/cron-jobs)

`ortida.uz` is configured in the web service's Public Networking settings and in Django's host and origin lists. Copy the verification TXT record and apex target shown there to the authoritative DNS provider. Point `@` to the target using a dynamic ALIAS or flattened CNAME. If aHOST lacks apex support, keep the registration there and set Cloudflare's assigned nameservers at aHOST. In Cloudflare DNS use a proxied apex CNAME, leave Universal SSL enabled and set the SSL/TLS mode to Full. Wait for DNS verification and HTTPS before using the custom domain. [Railway custom domains](https://docs.railway.com/networking/domains/working-with-domains), [Cloudflare nameservers](https://developers.cloudflare.com/dns/zone-setups/full-setup/setup/)

## Runtime maintenance

Review the locked dependencies and base image patches monthly and before each release. Qualify major or LTS upgrades before these internal targets so there is time to verify migrations and rollback.

| Baseline | Target to qualify successor | Published support horizon |
| --- | --- | --- |
| Django 5.2 LTS | January 2028 | April 2028 ([Django roadmap](https://www.djangoproject.com/download/)) |
| Node.js 24 LTS build tooling | January 2028 | April 2028 ([Node.js release schedule](https://github.com/nodejs/Release/blob/main/schedule.json)) |
| Python 3.13 | July 2029 | October 2029 ([PEP 719](https://peps.python.org/pep-0719/)) |
| PostgreSQL 17 | August 2029 | November 8, 2029 ([PostgreSQL versioning policy](https://www.postgresql.org/support/versioning/)) |
| Redis Open Source 7.4 | September 2029 | December 1, 2029 ([Redis version management](https://redis.io/docs/latest/operate/oss_and_stack/install/version-mgmt/)) |

The Linux image uses Python 3.13.18 and the locked Gunicorn 26.2 series. Check Gunicorn's supported series during patch reviews. [Gunicorn security policy](https://github.com/benoitc/gunicorn/security)

## Recorded progress

See [TRACKER](TRACKER.md) for task-level acceptance and the [PH0 packet](docs/ph0/README.md) for external evidence requirements. Engineering can advance with synthetic material while those gates remain open. No test, fixture, desk review or source-page observation substitutes for a real interview, legal opinion, platform grant, independently approved real record or operating commitment.
