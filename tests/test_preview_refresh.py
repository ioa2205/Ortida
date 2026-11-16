import socket
from datetime import timedelta
from io import StringIO
from unittest.mock import Mock

import pytest
from django.core.management import CommandError, call_command
from django.db import OperationalError
from django.utils import timezone

from ortida.core.models import (
    CreatorPreviewCandidate,
    CreatorPreviewCheck,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
)
from ortida.core.preview_refresh import check_monitor, claim_monitor
from ortida.core.preview_sources import SourceCheckError, public_fetch, telegram_posts


def message(number, text="Code EXAMPLE · #reklama", *, forwarded=False, day="2025-01-02"):
    forward = '<div class="tgme_widget_message_forwarded_from">Other publisher</div>' if forwarded else ""
    return (f'<div class="tgme_widget_message" data-post="example/{number}">{forward}'
            f'<div class="tgme_widget_message_text">{text}</div><time datetime="{day}T10:00:00+00:00"></time>'
            '<span class="tgme_widget_message_views">123</span></div>')


@pytest.fixture
def profile(db):
    return CreatorPreviewProfile.objects.create(slug="example", display_name="Example Studio", platform="telegram",
        handle="example", source_title="Fixture", source_url="https://example.org", checked_on="2025-01-01")


def make_due(monitor):
    CreatorPreviewMonitor.objects.filter(pk=monitor.pk).update(next_check_at=timezone.now() - timedelta(seconds=1))
    return claim_monitor()


def test_parser_separates_reply_text_forwarding_and_volatile_counters():
    reply = ('<a class="tgme_widget_message_reply"><div class="tgme_widget_message_text">'
             'Old offer #reklama</div></a>')
    html = message(1, "Actual message").replace('<div class="tgme_widget_message_text">',
                                               reply + '<div class="tgme_widget_message_text">', 1)
    html += message(2, forwarded=True)
    posts = telegram_posts(html, "EXAMPLE")
    assert posts["example/1"].text == "Actual message"
    assert posts["example/2"].forwarded
    assert posts["example/1"].fingerprint == telegram_posts(html.replace('>123<', '>999<'), "example")["example/1"].fingerprint
    assert not telegram_posts(html, "another_channel")


@pytest.mark.parametrize("url", [
    "http://t.me/s/example/1", "https://evil.example/post", "https://user:pass@t.me/s/example/1",
    "https://t.me:8443/s/example/1", "https://127.0.0.1/", "https://t.me\\@127.0.0.1/",
])
def test_fetch_refuses_unconfigured_urls_without_network(url, monkeypatch):
    dns = Mock()
    monkeypatch.setattr(socket, "getaddrinfo", dns)
    with pytest.raises(SourceCheckError):
        public_fetch(url)
    dns.assert_not_called()


def test_fetch_rejects_private_dns_answers_before_connecting(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [(2, 1, 6, "", ("127.0.0.1", 443))])
    connect = Mock()
    monkeypatch.setattr(socket, "create_connection", connect)
    with pytest.raises(SourceCheckError, match="nonpublic_address"):
        public_fetch("https://t.me/s/example/1")
    connect.assert_not_called()


def test_changes_remain_flagged_and_failures_preserve_last_success(profile):
    source = CreatorPreviewMonitor.objects.create(url="https://t.me/s/example/1")
    lease = claim_monitor()
    assert claim_monitor() is None
    def initial(url):
        return 200, message(1).encode(), "text/html"
    assert check_monitor(lease, fetch=initial) == ("available", 0)
    source.refresh_from_db()
    original = source.baseline_hash
    assert source.next_check_at > source.checked_at + timedelta(hours=71)
    def changed(url):
        return 200, message(1, "Changed offer").encode(), "text/html"
    assert check_monitor(make_due(source), fetch=changed)[0] == "changed"
    assert check_monitor(make_due(source), fetch=changed)[0] == "changed"
    source.refresh_from_db()
    success = source.succeeded_at
    assert source.baseline_hash == original
    assert check_monitor(make_due(source), fetch=lambda url: (429, b"", "text/html"))[0] == "rate_limited"
    source.refresh_from_db()
    assert source.succeeded_at == success
    assert source.failures == 1
    assert source.next_check_at >= source.checked_at + timedelta(hours=144)
    assert list(CreatorPreviewCheck.objects.values_list("status", flat=True)) == [
        "rate_limited", "changed", "changed", "available"]


def test_wrong_post_soft_404_and_redirect_are_unavailable(profile):
    monitor = CreatorPreviewMonitor.objects.create(url="https://t.me/s/example/1")
    assert check_monitor(claim_monitor(), fetch=lambda url: (200, message(2).encode(), "text/html"))[0] == "unavailable"
    assert check_monitor(make_due(monitor), fetch=lambda url: (302, b"", "text/html"))[0] == "redirected"


def test_candidate_discovery_is_bounded_idempotent_and_does_not_publish(profile):
    monitor = CreatorPreviewMonitor.objects.create(url="https://t.me/s/example", creator=profile, is_feed=True, interval_hours=24)
    html = message(1) + message(2, "Ordinary personal update") + message(3, forwarded=True)
    html += message(4, day="2099-01-01")
    def fetch(url):
        return 200, html.encode(), "text/html"
    assert check_monitor(claim_monitor(), fetch=fetch) == ("available", 1)
    assert check_monitor(make_due(monitor), fetch=fetch) == ("available", 0)
    candidate = CreatorPreviewCandidate.objects.get()
    assert candidate.url == "https://t.me/s/example/1"
    assert candidate.matched_terms == ["#reklama"]
    assert not CreatorPreviewConnection.objects.exists()
    assert not hasattr(candidate, "text")


def test_expired_worker_cannot_overwrite_reclaimed_work(profile):
    source = CreatorPreviewMonitor.objects.create(url="https://t.me/s/example/1")
    old = claim_monitor()
    CreatorPreviewMonitor.objects.filter(pk=source.pk).update(lease_until=timezone.now() - timedelta(seconds=1))
    new = claim_monitor()
    assert new.lease_token != old.lease_token
    assert check_monitor(old, fetch=lambda url: (404, b"", "text/html")) == ("superseded", 0)
    assert check_monitor(new, fetch=lambda url: (200, message(1).encode(), "text/html"))[0] == "available"


def test_command_is_gated_and_configuration_is_atomic(profile, settings, tmp_path):
    settings.CREATOR_PREVIEW = False
    with pytest.raises(CommandError, match="ORTIDA_CREATOR_PREVIEW"):
        call_command("refresh_creator_sources", stdout=StringIO())
    settings.CREATOR_PREVIEW = True
    config = tmp_path / "feeds.json"
    config.write_text('{"schema_version":1,"feeds":[{"url":"https://t.me/s/example",'
                      '"creator_id":"example","interval_hours":24},{"url":"https://127.0.0.1/"}]}')
    with pytest.raises(CommandError, match="configuration rejected"):
        call_command("refresh_creator_sources", "--configure", str(config))
    assert not CreatorPreviewMonitor.objects.exists()


def test_hosted_refresh_is_one_shot(transactional_db, settings):
    settings.CREATOR_PREVIEW = False
    settings.HOSTED_CREATOR_PREVIEW = True
    call_command("refresh_creator_sources", stdout=StringIO())
    with pytest.raises(CommandError, match="one-shot"):
        call_command("refresh_creator_sources", "--watch")


def test_watch_retries_database_outage_without_losing_the_loop(settings, monkeypatch):
    from ortida.core.management.commands import refresh_creator_sources

    settings.CREATOR_PREVIEW = True
    claim = Mock(side_effect=[OperationalError("offline"), None])
    sleep = Mock(side_effect=[None, KeyboardInterrupt])
    monkeypatch.setattr(refresh_creator_sources, "claim_monitor", claim)
    monkeypatch.setattr(refresh_creator_sources, "close_old_connections", lambda: None)
    monkeypatch.setattr(refresh_creator_sources.time, "sleep", sleep)
    errors = StringIO()
    with pytest.raises(KeyboardInterrupt):
        call_command("refresh_creator_sources", "--watch", stdout=StringIO(), stderr=errors)
    assert claim.call_count == 2
    assert "Retrying" in errors.getvalue()


def test_shared_pages_show_grouped_evidence_and_real_coverage(client, profile, settings):
    settings.CREATOR_PREVIEW = True
    target = CreatorPreviewTarget.objects.create(slug="brand", display_name="Fixture brand", kind="brand")
    for number, day in enumerate(["2025-01-01", "2025-02-01", None]):
        CreatorPreviewConnection.objects.create(slug=f"record-{number}", creator=profile, target=target,
            kind="promotion", summary="A fictional test offer.", source_title="Test source",
            source_url=f"https://t.me/s/example/{number}", source_date=day,
            reviewed_on="2025-03-01", evidence_basis="post", source_locator=f"Post {number}",
            status="reviewed", provenance="human")
    graph = client.get("/en/map").context["graph"]
    assert len(graph["edges"]) == 1
    assert len(graph["edges"][0]["records"]) == 3
    assert all(node["degree"] == 1 for node in graph["nodes"])
    query = {"kind": "promotion", "from": "2025-02-01", "to": "2025-02-28", "undated": "0"}
    ledger = client.get("/en/connections", query)
    assert [r["id"] for r in ledger.context["records"]] == ["record-1"]
    assert len(client.get("/en/connections", {**query, "undated": "1"}).context["records"]) == 2
    assert client.get("/en/connections", {"from": "invalid"}).status_code == 400
    assert client.get("/en/connections", {"from": "20250101"}).status_code == 400
    assert len(client.get("/en/connections?undated=0&undated=1").context["records"]) == 3
    assert client.get("/en/map", {"from": "2026-01-01", "to": "2025-01-01"}).status_code == 400
    for url in ("/en/index", "/en/organizations/brand", "/en/coverage", "/en/methodology"):
        page = client.get(url)
        assert page.status_code == 200
        assert b'All examples are fictional' not in page.content
        assert b'No real accounts monitored' not in page.content
    assert len(client.get("/en/index", {"type": "brand"}).context["entities"]) == 1
    assert client.get("/en/organizations/brand").context["counterpart_count"] == 1
