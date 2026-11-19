import datetime as dt
import json
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

from ortida.core import pipeline, review
from ortida.core.management.commands.sync_deployed_preview import (
    SNAPSHOT_PATH,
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
def test_deploy_keeps_review_decisions_made_in_production(django_user_model):
    sync_preview_snapshot(SNAPSHOT_PATH)
    reviewer = django_user_model.objects.create_user(username="editor", password="x-long-test-pass-2026")
    review.decide("target", "tc-kun-imarat-arrest-2026", "accept", reviewer)
    review.decide("creator", "exp-xushnudbek-imarat-2025", "reject", reviewer)

    # The next deploy loads the same snapshot, which still lists both rows as candidates.
    sync_preview_snapshot(SNAPSHOT_PATH)

    accepted = TargetConnection.objects.get(slug="tc-kun-imarat-arrest-2026")
    assert (accepted.status, accepted.reviewed_by) == ("reviewed", "editor")
    assert accepted.reviewed_on is not None
    assert accepted.status in PUBLIC_STATUSES
    rejected = CreatorPreviewConnection.objects.get(slug="exp-xushnudbek-imarat-2025")
    assert (rejected.status, rejected.reviewed_by) == ("rejected", "editor")
    # Rows nobody decided still follow the snapshot.
    assert CreatorPreviewConnection.objects.get(slug="exp-timur-imarat").status == "candidate"


@pytest.mark.django_db
def test_deploy_keeps_pipeline_rows_created_in_production():
    sync_preview_snapshot(SNAPSHOT_PATH)
    creator = CreatorPreviewProfile.objects.get(slug="xushnudbek")
    # The pipeline found a new brand and a new edge after the snapshot was exported.
    new_target = CreatorPreviewTarget.objects.create(slug="prod-new-brand", display_name="Prod New Brand", kind="brand")
    edge_fields = {
        "creator": creator,
        "target": new_target,
        "kind": "promotion",
        "summary": "Found by the pipeline in production.",
        "source_title": "Telegram post",
    }
    CreatorPreviewConnection.objects.create(
        slug="prod-model-edge", source_url="https://t.me/s/xushnudbek/99001", provenance="model", **edge_fields,
    )
    # A seed row that was dropped from the snapshot must still be removed.
    CreatorPreviewConnection.objects.create(
        slug="exp-dropped-seed", source_url="https://t.me/s/xushnudbek/99002", provenance="seed", **edge_fields,
    )
    orphan = CreatorPreviewTarget.objects.create(slug="prod-orphan-target", display_name="Orphan", kind="brand")

    sync_preview_snapshot(SNAPSHOT_PATH)

    assert CreatorPreviewConnection.objects.filter(slug="prod-model-edge", status="candidate").exists()
    assert CreatorPreviewTarget.objects.filter(slug=new_target.slug).exists()
    assert not CreatorPreviewConnection.objects.filter(slug="exp-dropped-seed").exists()
    assert not CreatorPreviewTarget.objects.filter(slug=orphan.slug).exists()


@pytest.mark.django_db
def test_seed_creates_no_public_or_fabricated_rows():
    pipeline.seed_expanded_network()

    assert not CreatorPreviewConnection.objects.filter(provenance="seed", status__in=PUBLIC_STATUSES).exists()
    assert not TargetConnection.objects.filter(provenance="seed", status__in=PUBLIC_STATUSES).exists()
    assert not CreatorPreviewSourceReview.objects.filter(items_checked=64).exists()
    assert not CreatorPreviewMonitor.objects.filter(status="available").exists()
    assert not SocialPostIngest.objects.exists()
    assert not CreatorPreviewProfile.objects.exclude(risk_level="none").exists()


@pytest.mark.django_db
def test_review_decide_enforces_quote_source_and_kind_guards(django_user_model):
    reviewer = django_user_model.objects.create_user(username="strict_editor", password="x-long-test-pass-2026")
    creator = CreatorPreviewProfile.objects.create(
        slug="guard-creator",
        display_name="Guard Creator",
        platform="telegram",
        handle="guardcreator",
        source_title="Channel",
        source_url="https://t.me/s/guardcreator",
        checked_on=dt.date(2026, 11, 19),
    )
    target = CreatorPreviewTarget.objects.create(slug="guard-company", display_name="Guard Co", kind="company")

    no_quote = CreatorPreviewConnection.objects.create(
        slug="guard-no-quote",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Unquoted model guess",
        evidence_quote="",
        source_title="Post",
        source_url="https://t.me/s/guardcreator/1",
        provenance="model",
        status="candidate",
    )
    with pytest.raises(ValueError, match="evidence quote"):
        review.decide("creator", no_quote.slug, "accept", reviewer)

    gone = CreatorPreviewConnection.objects.create(
        slug="guard-not-found",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Vanished post",
        evidence_quote="Some quote",
        source_check="not_found",
        source_title="Post",
        source_url="https://t.me/s/guardcreator/2",
        provenance="model",
        status="candidate",
    )
    with pytest.raises(ValueError, match="not_found"):
        review.decide("creator", gone.slug, "accept", reviewer)

    bad_kind = CreatorPreviewConnection.objects.create(
        slug="guard-bad-kind",
        creator=creator,
        target=target,
        kind="award",
        summary="Award to company",
        evidence_quote="Won award",
        source_title="Post",
        source_url="https://t.me/s/guardcreator/3",
        provenance="seed",
        status="candidate",
    )
    with pytest.raises(ValueError, match="incompatible"):
        review.decide("creator", bad_kind.slug, "accept", reviewer)


@pytest.mark.django_db
def test_sync_reconciles_bulk_accepted_invalid_rows_while_preserving_valid_decisions(django_user_model):
    sync_preview_snapshot(SNAPSHOT_PATH)
    reviewer = django_user_model.objects.create_user(username="prod_editor", password="x-long-test-pass-2026")
    # Simulate an A1-violating model row and a known false legacy row that were mistakenly bulk-accepted in production.
    creator = CreatorPreviewProfile.objects.get(slug="kurbanoff-net")
    click = CreatorPreviewTarget.objects.get(slug="click")
    CreatorPreviewConnection.objects.create(
        slug="kurbanoff-net-click-founding-httpstmeskurbanoffnet7740",
        creator=creator,
        target=click,
        kind="founding",
        summary="False legacy founding row",
        evidence_quote="",
        source_title="Post",
        source_url="https://t.me/s/kurbanoffnet/7740",
        provenance="model",
        status="reviewed",
        reviewed_by="prod_editor",
        reviewed_on=dt.date(2026, 11, 17),
    )
    CreatorPreviewConnection.objects.create(
        slug="prod-unquoted-model-row",
        creator=creator,
        target=click,
        kind="promotion",
        summary="Unquoted model row",
        evidence_quote="",
        source_title="Post",
        source_url="https://t.me/s/kurbanoffnet/99999",
        provenance="model",
        status="reviewed",
        reviewed_by="prod_editor",
        reviewed_on=dt.date(2026, 11, 17),
    )
    # Meanwhile, a legitimate reviewer decision on a localized valid candidate must be kept.
    review.decide("target", "tc-kun-imarat-arrest-2026", "accept", reviewer)

    sync_preview_snapshot(SNAPSHOT_PATH)

    assert not CreatorPreviewConnection.objects.filter(
        slug="kurbanoff-net-click-founding-httpstmeskurbanoffnet7740",
    ).exists()
    demoted = CreatorPreviewConnection.objects.get(slug="prod-unquoted-model-row")
    assert demoted.status == "candidate"
    assert demoted.reviewed_by == ""
    kept = TargetConnection.objects.get(slug="tc-kun-imarat-arrest-2026")
    assert kept.status == "reviewed"
    assert kept.reviewed_by == "prod_editor"


