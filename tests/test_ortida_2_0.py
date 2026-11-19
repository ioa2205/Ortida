"""End-to-end tests for Ortida 2.0 consumer, journalist, API, OG card, and community features."""

from __future__ import annotations

import datetime as dt

import pytest
from django.contrib.auth import get_user_model

from ortida.core import review
from ortida.core.models import (
    CreatorPreviewConnection,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
    PublicSubmission,
    RecordResponse,
)


def _seed_two_creators_and_brands():
    c1 = CreatorPreviewProfile.objects.create(
        slug="alpha-creator",
        display_name="Alpha Creator",
        platform="telegram",
        handle="alphacreator",
        specialty="Tech & delivery",
        source_title="Channel",
        source_url="https://t.me/s/alphacreator",
        checked_on=dt.date(2026, 11, 1),
    )
    c2 = CreatorPreviewProfile.objects.create(
        slug="beta-creator",
        display_name="Beta Creator",
        platform="youtube",
        handle="betacreator",
        specialty="Real estate & reviews",
        source_title="Channel",
        source_url="https://www.youtube.com/@betacreator",
        checked_on=dt.date(2026, 11, 1),
    )
    b1 = CreatorPreviewTarget.objects.create(
        slug="nrg-tower",
        display_name="NRG Tower",
        kind="brand",
        sector="real_estate",
    )
    b2 = CreatorPreviewTarget.objects.create(
        slug="fast-pay",
        display_name="Fast Pay",
        kind="brand",
        sector="fintech",
    )
    b_own = CreatorPreviewTarget.objects.create(
        slug="alpha-school",
        display_name="Alpha School",
        kind="learning_center",
        sector="edtech",
    )

    r1 = CreatorPreviewConnection.objects.create(
        slug="alpha-nrg-1",
        creator=c1,
        target=b1,
        kind="promotion",
        summary="Alpha promoted NRG Tower.",
        summary_uz="Alpha NRG Tower majmuasini reklama qildi.",
        summary_ru="Alpha прорекламировал ЖК NRG Tower.",
        summary_en="Alpha promoted NRG Tower.",
        evidence_quote="NRG Tower bilan yangi kvartira — ALPHA10 kodi.",
        disclosure="#reklama",
        offer="10% discount with code ALPHA10",
        promo_code="ALPHA10",
        source_title="Telegram post",
        source_url="https://t.me/s/alphacreator/101",
        source_date=dt.date(2026, 10, 12),
        reviewed_on=dt.date(2026, 11, 5),
        status="reviewed",
        provenance="human",
        source_check="quote_found",
    )
    r2 = CreatorPreviewConnection.objects.create(
        slug="beta-nrg-2",
        creator=c2,
        target=b1,
        kind="campaign",
        summary="Beta appeared in the NRG Tower campaign.",
        summary_uz="Beta NRG Tower kampaniyasida ishtirok etdi.",
        summary_ru="Beta участвовал в кампании NRG Tower.",
        summary_en="Beta appeared in the NRG Tower campaign.",
        source_title="YouTube video",
        source_url="https://t.me/s/betacreator/202",
        source_date=dt.date(2026, 10, 20),
        reviewed_on=dt.date(2026, 11, 5),
        status="reviewed",
        provenance="human",
        source_check="not_found",
    )
    r3 = CreatorPreviewConnection.objects.create(
        slug="alpha-fastpay-3",
        creator=c1,
        target=b2,
        kind="promotion",
        summary="Alpha promoted Fast Pay.",
        summary_uz="Alpha Fast Pay ilovasini tavsiya qildi.",
        summary_ru="Alpha рекомендовал Fast Pay.",
        summary_en="Alpha promoted Fast Pay.",
        source_title="Telegram post",
        source_url="https://t.me/s/alphacreator/102",
        source_date=dt.date(2026, 11, 1),
        reviewed_on=dt.date(2026, 11, 5),
        status="reviewed",
        provenance="human",
    )
    r4 = CreatorPreviewConnection.objects.create(
        slug="alpha-school-founder",
        creator=c1,
        target=b_own,
        kind="founding",
        summary="Alpha founded Alpha School.",
        summary_uz="Alpha Alpha School markaziga asos solgan.",
        summary_ru="Alpha основал учебный центр Alpha School.",
        summary_en="Alpha founded Alpha School.",
        source_title="Website",
        source_url="https://example.org/about",
        reviewed_on=dt.date(2026, 11, 5),
        source_locator="About page",
        evidence_basis="document",
        status="reviewed",
        provenance="human",
    )
    return c1, c2, b1, b2, b_own, (r1, r2, r3, r4)


@pytest.mark.django_db
def test_homepage_localized_briefing_waves_and_sectors(client):
    _seed_two_creators_and_brands()

    uz = client.get("/uz/")
    assert uz.status_code == 200
    uz_html = uz.content.decode("utf-8")
    assert "Reklama ortidagi aloqalar" in uz_html
    assert "NRG Tower" in uz_html
    assert "Alpha NRG Tower majmuasini reklama qildi." in uz_html
    assert "ALPHA10" in uz_html
    assert 'id="home-signal-data"' in uz_html
    assert "style=" not in uz_html
    assert 'property="og:image"' in uz_html
    assert "noindex" not in uz.get("X-Robots-Tag", "")

    ru = client.get("/ru/")
    assert ru.status_code == 200
    ru_html = ru.content.decode("utf-8")
    assert "Связи за рекламой" in ru_html
    assert "Alpha прорекламировал ЖК NRG Tower." in ru_html


@pytest.mark.django_db
def test_bot_summary_localization_and_submit_url_prefill(client):
    c1, _c2, _b1, b2, _b_own, _recs = _seed_two_creators_and_brands()
    stub = CreatorPreviewConnection.objects.create(
        slug="bot-stub-row",
        creator=c1,
        target=b2,
        kind="promotion",
        status="reviewed",
        provenance="model",
        summary="Alpha Creator published telegram content connecting to Fast Pay.",
        summary_en="Alpha Creator published telegram content connecting to Fast Pay.",
        summary_uz="",
        summary_ru="",
        source_title="Stub post",
        source_url="https://t.me/alphacreator/999",
        source_date=dt.date(2026, 11, 10),
    )
    uz_text, uz_lang = stub.localized_summary("uz")
    ru_text, ru_lang = stub.localized_summary("ru")
    assert uz_lang == "uz-Latn"
    assert "published telegram content" not in uz_text
    assert "Fast Pay" in uz_text
    assert ru_lang == "ru"
    assert "Fast Pay" in ru_text

    sub = client.get("/uz/submit?url=https://t.me/alphacreator/555")
    assert sub.status_code == 200
    assert "https://t.me/alphacreator/555" in sub.content.decode("utf-8")

    for route in ("/uz/map", "/uz/offers", f"/uz/creators/{c1.slug}", f"/uz/brands/{b2.slug}"):
        resp = client.get(route)
        assert resp.status_code == 200
        assert "style=" not in resp.content.decode("utf-8")

    # Map must not have the removed Sayohat/Tour feature and must pass localized hover labels.
    map_uz = client.get("/uz/map").content.decode("utf-8")
    assert "data-map-tour" not in map_uz
    assert "Sayohat" not in map_uz
    assert 'data-label-record="dalil"' in map_uz
    assert 'data-label-partner="hamkor"' in map_uz


@pytest.mark.django_db
def test_localization_and_accurate_verdicts_across_uz_and_ru(client):
    from ortida.core.creator_map import entity_verdict
    from ortida.core.models import CreatorPreviewSourceReview

    creator = CreatorPreviewProfile.objects.create(
        slug="bek-vines",
        display_name="Ozodbek Manapov",
        platform="instagram",
        handle="bek_vines",
        specialty="Comedy sketches, Reels & ONE23 founder",
        source_title="Hafi · Uzbekistan Instagram audience list",
        source_url="https://hafi.pro/top/most-followed-instagram/uzbekistan",
        checked_on=dt.date(2026, 11, 5),
    )
    CreatorPreviewSourceReview.objects.create(
        creator=creator,
        surface=CreatorPreviewSourceReview.Surface.INSTAGRAM,
        source_url="https://www.instagram.com/bek_vines/",
        from_on=dt.date(2026, 10, 1),
        through_on=dt.date(2026, 11, 5),
        checked_on=dt.date(2026, 11, 5),
        status=CreatorPreviewSourceReview.Status.PARTIAL,
        items_checked=2,
        note="Read the founder bio and the October 27 caption and co-author header. Older posts and video content await review.",
    )
    brand = CreatorPreviewTarget.objects.create(
        slug="imarat-development",
        display_name="Imarat Development",
        kind="investigated",
        sector="real_estate",
        risk_level="investigated",
        risk_summary="Tracked for widespread influencer installment-housing promotions, buyer complaints, and Tashkent IIBB criminal fraud investigation.",
    )
    CreatorPreviewConnection.objects.create(
        slug="bek-promo-loc-test",
        creator=creator,
        target=brand,
        kind="promotion",
        summary="English summary.",
        summary_uz="O‘zbekcha qisqacha izoh.",
        summary_ru="Краткое описание на русском.",
        summary_en="English summary.",
        offer="Code AXROR. The post does not state a discount amount.",
        promo_code="AXROR",
        source_locator="Public channel post 657 · message text",
        disclosure="Reklama huquqi asosida (publisher article)",
        source_title="Axror Alixonov · Telegram post 657",
        source_url="https://t.me/s/axror_alixonov/657",
        source_date=dt.date(2026, 1, 15),
        reviewed_on=dt.date(2026, 11, 5),
        status="reviewed",
        provenance="human",
    )

    c_uz = client.get("/uz/creators/bek-vines").content.decode("utf-8")
    assert "Komediya skechlari, Reels va ONE23 asoschisi" in c_uz
    assert "Comedy sketches" not in c_uz
    assert "Older posts and video content await review" not in c_uz

    b_uz = client.get("/uz/brands/imarat-development").content.decode("utf-8")
    assert "Ko‘chmas mulk bo‘lib to‘lash" in b_uz
    assert "Tracked for widespread influencer" not in b_uz

    r_uz = client.get("/uz/records/bek-promo-loc-test").content.decode("utf-8")
    assert "AXROR promokodi. Postda chegirma miqdori ko‘rsatilmagan." in r_uz
    assert "Ochiq kanal posti #657 · post matni" in r_uz
    assert "(nashr maqolasi)" in r_uz
    assert "The post does not state" not in r_uz

    # Award/show/founder verdicts must NOT falsely claim "bloger tomonidan targ'ib qilingan"
    award_verdict_uz = entity_verdict(
        "TEHNIKUM Awards",
        {"total": 10, "ads_total": 0, "collab_total": 0, "disclosed": 0, "ad_disclosed": 0, "own_ventures": 0, "counterparts": 10, "creator_counterparts": 10},
        is_creator=False,
        locale="uz",
    )
    assert "targ‘ib" not in award_verdict_uz
    assert "reklama belgisi" not in award_verdict_uz


@pytest.mark.django_db
def test_creator_and_brand_dossiers_overlaps_and_legacy_redirects(client):
    c1, _c2, b1, _b2, _b_own, _recs = _seed_two_creators_and_brands()

    creator_resp = client.get(f"/uz/creators/{c1.slug}")
    assert creator_resp.status_code == 200
    c_html = creator_resp.content.decode("utf-8")
    assert "Alpha School" in c_html
    assert "O‘z bizneslari va asoschilik" in c_html

    brand_resp = client.get(f"/en/brands/{b1.slug}")
    assert brand_resp.status_code == 200
    b_html = brand_resp.content.decode("utf-8")
    assert "Fast Pay" in b_html  # 2-hop shared creator overlap!
    assert "2026-10" in b_html  # monthly timeline strip!

    # Legacy 301 redirects stay unbroken
    assert client.get(f"/en/organizations/{b1.slug}").status_code == 301
    assert client.get("/en/connections").status_code == 301
    assert client.get("/en/connections/alpha-nrg-1").status_code == 301
    assert client.get("/en/explore").status_code == 301


@pytest.mark.django_db
def test_offers_changes_and_compare_views(client):
    _seed_two_creators_and_brands()

    offers = client.get("/en/offers?q=ALPHA10")
    assert offers.status_code == 200
    assert "ALPHA10" in offers.content.decode("utf-8")
    assert "NRG Tower" in offers.content.decode("utf-8")

    changes = client.get("/en/changes")
    assert changes.status_code == 200
    ch_html = changes.content.decode("utf-8")
    assert "Beta Creator" in ch_html
    assert "alpha-fastpay-3" not in ch_html

    cmp_resp = client.get("/en/compare?a=creator:alpha-creator&b=creator:beta-creator")
    assert cmp_resp.status_code == 200
    cmp_html = cmp_resp.content.decode("utf-8")
    assert "NRG Tower" in cmp_html
    assert "Fast Pay" in cmp_html


@pytest.mark.django_db
def test_dynamic_og_png_cards_and_public_api(client):
    _seed_two_creators_and_brands()

    for path in (
        "/og/home/uz.png",
        "/og/record/uz/alpha-nrg-1.png",
        "/og/creator/ru/alpha-creator.png",
        "/og/brand/en/nrg-tower.png",
    ):
        resp = client.get(path)
        assert resp.status_code == 200
        assert resp["Content-Type"] == "image/png"
        assert resp.content.startswith(b"\x89PNG\r\n\x1a\n")

    api_rec = client.get("/api/v1/records?locale=uz&sector=real_estate")
    assert api_rec.status_code == 200
    data = api_rec.json()
    assert data["count"] == 2
    assert data["results"][0]["sector"] == "real_estate"

    api_offers = client.get("/api/v1/offers?q=ALPHA10")
    assert api_offers.status_code == 200
    assert api_offers.json()["count"] == 1

    api_changes = client.get("/api/v1/changes")
    assert api_changes.status_code == 200
    assert api_changes.json()["count"] == 1

    json_export = client.get("/uz/records.json?sector=fintech")
    assert json_export.status_code == 200
    assert json_export.json()["count"] == 1

    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "Disallow: /uz/admin-dashboard" in robots.content.decode("utf-8")
    assert "Sitemap:" in robots.content.decode("utf-8")

    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    sm_xml = sitemap.content.decode("utf-8")
    assert "/uz/brands/nrg-tower" in sm_xml
    assert "/uz/records/alpha-nrg-1" in sm_xml

    brand_resp = client.get("/en/brands/nrg-tower")
    assert brand_resp.status_code == 200
    assert brand_resp.context["stats"]["counterparts"] == 2


@pytest.mark.django_db
def test_public_submission_official_response_and_target_merge_workflow(client):
    _c1, _c2, b1, _b2, _b_own, _recs = _seed_two_creators_and_brands()
    dup = CreatorPreviewTarget.objects.create(slug="nrg-tower-dup", display_name="NRG Tower Duplicate", kind="brand")

    # 1. Public tip submission
    tip_resp = client.post(
        "/uz/submit",
        {
            "source_url": "https://t.me/s/alphacreator/999",
            "creator_hint": "@alphacreator",
            "brand_hint": "NRG Tower",
            "note": "Explicit #reklama post pushing apartments.",
        },
    )
    assert tip_resp.status_code == 302
    sub = PublicSubmission.objects.get()
    assert sub.status == PublicSubmission.Status.PENDING

    # 2. Record official response stays hidden until editor publishes it
    reply_resp = client.post(
        "/en/records/alpha-nrg-1",
        {
            "kind": RecordResponse.Kind.OFFICIAL_REPLY,
            "author_name": "Alpha PR",
            "author_role": "Manager",
            "body": "We confirm this campaign took place in October 2026.",
        },
    )
    assert reply_resp.status_code == 302
    rr = RecordResponse.objects.get()
    assert rr.status == RecordResponse.Status.PENDING
    assert "We confirm this campaign" not in client.get("/en/records/alpha-nrg-1").content.decode("utf-8")

    # 3. Staff editor publishes reply, handles tip, and merges duplicate target
    User = get_user_model()
    staff = User.objects.create_superuser("editor1", "editor@example.org", "super-strong-password-99")
    client.force_login(staff)

    review.moderate_response(rr.pk, "publish", staff)
    assert "We confirm this campaign" in client.get("/en/records/alpha-nrg-1").content.decode("utf-8")

    review.moderate_submission(sub.pk, "convert", staff)
    sub.refresh_from_db()
    assert sub.status == PublicSubmission.Status.CONVERTED

    merge_resp = client.post(
        "/en/admin-dashboard/review",
        {"action_type": "merge_targets", "duplicate_slug": dup.slug, "survivor_slug": b1.slug},
    )
    assert merge_resp.status_code == 302
    dup.refresh_from_db()
    assert dup.merged_into_id == b1.slug
    redir = client.get(f"/en/brands/{dup.slug}")
    assert redir.status_code == 301
    assert redir["Location"].endswith(f"/en/brands/{b1.slug}")
