import json
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client

from ortida.core import admin_dashboard, pipeline
from ortida.core.models import (
    AIUsageLog,
    AnalyticsEvent,
    CreatorPreviewConnection,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
    EditorialMembership,
    PipelineRunLog,
    SocialPostIngest,
    TargetConnection,
)


@pytest.mark.django_db
def test_analytics_middleware_and_beacon_api(settings):
    settings.CREATOR_PREVIEW = True
    settings.HOSTED_CREATOR_PREVIEW = False
    settings.ORTIDA_ANALYTICS_ENABLED = True
    pipeline.seed_expanded_network()
    CreatorPreviewConnection.objects.filter(slug="exp-timur-imarat").update(status="reviewed")

    client = Client(REMOTE_ADDR="127.0.0.1")
    res_map = client.get("/en/map")
    res_search = client.get("/en/index?q=Imarat")
    res_target = client.get("/en/organizations/imarat-development")
    res_conn = client.get("/en/connections/exp-timur-imarat")
    res_admin = client.get("/en/admin-dashboard")

    assert res_map.status_code == 200
    assert res_search.status_code == 200
    assert res_target.status_code == 200
    assert res_conn.status_code == 200
    assert res_admin.status_code == 200

    # Middleware skips admin-dashboard page views, records public routes + search query
    assert not AnalyticsEvent.objects.filter(path="/en/admin-dashboard").exists()
    assert AnalyticsEvent.objects.filter(event_type=AnalyticsEvent.EventType.PAGE_VIEW).count() >= 4
    assert AnalyticsEvent.objects.filter(
        event_type=AnalyticsEvent.EventType.SEARCH_QUERY, search_term="Imarat",
    ).exists()
    assert AnalyticsEvent.objects.filter(entity_slug="imarat-development").exists()
    assert AnalyticsEvent.objects.filter(connection_slug="exp-timur-imarat").exists()

    # Session hashes should be salted digests rather than literal IP addresses
    hashes = set(AnalyticsEvent.objects.values_list("session_hash", flat=True))
    assert all(len(h) == 32 and "127.0.0.1" not in h for h in hashes)

    # Test analytics beacon POST endpoint
    ok_beacon = client.post(
        "/api/v1/analytics/event",
        data=json.dumps({
            "event_type": "connection_click",
            "connection_slug": "exp-timur-imarat",
            "locale": "en",
            "path": "/en/map",
        }),
        content_type="application/json",
    )
    assert ok_beacon.status_code == 201
    assert AnalyticsEvent.objects.filter(
        event_type=AnalyticsEvent.EventType.CONNECTION_CLICK, connection_slug="exp-timur-imarat",
    ).exists()

    bad_beacon = client.post(
        "/api/v1/analytics/event",
        data=json.dumps({"event_type": "drop_table"}),
        content_type="application/json",
    )
    assert bad_beacon.status_code == 400


@pytest.mark.django_db
def test_admin_dashboard_access_control_hosted_vs_local_and_staff(settings):
    pipeline.seed_expanded_network()

    # Remote anonymous visitor in hosted mode must get 404 and no admin links
    settings.CREATOR_PREVIEW = False
    settings.HOSTED_CREATOR_PREVIEW = True
    anon = Client(REMOTE_ADDR="192.0.2.1")
    assert anon.get("/en/admin-dashboard").status_code == 404
    assert anon.get("/api/v1/admin/metrics").status_code == 404
    public_map = anon.get("/en/map")
    assert public_map.status_code == 200
    assert "/en/admin-dashboard" not in public_map.content.decode("utf-8")

    # Authenticated editorial member on hosted mode can access admin dashboard
    User = get_user_model()
    editor = User.objects.create_user(username="lead_editor", password="strong-password-123")
    EditorialMembership.objects.create(user=editor, can_prepare=True, can_review=True)
    anon.force_login(editor)
    assert anon.get("/en/admin-dashboard").status_code == 200
    assert anon.get("/api/v1/admin/metrics").status_code == 200


@pytest.mark.django_db
def test_admin_dashboard_metrics_ai_costs_and_interactive_actions(settings):
    settings.CREATOR_PREVIEW = True
    settings.HOSTED_CREATOR_PREVIEW = False
    pipeline.seed_expanded_network()

    post = SocialPostIngest.objects.create(
        platform="telegram",
        author_handle="kurbanoffnet",
        source_url="https://t.me/kurbanoffnet/8888",
        raw_text="Iman Invest tahlili",
        content_hash="f" * 64,
    )
    AIUsageLog.objects.create(
        ingest_post=post,
        model_name="gemini-3.5-flash-lite",
        tier=AIUsageLog.Tier.PRIMARY,
        routing_reason="routine_scrape",
        prompt_tokens=1000,
        completion_tokens=250,
        cached_tokens=500,
        total_tokens=1250,
        estimated_cost_usd=Decimal("0.000150"),
        latency_ms=70,
        status=AIUsageLog.Status.SUCCESS,
        connections_found=2,
    )
    AIUsageLog.objects.create(
        ingest_post=post,
        model_name="gemini-3.8-flash",
        tier=AIUsageLog.Tier.FALLBACK,
        routing_reason="high_risk_scandal",
        prompt_tokens=1200,
        completion_tokens=400,
        thought_tokens=200,
        total_tokens=1800,
        estimated_cost_usd=Decimal("0.001080"),
        latency_ms=190,
        status=AIUsageLog.Status.SUCCESS,
        connections_found=2,
    )
    PipelineRunLog.objects.create(
        trigger="manual_cli",
        platforms=["telegram", "instagram"],
        status=PipelineRunLog.Status.COMPLETED,
        posts_ingested=14,
        entities_discovered=6,
        connections_mapped=9,
        high_risk_flagged=3,
        primary_calls=11,
        fallback_calls=3,
        total_cost_usd=Decimal("0.001230"),
    )

    client = Client(REMOTE_ADDR="127.0.0.1")
    client.get("/en/organizations/pdp-academy")
    client.post(
        "/api/v1/analytics/event",
        data=json.dumps({"event_type": "connection_click", "connection_slug": "exp-timur-imarat"}),
        content_type="application/json",
    )
    client.post(
        "/api/v1/analytics/event",
        data=json.dumps({"event_type": "source_click", "connection_slug": "exp-timur-imarat"}),
        content_type="application/json",
    )
    client.post(
        "/api/v1/analytics/event",
        data=json.dumps({"event_type": "search_query", "search_term": "Iman Invest"}),
        content_type="application/json",
    )

    metrics = admin_dashboard.collect_admin_metrics("7d")
    assert metrics["ai"]["primary_calls"] == 1
    assert metrics["ai"]["fallback_calls"] == 1
    assert metrics["ai"]["escalation_rate_pct"] == 50
    assert metrics["ai"]["cache_hit_rate_pct"] > 0
    assert metrics["ai"]["primary_avg_latency_ms"] == 70
    assert metrics["ai"]["fallback_avg_latency_ms"] == 190
    assert metrics["ai"]["primary_cost_per_connection"] == Decimal("0.000075")
    assert metrics["ai"]["total_tokens"] == 3050
    assert metrics["ai"]["total_cost_usd"] == Decimal("0.001230")
    assert metrics["ai"]["savings_usd"] > Decimal("0")
    assert metrics["analytics"]["top_high_risk_connections"] == []
    assert any(item["slug"] == "exp-timur-imarat" for item in metrics["analytics"]["top_connections"])
    assert any(item["slug"] == "pdp-academy" for item in metrics["analytics"]["top_educators_courses"])
    assert metrics["analytics"]["evidence_ctr_pct"] == 100
    assert len(metrics["pipeline"]["profile_coverage"]) >= 40
    assert all(p["specialty"] and p["connections"] >= 2 for p in metrics["pipeline"]["profile_coverage"])
    assert len(metrics["pipeline"]["year_breakdown"]) == 6

    resp = client.get("/en/admin-dashboard?range=7d")
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Gemini 3.5 Flash Lite" in html
    assert "Gemini Flash Lite" in html
    assert "Gemini Flash 3.8" in html
    assert "Multi-Year Temporal Coverage (2021–2026)" in html
    assert "Imarat Development" in html
    assert "Iman Invest" in html
    assert "style=" not in html
    assert "<script>" not in html

    api_resp = client.get("/api/v1/admin/metrics?range=7d")
    assert api_resp.status_code == 200
    payload = json.loads(api_resp.content)
    assert payload["ai"]["total_calls"] == 2
    assert payload["risk"]["flagged_connections_total"] == 0
    assert any(item["slug"] == "exp-timur-imarat" for item in payload["analytics"]["top_connections"])

    # Trigger POST pipeline run via Admin UI
    post_resp = client.post(
        "/en/admin-dashboard",
        {"action": "seed_expanded"},
        follow=True,
    )
    assert post_resp.status_code == 200
    assert "Synced expanded network" in post_resp.content.decode("utf-8")


@pytest.mark.django_db
def test_hosted_admin_login_logout_and_role_enforcement(settings):
    settings.CREATOR_PREVIEW = False
    settings.HOSTED_CREATOR_PREVIEW = False
    anon = Client(REMOTE_ADDR="192.0.2.1")
    assert anon.get("/en/admin-dashboard/sign-in").status_code == 404

    settings.HOSTED_CREATOR_PREVIEW = True
    assert anon.get("/en/staff/sign-in").status_code == 404
    login_page = anon.get("/en/admin-dashboard/sign-in")
    assert login_page.status_code == 200
    assert "Operator sign-in" in login_page.content.decode("utf-8")

    User = get_user_model()
    regular = User.objects.create_user(username="reader_only", password="strong-password-123")
    super_admin = User.objects.create_superuser(username="ops_admin", password="strong-password-123")

    # Regular authenticated-eligible user without superuser or EditorialMembership is rejected
    rejected = anon.post(
        "/en/admin-dashboard/sign-in",
        {"username": regular.username, "password": "strong-password-123"},
    )
    assert rejected.status_code == 200
    assert anon.get("/en/admin-dashboard").status_code == 404

    # Superuser can authenticate and open dashboard + metrics API, then sign out
    ok = anon.post(
        "/en/admin-dashboard/sign-in",
        {"username": super_admin.username, "password": "strong-password-123"},
    )
    assert ok.status_code == 302
    assert ok["Location"] == "/en/admin-dashboard"
    dash = anon.get("/en/admin-dashboard")
    assert dash.status_code == 200
    assert "Sign out" in dash.content.decode("utf-8")
    assert anon.get("/api/v1/admin/metrics").status_code == 200

    out = anon.post("/en/admin-dashboard/sign-out")
    assert out.status_code == 302
    assert out["Location"] == "/en/map"
    assert anon.get("/en/admin-dashboard").status_code == 404


@pytest.mark.django_db
def test_sync_deployed_preview_snapshot_reconciles_stale_rows_and_admin_env(settings, monkeypatch):
    settings.HOSTED_CREATOR_PREVIEW = True
    settings.CREATOR_PREVIEW = False
    monkeypatch.setenv("ORTIDA_ADMIN_USERNAME", "deploy_operator")
    monkeypatch.setenv("ORTIDA_ADMIN_PASSWORD", "very-strong-deploy-pass-2026")

    # Inject stale legacy profile & target to ensure sync reconciles DB cleanly
    CreatorPreviewProfile.objects.create(
        slug="stale-old-profile",
        display_name="Stale Profile",
        platform="instagram",
        handle="iman.uz",
        source_title="Broken stale source",
        source_url="https://www.instagram.com/iman.uz/",
        checked_on="2025-01-01",
    )
    CreatorPreviewTarget.objects.create(slug="stale-target", display_name="Stale Target", kind="company")

    call_command("sync_deployed_preview")

    assert not CreatorPreviewProfile.objects.filter(slug="stale-old-profile").exists()
    assert not CreatorPreviewTarget.objects.filter(slug="stale-target").exists()
    assert CreatorPreviewProfile.objects.count() == 41
    assert CreatorPreviewTarget.objects.count() == 176
    assert CreatorPreviewConnection.objects.count() == 229
    assert TargetConnection.objects.count() == 45
    iman = CreatorPreviewTarget.objects.get(slug="iman-invest")
    assert iman.metadata["instagram_handle"] == "imaninvest"

    # Running a second time is idempotent
    call_command("sync_deployed_preview")
    assert CreatorPreviewProfile.objects.count() == 41
    assert CreatorPreviewConnection.objects.count() == 229

    User = get_user_model()
    admin_user = User.objects.get(username="deploy_operator")
    assert admin_user.is_superuser is True
    assert admin_user.check_password("very-strong-deploy-pass-2026")
