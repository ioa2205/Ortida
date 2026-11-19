"""Re-verify Telegram connection source URLs against current public HTML."""

from __future__ import annotations

import re

from django.db.models import F
from django.utils import timezone

from . import ai_router, preview_sources, preview_triage
from .models import PUBLIC_STATUSES, CreatorPreviewConnection, TargetConnection

_TELEGRAM_POST_RE = re.compile(r"^https://t\.me/(?:s/)?([A-Za-z0-9_]+)/(\d+)/?(?:\?.*)?$")


def _normalize_tokens(value: str) -> str:
    return " ".join(re.sub(r"[-_./:@]+", " ", preview_triage.normalize(value)).split())


def _target_named_in_post(target, post) -> bool:
    haystack = preview_triage.normalize(" ".join([post.text, *post.links]))
    token_haystack = _normalize_tokens(" ".join([post.text, *post.links]))
    compact_links = re.sub(r"[^a-z0-9]+", "", preview_triage.normalize(" ".join(post.links)))
    meta = getattr(target, "metadata", None) or {}
    alias_handles = [
        k for k, v in ai_router.KNOWN_TARGET_ALIASES.items()
        if v[0] == target.slug
    ]
    candidates = [
        target.display_name,
        target.slug,
        *(target.aliases or []),
        *alias_handles,
        meta.get("telegram_handle", ""),
        meta.get("instagram_handle", ""),
    ]
    for cand in candidates:
        raw_cand = str(cand or "").strip()
        if not raw_cand:
            continue
        norm_cand = preview_triage.normalize(raw_cand)
        if norm_cand and norm_cand in haystack:
            return True
        token_cand = _normalize_tokens(raw_cand)
        if token_cand and token_cand in token_haystack:
            return True
        compact_cand = re.sub(r"[^a-z0-9]+", "", norm_cand)
        if len(compact_cand) >= 4 and compact_cand in compact_links:
            return True
    return False


def check_connection(connection, *, fetch_fn=preview_sources.public_fetch) -> str:
    """Re-fetch and check one connection's Telegram post against its quote or target."""
    match = _TELEGRAM_POST_RE.match((connection.source_url or "").strip())
    if not match:
        return "unsupported"

    channel, post_id = match.groups()
    fetch_url = f"https://t.me/s/{channel}/{post_id}"
    try:
        fetched = fetch_fn(fetch_url)
    except preview_sources.SourceCheckError:
        return "not_found"

    if isinstance(fetched, tuple):
        status_code, body, _content_type = fetched
        if status_code != 200:
            return "not_found"
        html = body.decode("utf-8", errors="replace") if isinstance(body, (bytes, bytearray)) else str(body)
    else:
        html = str(fetched)

    posts = preview_sources.telegram_posts(html, channel)
    post = posts.get(f"{channel.lower()}/{post_id}")
    if post is None:
        return "not_found"

    quote = (connection.evidence_quote or "").strip()
    norm_text = preview_triage.normalize(post.text)
    if quote:
        norm_quote = preview_triage.normalize(quote)
        return "quote_found" if (norm_quote and norm_quote in norm_text) else "not_found"

    return "target_named" if _target_named_in_post(connection.target, post) else "not_found"


def _oldest_rows(model, limit: int):
    return list(
        model.objects.select_related("target")
        .order_by(F("source_checked_at").asc(nulls_first=True), "slug")[:limit]
    )


def run_source_checks(*, limit: int = 50, fetch_fn=None) -> dict[str, int]:
    """Check oldest connections, update source_check metadata, and track newly vanished posts."""
    resolved_fetch = fetch_fn or preview_sources.public_fetch
    creator_rows = _oldest_rows(CreatorPreviewConnection, limit)
    target_rows = _oldest_rows(TargetConnection, limit)

    combined = sorted(
        [*creator_rows, *target_rows],
        key=lambda row: (
            row.source_checked_at is not None,
            row.source_checked_at.timestamp() if row.source_checked_at else 0.0,
            row.slug,
        ),
    )[:limit]

    counts = {
        "quote_found": 0,
        "target_named": 0,
        "not_found": 0,
        "unsupported": 0,
    }
    now = timezone.now()
    for row in combined:
        previous = row.source_check
        result = check_connection(row, fetch_fn=resolved_fetch)
        counts[result] = counts.get(result, 0) + 1
        row.source_check = result
        row.source_checked_at = now
        update_fields = ["source_check", "source_checked_at"]
        if result == "not_found" and previous != "not_found":
            row.source_status_changed_at = now
            update_fields.append("source_status_changed_at")
        if result == "not_found" and row.provenance == "model" and row.status in PUBLIC_STATUSES:
            row.status = "candidate"
            update_fields.append("status")
        row.save(update_fields=update_fields)
    return counts
