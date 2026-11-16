# Fix plan — connection accuracy

Follow this file top to bottom. It implements the findings in [platform-audit.md](platform-audit.md) (IDs like F06 refer to it). Read that file once before you start.

## 0. Rules for the whole job

1. Work on a new branch: `git checkout -b fix/connection-accuracy`.
2. Do the steps in order. Do not start a step until the previous step's "Done when" list is true.
3. After every step run its tests, then the full suite, then commit with message `Step N: <title>`.
4. Never push, never deploy, never touch the Railway database, never call the real Gemini API. Tests must fake the model.
5. Never delete a connection row to fix a problem. Change its `status` instead.
6. If an existing test fails because it asserts old behaviour that this plan removes, rewrite the test to assert the new behaviour. Do not weaken a test for any other reason. List every rewritten test in the final report.
7. If a step cannot be done as written, stop and write what blocked you in `docs/audit/fix-report.md`. Do not invent a workaround.
8. User-visible text: add strings the same way `evidence_checked` is added. Search for `evidence_checked` in `ortida/core/i18n.py`, `locale/messages.json`, `locale/uz/LC_MESSAGES/django.po`, `locale/ru/LC_MESSAGES/django.po` and copy the pattern for all three languages.

Commands (PowerShell, from the repository root):

```powershell
docker compose up -d --wait db redis
$env:DATABASE_URL = 'postgresql://ortida:ortida-local-only@127.0.0.1:55432/ortida'
$env:ORTIDA_CREATOR_PREVIEW = '1'
uv run --frozen pytest -q tests/test_<name>.py     # one file
.\tools\check.ps1                                   # everything; must pass before each commit
```

Before step 1, run `.\tools\check.ps1` and record the number of passing tests in `docs/audit/fix-report.md`. If it fails before you change anything, stop and report.

## Definitions used in every step

**Status** of a connection:

| Value | Meaning | Shown publicly |
| --- | --- | --- |
| `candidate` | Made by seed code, rules or a model; nobody checked it | No |
| `accepted` | Model-made, quote found in source, second model call agreed, auto-accept enabled | Yes, labelled "Automatically accepted" |
| `reviewed` | A person checked it | Yes, labelled "Reviewed" |
| `rejected` | A person or a check refused it | No |

**Provenance:** `human` (manifest import), `seed` (Python seed specs), `rules`, `model`.

**Public record** = status is `reviewed` or `accepted`. Use the constant `PUBLIC_STATUSES = ("reviewed", "accepted")` everywhere.

**Normalised text** = `ortida.core.preview_triage.normalize(text)`. Use it for every "is A inside B" comparison.

---

## Step 1 — Add status, provenance and evidence fields (F09)

Files: `ortida/core/models.py`, new migration `0019_connection_review_state.py`.

Add to **both** `CreatorPreviewConnection` and `TargetConnection`:

```python
status = models.CharField(max_length=12, default="candidate", db_index=True, choices=[
    ("candidate", "Candidate"), ("accepted", "Automatically accepted"),
    ("reviewed", "Reviewed"), ("rejected", "Rejected")])
provenance = models.CharField(max_length=8, default="model", choices=[
    ("human", "Human research"), ("seed", "Seed data"), ("rules", "Rules"), ("model", "Model")])
evidence_quote = models.CharField(max_length=1000, blank=True)
reviewed_by = models.CharField(max_length=120, blank=True)
source_check = models.CharField(max_length=16, default="unchecked", choices=[
    ("unchecked", "Not checked"), ("quote_found", "Quote found in source"),
    ("target_named", "Target named in source"), ("not_found", "Not found in source"),
    ("unsupported", "Source cannot be fetched")])
source_checked_at = models.DateTimeField(null=True, blank=True)
```

Add to `CreatorPreviewTarget`: `aliases = models.JSONField(default=list, blank=True)`.

Add `PUBLIC_STATUSES = ("reviewed", "accepted")` at module level in `models.py`.

Create a new module `ortida/core/review.py` with one pure function. It decides the state of rows that existed before this change:

```python
def legacy_state(slug: str, discovered_by_model: str, confidence_score, source_title: str = "") -> tuple[str, str]:
    """Return (provenance, status) for a pre-0019 row."""
    if slug.startswith("exp-") or source_title.startswith("Verified ecosystem mapping"):
        return "seed", "candidate"
    if not discovered_by_model or (discovered_by_model == "gemini-3.5-flash-lite" and confidence_score == 0.94):
        return "human", "reviewed"
    if discovered_by_model == "rules-only":
        return "rules", "candidate"
    return "model", "candidate"
```

For `TargetConnection` rows always pass `source_title`; every existing one must come out as `seed` or `model`, never `human`.

The migration only adds columns. It does not move data (step 2 does).

Tests — new file `tests/test_review_state.py`:

- `test_legacy_state_table`: parametrised over these inputs and outputs:
  - `("exp-troll-uzum", "gemini-3.5-flash-lite", 0.96, "")` → `("seed", "candidate")`
  - `("momin-live-uzcard", "", None, "")` → `("human", "reviewed")`
  - `("bek-vines-itv-film-premiere", "gemini-3.5-flash-lite", 0.94, "")` → `("human", "reviewed")`
  - `("kurbanoff-net-click-x", "gemini-3.5-flash-lite", 0.78, "")` → `("model", "candidate")`
  - `("abdukarim-x", "rules-only", 0.78, "")` → `("rules", "candidate")`
  - `("tc-1", "gemini-3.8-flash", 0.95, "Verified ecosystem mapping · PDP")` → `("seed", "candidate")`
- `test_new_connection_defaults_are_not_public`: create a `CreatorPreviewConnection` with only required fields; assert `status == "candidate"` and `status not in PUBLIC_STATUSES`.

Done when: `makemigrations --check` is clean, both tests pass, full suite passes.

## Step 2 — Backfill existing data and stop false labels (F06, F08, F09)

Files: `ortida/core/management/commands/sync_deployed_preview.py`, new command `ortida/core/management/commands/backfill_review_state.py`, `ortida/core/review.py`.

Add to `review.py`:

```python
def backfill_review_state() -> dict[str, int]:
```

It must, in one transaction:

1. For every `CreatorPreviewConnection` and `TargetConnection`: set `provenance, status = legacy_state(...)`. For rows that come out `human`: set `discovered_by_model = ""` and `confidence_score = None`. Skip rows whose `reviewed_by` is not empty (already reviewed under the new system).
2. For every connection and target connection: set `is_high_risk = False`, `risk_flag_reason = ""`.
3. For every `CreatorPreviewProfile`: set `risk_level = "none"`.
4. For every `CreatorPreviewTarget` whose slug is **not** a key of `risk_watchlist.WATCHLISTED_ENTITIES`: set `risk_level = "none"`, `risk_category = ""`, `risk_summary = ""`. Leave the watchlisted ones unchanged and name them in the final report as needing an owner decision.
5. Delete `CreatorPreviewSourceReview` rows where `items_checked == 64` and `note` starts with `"Multi-year"`.
6. For every `CreatorPreviewMonitor` where `latest_hash == ""`: set `status = "unchecked"`, `checked_at = None`, `succeeded_at = None`.
7. Return counts per action.

The command `backfill_review_state` calls the function and prints the counts.

In `sync_deployed_preview.py`:

- Export the new fields (`status`, `provenance`, `evidence_quote`, `reviewed_by`, `source_check`, `source_checked_at`, target `aliases`). Write `"schema_version": 2`.
- Accept schema versions 1 and 2. When loading an item that has no `"status"` key, use `legacy_state` for it and apply the same clean-ups as items 2–6 above to the loaded data (the simplest way: after loading a version 1 snapshot, call `backfill_review_state()`).

Then regenerate the snapshot from the committed one:

```powershell
uv run --frozen python manage.py migrate --noinput
uv run --frozen python manage.py sync_deployed_preview
uv run --frozen python manage.py sync_deployed_preview --export
```

Tests — add to `tests/test_review_state.py`:

- `test_backfill_on_committed_snapshot` (`@pytest.mark.django_db`): load the **version 1** snapshot fixture (copy the current `ortida/core/snapshots/creator_network.json` to `tests/fixtures/creator_network_v1.json` before you regenerate it) with `sync_preview_snapshot(path)`. Assert exactly:
  - `CreatorPreviewConnection.objects.filter(status="reviewed", provenance="human").count() == 153`
  - `CreatorPreviewConnection.objects.filter(provenance="seed").count() == 41`
  - `CreatorPreviewConnection.objects.filter(provenance__in=["model", "rules"]).count() == 35`
  - `CreatorPreviewConnection.objects.filter(status__in=PUBLIC_STATUSES).count() == 153`
  - `TargetConnection.objects.filter(status__in=PUBLIC_STATUSES).count() == 0`
  - `CreatorPreviewProfile.objects.exclude(risk_level="none").count() == 0`
  - `CreatorPreviewConnection.objects.filter(is_high_risk=True).count() == 0`
  - no reviewed row has a non-empty `discovered_by_model`
  - `CreatorPreviewSourceReview.objects.filter(items_checked=64, note__startswith="Multi-year").count() == 0`
  - `CreatorPreviewMonitor.objects.filter(status="available", latest_hash="").count() == 0`
  - the connection with creator `kurbanoff-net`, target `click`, kind `founding` has `status == "candidate"`
- `test_backfill_is_idempotent`: run `backfill_review_state()` twice; second run changes nothing; a row with `reviewed_by="editor"` and `status="rejected"` keeps both values.
- `test_snapshot_v2_round_trip`: export, wipe the tables, sync the export, assert the counts above are unchanged.

Done when: the three tests pass, the regenerated snapshot has `"schema_version": 2`, full suite passes.

## Step 3 — Show only public records, and say what they are (F09, F20, F24)

Files: `ortida/core/creator_map.py`, `ortida/core/views.py`, `templates/components/preview_record_body.html`, `templates/components/preview_record_link.html`, i18n files.

1. In `creator_map.preview_records()` add `.filter(status__in=PUBLIC_STATUSES)` to both querysets. This is the single place the map, index, ledger and profile pages read from; confirm with `grep -n "CreatorPreviewConnection.objects\|TargetConnection.objects" ortida/core/views.py ortida/core/creator_map.py` and add the same filter to any other **public** query you find. Do not filter queries in `admin_dashboard.py`.
2. In `views.py` the readiness check `CreatorPreviewConnection.objects.exists()` becomes `...filter(status__in=PUBLIC_STATUSES).exists()`.
3. In `record_view` and `target_record_view` add `"status"`, `"status_label"`, `"provenance"`, `"evidence_quote"`, `"reviewed_by"`. Remove `"discovered_by_model"` and `"confidence_score"` from both dicts and from any template or TypeScript that reads them.
4. In `record_view`, `"reviewed_on"` is `connection.reviewed_on if connection.status == "reviewed" else None`.
5. In `preview_record_body.html` show the status label next to the relation kind, and show `evidence_quote` as a block quote above the source link when it is not empty.
6. In `map_context()`, a node with no dated records currently gets `year_span = "2021–2026"`. Change that default to `""`.

Tests — new file `tests/test_public_visibility.py` (`@pytest.mark.django_db`, create rows directly):

- `test_candidate_and_rejected_are_hidden`: one profile, one target, four connections with the four statuses. `creator_map.preview_records()` returns exactly the `reviewed` and `accepted` ones.
- `test_target_with_only_candidate_edges_is_not_a_node`: `map_context()["nodes"]` has no node for that target.
- `test_record_page_404_for_candidate`: GET the `creator_connection` URL for a candidate slug returns 404; for a reviewed slug returns 200 and contains the status label and the quote.
- `test_auto_fields_not_shown`: a record with `status="accepted"` renders no "Evidence checked" date; the response does not contain `gemini` or `confidence`.

Done when: tests pass; `uv run --frozen python manage.py runserver` and `/en/map` shows 153 records' worth of edges and no "Investigated entity" pill on `/en/creators/kurbanoff-net`.

## Step 4 — Remove automatic risk labels (F06)

Files: `ortida/core/pipeline.py`, `ortida/core/ai_router.py`.

1. Delete the block in `materialize_analysis` that upgrades `creator.risk_level` (the `if creator is not None and risk_assessment.get("is_high_risk")` block).
2. In `_ensure_target`: remove the `risk_level`, `risk_category`, `risk_summary` parameters and every write to those fields on an **existing** target. A new target is created with `risk_level="none"` unless its slug is in `WATCHLISTED_ENTITIES`.
3. Every connection the pipeline creates has `is_high_risk=False`, `risk_flag_reason=""`. The pipeline never creates kind `high_risk_promo`.
4. Remove from `PIPELINE_SCHEMA` and from sanitising code: entity `risk_level`, `risk_category`; connection `is_high_risk`, `risk_flag_reason`; the whole `risk_assessment` object. Remove the sentence naming Imarat Development and Iman Invest from `SYSTEM_PROMPT`.
5. `SocialPostIngest.risk_signals` may still be filled by `detect_risk_signals`. It is internal triage only and must not be copied to profiles, targets or connections.

Tests: covered by golden case G14 in step 6. Also rewrite `test_pipeline_seed_and_cli_execution_builds_expanded_and_high_risk_graph` in `tests/test_ai_routing_pipeline.py`: the post by `new_fin_blogger` mentioning `@iman_invest` with `use_ai=False` must now produce **no** profile, **no** connection and no risk change.

Done when: `grep -n "risk_level" ortida/core/pipeline.py` shows no assignment to a profile's risk level and no model-derived assignment to a target's.

## Step 5 — Shared relation rules, no coercion (F04, F12)

Files: new `ortida/core/relation_rules.py`, `ortida/core/management/commands/import_creator_preview.py`, `ortida/core/ai_router.py`.

1. Move the `TARGET_KINDS` dict from `import_creator_preview.py` into `relation_rules.py` and import it back. Add:

```python
MODEL_KINDS = ("promotion", "campaign", "collaboration", "contact", "founding", "teaches_at", "instructs_course")
AUTO_ACCEPT_KINDS = ("promotion", "collaboration")
RELATION_STANCES = ("promotes", "own_project")          # a relationship exists
NON_RELATION_STANCES = ("news_or_commentary", "criticism", "mention_only")

def kind_allowed(kind: str, target_kind: str) -> bool:
    return kind in TARGET_KINDS and target_kind in TARGET_KINDS[kind]
```

2. Delete `_normalize_connection_kind`, `_normalize_target_kind` and `_compatible_connection_kind` from `ai_router.py` and every call to them (also in `pipeline.py`). Nothing replaces them: an invalid value is rejected in step 6.
3. In `import_creator_preview.py` remove `"discovered_by_model"`, `"confidence_score"`, `"is_high_risk"`, `"risk_flag_reason"` from `DETAIL_FIELDS` and `"risk_level"` from `OPTIONAL_PROFILE_FIELDS`. Add optional `"evidence_quote"`. Every imported connection is saved with `provenance="human"` and `status="reviewed"` if `reviewed_on` is present, else `status="candidate"`.

Tests — add to `tests/test_creator_preview.py`:

- `test_import_sets_human_provenance`: a manifest row with `reviewed_on` ends `human` / `reviewed`; without it ends `human` / `candidate`.
- `test_import_rejects_model_fields`: a manifest row containing `discovered_by_model` is rejected with `CommandError`.

Done when: `grep -rn "_compatible_connection_kind\|_normalize_connection_kind" ortida` returns nothing; tests pass.

## Step 6 — New extraction: quote required, model decides, rules only nominate (F01, F02, F03, F05, F07, F11)

This is the main step. Files: `ortida/core/ai_router.py`, `ortida/core/pipeline.py`, `ortida/core/scrapers.py`, `ortida/settings.py`.

### 6.1 Rules only nominate

Replace the body of `extract_rule_based_structure` so that it returns `{"candidate_targets": [slug, ...]}` and nothing else. Build candidates with `preview_triage.target_patterns(names, aliases)` and `preview_triage.matching_targets(preview_triage.normalize(text), patterns)`, plus exact handle matches from `mentions` against `KNOWN_TARGET_ALIASES` and each target's `aliases`. Add `"foydali"`, `"telegram"`, `"humans"`, `"oson"` to `preview_triage.AMBIGUOUS_NAMES`. Delete `_merge_with_rules`.

### 6.2 Two model calls with strict schemas

```python
def extract_connections(text, *, author_name, author_handle, platform, mentions, candidate_names, api_key, model) -> list[dict]
def verify_connection(*, author_name, target_name, kind, quote, api_key, model) -> bool
```

Extraction response schema, one item per proposed relationship:

| Field | Type | Rule |
| --- | --- | --- |
| `target_name` | string | name or handle exactly as written in the post |
| `kind` | enum | one of `MODEL_KINDS` or `"none"` |
| `stance` | enum | one of `RELATION_STANCES + NON_RELATION_STANCES` |
| `quote` | string | copied word for word from the post |
| `subject_is_author` | boolean | true only if the post author is the one promoting, founding, teaching and so on |

Extraction system prompt (use this text):

> You read one public social media post and list commercial or professional relationships between the post's AUTHOR and other named entities. Return an item only when the post itself states or shows the relationship. For each item copy the exact words from the post that prove it into `quote`. Do not paraphrase. If the author is reporting news, warning about scams, criticising, comparing, or just mentioning a name, set `stance` accordingly and `kind` to "none". If the statement is about another person, set `subject_is_author` to false. Never guess. An empty list is a correct answer.

Pass `candidate_names` in the user message as "Known entities that may appear: …". The verify call receives only author, target, kind and quote and answers `{"supported": true|false}` to the question: "Does this quote, on its own, show that the author has this relationship with the target?"

Both functions raise `preview_gemini.InferenceError` on failure. Extraction uses `primary_model_name()`, verify uses `fallback_model_name()`.

### 6.3 Validation in code

```python
def validate_extracted(item: dict, *, post_text: str, mentions: list[str], target) -> str:
    """Return "" if acceptable, otherwise the first failing reason code."""
```

Check in this order and return the first failure:

| Reason code | Fails when |
| --- | --- |
| `invalid_kind` | `kind` is not in `MODEL_KINDS` and is not `"none"` |
| `stance_not_relationship` | `stance` not in `RELATION_STANCES`, or `kind == "none"` |
| `subject_not_author` | `subject_is_author` is not `True` |
| `quote_too_short` | normalised quote shorter than 8 characters |
| `quote_not_in_text` | normalised quote is not a substring of normalised `post_text` |
| `target_unresolved` | `target` is `None` (see 6.4) |
| `target_not_in_text` | neither the target's display name, slug, nor any alias appears (normalised) in `post_text`, and none of its handles is in `mentions` |
| `incompatible_target_kind` | `not kind_allowed(kind, target.kind)` |

Rejected items are stored on `SocialPostIngest.extracted_connections` with a `"rejected": reason` key. They never become rows.

### 6.4 Resolving the target

```python
def resolve_target(name: str) -> CreatorPreviewTarget | None
```

Match, in order: `KNOWN_TARGET_ALIASES` (by handle); exact slug; `display_name` case-insensitive; any entry of a target's `aliases`, comparing with the same normalisation on both sides (lower case, Cyrillic transliterated with `_transliterate_cyrillic`, all non-alphanumerics removed). A name in `preview_triage.AMBIGUOUS_NAMES` matches only through `KNOWN_TARGET_ALIASES` or `aliases`. No match returns `None`. **The pipeline no longer creates targets or profiles.** Delete the profile auto-creation block in `materialize_analysis` and the entity-creation loops.

### 6.5 Materialising

Rewrite `route_and_analyze` and `materialize_analysis` to this flow for one post:

1. If the post has no `creator`: store nothing, set `routing_reason = "no_attributed_author"`, leave `pipeline_status = "queued"`. Stop.
2. If `use_ai` is false, there is no API key, or the primary budget is used up: store nothing, `routing_reason = "no_model_verdict"`, leave `queued`. Stop.
3. Call `extract_connections`. On `InferenceError`: store nothing, `routing_reason = "model_error"`, leave `queued`. Stop.
4. For each item: `target = resolve_target(item["target_name"])`, then `validate_extracted`. Keep the valid ones.
5. For each valid item call `verify_connection` if fallback budget remains. `verified` is its answer; budget exhausted or `InferenceError` means `verified = False`.
6. Create the row with `get_or_create` on `(creator, target, kind, source_url)`:
   - `provenance="model"`, `evidence_quote=quote`, `source_check="quote_found"`, `source_checked_at=now`
   - `status="accepted"` only if `verified and kind in AUTO_ACCEPT_KINDS and settings.ORTIDA_AUTO_ACCEPT`; otherwise `"candidate"`
   - `reviewed_on=None`, `reviewed_by=""`, `is_high_risk=False`, `confidence_score=None`
   - `discovered_by_model` = the extraction model name
   - `summary` = `f'{creator.display_name}: "{quote}"'` cut to 1,200 characters. Do not ask the model for a summary.
   - `source_locator="Post text"`, `evidence_basis="post"` (or `"publisher"` for platform `web`)
7. Set `pipeline_status = "mapped"` if any row was created, else `"routed_primary"`.

The pipeline creates no `TargetConnection` rows. Remove that branch.

Add to `settings.py`: `ORTIDA_AUTO_ACCEPT = os.environ.get("ORTIDA_AUTO_ACCEPT") == "1"`. Default is off.

### 6.6 Forwarded posts

Add `forwarded: bool = False` to `ScrapedPost`. In `parse_telegram_channel` skip items where `item.forwarded` is true.

### 6.7 Tests

Copy `docs/audit/golden-cases.json` to `tests/fixtures/golden_cases.json`. New file `tests/test_extraction_golden.py`:

- A fixture creates the `targets` and `profiles` from the JSON.
- One parametrised test over `cases`. For each case: create the `SocialPostIngest`; monkeypatch `ai_router.extract_connections` to return `extract_output["connections"]` (or raise `InferenceError` when `extract_raises`), and `ai_router.verify_connection` to return `verify_supported` (default `True`); apply `settings` overrides; run the pipeline for that post; then assert every key in `expect`:
  - `connections`: the set of created rows equals the listed rows, comparing every field given
  - `rejected_reasons`: equals the `"rejected"` values stored on the post
  - `creator_risk_level`, `all_target_risk_levels_unchanged`, `profile_count_unchanged`, `post_status`
  - `rule_candidate_slugs_must_not_include`: call `extract_rule_based_structure` and check
  - `connection_count_after_second_run`: run the same post twice
- `test_validate_extracted_order`: one direct call per reason code in the table in 6.3.
- `test_forwarded_telegram_post_is_skipped`: HTML with two `tgme_widget_message` blocks, one containing an element with class `tgme_widget_message_forwarded_from`; `parse_telegram_channel` returns one post.

Rewrite the three routing tests in `tests/test_ai_routing_pipeline.py` to the new functions. Keep the cost-calculation assertions.

Done when: all 16 golden cases pass; `grep -n "TargetConnection.objects.create\|CreatorPreviewProfile.objects.create\|CreatorPreviewTarget.objects.create" ortida/core/pipeline.py` shows matches only inside `seed_expanded_network` and `_sync_artifact_rounds`.

## Step 7 — Clean the seed code (F08)

File: `ortida/core/pipeline.py`, function `seed_expanded_network` and `_sync_artifact_rounds`.

1. Delete the `multi_year_posts_spec` list and its loop (paraphrased post text).
2. Delete the block that creates a `CreatorPreviewSourceReview` with `items_checked=64`.
3. Monitors are created with `status="unchecked"` and without `checked_at` / `succeeded_at`.
4. Rows from `connections_spec` and the target-connection spec: `provenance="seed"`, `status="candidate"`, `discovered_by_model=""`, `confidence_score=None`, `is_high_risk=False`.
5. Rows from `_sync_artifact_rounds`: `provenance="human"`, `status="reviewed"`, `discovered_by_model=""`, `confidence_score=None`.
6. Remove the profile risk upgrade loop that uses `PROFILE_METADATA_CATALOG` risk values (keep category and specialty).

Tests — add to `tests/test_review_state.py`:

- `test_seed_creates_no_public_or_fabricated_rows`: after `pipeline.seed_expanded_network()`: no connection with `provenance="seed"` is public; no review with `items_checked=64`; no monitor with status `available`; no `SocialPostIngest` rows; no profile with risk other than `none`.

Done when: test passes.

## Step 8 — Review queue for staff (F14)

Files: `ortida/core/admin_dashboard.py`, `templates/admin_dashboard.html`, `ortida/core/review.py`.

1. `review.py`: `def decide(table: str, slug: str, decision: str, user) -> None`. `table` is `"creator"` or `"target"`; `decision` is `"accept"` or `"reject"`. Accept sets `status="reviewed"`, `reviewed_by=user.get_username()`, `reviewed_on=today`. Reject sets `status="rejected"`, `reviewed_by=...`, `reviewed_on=None`. Any other value raises `ValueError`.
2. In `admin_dashboard` POST handling add `action == "review"` reading `table`, `slug`, `decision` and calling `decide`.
3. In `collect_admin_metrics` add `review_queue`: the 50 oldest `candidate` rows from both tables with creator/source, target, kind, `evidence_quote`, `summary`, `source_url`, `provenance`.
4. In the template add a "Review queue" section: one row per item, the quote, a link to the source that opens in a new tab, and two buttons in a CSRF-protected form.

Tests — add to `tests/test_admin_analytics.py`:

- `test_review_accept_makes_record_public`: staff POST with `decision=accept`; row is `reviewed`, `reviewed_by` is the username, and it now appears in `creator_map.preview_records()`.
- `test_review_reject_hides_record`: row is `rejected` and absent from `preview_records()`.
- `test_review_requires_staff`: anonymous POST returns 404 and changes nothing.

Done when: tests pass.

## Step 9 — Invariant check command (F18)

New command `ortida/core/management/commands/audit_preview.py`. It prints one line per violation as `CODE slug detail` and exits with status 1 if there is any, 0 otherwise.

| Code | Violation |
| --- | --- |
| `A1` | public row with provenance `model` or `rules` and empty `evidence_quote` |
| `A2` | public row with provenance `model` whose normalised `evidence_quote` is not inside the normalised `raw_text` of the `SocialPostIngest` with the same `source_url` (or no such post exists) |
| `A3` | row with `reviewed_on` set, provenance not `human`, and empty `reviewed_by` |
| `A4` | row with provenance `human` and non-empty `discovered_by_model` |
| `A5` | profile with `risk_level` other than `none` |
| `A6` | connection with `is_high_risk=True` and empty `reviewed_by` |
| `A7` | source review with `items_checked=64` and note starting `Multi-year` |
| `A8` | monitor with status `available` and empty `latest_hash` |
| `A9` | public row with status `accepted` whose kind is not in `AUTO_ACCEPT_KINDS` |

Tests — new file `tests/test_audit_preview.py`:

- One test per code: build the smallest data that violates it, run `call_command("audit_preview")`, assert `SystemExit` code 1 and that the code appears in the output.
- `test_audit_passes_on_committed_snapshot`: `sync_preview_snapshot()` on the regenerated version 2 snapshot, then the command exits 0. **This test is the proof that the shipped data is clean.**

`tools/check.ps1` needs no change: its `pytest -q` line already runs this file.

Done when: tests pass.

## Step 10 — Source re-check command (F07, F13, F19)

New module `ortida/core/source_check.py` and command `check_connection_sources`.

```python
def check_connection(connection, *, fetch_fn=preview_sources.public_fetch) -> str
```

1. If `source_url` is not a Telegram post URL (`https://t.me/s/<channel>/<number>`): return `"unsupported"`.
2. Fetch it. Parse with `preview_sources.telegram_posts(html, channel)`. If the post key is missing: `"not_found"`.
3. If `evidence_quote` is set: `"quote_found"` if the normalised quote is in the normalised post text, else `"not_found"`.
4. If there is no quote: `"target_named"` if the target's normalised display name, slug or an alias is in the normalised post text or links, else `"not_found"`.

The command takes `--limit N` (default 50), checks rows with the oldest `source_checked_at` first, saves `source_check` and `source_checked_at`, and for a public row with provenance `model` that returns `"not_found"` sets `status="candidate"`. It never changes `human` rows' status; it only records the result. It prints a count per result.

Tests — new file `tests/test_source_check.py`, all with a fake `fetch_fn` returning small HTML:

- quote present → `quote_found`; quote absent → `not_found`; post missing → `not_found`; Instagram URL → `unsupported` and `fetch_fn` not called; no quote but target named → `target_named`.
- `test_model_row_demoted_when_quote_disappears`; `test_human_row_status_unchanged`.

Done when: tests pass. Do not run this command against the network.

## Step 11 — Smaller fixes (F16, F21)

1. `pipeline.run_pipeline`: order monitors by `next_check_at` before the `[:30]` slice. Delete the hardcoded `archive_queries` block.
2. `ai_router.MODEL_PRICING`: set `gemini-3.5-flash-lite` to input `0.30`, output `2.50`, cached `0.03`; `gemini-3.1-flash-lite` to `0.25`, `1.50`, `0.025`; `gemini-3.8-flash` to `0.75`, `3.75`, `0.075`; `gemini-4-hydrogen` to `1.50`, `7.50`, `0.075`. Add a comment: `# USD per 1M tokens, Google pricing page, checked 2026-11-16`. Update the cost assertions in tests to the new numbers.
3. CSV export of the ledger: new view at `/{locale}/connections.csv` using the same filtered records as the ledger page. Columns: `id, source, target, kind, status, provenance, source_date, reviewed_on, evidence_quote, source_url`. Prefix any cell that starts with `=`, `+`, `-` or `@` with a single quote. Link to it from the ledger page.

Tests: `test_monitors_processed_in_due_order`; `test_cost_uses_current_prices`; `test_csv_export_public_only_and_escaped` (a candidate row is absent; a summary starting with `=` is escaped).

Done when: tests pass.

## Step 12 — Documents and final report

1. PLAN.md, DESIGN.md §2.1 and TRACKER.md: add a short section describing the automated pipeline as it now works (statuses, provenance, quote check, review queue, auto-accept off by default). Add a new tracker task `ORT-025 — Connection accuracy fixes` with status IN_REVIEW.
2. README.md: document `backfill_review_state`, `audit_preview`, `check_connection_sources`, `ORTIDA_AUTO_ACCEPT`.
3. Write `docs/audit/fix-report.md`:
   - test count before and after
   - one line per step: commit hash, tests added
   - every existing test you rewrote and why
   - output of `uv run --frozen python manage.py audit_preview` on the local database
   - counts from the regenerated snapshot: public / candidate / rejected, per provenance
   - what you could not do
   - items for the owner: the two watchlisted targets that still carry a risk level; 76 candidates waiting in the review queue; duplicate targets (`uzum*`, `taps*`) not merged

## Not part of this job

Do not do these; list them as open in the report: Instagram or video access (F17), Railway service settings (F15), merging duplicate targets (F10), account attribution records (F11 second half), brand and agency pages (F23), public "report a problem" form (F25), running the real model on a labelled sample (audit section 6).

## Final acceptance

All of these must be true before you say the job is finished:

1. `.\tools\check.ps1` passes.
2. `uv run --frozen python manage.py audit_preview` exits 0 on a database freshly loaded with `sync_deployed_preview`.
3. All 16 golden cases pass.
4. On the local server: `/en/creators/kurbanoff-net` has no risk pill and no founder credit for Click, Payme or Uzum Bank; `/en/map` loads; `/en/connections.csv` downloads.
5. `git status` is clean and every step has its own commit on `fix/connection-accuracy`.
6. `docs/audit/fix-report.md` exists and is complete.
