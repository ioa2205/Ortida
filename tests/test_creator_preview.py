import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from ortida.core.models import CreatorPreviewProfile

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
    assert client.get("/")["Location"] == "/uz/creators"
    results = client.get("/en/creators", {"q": "@ORIK_studio", "platform": "youtube"})
    assert results.status_code == 200
    assert "O‘rik Studio" in results.content.decode()
    excluded = client.get("/en/creators", {"q": "O'rik", "platform": "instagram"})
    assert b"No creators match these filters." in excluded.content
    profile = client.get("/ru/creators/studio-example")
    assert profile.status_code == 200
    assert b'<html lang="ru"' in profile.content
    assert b'href="https://www.youtube.com/@Orik_Studio"' in profile.content
    assert b'href="https://example.org/creator"' in profile.content
    assert b'datetime="2025-01-01"' in profile.content
    assert "O‘rik Studio" not in client.get("/en/explore").content.decode()


def test_preview_routes_and_import_are_gated(client, db, settings, tmp_path):
    settings.CREATOR_PREVIEW = False
    with pytest.raises(CommandError, match="ORTIDA_CREATOR_PREVIEW"):
        call_command("import_creator_preview", str(manifest_at(tmp_path, SAMPLE)))
    assert client.get("/")["Location"] == "/uz/explore"
    for path in ("/en/creators", "/en/creators/studio-example"):
        assert client.get(path).status_code == 404
    settings.CREATOR_PREVIEW = True
    call_command("import_creator_preview", str(manifest_at(tmp_path, SAMPLE)), stdout=StringIO())
    for path in ("/en/creators", "/en/creators/studio-example"):
        assert client.get(path, REMOTE_ADDR="192.0.2.1", HTTP_X_FORWARDED_FOR="127.0.0.1").status_code == 404
