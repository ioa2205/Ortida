import json
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from ortida.core import admin_dashboard, creator_map, pipeline, review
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
    res_target = client.get("/en/brands/imarat-development")
    res_conn = client.get("/en/records/exp-timur-imarat")
    res_admin = client.get("/en/admin-dashboard")

    assert res_map.status_code == 200
    assert res_search.status_code == 200
    assert res_target.status_code == 200
    assert res_conn.status_code == 200
    assert res_admin.status_code == 200

    # Legacy routes redirect permanently to Ortida 2.0 canonical paths
    legacy_org = client.get("/en/organizations/imarat-development")
    assert legacy_org.status_code == 301 and legacy_org["Location"] == "/en/brands/imarat-development"
    legacy_conn = client.get("/en/connections/exp-timur-imarat")
    assert legacy_conn.status_code == 301 and legacy_conn["Location"] == "/en/records/exp-timur-imarat"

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
    client.get("/en/brands/pdp-academy")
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
    settings.HOSTED_CREATOR_PREVIEW = True
    anon = Client(REMOTE_ADDR="192.0.2.1")
    assert anon.get("/en/admin-dashboard").status_code == 404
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
    assert out["Location"] == "/en/"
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
    assert CreatorPreviewConnection.objects.count() == 185
    assert TargetConnection.objects.count() == 36
    assert CreatorPreviewConnection.objects.filter(status__in=("reviewed", "accepted")).count() == 160
    assert TargetConnection.objects.filter(status__in=("reviewed", "accepted")).count() == 3
    iman = CreatorPreviewTarget.objects.get(slug="iman-invest")
    assert iman.metadata["instagram_handle"] == "imaninvest"

    # Running a second time is idempotent
    call_command("sync_deployed_preview")
    assert CreatorPreviewProfile.objects.count() == 41
    assert CreatorPreviewConnection.objects.count() == 185

    User = get_user_model()
    admin_user = User.objects.get(username="deploy_operator")
    assert admin_user.is_superuser is True
    assert admin_user.check_password("very-strong-deploy-pass-2026")


def _create_review_candidate(suffix: str = "1"):
    profile = CreatorPreviewProfile.objects.create(
        slug=f"review-creator-{suffix}",
        display_name=f"Review Creator {suffix}",
        platform="telegram",
        handle=f"reviewcreator{suffix}",
        source_title="Telegram channel",
        source_url=f"https://t.me/s/reviewcreator{suffix}",
        checked_on="2026-11-16",
    )
    source_target = CreatorPreviewTarget.objects.create(
        slug=f"review-source-{suffix}",
        display_name=f"Review Source {suffix}",
        kind="company",
    )
    target = CreatorPreviewTarget.objects.create(
        slug=f"review-target-{suffix}",
        display_name=f"Review Target {suffix}",
        kind="company",
    )
    creator_conn = CreatorPreviewConnection.objects.create(
        slug=f"review-conn-{suffix}",
        creator=profile,
        target=target,
        kind="promotion",
        summary="Review candidate quote",
        evidence_quote="Biz Review Target kompaniyasi bilan ishlaymiz",
        source_title="Telegram post",
        source_url=f"https://t.me/s/reviewcreator{suffix}/10",
        status="candidate",
        provenance="model",
    )
    target_conn = TargetConnection.objects.create(
        slug=f"review-tconn-{suffix}",
        source_target=source_target,
        target=target,
        kind="affiliated_with",
        summary="Target candidate quote",
        evidence_quote="Review Source va Review Target hamkorlari",
        source_title="Telegram post",
        source_url=f"https://t.me/s/reviewcreator{suffix}/11",
        status="candidate",
        provenance="model",
    )
    return creator_conn, target_conn


REVIEW_URL = "/en/admin-dashboard/review"


def _editor(username: str):
    user = get_user_model().objects.create_user(username=username, password="strong-password-123")
    EditorialMembership.objects.create(user=user, can_prepare=True, can_review=True)
    client = Client(REMOTE_ADDR="192.0.2.1")
    client.force_login(user)
    return user, client


@pytest.fixture
def hosted(settings):
    settings.CREATOR_PREVIEW = False
    settings.HOSTED_CREATOR_PREVIEW = True


@pytest.mark.django_db
def test_review_accept_makes_record_public(hosted):
    creator_conn, _ = _create_review_candidate("accept")
    editor, client = _editor("review_editor")

    assert all(r["id"] != creator_conn.slug for r in creator_map.preview_records())
    dash = client.get("/en/admin-dashboard")
    assert dash.status_code == 200
    assert "Open review queue" in dash.content.decode("utf-8")
    assert admin_dashboard.collect_admin_metrics("7d")["review_counts"]["candidate"] == 2

    page = client.get(REVIEW_URL)
    html = page.content.decode("utf-8")
    assert page.status_code == 200
    assert creator_conn.evidence_quote in html
    assert 'target="_blank"' in html
    assert 'name="decision"' in html

    resp = client.post(
        REVIEW_URL,
        {"item": f"creator:{creator_conn.slug}", "decision": "accept", "next": f"{REVIEW_URL}?status=candidate"},
    )
    assert resp.status_code == 302
    assert resp["Location"].startswith(f"{REVIEW_URL}?status=candidate&notice=")
    assert resp["Location"].endswith("#queue")

    creator_conn.refresh_from_db()
    assert creator_conn.status == "reviewed"
    assert creator_conn.reviewed_by == "review_editor"
    assert creator_conn.reviewed_on == timezone.localdate()
    assert any(r["id"] == creator_conn.slug for r in creator_map.preview_records())

    with pytest.raises(ValueError):
        review.decide("bad_table", creator_conn.slug, "accept", editor)
    with pytest.raises(ValueError):
        review.decide("creator", creator_conn.slug, "bad_decision", editor)


@pytest.mark.django_db
def test_bulk_reject_returns_json_and_hides_records(hosted):
    creator_conn, target_conn = _create_review_candidate("reject")
    _, client = _editor("reject_editor")

    resp = client.post(
        REVIEW_URL,
        {"item": [f"creator:{creator_conn.slug}", f"target:{target_conn.slug}"], "decision": "reject"},
        HTTP_ACCEPT="application/json",
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"] == "Rejected: 2 connections."
    assert {u["key"]: u["status"] for u in body["updated"]} == {
        f"creator:{creator_conn.slug}": "rejected",
        f"target:{target_conn.slug}": "rejected",
    }
    assert body["counts"]["rejected"] == 2
    assert body["counts"]["candidate"] == 0

    for row in (creator_conn, target_conn):
        row.refresh_from_db()
        assert (row.status, row.reviewed_by, row.reviewed_on) == ("rejected", "reject_editor", None)
    public_ids = {r["id"] for r in creator_map.preview_records()}
    assert creator_conn.slug not in public_ids
    assert target_conn.slug not in public_ids


@pytest.mark.django_db
def test_bulk_decision_is_all_or_nothing(hosted):
    creator_conn, _ = _create_review_candidate("atomic")
    _, client = _editor("atomic_editor")

    resp = client.post(
        REVIEW_URL,
        {"item": [f"creator:{creator_conn.slug}", "creator:does-not-exist"], "decision": "accept"},
        HTTP_ACCEPT="application/json",
    )
    assert resp.status_code == 400
    assert "not found" in resp.json()["error"]
    creator_conn.refresh_from_db()
    assert creator_conn.status == "candidate"

    empty = client.post(REVIEW_URL, {"decision": "accept"}, HTTP_ACCEPT="application/json")
    assert empty.status_code == 400


@pytest.mark.django_db
def test_undo_returns_record_to_waiting(hosted):
    creator_conn, _ = _create_review_candidate("undo")
    _, client = _editor("undo_editor")
    client.post(REVIEW_URL, {"item": f"creator:{creator_conn.slug}", "decision": "accept"})
    client.post(REVIEW_URL, {"item": f"creator:{creator_conn.slug}", "decision": "reopen"})

    creator_conn.refresh_from_db()
    assert creator_conn.status == "candidate"
    # The reviewer stays recorded so a deploy keeps the undo.
    assert creator_conn.reviewed_by == "undo_editor"
    assert creator_conn.reviewed_on is None
    assert all(r["id"] != creator_conn.slug for r in creator_map.preview_records())


@pytest.mark.django_db
def test_review_filters_and_accuracy_checks(hosted):
    creator_conn, target_conn = _create_review_candidate("filter")
    other, _ = _create_review_candidate("other")
    other.evidence_quote = "Bugun ajoyib kun"
    other.save(update_fields=["evidence_quote"])
    _, client = _editor("filter_editor")

    by_entity = client.get(REVIEW_URL, {"entity": "review-target-filter"}).content.decode("utf-8")
    assert f'data-row="creator:{creator_conn.slug}"' in by_entity
    assert f'data-row="target:{target_conn.slug}"' in by_entity
    assert f'data-row="creator:{other.slug}"' not in by_entity

    only_orgs = client.get(REVIEW_URL, {"table": "target"}).content.decode("utf-8")
    assert f'data-row="creator:{creator_conn.slug}"' not in only_orgs
    assert f'data-row="target:{target_conn.slug}"' in only_orgs

    search = client.get(REVIEW_URL, {"q": "ajoyib"}).content.decode("utf-8")
    assert f'data-row="creator:{other.slug}"' in search
    assert f'data-row="creator:{creator_conn.slug}"' not in search
    # The saved quote does not name the organization, so the reviewer is warned.
    assert "Quote doesn&#x27;t name Review Target other" in search

    rejected = client.get(REVIEW_URL, {"status": "rejected"}).content.decode("utf-8")
    assert "data-row=" not in rejected
    assert client.get(REVIEW_URL, {"per_page": 25, "page": 99}).status_code == 200


@pytest.mark.django_db
def test_review_requires_staff(hosted):
    creator_conn, _ = _create_review_candidate("anon")
    payload = {"item": f"creator:{creator_conn.slug}", "decision": "accept"}

    anon = Client(REMOTE_ADDR="192.0.2.1")
    assert anon.get(REVIEW_URL).status_code == 404
    assert anon.post(REVIEW_URL, payload).status_code == 404

    regular = get_user_model().objects.create_user(username="non_staff_user", password="strong-password-123")
    anon.force_login(regular)
    assert anon.post(REVIEW_URL, payload).status_code == 404

    creator_conn.refresh_from_db()
    assert (creator_conn.status, creator_conn.reviewed_by, creator_conn.reviewed_on) == ("candidate", "", None)


@pytest.mark.django_db
def test_review_needs_signed_in_reviewer_on_open_local_preview(monkeypatch):
    # The local preview authorizes the dashboard without an account.
    monkeypatch.setattr(admin_dashboard, "local_creator_preview_available", lambda request: True)
    monkeypatch.setattr(admin_dashboard, "creator_preview_available", lambda request: True)
    creator_conn, _ = _create_review_candidate("local")

    anon = Client()
    page = anon.get(REVIEW_URL)
    assert page.status_code == 200
    html = page.content.decode("utf-8")
    assert "Sign in to review" in html
    assert 'name="decision"' not in html
    assert anon.get("/en/admin-dashboard/sign-in").status_code == 200

    resp = anon.post(REVIEW_URL, {"item": f"creator:{creator_conn.slug}", "decision": "accept"})
    assert resp.status_code == 403

    from django.contrib.auth.models import AnonymousUser

    with pytest.raises(ValueError):
        review.decide("creator", creator_conn.slug, "accept", AnonymousUser())

    creator_conn.refresh_from_db()
    assert (creator_conn.status, creator_conn.reviewed_by, creator_conn.reviewed_on) == ("candidate", "", None)
    assert all(r["id"] != creator_conn.slug for r in creator_map.preview_records())
