import datetime as dt
import hashlib
import json
from pathlib import Path

import pytest

from ortida.core import ai_router, pipeline, preview_gemini, scrapers
from ortida.core.models import (
    CreatorPreviewConnection,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
    SocialPostIngest,
)

GOLDEN_DATA = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "golden_cases.json").read_text(encoding="utf-8"),
)
CASES = GOLDEN_DATA["cases"]
CASES_BY_ID = {case["id"]: case for case in CASES}


@pytest.fixture
def golden_catalog(db):
    targets = {}
    for item in GOLDEN_DATA["targets"]:
        targets[item["slug"]] = CreatorPreviewTarget.objects.create(
            slug=item["slug"],
            display_name=item["display_name"],
            kind=item["kind"],
            aliases=item.get("aliases", []),
        )
    profiles = {}
    for item in GOLDEN_DATA["profiles"]:
        platform = item["platform"]
        handle = item["handle"]
        source_url = (
            f"https://t.me/s/{handle}"
            if platform == "telegram"
            else f"https://www.instagram.com/{handle}/"
        )
        profiles[item["slug"]] = CreatorPreviewProfile.objects.create(
            slug=item["slug"],
            display_name=item["display_name"],
            platform=platform,
            handle=handle,
            source_title=f"{platform.title()} · @{handle}",
            source_url=source_url,
            checked_on=dt.date(2026, 11, 16),
        )
    return {"targets": targets, "profiles": profiles}


@pytest.mark.django_db
@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_golden_extraction_cases(case, golden_catalog, monkeypatch, settings):
    source_case = CASES_BY_ID[case["repeat_of"]] if "repeat_of" in case else case
    expect = case["expect"]

    for key, val in source_case.get("settings", {}).items():
        setattr(settings, key, val)
    for key, val in case.get("settings", {}).items():
        setattr(settings, key, val)
    if source_case.get("use_ai", True):
        settings.GEMINI_API_KEY = "test-key"

    creator = golden_catalog["profiles"].get(source_case["creator"]) if source_case.get("creator") else None
    post = SocialPostIngest.objects.create(
        platform=source_case["platform"],
        creator=creator,
        author_handle=source_case.get("author_handle") or (creator.handle if creator else ""),
        source_url=source_case["source_url"],
        raw_text=source_case["text"],
        mentioned_handles=source_case.get("mentions", []),
        content_hash=hashlib.sha256(source_case["text"].encode("utf-8")).hexdigest(),
    )

    if source_case.get("extract_raises"):
        def fake_extract(*args, **kwargs):
            raise preview_gemini.InferenceError("Simulated extraction failure")
    else:
        extracted_list = list(source_case.get("extract_output", {}).get("connections", []))

        def fake_extract(*args, **kwargs):
            return extracted_list

    verify_answer = bool(source_case.get("verify_supported", True))

    def fake_verify(*args, **kwargs):
        return verify_answer

    monkeypatch.setattr(ai_router, "extract_connections", fake_extract)
    monkeypatch.setattr(ai_router, "verify_connection", fake_verify)

    before_target_risks = dict(CreatorPreviewTarget.objects.values_list("slug", "risk_level"))
    profile_count_before = CreatorPreviewProfile.objects.count()

    use_ai = source_case.get("use_ai", True)
    pipeline.run_pipeline(
        platforms=[source_case["platform"]],
        auto_map=True,
        use_ai=use_ai,
        fetch_fn=lambda *args, **kwargs: (200, b"", "text/html"),
    )

    if "connection_count_after_second_run" in expect:
        post.refresh_from_db()
        post.pipeline_status = SocialPostIngest.PipelineStatus.QUEUED
        post.save(update_fields=["pipeline_status"])
        pipeline.run_pipeline(
            platforms=[source_case["platform"]],
            auto_map=True,
            use_ai=use_ai,
            fetch_fn=lambda *args, **kwargs: (200, b"", "text/html"),
        )
        assert (
            CreatorPreviewConnection.objects.filter(source_url=post.source_url).count()
            == expect["connection_count_after_second_run"]
        )

    post.refresh_from_db()

    if "connections" in expect:
        actual_rows = list(
            CreatorPreviewConnection.objects.filter(source_url=post.source_url).order_by("slug"),
        )
        expected_rows = expect["connections"]
        assert len(actual_rows) == len(expected_rows)
        actual_comparable = sorted(
            [
                {
                    key: (row.target_id if key == "target" else getattr(row, key))
                    for key in exp
                }
                for row, exp in zip(actual_rows, expected_rows, strict=True)
            ],
            key=lambda item: (item.get("target", ""), item.get("kind", "")),
        )
        expected_comparable = sorted(
            expected_rows,
            key=lambda item: (item.get("target", ""), item.get("kind", "")),
        )
        assert actual_comparable == expected_comparable

    if "rejected_reasons" in expect:
        actual_rejected = [
            entry["rejected"] for entry in post.extracted_connections if "rejected" in entry
        ]
        assert actual_rejected == expect["rejected_reasons"]

    if "creator_risk_level" in expect:
        assert CreatorPreviewProfile.objects.get(slug=source_case["creator"]).risk_level == expect["creator_risk_level"]

    if expect.get("all_target_risk_levels_unchanged"):
        assert dict(CreatorPreviewTarget.objects.values_list("slug", "risk_level")) == before_target_risks

    if expect.get("profile_count_unchanged"):
        assert CreatorPreviewProfile.objects.count() == profile_count_before

    if "post_status" in expect:
        assert post.pipeline_status == expect["post_status"]

    if "rule_candidate_slugs_must_not_include" in expect:
        rule_result = ai_router.extract_rule_based_structure(
            source_case["text"],
            mentions=source_case.get("mentions", []),
        )
        for forbidden_slug in expect["rule_candidate_slugs_must_not_include"]:
            assert forbidden_slug not in rule_result["candidate_targets"]


@pytest.mark.django_db
def test_validate_extracted_order():
    uzcard = CreatorPreviewTarget.objects.create(slug="uzcard", display_name="UZCARD", kind="brand")
    post_text = "Bugun UZCARD bilan zo'r hamkorlik e'lon qilamiz, batafsil ko'ring!"

    assert ai_router.validate_extracted(
        {
            "kind": "bad_kind",
            "stance": "criticism",
            "subject_is_author": False,
            "quote": "no",
        },
        post_text=post_text,
        mentions=[],
        target=None,
    ) == "invalid_kind"

    assert ai_router.validate_extracted(
        {
            "kind": "none",
            "stance": "criticism",
            "subject_is_author": False,
            "quote": "no",
        },
        post_text=post_text,
        mentions=[],
        target=None,
    ) == "stance_not_relationship"

    assert ai_router.validate_extracted(
        {
            "kind": "promotion",
            "stance": "promotes",
            "subject_is_author": False,
            "quote": "no",
        },
        post_text=post_text,
        mentions=[],
        target=None,
    ) == "subject_not_author"

    assert ai_router.validate_extracted(
        {
            "kind": "promotion",
            "stance": "promotes",
            "subject_is_author": True,
            "quote": "Bugun",
        },
        post_text=post_text,
        mentions=[],
        target=None,
    ) == "quote_too_short"

    assert ai_router.validate_extracted(
        {
            "kind": "promotion",
            "stance": "promotes",
            "subject_is_author": True,
            "quote": "Completely invented quote not in post",
        },
        post_text=post_text,
        mentions=[],
        target=None,
    ) == "quote_not_in_text"

    assert ai_router.validate_extracted(
        {
            "kind": "promotion",
            "stance": "promotes",
            "subject_is_author": True,
            "quote": "Bugun UZCARD bilan zo'r hamkorlik",
        },
        post_text=post_text,
        mentions=[],
        target=None,
    ) == "target_unresolved"

    assert ai_router.validate_extracted(
        {
            "kind": "promotion",
            "stance": "promotes",
            "subject_is_author": True,
            "quote": "Bugun hamkorlik e'lon qilamiz",
        },
        post_text="Bugun hamkorlik e'lon qilamiz!",
        mentions=[],
        target=uzcard,
    ) == "target_not_in_text"

    assert ai_router.validate_extracted(
        {
            "kind": "teaches_at",
            "stance": "promotes",
            "subject_is_author": True,
            "quote": "Bugun UZCARD bilan zo'r hamkorlik",
        },
        post_text=post_text,
        mentions=[],
        target=uzcard,
    ) == "incompatible_target_kind"

    assert ai_router.validate_extracted(
        {
            "kind": "promotion",
            "stance": "promotes",
            "subject_is_author": True,
            "quote": "Bugun UZCARD bilan zo'r hamkorlik",
        },
        post_text=post_text,
        mentions=[],
        target=uzcard,
    ) == ""


def test_forwarded_telegram_post_is_skipped():
    html = """
    <div class="tgme_widget_message" data-post="samplechan/101">
      <div class="tgme_widget_message_forwarded_from">Forwarded from Other</div>
      <div class="tgme_widget_message_text">Forwarded promo content</div>
      <a class="tgme_widget_message_date" href="https://t.me/samplechan/101"><time datetime="2026-11-10T10:00:00+00:00"></time></a>
    </div>
    <div class="tgme_widget_message" data-post="samplechan/102">
      <div class="tgme_widget_message_text">Original channel post content</div>
      <a class="tgme_widget_message_date" href="https://t.me/samplechan/102"><time datetime="2026-11-11T10:00:00+00:00"></time></a>
    </div>
    """
    posts = scrapers.parse_telegram_channel(html, "https://t.me/s/samplechan")
    assert len(posts) == 1
    assert posts[0].source_url == "https://t.me/s/samplechan/102"
    assert "Original channel post content" in posts[0].text
