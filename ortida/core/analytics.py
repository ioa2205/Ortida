"""Privacy-preserving request and interaction analytics collection."""

from __future__ import annotations

import hashlib
import hmac
from typing import Any

from django.conf import settings
from django.db import DatabaseError
from django.utils import timezone

from .models import AnalyticsEvent

ALLOWED_EVENT_TYPES = set(AnalyticsEvent.EventType.values)
SKIP_PATH_PREFIXES = ("/static/", "/healthz", "/api/", "/favicon")
LOCALES = {"en", "uz", "ru"}


def visitor_session_hash(request) -> str:
    """Compute a daily-salted HMAC session identifier without storing raw IPs or PII."""
    day_salt = timezone.localdate().isoformat()
    user = getattr(request, "user", None)
    if user is not None and getattr(user, "is_authenticated", False):
        subject = f"user:{user.pk}"
    else:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "")
        ua = request.META.get("HTTP_USER_AGENT", "")[:120]
        subject = f"anon:{ip}|{ua}"
    key = f"{settings.SECRET_KEY}:{day_salt}".encode()
    return hmac.new(key, subject.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def _extract_locale(path: str) -> str:
    parts = [part for part in path.split("/") if part]
    if parts and parts[0] in LOCALES:
        return parts[0]
    return "en"


def record_event(
    request,
    *,
    event_type: str,
    path: str = "",
    locale: str = "",
    entity_slug: str = "",
    connection_slug: str = "",
    search_term: str = "",
    metadata: dict[str, Any] | None = None,
) -> AnalyticsEvent | None:
    """Persist one validated analytics event; fails open on database errors."""
    if not getattr(settings, "ORTIDA_ANALYTICS_ENABLED", True):
        return None
    if event_type not in ALLOWED_EVENT_TYPES:
        return None
    resolved_path = (path or request.path or "/")[:240]
    resolved_locale = (locale or getattr(request, "locale", "") or _extract_locale(resolved_path))[:8]
    if resolved_locale not in LOCALES:
        resolved_locale = "en"
    safe_meta = metadata if isinstance(metadata, dict) else {}
    try:
        return AnalyticsEvent.objects.create(
            session_hash=visitor_session_hash(request),
            event_type=event_type,
            path=resolved_path,
            locale=resolved_locale,
            entity_slug=str(entity_slug or "")[:120],
            connection_slug=str(connection_slug or "")[:120],
            search_term=str(search_term or "").strip()[:120],
            metadata=safe_meta,
        )
    except DatabaseError:
        return None


def record_request_telemetry(request, response) -> None:
    """Record server-side page views and GET search queries for public HTTP 200 GET responses."""
    if not getattr(settings, "ORTIDA_ANALYTICS_ENABLED", True):
        return
    if request.method != "GET" or response.status_code != 200:
        return
    path = request.path or "/"
    if any(path.startswith(prefix) for prefix in SKIP_PATH_PREFIXES) or "/admin-dashboard" in path:
        return

    match = getattr(request, "resolver_match", None)
    url_name = match.url_name if match else ""
    kwargs = match.kwargs if match else {}

    entity_slug = ""
    connection_slug = ""
    if url_name in {"creator", "creator_organization", "entity"}:
        entity_slug = str(kwargs.get("slug") or kwargs.get("entity_id") or "")
    elif url_name in {"creator_connection", "record", "revision"}:
        connection_slug = str(kwargs.get("slug") or kwargs.get("assertion_id") or "")

    record_event(
        request,
        event_type=AnalyticsEvent.EventType.PAGE_VIEW,
        path=path,
        entity_slug=entity_slug,
        connection_slug=connection_slug,
        metadata={"route": url_name} if url_name else {},
    )

    search_term = request.GET.get("q", "").strip()
    if search_term:
        record_event(
            request,
            event_type=AnalyticsEvent.EventType.SEARCH_QUERY,
            path=path,
            search_term=search_term,
            metadata={"route": url_name} if url_name else {},
        )
