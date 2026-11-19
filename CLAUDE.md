# Ortida — Engineering & Design Contract

Ortida (*"behind it"*) is Uzbekistan's public, evidence-led archive of creator promotions, disclosures, promo codes, and business ties. Every public claim must trace directly to an identifiable source.

## 1. Visual Constitution (Zero AI Templates)

Ortida follows an **editorial newspaper & archival ledger** aesthetic ("Tashkent Archival Gazette"). Never drift into generic AI SaaS or cyberpunk templates.

- **Palette (warm archival paper, light mode by default):**
  - `--paper: #F6F3EC` (page canvas)
  - `--surface: #FFFDF9` (cards, dossiers, ledger sheets)
  - `--surface-tint: #ECE7DC` (subtle shaded bands, table headers, quote wells)
  - `--ink: #161614` (primary text & strong rules)
  - `--ink-muted: #5C584F` (metadata, dates, secondary labels)
  - `--rule: #D7D0C2` (1px hairline dividers)
  - `--cobalt: #1B436E` (editorial accent: links, active tabs, focal nodes)
  - `--vermilion: #B53D24` (stamp alert: changed/removed source, missing disclosure notice, disputed item)
  - `--botanical: #1F5E3B` (verification: explicit ad disclosure, live quote confirmed)
  - `--ochre: #8F6214` (founder/ownership ties & historical offers)
- **Typography:**
  - Headlines & pull-quotes: `"IBM Plex Serif", "PT Serif", Georgia, serif`
  - UI & body: `"IBM Plex Sans", "PT Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`
  - Dates, counts, URLs, promo codes: `"IBM Plex Mono", "Cascadia Mono", Consolas, monospace` with `tabular-nums`
- **Geometry:** `border-radius: 2px` max, `box-shadow: none`, no `backdrop-filter` blur, no gradients, no glowing dots. Use hairline rules, typographic hierarchy, and whitespace.
- **Hard bans:**
  - Never use neon lime/cyan/crimson-on-black dark themes or purple/indigo gradients.
  - Never add spy/terminal cosplay (`FILES // 01`, `CRE-0001`, `SCANDAL & WATCHLIST`).
  - Never ship AI copywriting clichés (*"Unlock"*, *"Empower"*, *"Seamless"*, *"Dive deep"*, *"Comprehensive"*, *"AI-powered"*, *"Actionable insights"*). Write short, plain, factual Uzbek, Russian, and English.
  - Never render filter buttons or preset chips that match 0 public records.
  - Never display English-only hardcoded UI strings on `/uz/` or `/ru/` pages.

## 2. Non-Negotiable Evidentiary Rules

1. **No automatic publication of unverified claims.** Automated extractions enter `status="candidate"` unless `ORTIDA_AUTO_ACCEPT=1` and the kind is in `AUTO_ACCEPT_KINDS` (`promotion`, `collaboration`) with verified verbatim quote grounding.
2. **No automatic risk labels.** Never write to `profile.risk_level`, `target.risk_level`, or `connection.is_high_risk` from rules or LLMs.
3. **Preserve invariants `A1`–`A9`.** Run `uv run --frozen python manage.py audit_preview` and verify exit code `0`.
4. **Honest language:** Observed promotion ≠ proven payment. Founder credit ≠ current shareholding. Missing disclosure ≠ accusation of an illegal ad.
5. **Preserve staff decisions & public submissions:** Never overwrite reviewer-decided connections or silently drop public tips/replies.

## 3. Architecture Rules

- Single Django application (`ortida/core/`) serving the real Uzbekistan archive directly—no synthetic/fictional parallel explorer.
- All user-visible UI strings live in `ortida/core/i18n.py` and `locale/messages.json` (compiled via `python tools/compile_catalogs.py`).
- All public records store localized `summary_uz`, `summary_ru`, `summary_en` (falling back to `summary`), and expose dynamic Open Graph cards via `ortida/core/og_cards.py`.
- Public pages must be indexable (`X-Robots-Tag: noindex, nofollow` and `Cache-Control: no-store` apply only to `/admin-dashboard*` and error pages).

## 4. Verification Gate (Run Before Finishing Any Change)

```powershell
uv run --frozen python tools/compile_catalogs.py
npm run build
uv run --frozen python manage.py check
uv run --frozen python manage.py makemigrations --check --dry-run
uv run --frozen ruff check ortida tests tools manage.py
uv run --frozen pytest -q
uv run --frozen python manage.py audit_preview
```

For UI changes, inspect desktop (`1440px`) and mobile (`390px`) layouts across `uz`, `ru`, and `en`.
