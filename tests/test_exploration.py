from datetime import timedelta
from urllib.parse import urlencode

import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import QueryDict
from django.test import Client
from django.utils import timezone

from ortida.core.graph import graph_data
from ortida.core.models import CorrectionCase, SourcePolicy
from ortida.core.query import ExplorerQuery, query_records
from ortida.core.services import restrict_assertion
from tests.test_editorial import actors


@pytest.mark.parametrize("params", ["date_mode=wrong", "date_match=wrong", "from=2026-13-01", "from=2026-W36-1", "from=2026-10-01&to=2026-09-01", "focus=wrong", "include_undated=yes", "predicate=connected_to", "dataset_version=999", "limit=101", "q=a&q=b", "timezone=UTC", "secret_filter=x"])
def test_invalid_filters_fail_explicitly(dataset, client, params):
    response = client.get("/api/v1/assertions?" + params)
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_query"


@pytest.mark.parametrize("locale,html_lang,word", [("uz", "uz-Latn", "Dalil"), ("ru", "ru", "доказательство"), ("en", "en", "evidence")])
def test_localized_explorer_renders(dataset, client, locale, html_lang, word):
    response = client.get(f"/{locale}/explore")
    assert response.status_code == 200
    html = response.content.decode()
    assert f'lang="{html_lang}"' in html
    assert word.lower() in html.lower()
    assert 'http-equiv="refresh"' not in html


def test_list_map_timeline_share_membership_and_query_version(dataset, client):
    focus = dataset["REL-DEMO-001"].subject_id
    params = urlencode({"focus": str(focus), "predicate": "promoted", "from": "2026-09-01", "to": "2026-09-30"})
    expected = {str(r.assertion_id) for r in query_records(ExplorerQuery.parse(QueryDict(params)))}
    hashes = set()
    for view in ("list", "map", "timeline"):
        response = client.get(f"/en/explore?{params}&view={view}")
        assert response.status_code == 200
        assert {row["id"] for row in response.context["rows"]} == expected
        hashes.add(response.context["meta"]["query_hash"])
    assert len(hashes) == 1
    graph = client.get(f"/api/v1/graph?{params}").json()
    assert {id for e in graph["edges"] for id in e["data"]["record_ids"]} == expected


def test_month_precision_and_undated_filters(dataset, client):
    base = "/api/v1/assertions?predicate=promoted&from=2026-09-14&to=2026-09-14"
    assert client.get(base).json()["total_records"] == 2
    assert client.get(base + "&date_match=definite").json()["total_records"] == 1
    assert client.get(base + "&include_undated=true").json()["total_records"] == 3


def test_cursor_cannot_be_reused_with_changed_filters(dataset, client):
    first = client.get("/api/v1/assertions?limit=1").json()
    cursor = first["next_cursor"]
    assert cursor
    assert client.get("/api/v1/assertions?" + urlencode({"limit": 1, "cursor": cursor})).status_code == 200
    assert client.get("/api/v1/assertions?" + urlencode({"limit": 1, "cursor": cursor, "predicate": "promoted"})).status_code == 400


def test_graph_requires_focus_and_hard_budgets(dataset, client):
    assert client.get("/api/v1/graph").status_code == 400
    query = ExplorerQuery.parse(QueryDict("focus=" + str(dataset["REL-DEMO-001"].subject_id)))
    with pytest.raises(ValidationError):
        graph_data(query_records(query), query, node_limit=201)
    graph = graph_data(query_records(query), query, node_limit=1)
    assert graph["truncated"]
    assert graph["displayed_nodes"] == 1
    assert not graph["edges"]


def test_expired_rights_hide_record_history_and_evidence(dataset, client):
    revision = dataset["REL-DEMO-001"]
    source_id = revision.citations.first().source_id
    policy = SourcePolicy.objects.get()
    policy.review_due = timezone.now() - timedelta(days=1)
    policy.save()
    for path in (f"/en/records/{revision.assertion_id}", f"/en/records/{revision.assertion_id}/revisions/1", f"/en/sources/{source_id}"):
        assert client.get(path).status_code == 404
    assert client.get("/api/v1/assertions").json()["total_records"] == 0


def test_restriction_tombstone_never_repeats_body(dataset, client):
    revision = dataset["REL-DEMO-001"]
    restrict_assertion(revision.assertion_id, actors()[2], public_reason="Synthetic restriction drill")
    response = client.get(f"/en/records/{revision.assertion_id}/revisions/1")
    assert response.status_code == 410
    assert revision.narrative.encode() not in response.content
    assert client.get(f"/api/v1/assertions/{revision.assertion_id}").status_code == 404


def test_correction_receipt_is_private_to_requester_session(dataset):
    cache.clear()
    owner, stranger = Client(), Client()
    url = f"/en/records/{dataset['REL-DEMO-001'].assertion_id}/correct"
    response = owner.post(url, {"disputed_field": "date", "explanation": "Synthetic correction request with sufficient context."})
    assert response.status_code == 302
    assert CorrectionCase.objects.count() == 1
    assert owner.get(response.url).status_code == 200
    assert stranger.get(response.url).status_code == 404


def test_correction_intake_requires_csrf(dataset):
    client = Client(enforce_csrf_checks=True)
    response = client.post(f"/en/records/{dataset['REL-DEMO-001'].assertion_id}/correct", {"disputed_field": "date", "explanation": "Synthetic CSRF failure must not create a private case."})
    assert response.status_code == 403
    assert not CorrectionCase.objects.exists()


def test_core_public_surfaces_have_security_headers(dataset, client):
    response = client.get("/en/explore")
    assert response["Cache-Control"] == "no-store"
    assert response["X-Frame-Options"] == "DENY"
    assert "object-src 'none'" in response["Content-Security-Policy"]
    assert response["X-Robots-Tag"] == "noindex, nofollow"
