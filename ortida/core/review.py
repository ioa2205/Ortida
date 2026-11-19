"""Review state, target merge, and public submission/reply moderation helpers."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone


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
        items_checked__in=[48, 64],
        note__startswith="Multi-year",
    ).delete()
    counts["source_reviews_deleted"] = deleted

    counts["monitors_reset"] = (
        CreatorPreviewMonitor.objects.filter(latest_hash="")
        .filter(~Q(status="unchecked") | Q(checked_at__isnull=False) | Q(succeeded_at__isnull=False))
        .update(status="unchecked", checked_at=None, succeeded_at=None)
    )

    return counts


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
    from . import relation_rules

    model = _connection_model(table)
    if decision not in DECISIONS:
        raise ValueError(f"Unsupported review decision: {decision!r}")

    row = model.objects.select_related("target").filter(slug=slug).first()
    if row is None:
        raise ValueError(f"Connection {table}:{slug!r} not found")

    username = user.get_username() if user is not None and hasattr(user, "get_username") else ""
    if not username:
        raise ValueError("A signed-in reviewer is required to record a decision.")

    if decision == "accept":
        if row.provenance in ("model", "rules") and not (row.evidence_quote or "").strip():
            raise ValueError(
                f"Cannot accept {table}:{slug!r}: model/rule connections require a verbatim evidence quote.",
            )
        if row.source_check == "not_found":
            raise ValueError(
                f"Cannot accept {table}:{slug!r}: source check reported not_found.",
            )
        if table == "creator" and not relation_rules.kind_allowed(row.kind, row.target.kind):
            raise ValueError(
                f"Cannot accept {table}:{slug!r}: relationship '{row.kind}' is incompatible with target kind '{row.target.kind}'.",
            )

    row.status = DECISIONS[decision]
    row.reviewed_by = username
    row.reviewed_on = timezone.localdate() if decision == "accept" else None
    row.save(update_fields=["status", "reviewed_by", "reviewed_on"])
    return row


@transaction.atomic
def merge_targets(duplicate_slug: str, survivor_slug: str, user=None) -> dict[str, int]:
    """Merge a duplicate organization/brand into a survivor, preserving aliases and 301 redirect."""
    from .models import CreatorPreviewConnection, CreatorPreviewTarget, TargetConnection

    if not duplicate_slug or not survivor_slug or duplicate_slug == survivor_slug:
        raise ValueError("Choose two different organizations to merge.")

    duplicate = CreatorPreviewTarget.objects.filter(slug=duplicate_slug).first()
    survivor = CreatorPreviewTarget.objects.filter(slug=survivor_slug).first()
    if duplicate is None or survivor is None:
        raise ValueError("Both organizations must exist.")

    # Resolve chain if survivor was itself already merged.
    seen = {duplicate.slug}
    while survivor.merged_into_id:
        if survivor.merged_into_id in seen:
            raise ValueError("Circular merge chain detected.")
        seen.add(survivor.slug)
        survivor = survivor.merged_into

    moved_creator = 0
    deduped_creator = 0
    for conn in list(CreatorPreviewConnection.objects.filter(target=duplicate)):
        clash = CreatorPreviewConnection.objects.filter(
            creator_id=conn.creator_id,
            target=survivor,
            kind=conn.kind,
            source_url=conn.source_url,
        ).exists()
        if clash:
            conn.delete()
            deduped_creator += 1
        else:
            conn.target = survivor
            conn.save(update_fields=["target"])
            moved_creator += 1

    moved_target = 0
    deduped_target = 0
    for tc in list(TargetConnection.objects.filter(Q(source_target=duplicate) | Q(target=duplicate))):
        new_src = survivor if tc.source_target_id == duplicate.slug else tc.source_target
        new_dst = survivor if tc.target_id == duplicate.slug else tc.target
        if new_src.slug == new_dst.slug:
            tc.delete()
            deduped_target += 1
            continue
        clash = TargetConnection.objects.filter(
            source_target=new_src,
            target=new_dst,
            kind=tc.kind,
            source_url=tc.source_url,
        ).exclude(pk=tc.pk).exists()
        if clash:
            tc.delete()
            deduped_target += 1
        else:
            tc.source_target = new_src
            tc.target = new_dst
            tc.save(update_fields=["source_target", "target"])
            moved_target += 1

    # Reparent child targets pointing at duplicate.
    CreatorPreviewTarget.objects.filter(parent_target=duplicate).exclude(slug=survivor.slug).update(
        parent_target=survivor,
    )
    CreatorPreviewTarget.objects.filter(merged_into=duplicate).exclude(slug=survivor.slug).update(
        merged_into=survivor,
    )

    aliases = list(survivor.aliases or [])
    for candidate in [duplicate.display_name, duplicate.slug, *(duplicate.aliases or [])]:
        clean = str(candidate or "").strip()
        if clean and clean.casefold() != survivor.display_name.casefold() and clean not in aliases:
            aliases.append(clean)
    survivor.aliases = aliases
    if survivor.sector == "other" and duplicate.sector != "other":
        survivor.sector = duplicate.sector
    survivor.save(update_fields=["aliases", "sector"])

    duplicate.merged_into = survivor
    duplicate.save(update_fields=["merged_into"])

    return {
        "moved_creator_connections": moved_creator,
        "deduped_creator_connections": deduped_creator,
        "moved_target_connections": moved_target,
        "deduped_target_connections": deduped_target,
    }


def moderate_submission(submission_id, action: str, user):
    """Mark a public tip submission as converted or dismissed."""
    from .models import PublicSubmission

    username = user.get_username() if user is not None and hasattr(user, "get_username") else ""
    if not username:
        raise ValueError("A signed-in reviewer is required.")
    status_map = {
        "convert": PublicSubmission.Status.CONVERTED,
        "dismiss": PublicSubmission.Status.DISMISSED,
        "reopen": PublicSubmission.Status.PENDING,
    }
    if action not in status_map:
        raise ValueError(f"Unsupported submission action: {action!r}")
    row = PublicSubmission.objects.filter(pk=submission_id).first()
    if row is None:
        raise ValueError("Submission not found.")
    row.status = status_map[action]
    row.reviewed_by = username
    row.save(update_fields=["status", "reviewed_by"])
    return row


def moderate_response(response_id, action: str, user):
    """Publish, reject, or reopen a reader correction or official creator/brand response."""
    from .models import RecordResponse

    username = user.get_username() if user is not None and hasattr(user, "get_username") else ""
    if not username:
        raise ValueError("A signed-in reviewer is required.")
    status_map = {
        "publish": RecordResponse.Status.PUBLISHED,
        "reject": RecordResponse.Status.REJECTED,
        "reopen": RecordResponse.Status.PENDING,
    }
    if action not in status_map:
        raise ValueError(f"Unsupported response action: {action!r}")
    row = RecordResponse.objects.filter(pk=response_id).first()
    if row is None:
        raise ValueError("Response not found.")
    row.status = status_map[action]
    row.reviewed_by = username
    row.published_at = timezone.now() if action == "publish" else None
    row.save(update_fields=["status", "reviewed_by", "published_at"])
    return row
