import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from ortida.core.models import (
    CreatorPreviewCandidate,
    CreatorPreviewConnection,
    CreatorPreviewLead,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewSourceReview,
    CreatorPreviewTarget,
)

SAMPLE = {
    "slug": "studio-example", "display_name": "O‘rik Studio", "platform": "youtube",
    "handle": "Orik_Studio", "source_title": "Example source",
    "source_url": "https://example.org/creator", "checked_on": "2025-01-01",
}


def manifest_at(tmp_path, *profiles):
    path = tmp_path / "profiles.json"
    path.write_text(json.dumps({"schema_version": 1, "profiles": profiles}), encoding="utf-8")
    return path


def test_import_updates_without_duplicates_and_rolls_back_conflicts(db, settings, tmp_path):
    settings.CREATOR_PREVIEW = True
    path = manifest_at(tmp_path, SAMPLE)
    for _ in range(2):
        call_command("import_creator_preview", str(path), stdout=StringIO())
    assert CreatorPreviewProfile.objects.count() == 1

    unrelated = {**SAMPLE, "slug": "another-studio", "handle": "another"}
    conflicting = {**SAMPLE, "slug": "z-other-studio", "handle": "orik_studio"}
    with pytest.raises(CommandError, match="manifest rejected"):
        call_command("import_creator_preview", str(manifest_at(tmp_path, unrelated, conflicting)))
    assert list(CreatorPreviewProfile.objects.values_list("slug", flat=True)) == [SAMPLE["slug"]]


@pytest.mark.parametrize("invalid", [
    {"source_url": "http://example.org/creator"},
    {"source_url": "https://account@example.org/creator"},
    {"handle": "../channel"},
    {"contact": "extra private field"},
])
def test_import_rejects_unsafe_references(db, settings, tmp_path, invalid):
    settings.CREATOR_PREVIEW = True
    with pytest.raises(CommandError, match="manifest rejected"):
        call_command("import_creator_preview", str(manifest_at(tmp_path, {**SAMPLE, **invalid})))
    assert not CreatorPreviewProfile.objects.exists()


def test_local_preview_search_and_profile_links(client, dataset, settings, tmp_path):
    settings.CREATOR_PREVIEW = True
    call_command("import_creator_preview", str(manifest_at(tmp_path, SAMPLE)), stdout=StringIO())
    assert client.get("/")["Location"] == "/uz/map"
    results = client.get("/en/creators", {"q": "@ORIK_studio", "platform": "youtube"})
    assert results.status_code == 200
    assert "O‘rik Studio" in results.content.decode()
    excluded = client.get("/en/creators", {"q": "O'rik", "platform": "instagram"})
    assert b"No creators match these filters." in excluded.content
    profile = client.get("/ru/creators/studio-example")
    assert profile.status_code == 200
    assert b'<html lang="ru"' in profile.content
    new_tab = b' target="_blank" rel="noopener noreferrer"'
    assert b'href="https://www.youtube.com/@Orik_Studio"' + new_tab in profile.content
    assert b'href="https://example.org/creator"' + new_tab in profile.content
    assert b'datetime="2025-01-01"' in profile.content
    assert "O‘rik Studio" not in client.get("/en/explore").content.decode()


def test_preview_routes_and_import_are_gated(client, db, settings, tmp_path):
    settings.CREATOR_PREVIEW = False
    with pytest.raises(CommandError, match="ORTIDA_CREATOR_PREVIEW"):
        call_command("import_creator_preview", str(manifest_at(tmp_path, SAMPLE)))
    assert client.get("/")["Location"] == "/uz/explore"
    paths = ("/en/creators", "/en/creators/studio-example", "/en/map", "/en/connections/sample-promo",
             "/en/index", "/en/connections", "/en/organizations/sample-brand")
    for path in paths:
        assert client.get(path).status_code == 404
    settings.CREATOR_PREVIEW = True
    call_command("import_creator_preview", str(manifest_at(tmp_path, SAMPLE)), stdout=StringIO())
    for path in paths:
        assert client.get(path, REMOTE_ADDR="192.0.2.1", HTTP_X_FORWARDED_FOR="127.0.0.1").status_code == 404


def test_hosted_preview_serves_public_routes_and_keeps_research_private(client, dataset, settings, tmp_path):
    settings.HOSTED_CREATOR_PREVIEW = True
    settings.CREATOR_PREVIEW = False
    settings.ON_RAILWAY = True
    assert client.get("/healthz").status_code == 503
    call_command("import_creator_preview", manifest_at(tmp_path, SAMPLE), stdout=StringIO())
    target = CreatorPreviewTarget.objects.create(slug="fixture-brand", display_name="Fixture brand", kind="brand")
    CreatorPreviewConnection.objects.create(slug="fixture-record", creator_id=SAMPLE["slug"], target=target,
        kind="promotion", summary="A fictional test promotion.", source_title="Fixture post",
        source_url="https://example.org/post", source_date="2025-01-01",
        status="reviewed", provenance="human")
    monitor = CreatorPreviewMonitor.objects.create(
        url="https://t.me/s/fixture", creator_id=SAMPLE["slug"], is_feed=True)
    CreatorPreviewCandidate.objects.create(
        monitor=monitor, url="https://t.me/s/fixture/1234", source_date="2025-01-01", fingerprint="a" * 64)
    CreatorPreviewLead.objects.create(
        creator_id=SAMPLE["slug"], source_url="https://example.org/lead", input_hash="a" * 64, priority="possible")
    CreatorPreviewSourceReview.objects.create(
        creator_id=SAMPLE["slug"], surface="youtube", source_url="https://www.youtube.com/@Orik_Studio",
        from_on="2025-01-01", through_on="2025-01-01", checked_on="2025-01-02", status="partial",
        items_checked=1, note="Private review note.")
    assert client.get("/healthz").json()["mode"] == "creator-preview"

    remote = {"REMOTE_ADDR": "192.0.2.1"}
    assert client.get("/", **remote)["Location"] == "/uz/map"
    for path in ("/en/map", "/en/index", "/en/connections/fixture-record", "/en/creators/studio-example",
                 "/en/coverage", "/en/coverage/accounts"):
        page = client.get(path, **remote)
        assert page.status_code == 200
        assert "WWW-Authenticate" not in page
        assert "no-store" in page["Cache-Control"]
        assert b"/en/coverage/leads" not in page.content
        assert b"fixture/1234" not in page.content
        assert b"Private review note." not in page.content
    assert client.get("/en/coverage/leads").status_code == 404
    assert client.get("/en/staff/sign-in", **remote).status_code == 404


def test_map_and_profiles_show_the_same_source_record(client, dataset, settings, tmp_path):
    settings.CREATOR_PREVIEW = True
    profile_manifest = manifest_at(tmp_path, SAMPLE)
    connection_manifest = tmp_path / "connections.json"
    document = {
        "schema_version": 1,
        "targets": [{"slug": "sample-brand", "display_name": "Sample brand", "kind": "brand"}],
        "connections": [{
            "slug": "sample-promo", "creator_id": SAMPLE["slug"], "target_id": "sample-brand", "kind": "promotion",
            "summary": "The studio offered a code in this fictional test.",
            "source_title": "Example post", "source_url": "https://example.org/post", "source_date": "2025-01-01",
        }],
    }
    connection_manifest.write_text(json.dumps(document), encoding="utf-8")
    for _ in range(2):
        call_command("import_creator_preview", str(profile_manifest), "--connections", str(connection_manifest), stdout=StringIO())
    assert CreatorPreviewConnection.objects.count() == 1
    assert client.get("/en/map").context["graph"]["edges"] == []
    CreatorPreviewConnection.objects.filter(slug="sample-promo").update(status="reviewed", provenance="human")

    page = client.get("/en/map")
    assert page.status_code == 200
    graph = page.context["graph"]
    assert {node["id"] for node in graph["nodes"]} == {"creator-studio-example", "target-sample-brand"}
    assert len(graph["edges"]) == 1
    edge = graph["edges"][0]
    assert (edge["source"], edge["target"], edge["kind"]) == (
        "creator-studio-example", "target-sample-brand", "promotion")
    assert edge["records"][0]["id"] == "sample-promo"
    assert b'data-map-panel="record=sample-promo"' in page.content
    assert b'href="https://example.org/post" target="_blank" rel="noopener noreferrer"' in page.content
    assert b"/en/connections/sample-promo" in client.get("/en/creators/studio-example").content
    evidence = client.get("/en/connections/sample-promo")
    assert evidence.status_code == 200
    assert b'href="https://example.org/post"' in evidence.content
    assert b"Whether compensation was received is not established." in evidence.content

    document["targets"][0]["kind"] = "media"
    connection_manifest.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(CommandError, match="incompatible target type"):
        call_command("import_creator_preview", str(profile_manifest), "--connections", str(connection_manifest))
    assert CreatorPreviewConnection.objects.get().target.kind == "brand"

    document["targets"][0]["kind"] = "brand"
    connection = document["connections"][0]
    connection["source_url"] = "https://www.instagram.com/example/reel/Fixture_ID/"
    document["connections"].append({**connection, "slug": "duplicate-promo",
                                    "source_url": "https://www.instagram.com/reel/Fixture_ID/?igsh=fixture"})
    connection_manifest.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(CommandError, match="duplicates a slug or source"):
        call_command("import_creator_preview", str(profile_manifest), "--connections", str(connection_manifest))
    assert CreatorPreviewConnection.objects.get().source_url == "https://example.org/post"

    document["connections"] = [connection]
    connection_manifest.write_text(json.dumps(document), encoding="utf-8")
    call_command("import_creator_preview", profile_manifest, connections=connection_manifest, stdout=StringIO())
    document["connections"] = [{**connection, "slug": "another-reel-alias",
                               "source_url": "https://www.instagram.com/reel/Fixture_ID/?igsh=fixture"}]
    document["targets"][0]["display_name"] = "Name in rejected batch"
    connection_manifest.write_text(json.dumps(document), encoding="utf-8")
    updated_profile = manifest_at(tmp_path, {**SAMPLE, "display_name": "Profile in rejected batch"})
    with pytest.raises(CommandError, match="repeats a stored source.*sample-promo"):
        call_command("import_creator_preview", updated_profile, connections=connection_manifest, stdout=StringIO())
    stored = CreatorPreviewConnection.objects.get()
    assert stored.source_url == "https://www.instagram.com/example/reel/Fixture_ID/"
    assert stored.target.display_name == "Sample brand"
    assert stored.creator.display_name == SAMPLE["display_name"]


def test_founder_credit_requires_evidence_and_filters_separately(client, db, settings, tmp_path):
    settings.CREATOR_PREVIEW = True
    profiles = manifest_at(tmp_path, SAMPLE)
    connections = tmp_path / "connections.json"
    role = {"slug": "sample-founder", "creator_id": SAMPLE["slug"], "target_id": "example-agency", "kind": "founding",
            "summary": "The fictional agency credits this creator as its founder.",
            "source_title": "Sample agency site", "source_url": "https://example.org/about", "source_date": None}
    document = {"schema_version": 1,
                "targets": [{"slug": "example-agency", "display_name": "Example Agency", "kind": "agency"}],
                "connections": [role]}
    connections.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(CommandError, match="needs a checked source and exact locator"):
        call_command("import_creator_preview", profiles, connections=connections, stdout=StringIO())
    assert not CreatorPreviewProfile.objects.exists()

    role.update(reviewed_on="2025-01-01", source_locator="About page, founding team section", evidence_basis="document")
    connections.write_text(json.dumps(document), encoding="utf-8")
    call_command("import_creator_preview", profiles, connections=connections, stdout=StringIO())
    stored_founder = CreatorPreviewConnection.objects.get(slug="sample-founder")
    assert (stored_founder.provenance, stored_founder.status) == ("human", "reviewed")
    graph = client.get("/en/map").context["graph"]
    assert [edge["kind"] for edge in graph["edges"]] == ["founding"]
    assert b"/en/connections/sample-founder" in client.get("/en/connections?kind=founding").content
    assert b"/en/connections/sample-founder" not in client.get("/en/connections?kind=promotion").content
    detail = client.get("/en/connections/sample-founder")
    assert detail.status_code == 200
    assert b"Ownership shares and current management require separate evidence." in detail.content
    assert b"About page, founding team section" in detail.content


def test_import_sets_human_provenance(db, settings, tmp_path):
    settings.CREATOR_PREVIEW = True
    profiles = manifest_at(tmp_path, SAMPLE)
    connections = tmp_path / "connections.json"
    document = {
        "schema_version": 1,
        "targets": [{"slug": "sample-brand", "display_name": "Sample Brand", "kind": "brand"}],
        "connections": [
            {
                "slug": "reviewed-import",
                "creator_id": SAMPLE["slug"],
                "target_id": "sample-brand",
                "kind": "promotion",
                "summary": "Reviewed import row.",
                "source_title": "Post 1",
                "source_url": "https://example.org/post-1",
                "source_date": "2025-01-01",
                "reviewed_on": "2025-01-02",
                "evidence_quote": "Use code ORIK",
            },
            {
                "slug": "candidate-import",
                "creator_id": SAMPLE["slug"],
                "target_id": "sample-brand",
                "kind": "promotion",
                "summary": "Unreviewed import row.",
                "source_title": "Post 2",
                "source_url": "https://example.org/post-2",
                "source_date": "2025-01-01",
            },
        ],
    }
    connections.write_text(json.dumps(document), encoding="utf-8")
    call_command("import_creator_preview", profiles, connections=connections, stdout=StringIO())

    reviewed = CreatorPreviewConnection.objects.get(slug="reviewed-import")
    candidate = CreatorPreviewConnection.objects.get(slug="candidate-import")
    assert (reviewed.provenance, reviewed.status) == ("human", "reviewed")
    assert reviewed.evidence_quote == "Use code ORIK"
    assert (candidate.provenance, candidate.status) == ("human", "candidate")


def test_import_rejects_model_fields(db, settings, tmp_path):
    settings.CREATOR_PREVIEW = True
    profiles = manifest_at(tmp_path, SAMPLE)
    connections = tmp_path / "connections.json"
    document = {
        "schema_version": 1,
        "targets": [{"slug": "sample-brand", "display_name": "Sample Brand", "kind": "brand"}],
        "connections": [{
            "slug": "bad-import",
            "creator_id": SAMPLE["slug"],
            "target_id": "sample-brand",
            "kind": "promotion",
            "summary": "Should be rejected.",
            "source_title": "Post",
            "source_url": "https://example.org/post-bad",
            "source_date": "2025-01-01",
            "discovered_by_model": "gemini-3.5-flash-lite",
        }],
    }
    connections.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(CommandError, match="manifest rejected"):
        call_command("import_creator_preview", profiles, connections=connections, stdout=StringIO())
    assert not CreatorPreviewConnection.objects.exists()

