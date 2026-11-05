"""Idempotent source availability and commercial-candidate discovery for local preview."""

import hashlib
import http.client
import re
import uuid
from datetime import timedelta
from urllib.parse import urlsplit

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    CreatorPreviewCandidate,
    CreatorPreviewCheck,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
)
from .preview_sources import SourceCheckError, public_fetch, telegram_posts

COMMERCIAL_SIGNALS = re.compile(
    r"(?i)(?<!\w)(?:#?reklama|#?реклама|promokod|promo\s*code|промокод|hamkorlik|homiy)(?!\w)"
)


def source_url(url):
    return url.split("#", 1)[0]


def claim_monitor():
    now = timezone.now()
    with transaction.atomic():
        due = CreatorPreviewMonitor.objects.filter(enabled=True, next_check_at__lte=now).filter(
            Q(lease_until__isnull=True) | Q(lease_until__lte=now)
        )
        monitor = due.select_for_update(skip_locked=True).first()
        if monitor is None:
            return None
        monitor.lease_token = uuid.uuid4()
        monitor.lease_until = now + timedelta(minutes=5)
        monitor.save(update_fields=["lease_token", "lease_until"])
        return monitor


def inspect_response(monitor, content, content_type):
    if urlsplit(monitor.url).hostname == "t.me":
        parts = urlsplit(monitor.url).path.strip("/").split("/")
        if len(parts) not in {2, 3} or parts[0] != "s":
            raise SourceCheckError("manual_check")
        posts = telegram_posts(content.decode("utf-8"), parts[1])
        if monitor.is_feed:
            if not posts:
                raise SourceCheckError("unavailable")
            return "", list(posts.values())
        post = posts.get("/".join(parts[1:]).lower())
        if post is None or not post.text:
            raise SourceCheckError("unavailable")
        return post.fingerprint, []
    if "application/pdf" in content_type and content.startswith(b"%PDF-"):
        return hashlib.sha256(content).hexdigest(), []
    # Whole dynamic pages cannot reliably distinguish a changed claim from counters or page chrome.
    raise SourceCheckError("manual_check")


def check_monitor(monitor, *, fetch=public_fetch):
    now = timezone.now()
    status = "error"
    http_status = None
    fingerprint = ""
    posts = []
    try:
        http_status, content, content_type = fetch(monitor.url)
        if http_status == 200:
            fingerprint, posts = inspect_response(monitor, content, content_type)
            status = "changed" if monitor.baseline_hash and fingerprint != monitor.baseline_hash else "available"
        elif http_status == 429:
            status = "rate_limited"
        elif http_status in {401, 403}:
            status = "blocked"
        elif http_status in {404, 410}:
            status = "unavailable"
        elif 300 <= http_status < 400:
            status = "redirected"
    except SourceCheckError as exc:
        status = str(exc) if str(exc) in {"manual_check", "unavailable"} else "blocked"
    except (OSError, ValueError, http.client.HTTPException):
        status = "error"

    with transaction.atomic():
        current = CreatorPreviewMonitor.objects.select_for_update().get(pk=monitor.pk)
        if current.lease_token != monitor.lease_token or not current.enabled:
            return "superseded", 0
        current.checked_at = now
        current.status = status
        current.http_status = http_status
        current.lease_token = None
        current.lease_until = None
        count = 0
        if status in {"available", "changed"}:
            current.succeeded_at = now
            current.failures = 0
            current.latest_hash = fingerprint
            if not current.baseline_hash:
                current.baseline_hash = fingerprint
            known = set(CreatorPreviewConnection.objects.values_list("source_url", flat=True))
            for post in posts:
                signals = sorted({match.group().casefold() for match in COMMERCIAL_SIGNALS.finditer(post.text)})
                if (not signals or post.forwarded or not post.published_on
                        or post.published_on > timezone.localdate() or post.url in known):
                    continue
                _, created = CreatorPreviewCandidate.objects.update_or_create(url=post.url, defaults={
                    "monitor": current, "source_date": post.published_on, "matched_terms": signals,
                    "fingerprint": post.fingerprint, "last_seen_at": now,
                })
                count += created
        else:
            current.failures = min(current.failures + 1, 20)
        interval = min(168, current.interval_hours * 2 ** min(current.failures, 3))
        current.next_check_at = now + timedelta(hours=interval)
        current.save()
        CreatorPreviewCheck.objects.create(monitor=current, checked_at=now, status=status,
            http_status=http_status, fingerprint=fingerprint, candidates_added=count)
        return status, count
