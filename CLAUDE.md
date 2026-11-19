# Ortida — Engineering & Design Contract

Ortida (*"behind it"*) is Uzbekistan's public, evidence-led archive of creator promotions, disclosures, promo codes, and business ties. Every public claim must trace directly to an identifiable source.

## 1. Visual Constitution (Signal Lab — Zero Borders, Zero AI Templates)

Ortida follows a **borderless graphic-editorial** visual system ("Signal Lab"): crisp gallery surfaces, a bold obsidian search monolith, saturated borderless visual story frames, and a living 60fps Canvas network observatory.

- **Strict Rule — Never use borderlines around boxes:**
  - Do not draw `1px solid` borders around cards, KPI panels, pills, chips, inputs, tables, or drawers.
  - Create structure exclusively through tonal surface layering, negative space, saturated graphic accents, and bold type scale.
- **Palette:**
  - `--bg: #F6F7F9` (cool-neutral gallery canvas)
  - `--surface: #FFFFFF` (borderless content islands & dossiers)
  - `--surface-soft: #ECEEF2` (recessed inputs, soft pills, hover targets)
  - `--slab: #12141A` (obsidian search monolith & full-screen living map stage)
  - `--ink: #111318`, `--ink-muted: #555D6B`, `--ink-subtle: #808897`
  - `--cobalt: #1C4ED8` (campaigns, primary actions, active links)
  - `--crimson: #C9352B` (action button, founder/ownership signals, alerts)
  - `--ochre: #C98216` (promo codes & commercial offers)
  - `--emerald: #12805C` (verified explicit ad disclosure)
- **Self-Hosted Typography (bundled locally via `@fontsource-variable`, zero OS fallback):**
  - Display headlines, wordmark, story titles, promo tickets: `"Unbounded Variable", "Onest Variable", sans-serif`
  - Body, navigation, UI, tables, dossiers: `"Onest Variable", sans-serif` with `tabular-nums` for numbers/dates
- **Hard bans:**
  - Never use `1px solid` borders around boxes or beige archival newspaper templates (`Georgia`/`Consolas` fallback).
  - Never add inline `style=` attributes or inline `<script>` tags (strict CSP `style-src 'self'; script-src 'self'`).
  - Never ship AI copywriting clichés or broken Uzbek numeral plurals (`8 bloger`, never `8 Blogerlar`).
  - Never leak raw English pipeline stubs (`"published telegram content connecting to"`) onto `/uz/` or `/ru/`.
  - Never display empty `0`-count nav tabs or giant zero-metric cards.

## 2. Non-Negotiable Evidentiary Rules

1. **No automatic publication of unverified claims.** Automated extractions enter `status="candidate"` unless `ORTIDA_AUTO_ACCEPT=1` and the kind is in `AUTO_ACCEPT_KINDS` (`promotion`, `collaboration`) with verified verbatim quote grounding.
2. **No automatic risk labels.** Never write to `profile.risk_level`, `target.risk_level`, or `connection.is_high_risk` from rules or LLMs.
3. **Preserve invariants `A1`–`A9`.** Run `uv run --frozen python manage.py audit_preview` and verify exit code `0`.
4. **Honest language:** Observed promotion ≠ proven payment. Founder credit ≠ current shareholding. Missing disclosure ≠ accusation of an illegal ad.
5. **Preserve staff decisions & public submissions:** Never overwrite reviewer-decided connections or silently drop public tips/replies.

## 3. Architecture Rules

- Single Django application (`ortida/core/`) serving the real Uzbekistan archive directly.
- All user-visible UI strings live in `ortida/core/i18n.py` and `locale/messages.json` (compiled via `python tools/compile_catalogs.py`).
- Interactive full-screen map (`frontend/creator-map.ts`) and dossier ego-maps (`frontend/ego-map.ts`) use custom zero-dependency 60fps HTML5 Canvas physics (zero Cytoscape CSP issues).
- Public pages must be indexable (`X-Robots-Tag: noindex, nofollow` and `Cache-Control: no-store` apply only to `/admin-dashboard*` and error pages).

## 4. Verification Gate (Run Before Finishing Any Change)

```powershell
uv run --frozen python tools/compile_catalogs.py
npm run build
uv run --frozen python manage.py collectstatic --noinput
uv run --frozen python manage.py check
uv run --frozen python manage.py makemigrations --check --dry-run
uv run --frozen ruff check ortida tests tools manage.py
uv run --frozen mypy ortida/domain
uv run --frozen pytest -q
uv run --frozen python manage.py audit_preview
```

For UI changes, inspect desktop (`1440px`) and mobile (`390px`) layouts across `uz`, `ru`, and `en`.
