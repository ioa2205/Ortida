"""Review state helpers for creator and target connections."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Q


def legacy_state(slug: str, discovered_by_model: str, confidence_score, source_title: str = "") -> tuple[str, str]:
    """Return (provenance, status) for a pre-0019 row."""
    if slug.startswith("exp-") or source_title.startswith("Verified ecosystem mapping"):
        return "seed", "candidate"
    if not discovered_by_model or (discovered_by_model == "gemini-3.5-flash-lite" and confidence_score == 0.94):
        return "human", "reviewed"
    if discovered_by_model == "rules-only":
        return "rules", "candidate"
    return "model", "candidate"


@transaction.atomic
def backfill_review_state() -> dict[str, int]:
    """Backfill provenance/status and strip unverified risk flags and fabricated coverage."""
    from .models import (
        CreatorPreviewConnection,
        CreatorPreviewMonitor,
        CreatorPreviewProfile,
        CreatorPreviewSourceReview,
        CreatorPreviewTarget,
        TargetConnection,
    )
    from .risk_watchlist import WATCHLISTED_ENTITIES

    counts = {
        "connections_updated": 0,
        "target_connections_updated": 0,
        "risk_flags_cleared": 0,
        "profiles_reset": 0,
        "targets_reset": 0,
        "source_reviews_deleted": 0,
        "monitors_reset": 0,
    }

    for conn in CreatorPreviewConnection.objects.all():
        changed_fields: list[str] = []
        if not conn.reviewed_by:
            new_provenance, new_status = legacy_state(
                conn.slug,
                conn.discovered_by_model,
                conn.confidence_score,
                conn.source_title,
            )
            if conn.provenance != new_provenance:
                conn.provenance = new_provenance
                changed_fields.append("provenance")
            if conn.status != new_status:
                conn.status = new_status
                changed_fields.append("status")
            if new_provenance == "human":
                if conn.discovered_by_model:
                    conn.discovered_by_model = ""
                    changed_fields.append("discovered_by_model")
                if conn.confidence_score is not None:
                    conn.confidence_score = None
                    changed_fields.append("confidence_score")
        if conn.is_high_risk or conn.risk_flag_reason:
            conn.is_high_risk = False
            conn.risk_flag_reason = ""
            changed_fields.extend(["is_high_risk", "risk_flag_reason"])
            counts["risk_flags_cleared"] += 1
        if changed_fields:
            conn.save(update_fields=list(dict.fromkeys(changed_fields)))
            counts["connections_updated"] += 1

    for tc in TargetConnection.objects.all():
        changed_fields = []
        if not tc.reviewed_by:
            new_provenance, new_status = legacy_state(
                tc.slug,
                tc.discovered_by_model,
                tc.confidence_score,
                tc.source_title,
            )
            if tc.provenance != new_provenance:
                tc.provenance = new_provenance
                changed_fields.append("provenance")
            if tc.status != new_status:
                tc.status = new_status
                changed_fields.append("status")
            if new_provenance == "human":
                if tc.discovered_by_model:
                    tc.discovered_by_model = ""
                    changed_fields.append("discovered_by_model")
                if tc.confidence_score is not None:
                    tc.confidence_score = None
                    changed_fields.append("confidence_score")
        if tc.is_high_risk or tc.risk_flag_reason:
            tc.is_high_risk = False
            tc.risk_flag_reason = ""
            changed_fields.extend(["is_high_risk", "risk_flag_reason"])
            counts["risk_flags_cleared"] += 1
        if changed_fields:
            tc.save(update_fields=list(dict.fromkeys(changed_fields)))
            counts["target_connections_updated"] += 1

    counts["profiles_reset"] = CreatorPreviewProfile.objects.exclude(risk_level="none").update(risk_level="none")

    counts["targets_reset"] = (
        CreatorPreviewTarget.objects.exclude(slug__in=WATCHLISTED_ENTITIES.keys())
        .exclude(risk_level="none", risk_category="", risk_summary="")
        .update(risk_level="none", risk_category="", risk_summary="")
    )

    deleted, _ = CreatorPreviewSourceReview.objects.filter(
        items_checked=64,
        note__startswith="Multi-year",
    ).delete()
    counts["source_reviews_deleted"] = deleted

    counts["monitors_reset"] = (
        CreatorPreviewMonitor.objects.filter(latest_hash="")
        .filter(~Q(status="unchecked") | Q(checked_at__isnull=False) | Q(succeeded_at__isnull=False))
        .update(status="unchecked", checked_at=None, succeeded_at=None)
    )

    return counts


def decide(table: str, slug: str, decision: str, user) -> None:
    """Apply a staff accept or reject decision to a creator or target connection."""
    from django.utils import timezone

    from .models import CreatorPreviewConnection, TargetConnection

    table_map = {
        "creator": CreatorPreviewConnection,
        "target": TargetConnection,
    }
    model = table_map.get(table)
    if model is None:
        raise ValueError(f"Unsupported connection table: {table!r}")
    if decision not in ("accept", "reject"):
        raise ValueError(f"Unsupported review decision: {decision!r}")

    row = model.objects.filter(slug=slug).first()
    if row is None:
        raise ValueError(f"Connection {table}:{slug!r} not found")

    username = user.get_username() if user is not None and hasattr(user, "get_username") else ""
    if decision == "accept":
        row.status = "reviewed"
        row.reviewed_by = username
        row.reviewed_on = timezone.localdate()
    else:
        row.status = "rejected"
        row.reviewed_by = username
        row.reviewed_on = None
    row.save(update_fields=["status", "reviewed_by", "reviewed_on"])

