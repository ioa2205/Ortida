# Connection accuracy fix report

Branch: `fix/connection-accuracy` (from `main` at `316fefd`).

## Test count before and after

- Baseline before Step 1 (`main` `316fefd`): **361 passed, 4 subtests passed** (`.\tools\check.ps1`)
- Final after Step 12: **420 passed, 4 subtests passed** (`.\tools\check.ps1`, exit 0; `audit_preview` exited 0 on local PostgreSQL snapshot)

## Step-by-step commits and tests added

1. Step 1 (`992dbc4` — Step 1: Add status, provenance and evidence fields): added `tests/test_review_state.py::test_legacy_state_table` (6 cases), `test_new_connection_defaults_are_not_public` (total 368 passed, 4 subtests).
2. Step 2 (`69f2c99` — Step 2: Backfill existing data and stop false labels): added `tests/test_review_state.py::test_backfill_on_committed_snapshot`, `test_backfill_is_idempotent`, `test_snapshot_v2_round_trip` (total 371 passed, 4 subtests).
3. Step 3 (`bed9c46` — Step 3: Show only public records, and say what they are): added `tests/test_public_visibility.py::test_candidate_and_rejected_are_hidden`, `test_target_with_only_candidate_edges_is_not_a_node`, `test_record_page_404_for_candidate`, `test_auto_fields_not_shown` (total 375 passed, 4 subtests).
4. Step 4 (`87f909e` — Step 4: Remove automatic risk labels): no new test functions added; verified automatic risk removal via updated `tests/test_ai_routing_pipeline.py` assertions (total 375 passed, 4 subtests). Note: the Step 4 plan test note for `new_fin_blogger` (`no profile, no connection`) depended on Step 6 removing profile auto-creation and rules-only edge creation, so that assertion was completed in Step 6.
5. Step 5 (`369a312` — Step 5: Shared relation rules, no coercion): added `tests/test_creator_preview.py::test_import_sets_human_provenance`, `test_import_rejects_model_fields` (total 377 passed, 4 subtests).
6. Step 6 (`3630477` — Step 6: New extraction with verbatim quotes and verification): added `tests/test_extraction_golden.py::test_golden_extraction_cases` (16 cases `G01`–`G16`), `test_validate_extracted_order`, `test_forwarded_telegram_post_is_skipped` (total 395 passed, 4 subtests).
7. Step 7 (`29a7a49` — Step 7: Clean the seed code): added `tests/test_review_state.py::test_seed_creates_no_public_or_fabricated_rows` (total 396 passed, 4 subtests).
8. Step 8 (`33155e9` — Step 8: Review queue for staff): added `tests/test_admin_analytics.py::test_review_accept_makes_record_public`, `test_review_reject_hides_record`, `test_review_requires_staff` (total 399 passed, 4 subtests).
9. Step 9 (`b7dd262` — Step 9: Invariant check command): added `tests/test_audit_preview.py::test_audit_a1_public_model_or_rules_without_quote` through `test_audit_a9_accepted_non_auto_accept_kind` and `test_audit_passes_on_committed_snapshot` (10 tests; total 409 passed, 4 subtests). Also updated `backfill_review_state()` to clear `reviewed_on` on unreviewed non-human rows (`reviewed_by == ""`) and re-exported `ortida/core/snapshots/creator_network.json` so invariant `A3` holds across all 121 candidate rows.
10. Step 10 (`ee2b548` — Step 10: Source re-check command): added `tests/test_source_check.py::test_check_connection_quote_present_returns_quote_found`, `test_check_connection_quote_absent_returns_not_found`, `test_check_connection_post_missing_returns_not_found`, `test_check_connection_instagram_url_unsupported_without_fetch`, `test_check_connection_no_quote_target_named_in_text_or_link`, `test_model_row_demoted_when_quote_disappears`, `test_human_row_status_unchanged`, `test_check_connection_sources_oldest_first_and_limit` (8 tests; total 417 passed, 4 subtests).
11. Step 11 (`5cc13e5` — Step 11: Smaller fixes): added `tests/test_ai_routing_pipeline.py::test_monitors_processed_in_due_order`, `test_cost_uses_current_prices`, `tests/test_public_visibility.py::test_csv_export_public_only_and_escaped` (3 tests; total 420 passed, 4 subtests).
12. Step 12 (documentation & final report): updated `PLAN.md`, `DESIGN.md`, `TRACKER.md` (`ORT-025`), `README.md`, and `docs/audit/fix-report.md`.

## Rewritten existing tests and why

1. `tests/test_admin_analytics.py::test_analytics_middleware_and_beacon_api` (Step 3): fixture connection explicitly created with `status="reviewed", provenance="human"` because new connections now default to `status="candidate"` and candidate rows are hidden from `/en/map`.
2. `tests/test_admin_analytics.py::test_admin_dashboard_metrics_ai_costs_and_interactive_actions` (Step 7): updated `top_high_risk_connections == []` and `flagged_connections_total == 0` because `seed_expanded_network()` no longer marks seeded connections `is_high_risk=True` automatically; verified `exp-timur-imarat` still appears in `top_connections`.
3. `tests/test_creator_preview.py::test_hosted_preview_serves_public_routes_and_keeps_research_private` (Step 3): fixture connection explicitly set to `status="reviewed", provenance="human"` because only public records are exposed on hosted routes.
4. `tests/test_creator_preview.py::test_map_and_profiles_show_the_same_source_record` (Step 3): manifest imports without `reviewed_on` now enter as `status="candidate"`; updated test to verify `/en/map` hides unreviewed imports and shows them once marked `reviewed`.
5. `tests/test_creator_preview.py::test_founder_credit_requires_evidence_and_filters_separately` (Steps 3, 5): updated to assert that an import with `reviewed_on` gets `(provenance="human", status="reviewed")` without manual DB mutation.
6. `tests/test_preview_refresh.py::test_shared_pages_show_grouped_evidence_and_real_coverage` (Step 3): fixture connections explicitly created with `status="reviewed", provenance="human"` so public shared pages and `/en/connections` include them.
7. `tests/test_ai_routing_pipeline.py::test_tiered_routing_primary_flash_lite_for_routine_post` (Steps 6, 11): rewritten to stub `ai_router.extract_connections` and `ai_router.verify_connection` for the new schema/flow (`status="candidate"`, `provenance="model"`), and updated expected primary cost from `Decimal("0.000066")` to `Decimal("0.000420")` matching Step 11 `MODEL_PRICING`.
8. `tests/test_ai_routing_pipeline.py::test_tiered_routing_direct_fallback_flash_38_for_imarat_scandal` (Step 6): rewritten from `_invoke_gemini` + automatic high-risk escalation to `extract_connections` + `verify_connection`, asserting quote-backed `candidate` output with `is_high_risk=False` and unchanged profile/target risk.
9. `tests/test_ai_routing_pipeline.py::test_tiered_routing_low_confidence_escalation_and_primary_failure` (Step 6): rewritten from confidence-score escalation + `rules-only` fallback to verifying `InferenceError` leaves the post `queued` (`routing_reason="model_error"`) with no connections created.
10. `tests/test_ai_routing_pipeline.py::test_scrapers_parse_all_platforms_and_ingest` (Step 6): updated rule-triage check from old `relations` rule dict to `candidate_targets` slug-nomination set.
11. `tests/test_ai_routing_pipeline.py::test_pipeline_seed_and_cli_execution_builds_expanded_and_high_risk_graph` (Steps 4, 6, 7): removed assertions expecting automatic target `high_risk` creation, creator `risk_level` upgrades, auto-created profiles for unknown authors, and rules-only edges when `use_ai=False`; updated to assert `new_fin_blogger` creates no profile/connection and `map_context()` contains no `exp-` seed or `is_high_risk` rows.
12. `tests/test_ai_routing_pipeline.py::test_source_url_verification_cyrillic_slug_and_telegram_search` (Step 6): removed assertion on deleted `_merge_with_rules` while preserving `_safe_entity_slug`, `_is_noisy_mention_handle`, `search_telegram_channel`, and `is_verified_source_url` checks.

## Local `audit_preview` verification output

Loaded snapshot on local PostgreSQL (`127.0.0.1:55432/ortida`):

```text
Synchronized preview database: {'profiles': 41, 'targets': 176, 'connections': 229, 'target_connections': 45, 'monitors': 112, 'source_reviews': 77, 'ingested_posts': 169, 'ai_logs': 114}
```

Command `uv run --frozen python manage.py audit_preview`:
- Exit code: `0`
- Output: empty (0 violations across `A1`–`A9`).

## Regenerated v2 snapshot counts (`ortida/core/snapshots/creator_network.json`)

Snapshot metadata: `schema_version: 2`, `41` profiles (`risk_level="none"`), `176` targets, `112` monitors, `77` source reviews, `169` ingested posts, `114` AI logs, `7` pipeline runs.

| Table | Status bucket | `human` | `seed` | `model` | `rules` | Total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `CreatorPreviewConnection` (`connections`) | Public (`reviewed`) | 153 | 0 | 0 | 0 | 153 |
| `CreatorPreviewConnection` (`connections`) | Public (`accepted`) | 0 | 0 | 0 | 0 | 0 |
| `CreatorPreviewConnection` (`connections`) | `candidate` | 0 | 41 | 30 | 5 | 76 |
| `CreatorPreviewConnection` (`connections`) | `rejected` | 0 | 0 | 0 | 0 | 0 |
| `TargetConnection` (`target_connections`) | Public (`reviewed` / `accepted`) | 0 | 0 | 0 | 0 | 0 |
| `TargetConnection` (`target_connections`) | `candidate` | 0 | 24 | 21 | 0 | 45 |
| `TargetConnection` (`target_connections`) | `rejected` | 0 | 0 | 0 | 0 | 0 |
| **Combined** | **All statuses** | **153** | **65** | **51** | **5** | **274** |

## What was not done / Out of scope for this job

Per the audit fix plan and rules, the following were intentionally excluded or remain open:
- Calling the real Gemini API on a labelled post sample (audit section 6).
- Running `check_connection_sources` against live external Telegram URLs.
- Pushing code, deploying to Railway, modifying Railway service settings (`F15`), or touching the production database.
- Instagram or video access (`F17`).
- Merging duplicate targets (`F10`).
- Account attribution records (`F11` second half).
- Brand and agency pages (`F23`).
- Public "report a problem" form (`F25`).

## Items for the owner

1. **Watchlisted targets still carrying a risk level**: three `WATCHLISTED_ENTITIES` targets in the snapshot retain non-`none` `risk_level` values pending owner review (`iman-invest`: `investigated`, `imarat-development`: `investigated`, `fin-signal-ring`: `high_risk`; note `konkurs-promo-syndicate` is not present in the shipped snapshot because legacy noisy-target cleanup removed it).
2. **Candidate backlog in the review queue**: **76** `CreatorPreviewConnection` candidates (41 `seed`, 30 `model`, 5 `rules`) plus **45** `TargetConnection` candidates (24 `seed`, 21 `model`) — **121** total candidates — await triage in the staff review queue on `/{locale}/admin-dashboard` (which surfaces the 50 oldest items per page).
3. **Unmerged duplicate targets (`F10`)**:
   - `taps*` group: `taps` (`taps`), `taps-blog` (`Taps Blog`), `taps_blog` (`taps_blog`), `tapsuz` (`taps.uz`)
   - `uzum*` group: `uzum` (`Uzum`), `uzum-bank` (`Uzum Bank`), `uzum-group` (`Uzum Group`), `uzum-karta` (`Uzum Karta`), `uzum-market` (`Uzum Market`), `uzum-tezkor` (`Uzum Tezkor`)
