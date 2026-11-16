import csv
import datetime as dt
import io

import pytest

from ortida.core import creator_map
from ortida.core.models import (
    CreatorPreviewConnection,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
)


def _sample_profile(slug="creator-one"):
    return CreatorPreviewProfile.objects.create(
        slug=slug,
        display_name="Creator One",
        platform="telegram",
        handle="creatorone",
        source_title="Channel",
        source_url="https://t.me/s/creatorone",
        checked_on=dt.date(2026, 11, 16),
    )


def _sample_target(slug="brand-one", display_name="Brand One"):
    return CreatorPreviewTarget.objects.create(
        slug=slug,
        display_name=display_name,
        kind="brand",
    )


@pytest.mark.django_db
def test_candidate_and_rejected_are_hidden():
    creator = _sample_profile()
    target = _sample_target()
    for idx, status in enumerate(("candidate", "accepted", "reviewed", "rejected"), 1):
        CreatorPreviewConnection.objects.create(
            slug=f"conn-{status}",
            creator=creator,
            target=target,
            kind="promotion",
            summary=f"Summary {status}",
            source_title="Post",
            source_url=f"https://t.me/s/creatorone/{idx}",
            status=status,
        )

    returned = {rec["id"] for rec in creator_map.preview_records()}
    assert returned == {"conn-reviewed", "conn-accepted"}


@pytest.mark.django_db
def test_target_with_only_candidate_edges_is_not_a_node():
    creator = _sample_profile()
    hidden_target = _sample_target("hidden-brand", "Hidden Brand")
    CreatorPreviewConnection.objects.create(
        slug="conn-hidden",
        creator=creator,
        target=hidden_target,
        kind="promotion",
        summary="Hidden candidate",
        source_title="Post",
        source_url="https://t.me/s/creatorone/10",
        status="candidate",
    )

    node_ids = {node["id"] for node in creator_map.map_context()["nodes"]}
    assert "target-hidden-brand" not in node_ids


@pytest.mark.django_db
def test_record_page_404_for_candidate(client, settings):
    settings.CREATOR_PREVIEW = True
    creator = _sample_profile()
    target = _sample_target()
    CreatorPreviewConnection.objects.create(
        slug="cand-conn",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Candidate summary",
        source_title="Post",
        source_url="https://t.me/s/creatorone/20",
        status="candidate",
    )
    CreatorPreviewConnection.objects.create(
        slug="rev-conn",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Reviewed summary",
        evidence_quote="Use my promo code for Brand One",
        source_title="Post",
        source_url="https://t.me/s/creatorone/21",
        status="reviewed",
        reviewed_on=dt.date(2026, 11, 16),
    )

    assert client.get("/en/connections/cand-conn").status_code == 404
    response = client.get("/en/connections/rev-conn")
    assert response.status_code == 200
    html = response.content.decode("utf-8")
    assert "Reviewed" in html
    assert "Use my promo code for Brand One" in html


@pytest.mark.django_db
def test_auto_fields_not_shown(client, settings):
    settings.CREATOR_PREVIEW = True
    creator = _sample_profile()
    target = _sample_target()
    CreatorPreviewConnection.objects.create(
        slug="auto-conn",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Auto summary",
        evidence_quote="Buy Brand One today",
        source_title="Post",
        source_url="https://t.me/s/creatorone/30",
        status="accepted",
        provenance="model",
        discovered_by_model="gemini-3.5-flash-lite",
        confidence_score=0.91,
        reviewed_on=dt.date(2026, 11, 16),
    )

    response = client.get("/en/connections/auto-conn")
    assert response.status_code == 200
    html = response.content.decode("utf-8")
    assert "Automatically accepted" in html
    assert "Evidence checked" not in html
    assert "2026-11-16" not in html
    assert "gemini" not in html.casefold()
    assert "confidence" not in html.casefold()


@pytest.mark.django_db
def test_csv_export_public_only_and_escaped(client, settings):
    settings.CREATOR_PREVIEW = True
    creator = _sample_profile()
    target = _sample_target()
    CreatorPreviewConnection.objects.create(
        slug="csv-public-formula",
        creator=creator,
        target=target,
        kind="promotion",
        summary="=SUM(1,2)",
        evidence_quote="=SUM(A1:A2)",
        source_title="Post",
        source_url="https://t.me/s/creatorone/40",
        status="reviewed",
        provenance="human",
        source_date=dt.date(2026, 11, 15),
        reviewed_on=dt.date(2026, 11, 16),
    )
    CreatorPreviewConnection.objects.create(
        slug="csv-public-at",
        creator=creator,
        target=target,
        kind="promotion",
        summary="@handle",
        evidence_quote="@brand_handle promo",
        source_title="Post",
        source_url="https://t.me/s/creatorone/41",
        status="accepted",
        provenance="model",
    )
    CreatorPreviewConnection.objects.create(
        slug="csv-hidden-candidate",
        creator=creator,
        target=target,
        kind="promotion",
        summary="Candidate should stay out of CSV",
        evidence_quote="Candidate quote",
        source_title="Post",
        source_url="https://t.me/s/creatorone/42",
        status="candidate",
        provenance="model",
    )

    ledger = client.get("/en/connections")
    assert ledger.status_code == 200
    assert "/en/connections.csv" in ledger.content.decode("utf-8")

    resp = client.get("/en/connections.csv")
    assert resp.status_code == 200
    assert resp["Content-Type"].startswith("text/csv")

    rows = list(csv.DictReader(io.StringIO(resp.content.decode("utf-8"))))
    assert list(rows[0].keys()) == [
        "id",
        "source",
        "target",
        "kind",
        "status",
        "provenance",
        "source_date",
        "reviewed_on",
        "evidence_quote",
        "source_url",
    ]
    by_id = {row["id"]: row for row in rows}
    assert "csv-hidden-candidate" not in by_id
    assert by_id["csv-public-formula"]["evidence_quote"] == "'=SUM(A1:A2)"
    assert by_id["csv-public-at"]["evidence_quote"] == "'@brand_handle promo"
    assert by_id["csv-public-formula"]["source_date"] == "2026-11-15"
    assert by_id["csv-public-formula"]["reviewed_on"] == "2026-11-16"
