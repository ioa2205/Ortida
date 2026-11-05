import json
from io import StringIO
from unittest.mock import Mock

import pytest
from django.core.management import CommandError, call_command

from ortida.core import preview_gemini as gemini
from ortida.core.models import (
    CreatorPreviewConnection,
    CreatorPreviewInference,
    CreatorPreviewLead,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
)
from ortida.core.preview_media import MediaInput, load_media
from ortida.core.preview_triage import (
    TextInput,
    canonical_post_url,
    local_cues,
    priority_for,
    target_patterns,
)


@pytest.fixture
def preview_source(db, settings):
    settings.CREATOR_PREVIEW = True
    profile = CreatorPreviewProfile.objects.create(
        slug="fixture-studio", display_name="Fixture Studio", platform="instagram", handle="fixture_studio",
        source_url="https://example.org/profile", source_title="Fixture", checked_on="2026-01-01",
    )
    CreatorPreviewTarget.objects.create(slug="fixture-brand", display_name="Fixture Lamp", kind="brand")
    return {
        "creator_id": profile.slug, "source_url": "https://instagram.com/reel/TEST_only/?igsh=tracking",
        "source_date": None,
    }


def manifest(tmp_path, *posts):
    path = tmp_path / "posts.json"
    path.write_text(json.dumps({"schema_version": 1, "posts": posts}), encoding="utf-8")
    return path


def test_public_notes_find_video_offer_without_caption_and_never_publish(client, tmp_path, preview_source):
    post = {
        **preview_source,
        "notes": [{"channel": "on_screen", "locator": "00:08", "text": "Fixture Lamp · Promokod FIXTURE25"}],
    }
    for _ in range(2):
        call_command("analyze_creator_posts", manifest(tmp_path, post), stdout=StringIO())
    lead = CreatorPreviewLead.objects.get()
    assert lead.source_url == "https://www.instagram.com/reel/TEST_only/"
    assert lead.priority == "review_first"
    assert lead.channels == ["on_screen"]
    assert any(cue["kind"] == "promo_code" and cue["targets"] == ["fixture-brand"]
               and "FIXTURE25" in cue["text"] and cue["locator"] == "00:08" for cue in lead.cues)
    assert not CreatorPreviewConnection.objects.exists()
    assert not CreatorPreviewInference.objects.exists()

    url = "/en/coverage/leads"
    response = client.get(url)
    assert response.status_code == 200
    assert b"FIXTURE25" in response.content and b"Possible match" in response.content
    assert "no-store" in response.headers["Cache-Control"]
    assert client.get(url, REMOTE_ADDR="192.0.2.1", HTTP_X_FORWARDED_FOR="127.0.0.1").status_code == 404


def test_tagger_separates_ambient_mentions_and_supports_russian_and_uzbek():
    patterns = target_patterns({"fixture": "Fixture Lamp", "click": "Click"}, {"click": ["Click FacePay"]})
    ordinary = local_cues([TextInput("caption", "", "Click this link. A Fixture Lamp sat in the background.")], patterns)
    assert priority_for(ordinary) == "possible"
    assert {slug for cue in ordinary for slug in cue["targets"]} == {"fixture"}
    mixed = local_cues([
        TextInput("caption", "", "#реклама Fixture Lamp. Промокод Light10. +998 90 000 00 00"),
        TextInput("on_screen", "00:12", "Chegirma. Ro‘yxatdan o‘ting."),
    ], patterns)
    assert priority_for(mixed) == "review_first"
    assert {cue["kind"] for cue in mixed} >= {"disclosure", "promo_code", "offer", "action"}
    assert all("998" not in cue["text"] for cue in mixed)


def test_unknown_profile_accounts_and_coauthors_generate_explainable_leads(client, tmp_path, preview_source):
    bio = {**preview_source, "source_url": "https://www.instagram.com/fixture_studio/",
           "notes": [{"channel": "bio", "locator": "Profile bio",
                      "text": "Co-Founder: @fixture_shop. contact@example.org +998 90 000 00 00. "
                              + "Background text. " * 15 + "Other account @another_fixture_shop"}]}
    authors = {**preview_source, "notes": [{"channel": "coauthor", "locator": "Post author header",
                                            "text": "@fixture_studio and @new_fixture_shop"}]}
    call_command("analyze_creator_posts", manifest(tmp_path, bio, authors), stdout=StringIO())
    profile_lead = CreatorPreviewLead.objects.get(source_url=bio["source_url"])
    assert {cue["kind"] for cue in profile_lead.cues} == {"role_credit", "account_mention"}
    assert profile_lead.priority == "review_first"
    assert len([cue for cue in profile_lead.cues if cue["kind"] == "account_mention"]) == 2
    assert any("@another_fixture_shop" in cue["text"] for cue in profile_lead.cues)
    assert all("contact@" not in cue["text"] and "998" not in cue["text"] for cue in profile_lead.cues)
    post_lead = CreatorPreviewLead.objects.exclude(pk=profile_lead.pk).get()
    assert post_lead.priority == "possible"
    assert any(cue["kind"] == "coauthor" and "@new_fixture_shop" in cue["text"] for cue in post_lead.cues)
    response = client.get("/en/coverage/leads", {"creator": "fixture-studio", "priority": "review_first"})
    assert list(response.context["page"]) == [profile_lead]
    assert b"Role stated in the source" in response.content
    invalid = client.get("/en/coverage/leads", {"creator": "unknown"})
    assert invalid.status_code == 400 and b'href="/en/coverage/leads"' in invalid.content
    assert client.get("/en/coverage/leads", {"priority": "paid"}).status_code == 400
    assert not CreatorPreviewConnection.objects.exists() and not CreatorPreviewInference.objects.exists()


def test_brand_excerpt_keeps_late_literal_match_and_ignores_redacted_urls():
    patterns = target_patterns({"lamp": "Fixture Lamp", "hidden": "Hidden"}, {})
    caption = "A long caption ß. " * 30 + "The Fixture Lamp appears here. https://hidden.example.org"
    cues = local_cues([TextInput("caption", "", caption)], patterns)
    assert len(cues) == 1 and cues[0]["targets"] == ["lamp"]
    assert "The Fixture Lamp appears here." in cues[0]["text"]


def test_handle_prefixed_instagram_reel_and_uzbek_app_promotion():
    assert canonical_post_url("https://www.instagram.com/example.ads/reel/ABcd1234/?igsh=fixture") == (
        "https://www.instagram.com/reel/ABcd1234/"
    )
    patterns = target_patterns({"sample-app": "Sample App"}, {})
    caption = "Sample App billing tizimida yangi xizmatlar. Hoziroq Play market yoki Appstore dan yuklab oling!"
    cues = local_cues([TextInput("caption", "", caption)], patterns)
    assert any(cue["kind"] == "action" and cue["targets"] == ["sample-app"] for cue in cues)
    direct = local_cues([TextInput("caption", "", "Sample App o'yinini yuklab ol va boshlang!")], patterns)
    assert any(cue["kind"] == "action" and cue["targets"] == ["sample-app"] for cue in direct)
    screening = local_cues([TextInput("caption", "", "Sample App: endi hamma kinoni ko'rishi mumkun!")], patterns)
    assert priority_for(screening) == "review_first"
    assert any(cue["kind"] == "action" and cue["targets"] == ["sample-app"] for cue in screening)


def test_uzbek_brand_case_endings_work_in_both_scripts_and_collisions_stay_unresolved():
    patterns = target_patterns({"lamp": "Sample Lamp", "kino": "Намуна", "click": "Click"}, {})
    for caption, target in [("Sample Lampdan xarid qiling", "lamp"), ("Намунада томоша қилинг", "kino")]:
        cues = local_cues([TextInput("caption", "", caption)], patterns)
        assert priority_for(cues) == "review_first"
        assert any(cue["kind"] == "action" and cue["targets"] == [target] for cue in cues)
    assert not local_cues([TextInput("caption", "", "Clickda yangi xabar bor")], patterns)
    ambiguous = target_patterns({"one": "Fixture", "other": "Fixtureda"}, {})
    assert not local_cues([TextInput("caption", "", "Fixtureda xarid qiling")], ambiguous)[0]["targets"]


def test_caption_without_cues_still_enters_the_media_review_worklist(client, tmp_path, preview_source):
    post = {**preview_source, "caption": "A new clip."}
    call_command("analyze_creator_posts", manifest(tmp_path, post), stdout=StringIO())
    lead = CreatorPreviewLead.objects.get()
    assert lead.priority == "no_signal" and lead.media_review == "pending"
    response = client.get("/en/coverage/leads", {"creator": lead.creator_id, "media": "needed"})
    assert list(response.context["page"]) == [lead]
    assert b"Media not reviewed" in response.content
    assert b'name="media"' in response.content
    assert client.get("/en/coverage/leads", {"media": "paid"}).status_code == 400
    assert not CreatorPreviewConnection.objects.exists() and not CreatorPreviewInference.objects.exists()


def test_scoped_media_review_survives_same_input_and_resets_for_changed_material(client, tmp_path, preview_source):
    post = {**preview_source, "caption": "Fictional clip with no named commercial cue."}
    reviewed = {**post, "media_review": "complete", "media_review_note": "Watched the full fictional ten-second clip and checked its audio."}
    call_command("analyze_creator_posts", manifest(tmp_path, reviewed), stdout=StringIO())
    call_command("analyze_creator_posts", manifest(tmp_path, post), stdout=StringIO())
    lead = CreatorPreviewLead.objects.get()
    assert lead.media_review == "complete" and "ten-second" in lead.media_review_note
    assert not client.get("/en/coverage/leads", {"media": "needed"}).context["page"]
    assert list(client.get("/en/coverage/leads", {"media": "complete"}).context["page"]) == [lead]
    call_command("analyze_creator_posts", manifest(tmp_path, {**post, "caption": "Changed supplied material"}), stdout=StringIO())
    lead.refresh_from_db()
    assert lead.media_review == "pending" and lead.media_review_note == ""
    assert not CreatorPreviewInference.objects.exists()


@pytest.mark.parametrize("review", [
    {"media_review": "complete"}, {"media_review": "partial"},
    {"media_review": "none", "media_review_note": "Pretend this Reel is text-only"},
    {"media_review": "automatically_verified"}, {"media_review_note": "Missing review state"},
    {"media_review": None},
])
def test_media_review_cannot_silently_claim_an_unscoped_completion(tmp_path, preview_source, review):
    post = {**preview_source, "caption": "A fictional public caption", **review}
    with pytest.raises(CommandError, match="Rejected"):
        call_command("analyze_creator_posts", manifest(tmp_path, post), stdout=StringIO(), stderr=StringIO())
    assert not CreatorPreviewLead.objects.exists()


def test_observed_image_tag_is_partial_media_review_without_an_ad_claim(tmp_path, preview_source):
    post = {**preview_source, "source_url": "https://www.instagram.com/p/IMAGE_ONLY/", "caption": "A portrait.",
            "notes": [{"channel": "on_screen", "locator": "Photo 1 tag overlay", "text": "@fixture_shop"}]}
    call_command("analyze_creator_posts", manifest(tmp_path, post), stdout=StringIO())
    lead = CreatorPreviewLead.objects.get()
    assert lead.media_review == "partial" and lead.priority == "possible"
    assert {cue["kind"] for cue in lead.cues} == {"account_mention"}
    assert not CreatorPreviewConnection.objects.exists()


def test_supplied_media_without_observations_stays_pending(tmp_path, preview_source):
    # The local reader only needs the file signature when no model is requested.
    (tmp_path / "fixture.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    post = {**preview_source, "source_url": "https://example.org/source", "origin": "creator_original",
            "permission_ref": "fixture-authority", "media": [{"file": "fixture.png"}]}
    call_command("analyze_creator_posts", manifest(tmp_path, post), stdout=StringIO())
    lead = CreatorPreviewLead.objects.get()
    assert lead.channels == ["image"]
    assert lead.media_review == "pending" and not lead.media_review_note


def test_model_requires_cleared_input_and_reuses_response_across_sources(tmp_path, preview_source, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-key")
    monkeypatch.setenv("ORTIDA_GEMINI_PAID", "1")
    extract = Mock(return_value=[{
        "input": 1, "kind": "brand_mention", "modality": "text", "second": -1,
        "evidence": "Fixture Lamp", "brand": "Fixture Lamp",
    }, {
        "input": 1, "kind": "disclosure", "modality": "text", "second": -1,
        "evidence": "invented disclosure", "brand": "Fixture Lamp",
    }])
    monkeypatch.setattr(gemini, "generate", extract)
    post = {**preview_source, "caption": "Look at the Fixture Lamp."}
    cleared = {**post, "origin": "creator_original", "permission_ref": "fixture-authority"}
    local_only = {**post, "source_url": "https://t.me/example/345"}
    mirror = {**cleared, "source_url": "https://example.org/authorized-mirror"}
    separate = {**cleared, "source_url": "https://example.org/another", "caption": "A different clip."}
    path = manifest(tmp_path, local_only, cleared, mirror, separate)
    result = StringIO()
    call_command("analyze_creator_posts", path, gemini=True, max_calls=1, stdout=result)
    extract.assert_called_once()
    assert "Gemini attempts: 1. Cached results reused: 1." in result.getvalue()
    assert CreatorPreviewInference.objects.get().status == "complete"
    assert CreatorPreviewLead.objects.filter(inference__isnull=False).count() == 2
    lead = CreatorPreviewLead.objects.get(source_url="https://www.instagram.com/reel/TEST_only/")
    assert any(cue["model"] and cue["targets"] == ["fixture-brand"] for cue in lead.cues)
    assert all(cue["kind"] != "disclosure" for cue in lead.cues)
    call_command("analyze_creator_posts", manifest(tmp_path, cleared, mirror), stdout=StringIO())
    extract.assert_called_once()


def test_model_reserves_attempt_and_stops_after_provider_error(tmp_path, preview_source, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-key")
    monkeypatch.setenv("ORTIDA_GEMINI_PAID", "1")
    extract = Mock(side_effect=gemini.InferenceError("Gemini returned HTTP 429."))
    monkeypatch.setattr(gemini, "generate", extract)
    first = {**preview_source, "origin": "creator_original", "permission_ref": "fixture-authority",
             "caption": "Needs a second look."}
    second = {**first, "source_url": "https://example.org/second", "caption": "Separate input."}
    call_command("analyze_creator_posts", manifest(tmp_path, first, second), gemini=True, stdout=StringIO())
    call_command("analyze_creator_posts", manifest(tmp_path, first), gemini=True, stdout=StringIO())
    extract.assert_called_once()
    assert CreatorPreviewInference.objects.get().status == "failed"
    assert CreatorPreviewLead.objects.count() == 2


def test_model_video_locator_uses_original_offset_and_rejects_outside_cues():
    media = [MediaInput("video/mp4", b"", offset=30, duration=6.0)]
    found = {"input": 1, "kind": "promo_code", "modality": "on_screen", "second": 3,
             "evidence": "Fixture Lamp · Use code LIGHT10", "brand": "Fixture Lamp"}
    findings = gemini.grounded_findings([found, {**found, "second": 7}, {**found, "input": 2}], [], media)
    assert len(findings) == 1
    cues = gemini.model_cues(findings, [], media, target_patterns({"fixture": "Fixture Lamp"}, {}))
    assert cues[0]["locator"] == "Clip 1 · 00:33" and cues[0]["targets"] == ["fixture"]


@pytest.mark.parametrize("url", [
    "https://instagram.com/some_profile/", "https://127.0.0.1/path",
    "https://example.org/post?access_token=example", "https://user:pass@example.org/post",
])
def test_reject_non_public_or_non_post_references(url):
    with pytest.raises(ValueError):
        canonical_post_url(url)


def test_media_must_be_cleared_and_inside_the_manifest_directory(tmp_path, preview_source):
    folder = tmp_path / "package"
    folder.mkdir()
    path = tmp_path / "outside.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n")
    with pytest.raises(ValueError, match="manifest directory"):
        load_media([{"file": "../outside.png"}], folder)
    post = {**preview_source, "media": [{"file": "outside.png"}]}
    with pytest.raises(CommandError, match="Rejected 1 invalid post"):
        call_command("analyze_creator_posts", manifest(tmp_path, post), stdout=StringIO(), stderr=StringIO())
    assert not CreatorPreviewLead.objects.exists()
