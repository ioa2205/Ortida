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


def _backfill_connection(row) -> tuple[bool, bool]:
    """Update provenance, status, legacy model/date metadata, and clear auto risk flags."""
    changed_fields: list[str] = []
    risk_cleared = False
    if not row.reviewed_by:
        new_provenance, new_status = legacy_state(
            row.slug,
            row.discovered_by_model,
            row.confidence_score,
            row.source_title,
        )
        if row.provenance != new_provenance:
            row.provenance = new_provenance
            changed_fields.append("provenance")
        if row.status != new_status:
            row.status = new_status
            changed_fields.append("status")
        if new_provenance == "human":
            if row.discovered_by_model:
                row.discovered_by_model = ""
                changed_fields.append("discovered_by_model")
            if row.confidence_score is not None:
                row.confidence_score = None
                changed_fields.append("confidence_score")
        elif row.reviewed_on is not None:
            row.reviewed_on = None
            changed_fields.append("reviewed_on")
    if row.is_high_risk or row.risk_flag_reason:
        row.is_high_risk = False
        row.risk_flag_reason = ""
        changed_fields.extend(["is_high_risk", "risk_flag_reason"])
        risk_cleared = True
    if changed_fields:
        row.save(update_fields=list(dict.fromkeys(changed_fields)))
        return True, risk_cleared
    return False, risk_cleared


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
        updated, risk_cleared = _backfill_connection(conn)
        if updated:
            counts["connections_updated"] += 1
        if risk_cleared:
            counts["risk_flags_cleared"] += 1

    for tc in TargetConnection.objects.all():
        updated, risk_cleared = _backfill_connection(tc)
        if updated:
            counts["target_connections_updated"] += 1
        if risk_cleared:
            counts["risk_flags_cleared"] += 1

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


# decision -> resulting status. "reopen" undoes a decision and keeps the reviewer's name, so a
# deploy does not overwrite it (see sync_deployed_preview).
DECISIONS = {"accept": "reviewed", "reject": "rejected", "reopen": "candidate"}

STATUS_LABELS = {
    "candidate": "Waiting",
    "reviewed": "Accepted",
    "accepted": "Auto-accepted",
    "rejected": "Rejected",
}


def _connection_model(table: str):
    from .models import CreatorPreviewConnection, TargetConnection

    model = {"creator": CreatorPreviewConnection, "target": TargetConnection}.get(table)
    if model is None:
        raise ValueError(f"Unsupported connection table: {table!r}")
    return model


def status_counts() -> dict[str, int]:
    """Count creator and target connections per review status."""
    from django.db.models import Count

    counts = dict.fromkeys(STATUS_LABELS, 0)
    for table in ("creator", "target"):
        for row in _connection_model(table).objects.values("status").annotate(n=Count("slug")):
            counts[row["status"]] = counts.get(row["status"], 0) + row["n"]
    counts["all"] = sum(counts[s] for s in STATUS_LABELS)
    return counts


@transaction.atomic
def decide_many(items: list[tuple[str, str]], decision: str, user) -> list:
    """Apply one decision to several connections; nothing is saved if any item fails."""
    return [decide(table, slug, decision, user) for table, slug in items]


def decide(table: str, slug: str, decision: str, user):
    """Apply a staff accept, reject or reopen decision to a creator or target connection."""
    from django.utils import timezone

    model = _connection_model(table)
    if decision not in DECISIONS:
        raise ValueError(f"Unsupported review decision: {decision!r}")

    row = model.objects.filter(slug=slug).first()
    if row is None:
        raise ValueError(f"Connection {table}:{slug!r} not found")

    username = user.get_username() if user is not None and hasattr(user, "get_username") else ""
    if not username:
        # A public "reviewed" record must always name the person who checked it.
        raise ValueError("A signed-in reviewer is required to record a decision.")
    row.status = DECISIONS[decision]
    row.reviewed_by = username
    row.reviewed_on = timezone.localdate() if decision == "accept" else None
    row.save(update_fields=["status", "reviewed_by", "reviewed_on"])
    return row

