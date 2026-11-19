"""Invariant check tests (A1-A9 and clean committed snapshot) for `audit_preview`."""

from __future__ import annotations

import datetime as dt
from io import StringIO

import pytest
from django.core.management import call_command

from ortida.core.management.commands.sync_deployed_preview import sync_preview_snapshot
from ortida.core.models import (
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewSourceReview,
    CreatorPreviewTarget,
    SocialPostIngest,
)


def _make_endpoints(suffix: str) -> tuple[CreatorPreviewProfile, CreatorPreviewTarget]:
    creator = CreatorPreviewProfile.objects.create(
        slug=f"audit-creator-{suffix}",
        display_name=f"Audit Creator {suffix}",
        platform="telegram",
        handle=f"auditcreator{suffix}",
        source_title="Telegram channel",
        source_url=f"https://t.me/s/auditcreator{suffix}",
        checked_on="2026-11-16",
    )
    target = CreatorPreviewTarget.objects.create(
        slug=f"audit-target-{suffix}",
        display_name=f"Audit Target {suffix}",
        kind="company",
    )
    return creator, target


def _run_audit_expecting_code(code: str, expected_slug: str = "") -> str:
    out = StringIO()
    with pytest.raises(SystemExit) as exc:
        call_command("audit_preview", stdout=out)
    assert exc.value.code == 1
    output = out.getvalue()
    assert code in output
    if expected_slug:
        assert expected_slug in output
    return output


@pytest.mark.django_db
def test_audit_a1_public_model_or_rules_without_quote():
    creator, target = _make_endpoints("a1")
    CreatorPreviewConnection.objects.create(
        slug="viol-a1",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Summary without quote",
        evidence_quote="",
        source_title="Post",
        source_url="https://t.me/s/auditcreatora1/1",
        status="accepted",
        provenance="model",
    )
    _run_audit_expecting_code("A1", "viol-a1")


@pytest.mark.django_db
def test_audit_a2_public_model_quote_not_in_post():
    creator, target = _make_endpoints("a2")
    source_url = "https://t.me/s/auditcreatora2/2"
    SocialPostIngest.objects.create(
        platform="telegram",
        creator=creator,
        author_handle=creator.handle,
        source_url=source_url,
        raw_text="Completely unrelated post content about weather",
        content_hash="a" * 64,
    )
    CreatorPreviewConnection.objects.create(
        slug="viol-a2",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Mismatched quote summary",
        evidence_quote="Quote not actually present in the post text",
        source_title="Post",
        source_url=source_url,
        status="accepted",
        provenance="model",
    )
    _run_audit_expecting_code("A2", "viol-a2")


@pytest.mark.django_db
def test_audit_a3_non_human_reviewed_on_without_reviewed_by():
    creator, target = _make_endpoints("a3")
    CreatorPreviewConnection.objects.create(
        slug="viol-a3",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Backdated review",
        source_title="Post",
        source_url="https://t.me/s/auditcreatora3/3",
        status="candidate",
        provenance="seed",
        reviewed_on=dt.date(2026, 11, 16),
        reviewed_by="",
    )
    _run_audit_expecting_code("A3", "viol-a3")


@pytest.mark.django_db
def test_audit_a4_human_row_with_discovered_by_model():
    creator, target = _make_endpoints("a4")
    CreatorPreviewConnection.objects.create(
        slug="viol-a4",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Human row with model tag",
        source_title="Post",
        source_url="https://t.me/s/auditcreatora4/4",
        status="reviewed",
        provenance="human",
        discovered_by_model="gemini-3.5-flash-lite",
        reviewed_on=dt.date(2026, 11, 16),
        reviewed_by="editor",
    )
    _run_audit_expecting_code("A4", "viol-a4")


@pytest.mark.django_db
def test_audit_a5_profile_with_non_none_risk_level():
    creator, _ = _make_endpoints("a5")
    creator.risk_level = "high_risk"
    creator.save(update_fields=["risk_level"])
    _run_audit_expecting_code("A5", creator.slug)


@pytest.mark.django_db
def test_audit_a6_high_risk_connection_without_reviewed_by():
    creator, target = _make_endpoints("a6")
    CreatorPreviewConnection.objects.create(
        slug="viol-a6",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Auto flagged connection",
        source_title="Post",
        source_url="https://t.me/s/auditcreatora6/6",
        status="candidate",
        provenance="seed",
        is_high_risk=True,
        reviewed_by="",
    )
    _run_audit_expecting_code("A6", "viol-a6")


@pytest.mark.django_db
def test_audit_a7_fabricated_multi_year_source_review():
    creator, _ = _make_endpoints("a7")
    CreatorPreviewSourceReview.objects.create(
        creator=creator,
        surface=CreatorPreviewSourceReview.Surface.TELEGRAM,
        from_on=dt.date(2021, 1, 1),
        through_on=dt.date(2026, 11, 16),
        status=CreatorPreviewSourceReview.Status.CHECKED,
        checked_on=dt.date(2026, 11, 16),
        items_checked=48,
        note="Multi-year 2022–2026 telegram archive & bio check completed.",
    )
    _run_audit_expecting_code("A7", str(creator.pk))


@pytest.mark.django_db
def test_audit_a10_public_missing_localized_summary():
    creator, target = _make_endpoints("a10")
    CreatorPreviewConnection.objects.create(
        slug="viol-a10",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Only English summary",
        summary_uz="",
        summary_ru="",
        source_title="Post",
        source_url="https://t.me/s/auditcreatora10/10",
        status="reviewed",
        provenance="human",
    )
    _run_audit_expecting_code("A10", "viol-a10")


@pytest.mark.django_db
def test_audit_a11_incompatible_kind_for_target():
    creator, target = _make_endpoints("a11")
    CreatorPreviewConnection.objects.create(
        slug="viol-a11",
        creator=creator,
        target=target,
        kind="award",
        summary="Award to company",
        summary_uz="Mukofot qaydi.",
        summary_ru="Запись премии.",
        source_title="Post",
        source_url="https://t.me/s/auditcreatora11/11",
        status="reviewed",
        provenance="human",
    )
    _run_audit_expecting_code("A11", "viol-a11")


@pytest.mark.django_db
def test_audit_a12_dead_mirror_url():
    creator, target = _make_endpoints("a12")
    CreatorPreviewConnection.objects.create(
        slug="viol-a12",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Mirror link",
        summary_uz="O‘zbekcha izoh.",
        summary_ru="Русское описание.",
        source_title="Post",
        source_url="https://salda.ws/video.php?id=abc123",
        status="reviewed",
        provenance="human",
    )
    _run_audit_expecting_code("A12", "viol-a12")


@pytest.mark.django_db
def test_audit_a8_available_monitor_without_hash():
    creator, _ = _make_endpoints("a8")
    CreatorPreviewMonitor.objects.create(
        url="https://t.me/s/auditcreatora8",
        creator=creator,
        platform="telegram",
        status="available",
        latest_hash="",
    )
    _run_audit_expecting_code("A8", "https://t.me/s/auditcreatora8")


@pytest.mark.django_db
def test_audit_a9_accepted_non_auto_accept_kind():
    creator, target = _make_endpoints("a9")
    source_url = "https://t.me/s/auditcreatora9/9"
    quote = "Men bu kompaniya asoschisiman"
    SocialPostIngest.objects.create(
        platform="telegram",
        creator=creator,
        author_handle=creator.handle,
        source_url=source_url,
        raw_text=f"Salom! {quote}.",
        content_hash="b" * 64,
    )
    CreatorPreviewConnection.objects.create(
        slug="viol-a9",
        creator=creator,
        target=target,
        kind="founding",
        summary=quote,
        evidence_quote=quote,
        source_title="Post",
        source_url=source_url,
        status="accepted",
        provenance="model",
    )
    _run_audit_expecting_code("A9", "viol-a9")


@pytest.mark.django_db
def test_audit_passes_on_committed_snapshot():
    sync_preview_snapshot()
    out = StringIO()
    try:
        call_command("audit_preview", stdout=out)
    except SystemExit as exc:
        pytest.fail(f"audit_preview exited with {exc.code}:\n{out.getvalue()}")
    assert out.getvalue().strip() == ""
