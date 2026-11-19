"""Offline source re-check tests using fake Telegram HTML fetchers."""

from __future__ import annotations

import datetime as dt
from io import StringIO
from unittest.mock import Mock

import pytest
from django.core.management import call_command

from ortida.core import preview_sources, source_check
from ortida.core.models import (
    CreatorPreviewConnection,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
)


def _tg_html(channel: str, post_id: int, text: str) -> bytes:
    return (
        f'<div class="tgme_widget_message" data-post="{channel}/{post_id}">'
        f'<div class="tgme_widget_message_text">{text}</div>'
        '<time datetime="2026-11-16T10:00:00+00:00"></time>'
        "</div>"
    ).encode()


def _make_connection(
    *,
    slug: str = "sc-conn",
    source_url: str = "https://t.me/s/testchan/42",
    evidence_quote: str = "Biz Acme Corp bilan hamkorlik qilamiz",
    status: str = "accepted",
    provenance: str = "model",
    source_checked_at=None,
) -> CreatorPreviewConnection:
    creator, _ = CreatorPreviewProfile.objects.get_or_create(
        slug="sc-creator",
        defaults={
            "display_name": "Source Check Creator",
            "platform": "telegram",
            "handle": "testchan",
            "source_title": "Telegram",
            "source_url": "https://t.me/s/testchan",
            "checked_on": dt.date(2026, 11, 16),
        },
    )
    target, _ = CreatorPreviewTarget.objects.get_or_create(
        slug="acme-corp",
        defaults={
            "display_name": "Acme Corp",
            "kind": "brand",
            "aliases": ["AcmeX"],
        },
    )
    return CreatorPreviewConnection.objects.create(
        slug=slug,
        creator=creator,
        target=target,
        kind="promotion",
        summary=evidence_quote or "Human mapped link",
        evidence_quote=evidence_quote,
        source_title="Telegram post",
        source_url=source_url,
        status=status,
        provenance=provenance,
        source_checked_at=source_checked_at,
    )


@pytest.mark.django_db
def test_check_connection_quote_present_returns_quote_found():
    conn = _make_connection()
    html = _tg_html("testchan", 42, "Salom! Biz Acme Corp bilan hamkorlik qilamiz va taklif beramiz.")
    result = source_check.check_connection(conn, fetch_fn=lambda url: (200, html, "text/html"))
    assert result == "quote_found"


@pytest.mark.django_db
def test_check_connection_quote_absent_returns_not_found():
    conn = _make_connection()
    html = _tg_html("testchan", 42, "Bu post butunlay boshqa mavzuda yozilgan.")
    result = source_check.check_connection(conn, fetch_fn=lambda url: (200, html, "text/html"))
    assert result == "not_found"


@pytest.mark.django_db
def test_check_connection_post_missing_returns_not_found():
    conn = _make_connection()
    html = _tg_html("testchan", 999, "Biz Acme Corp bilan hamkorlik qilamiz.")
    result = source_check.check_connection(conn, fetch_fn=lambda url: (200, html, "text/html"))
    assert result == "not_found"


@pytest.mark.django_db
def test_check_connection_instagram_url_unsupported_without_fetch():
    conn = _make_connection(source_url="https://www.instagram.com/p/C123456/")
    fetcher = Mock()
    result = source_check.check_connection(conn, fetch_fn=fetcher)
    assert result == "unsupported"
    fetcher.assert_not_called()


@pytest.mark.django_db
def test_check_connection_no_quote_target_named_in_text_or_link():
    conn = _make_connection(evidence_quote="", status="reviewed", provenance="human")
    html_text = _tg_html("testchan", 42, "Bugun AcmeX xizmati haqida qisqa sharh.")
    assert source_check.check_connection(conn, fetch_fn=lambda url: (200, html_text, "text/html")) == "target_named"

    html_link = _tg_html(
        "testchan",
        42,
        'Batafsil <a href="https://t.me/acme_corp">havolada</a>.',
    )
    assert source_check.check_connection(conn, fetch_fn=lambda url: (200, html_link, "text/html")) == "target_named"


@pytest.mark.django_db
def test_model_row_demoted_when_quote_disappears(monkeypatch):
    conn = _make_connection(slug="sc-model-demote", status="accepted", provenance="model")
    html = _tg_html("testchan", 42, "Post tahrirlandi va asl matn ochirildi.")
    monkeypatch.setattr(preview_sources, "public_fetch", lambda url: (200, html, "text/html"))

    out = StringIO()
    call_command("check_connection_sources", "--limit", "10", stdout=out)

    conn.refresh_from_db()
    assert conn.status == "candidate"
    assert conn.source_check == "not_found"
    assert conn.source_checked_at is not None
    assert "not_found=1" in out.getvalue()


@pytest.mark.django_db
def test_human_row_status_unchanged(monkeypatch):
    conn = _make_connection(
        slug="sc-human-stay",
        status="reviewed",
        provenance="human",
        evidence_quote="",
    )
    html = _tg_html("testchan", 42, "Boshqa matn, target nomi yoq.")
    monkeypatch.setattr(preview_sources, "public_fetch", lambda url: (200, html, "text/html"))

    out = StringIO()
    call_command("check_connection_sources", "--limit", "10", stdout=out)

    conn.refresh_from_db()
    assert conn.status == "reviewed"
    assert conn.source_check == "not_found"
    assert conn.source_checked_at is not None
    assert "not_found=1" in out.getvalue()


@pytest.mark.django_db
def test_check_connection_sources_oldest_first_and_limit(monkeypatch):
    from django.utils import timezone

    now = timezone.now()
    c_new = _make_connection(
        slug="sc-recent",
        source_url="https://t.me/s/testchan/101",
        source_checked_at=now - dt.timedelta(hours=1),
    )
    c_old = _make_connection(
        slug="sc-oldest",
        source_url="https://t.me/s/testchan/102",
        source_checked_at=now - dt.timedelta(days=5),
    )
    c_never = _make_connection(
        slug="sc-never",
        source_url="https://t.me/s/testchan/103",
        source_checked_at=None,
    )

    seen_urls: list[str] = []

    def fake_fetch(url: str):
        seen_urls.append(url)
        post_num = int(url.rsplit("/", 1)[-1])
        return 200, _tg_html("testchan", post_num, "Biz Acme Corp bilan hamkorlik qilamiz"), "text/html"

    monkeypatch.setattr(preview_sources, "public_fetch", fake_fetch)

    call_command("check_connection_sources", "--limit", "2", stdout=StringIO())

    assert seen_urls == [
        "https://t.me/s/testchan/103",
        "https://t.me/s/testchan/102",
    ]
    c_never.refresh_from_db()
    c_old.refresh_from_db()
    c_new.refresh_from_db()
    assert c_never.source_check == "quote_found"
    assert c_old.source_check == "quote_found"
    assert c_new.source_check == "unchecked"


@pytest.mark.django_db
def test_check_connection_reads_link_preview_and_normalizes_short_tme_url():
    conn = _make_connection(
        slug="sc-preview-short",
        source_url="https://t.me/testchan/77",
        evidence_quote="",
        status="reviewed",
        provenance="human",
    )
    seen: list[str] = []

    def fake_fetch(url: str):
        seen.append(url)
        html = (
            b'<div class="tgme_widget_message" data-post="testchan/77">'
            b'<div class="tgme_widget_message_text">https://youtu.be/abc123</div>'
            b'<a class="tgme_widget_message_link_preview" href="https://youtu.be/abc123">'
            b'<div class="link_preview_title">Episode with Acme Corp</div>'
            b'<div class="link_preview_description">Sponsored segment</div>'
            b"</a></div>"
        )
        return 200, html, "text/html"

    assert source_check.check_connection(conn, fetch_fn=fake_fetch) == "target_named"
    assert seen == ["https://t.me/s/testchan/77"]

