import datetime as dt

import pytest

from ortida.core.models import (
    PUBLIC_STATUSES,
    CreatorPreviewConnection,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
)
from ortida.core.review import legacy_state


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
