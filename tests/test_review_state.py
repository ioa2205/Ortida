import datetime as dt
import json
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

from ortida.core import pipeline
from ortida.core.management.commands.sync_deployed_preview import (
    export_preview_snapshot,
    sync_preview_snapshot,
)
from ortida.core.models import (
    PUBLIC_STATUSES,
    AIUsageLog,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewSourceReview,
    CreatorPreviewTarget,
    PipelineRunLog,
    SocialPostIngest,
    TargetConnection,
)
from ortida.core.review import backfill_review_state, legacy_state

FIXTURE_V1 = Path(__file__).resolve().parent / "fixtures" / "creator_network_v1.json"


@pytest.mark.parametrize(
    ("slug", "discovered_by_model", "confidence_score", "source_title", "expected"),
    [
        ("exp-troll-uzum", "gemini-3.5-flash-lite", 0.96, "", ("seed", "candidate")),
        ("momin-live-uzcard", "", None, "", ("human", "reviewed")),
        ("bek-vines-itv-film-premiere", "gemini-3.5-flash-lite", 0.94, "", ("human", "reviewed")),
        ("kurbanoff-net-click-x", "gemini-3.5-flash-lite", 0.78, "", ("model", "candidate")),
        ("abdukarim-x", "rules-only", 0.78, "", ("rules", "candidate")),
        ("tc-1", "gemini-3.8-flash", 0.95, "Verified ecosystem mapping · PDP", ("seed", "candidate")),
    ],
)
def test_legacy_state_table(slug, discovered_by_model, confidence_score, source_title, expected):
    assert legacy_state(slug, discovered_by_model, confidence_score, source_title) == expected


@pytest.mark.django_db
def test_new_connection_defaults_are_not_public():
    creator = CreatorPreviewProfile.objects.create(
        slug="sample-creator",
        display_name="Sample Creator",
        platform="telegram",
        handle="samplecreator",
        source_title="Sample channel",
        source_url="https://t.me/s/samplecreator",
        checked_on=dt.date(2026, 11, 16),
    )
    target = CreatorPreviewTarget.objects.create(
        slug="sample-target",
        display_name="Sample Target",
        kind="brand",
    )
    conn = CreatorPreviewConnection.objects.create(
        slug="sample-conn",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Sample summary.",
        source_title="Sample post",
        source_url="https://t.me/s/samplecreator/1",
    )
    assert conn.status == "candidate"
    assert conn.status not in PUBLIC_STATUSES


def _assert_snapshot_clean_counts():
    assert CreatorPreviewConnection.objects.filter(status="reviewed", provenance="human").count() == 153
    assert CreatorPreviewConnection.objects.filter(provenance="seed").count() == 41
    assert CreatorPreviewConnection.objects.filter(provenance__in=["model", "rules"]).count() == 35
    assert CreatorPreviewConnection.objects.filter(status__in=PUBLIC_STATUSES).count() == 153
    assert TargetConnection.objects.filter(status__in=PUBLIC_STATUSES).count() == 0
    assert CreatorPreviewProfile.objects.exclude(risk_level="none").count() == 0
    assert CreatorPreviewConnection.objects.filter(is_high_risk=True).count() == 0
    assert not CreatorPreviewConnection.objects.filter(status="reviewed").exclude(discovered_by_model="").exists()
    assert not TargetConnection.objects.filter(status="reviewed").exclude(discovered_by_model="").exists()
    assert CreatorPreviewSourceReview.objects.filter(items_checked=64, note__startswith="Multi-year").count() == 0
    assert CreatorPreviewMonitor.objects.filter(status="available", latest_hash="").count() == 0
    kurbanoff_click = CreatorPreviewConnection.objects.get(
        creator_id="kurbanoff-net",
        target_id="click",
        kind="founding",
    )
    assert kurbanoff_click.status == "candidate"


@pytest.mark.django_db
def test_backfill_on_committed_snapshot():
    sync_preview_snapshot(FIXTURE_V1)
    _assert_snapshot_clean_counts()


@pytest.mark.django_db
def test_backfill_is_idempotent():
    sync_preview_snapshot(FIXTURE_V1)
    creator = CreatorPreviewProfile.objects.first()
    target = CreatorPreviewTarget.objects.first()
    creator.risk_level = "investigated"
    creator.save(update_fields=["risk_level"])
    rejected = CreatorPreviewConnection.objects.create(
        slug="manual-rejected-row",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Rejected manually.",
        source_title="Manual check",
        source_url="https://t.me/s/manual/999",
        status="rejected",
        reviewed_by="editor",
    )
    first = backfill_review_state()
    assert sum(first.values()) > 0
    second = backfill_review_state()
    assert sum(second.values()) == 0
    rejected.refresh_from_db()
    assert rejected.reviewed_by == "editor"
    assert rejected.status == "rejected"

    out = StringIO()
    call_command("backfill_review_state", stdout=out)
    assert "Backfilled review state:" in out.getvalue()


@pytest.mark.django_db
def test_snapshot_v2_round_trip(tmp_path):
    sync_preview_snapshot(FIXTURE_V1)
    export_path = tmp_path / "snapshot_v2.json"
    export_preview_snapshot(export_path)
    exported = json.loads(export_path.read_text(encoding="utf-8"))
    assert exported["schema_version"] == 2

    AIUsageLog.objects.all().delete()
    PipelineRunLog.objects.all().delete()
    SocialPostIngest.objects.all().delete()
    CreatorPreviewSourceReview.objects.all().delete()
    CreatorPreviewMonitor.objects.all().delete()
    TargetConnection.objects.all().delete()
    CreatorPreviewConnection.objects.all().delete()
    CreatorPreviewTarget.objects.update(parent_target=None)
    CreatorPreviewTarget.objects.all().delete()
    CreatorPreviewProfile.objects.all().delete()

    sync_preview_snapshot(export_path)
    _assert_snapshot_clean_counts()


@pytest.mark.django_db
def test_seed_creates_no_public_or_fabricated_rows():
    pipeline.seed_expanded_network()

    assert not CreatorPreviewConnection.objects.filter(provenance="seed", status__in=PUBLIC_STATUSES).exists()
    assert not TargetConnection.objects.filter(provenance="seed", status__in=PUBLIC_STATUSES).exists()
    assert not CreatorPreviewSourceReview.objects.filter(items_checked=64).exists()
    assert not CreatorPreviewMonitor.objects.filter(status="available").exists()
    assert not SocialPostIngest.objects.exists()
    assert not CreatorPreviewProfile.objects.exclude(risk_level="none").exists()


