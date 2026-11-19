# Ortida

**Who is behind the ad?** — A public, source-backed archive of creator promotions, disclosures, promo codes, campaign waves, and business ties in Uzbekistan.

Built for everyday Uzbek consumers first (lookup utility, promo codes, vanished-post receipts, Telegram share cards) and journalists/researchers second (trilingual records, side-by-side comparison, filtered CSV/JSON exports, public JSON API, and right of reply).

See [CLAUDE.md](CLAUDE.md) for the engineering and visual constitution and [docs/ortida-2-0-plan.md](docs/ortida-2-0-plan.md) for the architecture plan.

## What is in Ortida 2.0

- **Trilingual public archive** (`/uz/` default, `/ru/`, `/en/`): Uzbek Latin and Russian summaries, search across Latin/Cyrillic spelling variants, and full UI localization.
- **Consumer & investigative tools**:
  - `/{locale}/` — Search-first editorial briefing with multi-creator campaign waves, flagship sectors, promo codes, and vanished-post alerts.
  - `/{locale}/creators/<slug>` & `/{locale}/brands/<slug>` — Archival dossiers with 4-stat fact strips, monthly campaign timelines, 2-hop brand overlap, and opt-in Cytoscape ego maps.
  - `/{locale}/records/<slug>` — Shareable archival receipt with verbatim quote, primary-source link, one-click citation copy, Pillow-rendered 1200×630 Open Graph PNG card (`/og/record/{locale}/{slug}.png`), and a moderated correction / official response workflow.
  - `/{locale}/offers` — Promo code & discount tracker.
  - `/{locale}/changes` — Vanished or modified source log.
  - `/{locale}/compare` — Side-by-side comparison of any two creators or brands.
  - `/{locale}/submit` — Community post submission form feeding the staff review queue.
  - `/{locale}/map` — Interactive Cytoscape network map.
  - `/api/v1/` & `/api/docs` — Public read-only JSON API (`records`, `creators`, `brands`, `offers`, `changes`) plus filtered CSV/JSON ledger downloads.
- **Editorial & operations backend**:
  - `/{locale}/admin-dashboard` & `/{locale}/admin-dashboard/review` — Staff-only review queue for candidate extractions, duplicate brand merges (with 301 redirects), public tips, and right-of-reply submissions.

## Local setup (Windows PowerShell)

Requirements: Python 3.13 via `uv`, Node 22.12+ (Node 24 recommended), and optionally PostgreSQL 17 via Docker.

```powershell
uv sync --frozen
npm ci --no-fund --no-audit
uv run --frozen python tools/compile_catalogs.py
npm run build
uv run --frozen python manage.py migrate --noinput
uv run --frozen python manage.py sync_deployed_preview
uv run --frozen python manage.py collectstatic --noinput
uv run --frozen python manage.py runserver 127.0.0.1:8000
```

Open [http://127.0.0.1:8000/uz/](http://127.0.0.1:8000/uz/) (Uzbek Latin), `/ru/` (Russian), or `/en/` (English).

By default, local development uses `local.sqlite3` when `DATABASE_URL` is unset. To run against local PostgreSQL instead:

```powershell
docker compose up -d --wait db
$env:DATABASE_URL = 'postgresql://ortida:ortida-local-only@127.0.0.1:55432/ortida'
```

## Editorial & pipeline commands

All automated extractions enter `status="candidate"` and stay hidden from the public archive until a staff editor accepts them.

- `uv run --frozen python manage.py sync_deployed_preview [--export]`: Reconciles the database against `ortida/core/snapshots/creator_network.json` while preserving recorded editorial decisions (`reviewed_by`). Pass `--export` to snapshot the current database back to JSON.
- `uv run --frozen python manage.py audit_preview`: Checks accuracy invariants `A1`–`A9` across connections, profiles, source reviews, and monitors. Exits `1` on any violation.
- `uv run --frozen python manage.py check_connection_sources [--limit 50]`: Re-fetches public Telegram posts, updates `source_check`, `source_checked_at`, and `source_status_changed_at`, and demotes missing model-extracted rows back to `candidate`.
- `uv run --frozen python manage.py backfill_review_state`: Normalizes legacy connection provenance and clears unreviewed risk flags.
- `uv run --frozen python manage.py review_creator_sources [--due] [--import <manifest.json>]`: Manages scoped creator-account coverage reviews.
- `uv run --frozen python manage.py run_pipeline`: Runs the social ingestion and Gemini-routed extraction pipeline into the review queue (`candidate`).

## Verification

```powershell
.\tools\check.ps1
```

This builds the Vite TypeScript/CSS bundle, compiles gettext `.mo` catalogs, checks migrations and Django system checks, runs `ruff`, `mypy ortida/domain`, `pytest`, and `manage.py audit_preview`.

To verify the production container against a disposable PostgreSQL container:

```powershell
docker build --pull -t ortida:verified .
uv run --frozen python tools/smoke_container.py ortida:verified
```

## Railway deployment

[Dockerfile](Dockerfile) builds the frontend bundle, installs locked Python dependencies, installs `fonts-dejavu-core` for Cyrillic/Uzbek Open Graph PNG cards, compiles translation catalogs, runs `collectstatic`, and launches Gunicorn as a non-root user.

Required environment variables on Railway:
- `DATABASE_URL` (private PostgreSQL)
- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG=0`
- `DJANGO_ALLOWED_HOSTS` (e.g. `ortida.uz,www.ortida.uz`)
- `DJANGO_CSRF_TRUSTED_ORIGINS` (e.g. `https://ortida.uz,https://www.ortida.uz`)
- Optional `ORTIDA_ADMIN_USERNAME` and `ORTIDA_ADMIN_PASSWORD` to bootstrap/sync the staff operator account on deploy.

Pre-deploy command (`railway.toml`): `python manage.py migrate --noinput && python manage.py sync_deployed_preview`. Healthcheck path: `/healthz`.
