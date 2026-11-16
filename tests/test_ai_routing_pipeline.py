import json
from decimal import Decimal

import pytest
from django.conf import settings
from django.core.management import call_command

from ortida.core import ai_router, creator_map, pipeline, preview_gemini, preview_triage, scrapers
from ortida.core.models import (
    AIUsageLog,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewTarget,
    PipelineRunLog,
    SocialPostIngest,
    TargetConnection,
)


@pytest.mark.django_db
def test_tiered_routing_primary_flash_lite_for_routine_post(monkeypatch):
    def fake_generate(body, api_key, *, model="", timeout=60):
        assert model == "gemini-3.5-flash-lite"
        return (
            {
                "confidence": 0.92,
                "requires_deep_analysis": False,
                "entities": [
                    {
                        "slug": "uzum-market",
                        "display_name": "Uzum Market",
                        "kind": "company",
                        "risk_level": "none",
                    },
                ],
                "connections": [
                    {
                        "source_name": "Test Blogger",
                        "source_kind": "creator",
                        "target_name": "Uzum Market",
                        "target_kind": "company",
                        "kind": "promotion",
                        "summary": "Shared Uzum Market promo code in routine Telegram post.",
                        "is_high_risk": False,
                        "disclosure": "reklama",
                        "offer": "TEST15",
                        "confidence": 0.92,
                    },
                ],
                "risk_assessment": {"is_high_risk": False, "risk_level": "none"},
            },
            {
                "promptTokenCount": 400,
                "candidatesTokenCount": 120,
                "thoughtsTokenCount": 0,
                "cachedContentTokenCount": 0,
                "totalTokenCount": 520,
            },
            85,
        )

    monkeypatch.setattr(preview_gemini, "generate_raw", fake_generate)
    post = SocialPostIngest.objects.create(
        platform="telegram",
        author_handle="test_blogger",
        source_url="https://t.me/test_blogger/101",
        raw_text="Uzum Market promo code TEST15 is active this week. #reklama",
        content_hash="a" * 64,
    )
    result = ai_router.route_and_analyze(
        post.raw_text,
        ingest_post=post,
        author_name="Test Blogger",
        author_handle="test_blogger",
        platform="telegram",
        api_key="test-key",
        use_ai=True,
    )

    assert result.tier_used == "primary"
    assert result.model_used == "gemini-3.5-flash-lite"
    assert result.escalated is False
    assert result.total_tokens == 520
    # 400 / 1M * 0.075 + 120 / 1M * 0.30 = 0.000030 + 0.000036 = 0.000066
    assert result.total_cost_usd == Decimal("0.000066")
    log = AIUsageLog.objects.get(ingest_post=post)
    assert log.tier == AIUsageLog.Tier.PRIMARY
    assert log.status == AIUsageLog.Status.SUCCESS


@pytest.mark.django_db
def test_tiered_routing_direct_fallback_flash_38_for_imarat_scandal(monkeypatch):
    models_called = []

    def fake_generate(body, api_key, *, model="", timeout=60):
        models_called.append(model)
        return (
            {
                "confidence": 0.94,
                "requires_deep_analysis": False,
                "entities": [
                    {
                        "slug": "imarat-development",
                        "display_name": "Imarat Development",
                        "kind": "investigated",
                        "risk_level": "investigated",
                        "risk_category": "real_estate_dispute",
                    },
                ],
                "connections": [
                    {
                        "source_name": "Promo Creator",
                        "source_kind": "creator",
                        "target_name": "Imarat Development",
                        "target_kind": "investigated",
                        "kind": "high_risk_promo",
                        "summary": "Promoted Imarat Development apartment installment campaign.",
                        "is_high_risk": True,
                        "risk_flag_reason": "Matched investigated real estate watchlist",
                        "confidence": 0.94,
                    },
                ],
                "risk_assessment": {
                    "is_high_risk": True,
                    "risk_level": "investigated",
                    "risk_category": "real_estate_dispute",
                },
            },
            {
                "promptTokenCount": 500,
                "candidatesTokenCount": 200,
                "thoughtsTokenCount": 150,
                "totalTokenCount": 850,
            },
            210,
        )

    monkeypatch.setattr(preview_gemini, "generate_raw", fake_generate)
    post = SocialPostIngest.objects.create(
        platform="instagram",
        author_handle="promo_creator",
        source_url="https://www.instagram.com/p/imarat-101/",
        raw_text="Imarat Development boshlang'ich to'lovsiz uy va bo'lib to'lashga kvartira taklif qiladi.",
        mentioned_handles=["imarat_development"],
        content_hash="b" * 64,
    )
    result = ai_router.route_and_analyze(
        post.raw_text,
        ingest_post=post,
        author_name="Promo Creator",
        author_handle="promo_creator",
        platform="instagram",
        mentions=post.mentioned_handles,
        api_key="test-key",
        use_ai=True,
    )

    assert models_called == ["gemini-3.8-flash"]
    assert result.tier_used == "fallback"
    assert result.routing_reason == "high_risk_scandal"
    log = AIUsageLog.objects.get(ingest_post=post)
    assert log.tier == AIUsageLog.Tier.FALLBACK
    assert log.thought_tokens == 150
    assert result.total_cost_usd > Decimal("0")


@pytest.mark.django_db
def test_tiered_routing_low_confidence_escalation_and_primary_failure(monkeypatch):
    calls = []

    def fake_generate(body, api_key, *, model="", timeout=60):
        calls.append(model)
        if model == "gemini-3.5-flash-lite":
            return (
                {
                    "confidence": 0.52,
                    "requires_deep_analysis": True,
                    "entities": [],
                    "connections": [],
                    "risk_assessment": {"is_high_risk": False, "risk_level": "none"},
                },
                {"promptTokenCount": 200, "candidatesTokenCount": 50, "totalTokenCount": 250},
                45,
            )
        return (
            {
                "confidence": 0.91,
                "requires_deep_analysis": False,
                "entities": [
                    {
                        "slug": "najot-talim",
                        "display_name": "Najot Ta'lim",
                        "kind": "learning_center",
                        "risk_level": "none",
                    },
                ],
                "connections": [
                    {
                        "source_name": "Mentor",
                        "source_kind": "creator",
                        "target_name": "Najot Ta'lim",
                        "target_kind": "learning_center",
                        "kind": "teaches_at",
                        "summary": "Teaches software bootcamp at Najot Ta'lim.",
                        "confidence": 0.91,
                    },
                ],
                "risk_assessment": {"is_high_risk": False, "risk_level": "none"},
            },
            {"promptTokenCount": 300, "candidatesTokenCount": 140, "thoughtsTokenCount": 80, "totalTokenCount": 520},
            140,
        )

    monkeypatch.setattr(preview_gemini, "generate_raw", fake_generate)
    post = SocialPostIngest.objects.create(
        platform="telegram",
        author_handle="mentor_uz",
        source_url="https://t.me/mentor_uz/55",
        raw_text="Darslarimiz yangi oqimda boshlanmoqda @najot_talim",
        mentioned_handles=["najot_talim"],
        content_hash="c" * 64,
    )
    result = ai_router.route_and_analyze(
        post.raw_text,
        ingest_post=post,
        author_name="Mentor",
        author_handle="mentor_uz",
        mentions=post.mentioned_handles,
        api_key="test-key",
        use_ai=True,
    )

    assert calls == ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
    assert result.escalated is True
    assert result.tier_used == "both"
    logs = list(AIUsageLog.objects.filter(ingest_post=post).order_by("created_at"))
    assert len(logs) == 2
    assert logs[0].status == AIUsageLog.Status.ESCALATED
    assert logs[1].status == AIUsageLog.Status.SUCCESS

    # Also verify primary InferenceError escalates cleanly to fallback
    def fail_primary_then_ok(body, api_key, *, model="", timeout=60):
        if model == "gemini-3.5-flash-lite":
            raise preview_gemini.InferenceError("HTTP 503")
        return fake_generate(body, api_key, model=model, timeout=timeout)

    monkeypatch.setattr(preview_gemini, "generate_raw", fail_primary_then_ok)
    post2 = SocialPostIngest.objects.create(
        platform="telegram",
        author_handle="mentor_uz",
        source_url="https://t.me/mentor_uz/56",
        raw_text="Bootcamp schedule update.",
        content_hash="d" * 64,
    )
    res2 = ai_router.route_and_analyze(post2.raw_text, ingest_post=post2, api_key="test-key", use_ai=True)
    assert res2.escalated is True
    assert AIUsageLog.objects.filter(ingest_post=post2, status=AIUsageLog.Status.FAILED).exists()
    assert AIUsageLog.objects.filter(ingest_post=post2, status=AIUsageLog.Status.SUCCESS).exists()


@pytest.mark.django_db
def test_scrapers_parse_all_platforms_and_ingest():
    tg_html = """
    <div class="tgme_widget_message" data-post="kurbanoffnet/777">
      <div class="tgme_widget_message_text">Yangi maqola: @iman_invest va @pdp_academy hamkorligi https://spot.uz/uz/story</div>
      <a class="tgme_widget_message_date" href="https://t.me/kurbanoffnet/777"><time datetime="2026-10-12T10:00:00+00:00"></time></a>
    </div>
    """
    ig_json = json.dumps({
        "data": {
            "user": {
                "username": "timuralimov",
                "biography": "Promo & ads @mega_konkurs_uz",
                "edge_owner_to_timeline_media": {
                    "edges": [
                        {
                            "node": {
                                "shortcode": "CxDemo99",
                                "taken_at_timestamp": 1760000000,
                                "edge_media_to_caption": {"edges": [{"node": {"text": "Imarat Development aksiya!"}}]},
                                "coauthor_producers": [{"username": "imarat_development"}],
                            },
                        },
                    ],
                },
            },
        },
    })
    yt_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">
      <entry>
        <title>Python Backend Bootcamp</title>
        <link rel="alternate" href="https://www.youtube.com/watch?v=py123"/>
        <published>2026-10-15T12:00:00Z</published>
        <media:group><media:description>O'quv markazi @pdp_academy bilan IT kurs.</media:description></media:group>
      </entry>
    </feed>"""
    tt_json = json.dumps({
        "itemList": [
            {"id": "998877", "desc": "Iman Invest sharh @iman_invest", "author": {"uniqueId": "fin_uz"}},
        ],
    })
    web_html = "<html><head><title>Gazeta: Imarat mojarosi</title><meta property='og:description' content='Tergov va prokuratura xabari Imarat Development haqida.'></head><body><p>Batafsil maqola matni shu yerda berilgan.</p></body></html>"

    tg_posts = scrapers.parse_telegram_channel(tg_html, "https://t.me/s/kurbanoffnet")
    ig_posts = scrapers.parse_instagram_source(ig_json, "https://www.instagram.com/timuralimov/")
    yt_posts = scrapers.parse_youtube_source(yt_xml, "https://www.youtube.com/feeds/videos.xml?channel_id=UC1", handle="pdp")
    tt_posts = scrapers.parse_tiktok_source(tt_json, "https://www.tiktok.com/@fin_uz")
    web_posts = scrapers.parse_web_article(web_html, "https://gazeta.uz/uz/imarat")

    assert len(tg_posts) == 1 and "iman_invest" in tg_posts[0].mentioned_handles
    assert len(ig_posts) == 2 and "imarat_development" in ig_posts[1].mentioned_handles
    assert len(yt_posts) == 1 and yt_posts[0].platform == "youtube"
    assert len(tt_posts) == 1 and "tiktok.com/@fin_uz/video/998877" in tt_posts[0].source_url
    assert len(web_posts) == 1 and "Tergov" in web_posts[0].text

    stored = scrapers.ingest_scraped_posts(tg_posts + ig_posts + yt_posts + tt_posts + web_posts)
    assert len(stored) == 6
    # Running twice deduplicates cleanly by canonical source_url
    stored_again = scrapers.ingest_scraped_posts(tg_posts)
    assert len(stored_again) == 1
    assert SocialPostIngest.objects.count() == 6

    # Verify multi-page Telegram pagination via ?before=<id> and alias resolution
    fetched_urls = []
    page1_html = """
    <div class="tgme_widget_message" data-post="kurbanoffnet/500">
      <div class="tgme_widget_message_text">2025 post with @one23_uz</div>
      <a class="tgme_widget_message_date" href="https://t.me/kurbanoffnet/500"><time datetime="2025-06-10T10:00:00+00:00"></time></a>
    </div>
    """
    page2_html = """
    <div class="tgme_widget_message" data-post="kurbanoffnet/120">
      <div class="tgme_widget_message_text">2023 archive post with @purebyliil</div>
      <a class="tgme_widget_message_date" href="https://t.me/kurbanoffnet/120"><time datetime="2023-04-10T10:00:00+00:00"></time></a>
    </div>
    """

    def fake_fetch(url, **kwargs):
        fetched_urls.append(url)
        if "before=500" in url:
            return 200, page2_html.encode("utf-8"), "text/html"
        return 200, page1_html.encode("utf-8"), "text/html"

    multi_posts = scrapers.fetch_and_parse_source(
        "https://t.me/s/kurbanoffnet",
        platform="telegram",
        handle="kurbanoffnet",
        fetch_fn=fake_fetch,
        max_pages=2,
        since_year=2022,
    )
    assert len(multi_posts) == 2
    assert any("before=500" in u for u in fetched_urls)

    rule_struct = ai_router.extract_rule_based_structure(
        "Founder of @one23_uz and partner with @purebyliil",
        author_name="Bek Vines",
        author_handle="bek_vines",
        platform="instagram",
        mentions=["one23_uz", "purebyliil", "bek_vines"],
    )
    slugs = {e["slug"] for e in rule_struct["entities"]}
    assert "one23" in slugs
    assert "pure-by-liil" in slugs
    assert "bek-vines" not in slugs


@pytest.mark.django_db
def test_pipeline_seed_and_cli_execution_builds_expanded_and_high_risk_graph():
    assert "run-social-pipeline-hourly" in settings.CELERY_BEAT_SCHEDULE
    call_command("run_social_pipeline", "--seed-expanded-network", "--auto-map")

    assert CreatorPreviewTarget.objects.filter(slug="imarat-development", risk_level="investigated").exists()
    assert CreatorPreviewTarget.objects.filter(slug="iman-invest", risk_level="investigated").exists()
    assert CreatorPreviewTarget.objects.filter(slug="tehnikum-school", kind="learning_center").exists()
    assert CreatorPreviewTarget.objects.filter(slug="englify", kind="learning_center").exists()
    assert CreatorPreviewTarget.objects.filter(slug="profsoyuz-creator-network", kind="promo_network").exists()
    assert CreatorPreviewTarget.objects.filter(kind="it_course").count() >= 7
    assert CreatorPreviewTarget.objects.filter(kind="learning_center").count() >= 8
    assert CreatorPreviewTarget.objects.filter(kind="educator").count() >= 2
    assert TargetConnection.objects.filter(kind="offers_course").exists()
    assert TargetConnection.objects.filter(kind="teaches_at").exists()
    assert TargetConnection.objects.filter(kind="instructs_course").exists()
    assert CreatorPreviewMonitor.objects.count() >= 5
    assert PipelineRunLog.objects.filter(trigger="manual_cli").exists()

    triage_res = preview_triage.expanded_triage_signals(
        "Imarat Development bo'lib to'lashga kvartira @imarat_development", mentions=["imarat_development"],
    )
    assert triage_res["is_high_risk"] is True

    # Verify new ingested post mentioning Iman Invest produces no risk labels on profiles/connections (Step 4;
    # Step 6 further stops profile auto-creation and rules-only connection creation on use_ai=False).
    iman_before = CreatorPreviewTarget.objects.get(slug="iman-invest")
    ingest = SocialPostIngest.objects.create(
        platform="telegram",
        author_handle="new_fin_blogger",
        source_url="https://t.me/new_fin_blogger/42",
        raw_text="Halol investitsiya oyiga 20% daromad @iman_invest orqali!",
        mentioned_handles=["iman_invest"],
        content_hash="e" * 64,
    )
    run_log = pipeline.run_pipeline(
        platforms=["telegram"], auto_map=True, use_ai=False, trigger="test_run",
        fetch_fn=lambda url, **kw: (200, b"", "text/html"),
    )
    assert run_log.status == PipelineRunLog.Status.COMPLETED
    ingest.refresh_from_db()
    assert ingest.risk_signals
    assert not CreatorPreviewConnection.objects.filter(source_url=ingest.source_url, is_high_risk=True).exists()
    assert not CreatorPreviewConnection.objects.filter(source_url=ingest.source_url, kind="high_risk_promo").exists()
    if ingest.creator_id:
        assert ingest.creator.risk_level == "none"
    iman_after = CreatorPreviewTarget.objects.get(slug="iman-invest")
    assert iman_after.risk_level == iman_before.risk_level

    ctx = creator_map.map_context()
    assert ctx["records"] == []
    assert ctx["links"] == []


@pytest.mark.django_db
def test_source_url_verification_cyrillic_slug_and_telegram_search():
    assert not scrapers.is_verified_source_url("https://www.instagram.com/iman.uz/")
    assert not scrapers.is_verified_source_url("https://www.instagram.com/bek_vines/reel/CyBekUzum23/")
    assert not scrapers.is_verified_source_url("https://www.youtube.com/watch?v=payme-subyektiv")
    assert scrapers.is_verified_source_url("https://t.me/s/imanumapp/966")
    assert scrapers.is_verified_source_url("https://www.youtube.com/watch?v=AhGAiIsRSlE")
    assert scrapers.is_verified_source_url("https://www.instagram.com/bek_vines/reel/DfMxgmNIRw8/")

    search_html = """
    <div class="tgme_widget_message" data-post="imanumapp/966">
      <div class="tgme_widget_message_text">Official IMAN Instagram https://instagram.com/imaninvest/</div>
      <a class="tgme_widget_message_date" href="https://t.me/imanumapp/966"><time datetime="2023-01-17T10:00:00+00:00"></time></a>
    </div>
    """
    seen_urls = []

    def fake_search_fetch(url, **kwargs):
        seen_urls.append(url)
        return 200, search_html.encode("utf-8"), "text/html"

    posts = scrapers.search_telegram_channel(
        "imanumapp", "instagram", fetch_fn=fake_search_fetch, since_year=2021,
    )
    assert len(posts) == 1
    assert posts[0].source_url == "https://t.me/s/imanumapp/966"
    assert any("?q=instagram" in u for u in seen_urls)

    cyr_sanitized = ai_router._sanitize_ai_output({
        "confidence": 0.9,
        "entities": [
            {"slug": "", "display_name": "Ташкент Плаза", "kind": "company"},
            {"slug": "gazyoqbot", "display_name": "Gaz Yoq Bot", "kind": "company"},
        ],
        "connections": [],
    })
    ent_slugs = {e["slug"] for e in cyr_sanitized["entities"]}
    assert "tashkent-plaza" in ent_slugs
    assert "entity" not in ent_slugs
    assert "gazyoqbot" not in ent_slugs

    pipeline.seed_expanded_network()
    iman = CreatorPreviewTarget.objects.get(slug="iman-invest")
    assert iman.metadata.get("instagram_handle") == "imaninvest"
    assert iman.metadata.get("instagram_url") == "https://www.instagram.com/imaninvest/"
    assert not any(
        not scrapers.is_verified_source_url(u)
        for u in CreatorPreviewConnection.objects.values_list("source_url", flat=True)
    )
    assert not any(
        not scrapers.is_verified_source_url(u)
        for u in TargetConnection.objects.values_list("source_url", flat=True)
    )
