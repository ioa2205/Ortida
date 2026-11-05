# Ortida

An evidence-led research application for commercial relationships connected to Uzbekistan. The relationship explorer uses **clearly fictional examples**. An optional local directory shows source-linked public creator profiles. The full scope is in [PLAN](PLAN.md), the contracts are in [DESIGN](DESIGN.md), and current status is in [TRACKER](TRACKER.md).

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

After the local setup and migrations, enable the directory and load the checked manifest. In this workspace the manifest is at `artifacts/creator-preview/profiles.json`. The import can be repeated to update the same profiles. The data file stays in the local workspace. See the [selection method and import format](docs/ph0/creator-pilot.md#local-profile-preview).

```powershell
$env:ORTIDA_CREATOR_PREVIEW = '1'
uv run --frozen python manage.py import_creator_preview artifacts/creator-preview/profiles.json
uv run --frozen python manage.py runserver 127.0.0.1:8000
```

Open the directory in [Uzbek](http://127.0.0.1:8000/uz/creators), [Russian](http://127.0.0.1:8000/ru/creators), or [English](http://127.0.0.1:8000/en/creators). Use the name or handle search and platform filter. Each profile has an account link and a dated source reference. The Explore link opens the separate fictional list, map, and timeline. The directory requires local debug settings and a local database. It serves loopback requests and the Railway configuration keeps it disabled.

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

## Railway preparation

[Dockerfile](Dockerfile) builds assets, installs the frozen runtime lockfile, compiles gettext catalogs, collects static files and runs Gunicorn as a non-root user. The local smoke test reads the migration command and readiness path from the [legacy configuration](railway.toml). Railway has closed Config as Code to new services and lists December 1, 2026 as the cutoff for existing services. [Railway's migration notice](https://docs.railway.com/config-as-code)

Once staging is authorized and linked, configure the new service with the root `Dockerfile`, pre-deploy command `python manage.py migrate --noinput`, `/healthz` and a 60-second readiness timeout. Supply a private PostgreSQL `DATABASE_URL`, a unique `DJANGO_SECRET_KEY` of at least 50 characters, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_DEBUG=0`, and `ORTIDA_MODE=synthetic`. Railway supplies `PORT`. With Railway's environment identifier present, `/healthz` accepts the platform's HTTP probe and requires the publication clock to be initialized. Interactive routes still redirect to HTTPS. [Pre-deploy command](https://docs.railway.com/deployments/pre-deploy-command), [Healthchecks](https://docs.railway.com/deployments/healthchecks)

Railway is the user-selected technical target. The current review is on the local preview. After UI review, the runtime can be checked in an isolated Railway environment with a separate PostgreSQL database. The real-profile directory needs a separate hosted access and data configuration before deployment. Mail uses the console backend. The directory import is offline and uses no model or API key.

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
