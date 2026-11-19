"""Synchronize the verified local creator network snapshot with the active database."""

from __future__ import annotations

import datetime as dt
import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils.dateparse import parse_date, parse_datetime

from ortida.core import pipeline, review
from ortida.core.models import (
    AIUsageLog,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewSourceReview,
    CreatorPreviewTarget,
    PipelineRunLog,
    SocialPostIngest,
    TargetConnection,
)

SNAPSHOT_PATH = Path(__file__).resolve().parents[2] / "snapshots" / "creator_network.json"


def _iso(val: Any) -> Any:
    if isinstance(val, (dt.datetime, dt.date)):
        return val.isoformat()
    if isinstance(val, (Decimal, UUID)):
        return str(val)
    return val


def export_preview_snapshot(output_path: Path = SNAPSHOT_PATH) -> dict[str, int]:
    """Export the clean, verified creator network, monitors, reviews, ingest posts, and AI logs."""
    profiles = [
        {
            "slug": p.slug,
            "display_name": p.display_name,
            "platform": p.platform,
            "handle": p.handle,
            "category": p.category,
            "specialty": p.specialty,
            "risk_level": p.risk_level,
            "source_title": p.source_title,
            "source_url": p.source_url,
            "checked_on": _iso(p.checked_on),
        }
        for p in CreatorPreviewProfile.objects.order_by("slug")
    ]
    targets = [
        {
            "slug": t.slug,
            "display_name": t.display_name,
            "kind": t.kind,
            "sector": t.sector,
            "parent_target_id": t.parent_target_id,
            "merged_into_id": t.merged_into_id,
            "risk_level": t.risk_level,
            "risk_category": t.risk_category,
            "risk_summary": t.risk_summary,
            "aliases": t.aliases or [],
            "metadata": t.metadata or {},
        }
        for t in CreatorPreviewTarget.objects.order_by("slug")
    ]
    connections = [
        {
            "slug": c.slug,
            "creator_id": c.creator_id,
            "target_id": c.target_id,
            "kind": c.kind,
            "summary": c.summary,
            "summary_uz": c.summary_uz,
            "summary_ru": c.summary_ru,
            "summary_en": c.summary_en,
            "source_title": c.source_title,
            "source_url": c.source_url,
            "source_date": _iso(c.source_date),
            "reviewed_on": _iso(c.reviewed_on),
            "source_locator": c.source_locator,
            "evidence_basis": c.evidence_basis,
            "disclosure": c.disclosure,
            "offer": c.offer,
            "promo_code": c.promo_code,
            "is_high_risk": c.is_high_risk,
            "risk_flag_reason": c.risk_flag_reason,
            "discovered_by_model": c.discovered_by_model,
            "confidence_score": c.confidence_score,
            "status": c.status,
            "provenance": c.provenance,
            "evidence_quote": c.evidence_quote,
            "reviewed_by": c.reviewed_by,
            "source_check": c.source_check,
            "source_checked_at": _iso(c.source_checked_at),
            "source_status_changed_at": _iso(c.source_status_changed_at),
        }
        for c in CreatorPreviewConnection.objects.order_by("slug")
    ]
    target_connections = [
        {
            "slug": tc.slug,
            "source_target_id": tc.source_target_id,
            "target_id": tc.target_id,
            "kind": tc.kind,
            "summary": tc.summary,
            "summary_uz": tc.summary_uz,
            "summary_ru": tc.summary_ru,
            "summary_en": tc.summary_en,
            "source_title": tc.source_title,
            "source_url": tc.source_url,
            "source_date": _iso(tc.source_date),
            "reviewed_on": _iso(tc.reviewed_on),
            "source_locator": tc.source_locator,
            "evidence_basis": tc.evidence_basis,
            "promo_code": tc.promo_code,
            "is_high_risk": tc.is_high_risk,
            "risk_flag_reason": tc.risk_flag_reason,
            "discovered_by_model": tc.discovered_by_model,
            "confidence_score": tc.confidence_score,
            "status": tc.status,
            "provenance": tc.provenance,
            "evidence_quote": tc.evidence_quote,
            "reviewed_by": tc.reviewed_by,
            "source_check": tc.source_check,
            "source_checked_at": _iso(tc.source_checked_at),
            "source_status_changed_at": _iso(tc.source_status_changed_at),
        }
        for tc in TargetConnection.objects.order_by("slug")
    ]
    monitors = [
        {
            "url": m.url,
            "creator_id": m.creator_id,
            "platform": m.platform,
            "is_feed": m.is_feed,
            "enabled": m.enabled,
            "interval_hours": m.interval_hours,
            "checked_at": _iso(m.checked_at),
            "succeeded_at": _iso(m.succeeded_at),
            "next_check_at": _iso(m.next_check_at),
            "status": m.status,
            "http_status": m.http_status,
            "baseline_hash": m.baseline_hash,
            "latest_hash": m.latest_hash,
            "failures": m.failures,
        }
        for m in CreatorPreviewMonitor.objects.order_by("url")
    ]
    source_reviews = [
        {
            "creator_id": r.creator_id,
            "surface": r.surface,
            "source_url": r.source_url,
            "from_on": _iso(r.from_on),
            "through_on": _iso(r.through_on),
            "checked_on": _iso(r.checked_on),
            "status": r.status,
            "items_checked": r.items_checked,
            "note": r.note,
        }
        for r in CreatorPreviewSourceReview.objects.order_by(
            "creator_id", "surface", "source_url", "from_on",
        )
    ]
    ingested_posts = [
        {
            "platform": p.platform,
            "creator_id": p.creator_id,
            "author_handle": p.author_handle,
            "source_url": p.source_url,
            "source_date": _iso(p.source_date),
            "raw_text": p.raw_text,
            "media_urls": p.media_urls or [],
            "mentioned_handles": p.mentioned_handles or [],
            "external_links": p.external_links or [],
            "content_hash": p.content_hash,
            "pipeline_status": p.pipeline_status,
            "routing_tier": p.routing_tier,
            "routing_reason": p.routing_reason,
            "confidence_score": p.confidence_score,
            "extracted_entities": p.extracted_entities or [],
            "extracted_connections": p.extracted_connections or [],
            "risk_signals": p.risk_signals or [],
            "created_at": _iso(p.created_at),
            "processed_at": _iso(p.processed_at),
        }
        for p in SocialPostIngest.objects.order_by("source_url")
    ]
    pipeline_runs = [
        {
            "id": _iso(r.id),
            "trigger": r.trigger,
            "platforms": r.platforms or [],
            "status": r.status,
            "posts_ingested": r.posts_ingested,
            "entities_discovered": r.entities_discovered,
            "connections_mapped": r.connections_mapped,
            "high_risk_flagged": r.high_risk_flagged,
            "primary_calls": r.primary_calls,
            "fallback_calls": r.fallback_calls,
            "total_cost_usd": _iso(r.total_cost_usd),
            "started_at": _iso(r.started_at),
            "finished_at": _iso(r.finished_at),
            "notes": r.notes,
        }
        for r in PipelineRunLog.objects.order_by("started_at", "id")
    ]
    ai_logs = [
        {
            "id": _iso(a.id),
            "ingest_source_url": a.ingest_post.source_url if a.ingest_post else None,
            "model_name": a.model_name,
            "tier": a.tier,
            "routing_reason": a.routing_reason,
            "prompt_tokens": a.prompt_tokens,
            "completion_tokens": a.completion_tokens,
            "thought_tokens": a.thought_tokens,
            "cached_tokens": a.cached_tokens,
            "total_tokens": a.total_tokens,
            "estimated_cost_usd": _iso(a.estimated_cost_usd),
            "latency_ms": a.latency_ms,
            "status": a.status,
            "confidence": a.confidence,
            "entities_found": a.entities_found,
            "connections_found": a.connections_found,
            "error_message": a.error_message,
            "created_at": _iso(a.created_at),
        }
        for a in AIUsageLog.objects.select_related("ingest_post").order_by("created_at", "id")
    ]

    payload = {
        "schema_version": 2,
        "profiles": profiles,
        "targets": targets,
        "connections": connections,
        "target_connections": target_connections,
        "monitors": monitors,
        "source_reviews": source_reviews,
        "ingested_posts": ingested_posts,
        "pipeline_runs": pipeline_runs,
        "ai_logs": ai_logs,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "profiles": len(profiles),
        "targets": len(targets),
        "connections": len(connections),
        "target_connections": len(target_connections),
        "monitors": len(monitors),
        "source_reviews": len(source_reviews),
        "ingested_posts": len(ingested_posts),
        "pipeline_runs": len(pipeline_runs),
        "ai_logs": len(ai_logs),
    }


def _bootstrap_admin_from_env() -> bool:
    username = os.environ.get("ORTIDA_ADMIN_USERNAME", "").strip()
    password = os.environ.get("ORTIDA_ADMIN_PASSWORD", "")
    if not username or len(password) < 12:
        return False
    User = get_user_model()
    user, created = User.objects.get_or_create(
        username=username,
        defaults={"is_staff": True, "is_superuser": True, "is_active": True},
    )
    if not created:
        changed = False
        if not user.is_superuser or not user.is_staff or not user.is_active:
            user.is_superuser = True
            user.is_staff = True
            user.is_active = True
            changed = True
        if not user.check_password(password):
            user.set_password(password)
            changed = True
        if changed:
            user.save()
    else:
        user.set_password(password)
        user.save()
    return True


# Provenances that only the pipeline creates, so a row may exist in production and not yet in the snapshot.
PIPELINE_PROVENANCES = ("model", "rules")

# Documented factually false, misclassified, or duplicate legacy rows retracted from public display.
RETRACTED_INACCURATE_SLUGS = frozenset({
    "kurbanoff-net-click-founding-httpstmeskurbanoffnet7740",
    "kurbanoff-net-payme-founding-httpstmeskurbanoffnet7740",
    "kurbanoff-net-uzum-bank-founding-httpstmeskurbanoffnet7740",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet7715",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet7849",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet8161",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet8280",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet8377",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet8821",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet9442",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet9498",
    "kurbanoff-net-click-promotion-httpstmeskurbanoffnet9543",
    "kurbanoff-net-payme-promotion-httpstmeskurbanoffnet8161",
    "kurbanoff-net-payme-promotion-httpstmeskurbanoffnet9442",
    "kurbanoff-net-payme-promotion-httpstmeskurbanoffnet9498",
    "kurbanoff-net-payme-promotion-httpstmeskurbanoffnet9543",
    "kurbanoff-net-paynet-promotion-httpstmeskurbanoffnet9498",
    "kurbanoff-net-uzum-market-promotion-httpstmeskurbanoffnet7715",
    "kurbanoff-net-svetanetuz-promotion-httpstmeskurbanoffnet11275",
    "kurbanoff-net-svetanetuz-promotion-httpstmeskurbanoffnet11276",
    "troll-uz-foydali-promotion-httpstmestrolluz14033",
    "troll-uz-telegram-promotion-httpstmestrolluz14014",
    "troll-uz-uzimei-promotion-httpstmestrolluz14051",
    "troll-uz-taps-blog-promotion-httpstmestrolluz14021",
    "troll-uz-tapsuz-promotion-httpstmestrolluz14022",
    "troll-uz-tapsuz-promotion-httpstmestrolluz14027",
    "troll-uz-uzum-promotion-httpstmestrolluz10733",
    "troll-uz-uzum-promotion-httpstmestrolluz12405",
    "troll-uz-uzum-promotion-httpstmestrolluz13068",
    "troll-uz-uzum-tezkor-promotion-httpstmestrolluz12405",
    "exp-kurbanoff-click",
    "exp-kurbanoff-uzum",
    "exp-kurbanoff-kapitalbank-applepay",
    "exp-troll-imarat-commentary-2026",
    "exp-xushnudbek-imarat-case-2026",
    "exp-nozim-trolluz-collab",
    "exp-arislandev-forte",
    "exp-arislandev-mohirdev",
    "exp-modumami-repost-uzcard-2025",
    "exp-aziz-estet-repost-awards-2025",
    "exp-asal-littos-stunt-profile",
    "exp-aziz-estet-sport-interview",
    "exp-bek-vines-itv-premiere",
    "exp-bek-vines-one23-reel",
    "exp-iminov-kapital-profile",
    "exp-yunka-asialuxe-bio",
    "cz-binance-founding-httpstmeskurbanoffnet11246",
    "xavfsiz-talaba-apk-qoriqchi-affiliated_with-httpstmeskurbanoffnet11257",
    "umidjon-ishmukhamedov-iman-invest-affiliated_with-httpstmesimanumapp2083",
    "tapsuz-telegram-affiliated_with-httpstmestrolluz14022",
    "safe-service-saferoad-affiliated_with-httpstmeskurbanoffnet11242",
    "marat_khayrullayevich-imarat-development-affiliated_with-httpstmesimarat_development4085",
    "tc-contact-school-mitti",
    "tc-isomtv-rahimov-course",
})


def _reconcile_production_integrity(*, retract_legacy: bool) -> None:
    """Enforce A1/A7/A10 integrity on existing DB rows before preserving legitimate staff decisions."""
    from ortida.core.models import PUBLIC_STATUSES

    if retract_legacy:
        CreatorPreviewConnection.objects.filter(slug__in=RETRACTED_INACCURATE_SLUGS).delete()
        TargetConnection.objects.filter(slug__in=RETRACTED_INACCURATE_SLUGS).delete()

    for model in (CreatorPreviewConnection, TargetConnection):
        # Never allow unquoted model/rules rows to remain public (Invariant A1).
        model.objects.filter(
            provenance__in=PIPELINE_PROVENANCES,
            status__in=PUBLIC_STATUSES,
            evidence_quote="",
        ).update(status="candidate", reviewed_by="", reviewed_on=None)

        # Demote legacy unlocalized & unquoted seed rows that were bulk-accepted without localization.
        if retract_legacy:
            model.objects.filter(
                provenance="seed",
                status="reviewed",
                summary_uz="",
                evidence_quote="",
            ).update(status="candidate", reviewed_by="", reviewed_on=None)

    CreatorPreviewSourceReview.objects.filter(
        items_checked__in=[48, 64],
        note__startswith="Multi-year",
    ).delete()


def _production_decision(model, slug: str, duplicates) -> dict[str, Any] | None:
    """Return the review decision already recorded for this record, if a reviewer made one.

    Decisions are made on the live dashboard, so the committed snapshot cannot know about
    them. A deploy must never reset one.
    """
    row = (
        model.objects.filter(slug=slug).exclude(reviewed_by="").first()
        or duplicates.exclude(reviewed_by="").first()
    )
    if row is None:
        return None
    return {"status": row.status, "reviewed_by": row.reviewed_by, "reviewed_on": row.reviewed_on}


def _prune_missing_rows(profile_slugs, target_slugs, conn_slugs, tconn_slugs) -> None:
    """Delete rows the snapshot no longer has, except production work the snapshot cannot hold.

    Kept: pipeline rows, rows a reviewer decided, and the profiles and targets they point to.
    To remove a kept row, reject it on the dashboard instead of deleting it.
    """
    production_work = Q(provenance__in=PIPELINE_PROVENANCES) | ~Q(reviewed_by="")
    CreatorPreviewConnection.objects.exclude(slug__in=conn_slugs).exclude(production_work).delete()
    TargetConnection.objects.exclude(slug__in=tconn_slugs).exclude(production_work).delete()

    used_profiles = set(CreatorPreviewConnection.objects.values_list("creator_id", flat=True))
    used_targets = (
        set(CreatorPreviewConnection.objects.values_list("target_id", flat=True))
        | set(TargetConnection.objects.values_list("source_target_id", flat=True))
        | set(TargetConnection.objects.values_list("target_id", flat=True))
    )
    CreatorPreviewProfile.objects.exclude(slug__in=profile_slugs | used_profiles).delete()
    stale_targets = CreatorPreviewTarget.objects.exclude(slug__in=target_slugs | used_targets)
    stale_targets.update(parent_target=None)
    stale_targets.delete()


@transaction.atomic
def sync_preview_snapshot(snapshot_path: Path = SNAPSHOT_PATH, *, prune: bool = True) -> dict[str, int]:
    """Reconcile the database with the committed creator network snapshot idempotently."""
    data = json.loads(snapshot_path.read_text(encoding="utf-8"))
    schema_version = data.get("schema_version")
    if schema_version not in (1, 2, 3):
        raise CommandError("Unsupported preview snapshot schema version.")

    pipeline._cleanup_and_merge_seed_data()
    _reconcile_production_integrity(retract_legacy=(snapshot_path.resolve() == SNAPSHOT_PATH.resolve()))

    profiles_data = data.get("profiles") or []
    targets_data = data.get("targets") or []
    connections_data = data.get("connections") or []
    tconns_data = data.get("target_connections") or []
    monitors_data = data.get("monitors") or []
    reviews_data = data.get("source_reviews") or []
    posts_data = data.get("ingested_posts") or []
    runs_data = data.get("pipeline_runs") or []
    ai_logs_data = data.get("ai_logs") or []

    profile_slugs = {item["slug"] for item in profiles_data}
    target_slugs = {item["slug"] for item in targets_data}
    conn_slugs = {item["slug"] for item in connections_data}
    tconn_slugs = {item["slug"] for item in tconns_data}

    if prune:
        _prune_missing_rows(profile_slugs, target_slugs, conn_slugs, tconn_slugs)

    for item in profiles_data:
        CreatorPreviewProfile.objects.filter(
            platform=item["platform"], handle__iexact=item["handle"],
        ).exclude(slug=item["slug"]).delete()
        CreatorPreviewProfile.objects.update_or_create(
            slug=item["slug"],
            defaults={
                "display_name": item["display_name"],
                "platform": item["platform"],
                "handle": item["handle"],
                "category": item.get("category") or "creator",
                "specialty": item.get("specialty") or "",
                "risk_level": item.get("risk_level") or "none",
                "source_title": item["source_title"],
                "source_url": item["source_url"],
                "checked_on": parse_date(item["checked_on"]),
            },
        )

    for item in targets_data:
        CreatorPreviewTarget.objects.update_or_create(
            slug=item["slug"],
            defaults={
                "display_name": item["display_name"],
                "kind": item["kind"],
                "sector": item.get("sector") or "other",
                "parent_target": None,
                "merged_into": None,
                "risk_level": item.get("risk_level") or "none",
                "risk_category": item.get("risk_category") or "",
                "risk_summary": item.get("risk_summary") or "",
                "aliases": item.get("aliases") or [],
                "metadata": item.get("metadata") or {},
            },
        )
    for item in targets_data:
        updates = {}
        parent_id = item.get("parent_target_id")
        if parent_id and parent_id != item["slug"] and parent_id in target_slugs:
            updates["parent_target_id"] = parent_id
        merged_id = item.get("merged_into_id")
        if merged_id and merged_id != item["slug"] and merged_id in target_slugs:
            updates["merged_into_id"] = merged_id
        if updates:
            CreatorPreviewTarget.objects.filter(slug=item["slug"]).update(**updates)

    missing_status = False
    for item in connections_data:
        duplicates = CreatorPreviewConnection.objects.filter(
            creator_id=item["creator_id"],
            target_id=item["target_id"],
            kind=item["kind"],
            source_url=item["source_url"],
        ).exclude(slug=item["slug"])
        decision = _production_decision(CreatorPreviewConnection, item["slug"], duplicates)
        duplicates.delete()
        if "status" in item:
            conn_status = item["status"]
            conn_provenance = item.get("provenance") or "model"
            discovered_by_model = item.get("discovered_by_model") or ""
            confidence_score = item.get("confidence_score")
        else:
            missing_status = True
            conn_provenance, conn_status = review.legacy_state(
                item["slug"],
                item.get("discovered_by_model") or "",
                item.get("confidence_score"),
                item.get("source_title") or "",
            )
            discovered_by_model = "" if conn_provenance == "human" else (item.get("discovered_by_model") or "")
            confidence_score = None if conn_provenance == "human" else item.get("confidence_score")
        defaults = {
            "creator_id": item["creator_id"],
            "target_id": item["target_id"],
            "kind": item["kind"],
            "summary": item["summary"],
            "summary_uz": item.get("summary_uz") or "",
            "summary_ru": item.get("summary_ru") or "",
            "summary_en": item.get("summary_en") or "",
            "source_title": item["source_title"],
            "source_url": item["source_url"],
            "source_date": parse_date(item["source_date"]) if item.get("source_date") else None,
            "reviewed_on": parse_date(item["reviewed_on"]) if item.get("reviewed_on") else None,
            "source_locator": item.get("source_locator") or "",
            "evidence_basis": item.get("evidence_basis") or "",
            "disclosure": item.get("disclosure") or "",
            "offer": item.get("offer") or "",
            "promo_code": item.get("promo_code") or "",
            "is_high_risk": bool(item.get("is_high_risk")),
            "risk_flag_reason": item.get("risk_flag_reason") or "",
            "discovered_by_model": discovered_by_model,
            "confidence_score": confidence_score,
            "status": conn_status,
            "provenance": conn_provenance,
            "evidence_quote": item.get("evidence_quote") or "",
            "reviewed_by": item.get("reviewed_by") or "",
            "source_check": item.get("source_check") or "unchecked",
            "source_checked_at": (
                parse_datetime(item["source_checked_at"]) if item.get("source_checked_at") else None
            ),
            "source_status_changed_at": (
                parse_datetime(item["source_status_changed_at"]) if item.get("source_status_changed_at") else None
            ),
        }
        if decision:
            defaults.update(decision)
        CreatorPreviewConnection.objects.update_or_create(slug=item["slug"], defaults=defaults)

    for item in tconns_data:
        duplicates = TargetConnection.objects.filter(
            source_target_id=item["source_target_id"],
            target_id=item["target_id"],
            kind=item["kind"],
            source_url=item["source_url"],
        ).exclude(slug=item["slug"])
        decision = _production_decision(TargetConnection, item["slug"], duplicates)
        duplicates.delete()
        if "status" in item:
            tc_status = item["status"]
            tc_provenance = item.get("provenance") or "model"
            discovered_by_model = item.get("discovered_by_model") or ""
            confidence_score = item.get("confidence_score")
        else:
            missing_status = True
            tc_provenance, tc_status = review.legacy_state(
                item["slug"],
                item.get("discovered_by_model") or "",
                item.get("confidence_score"),
                item.get("source_title") or "",
            )
            discovered_by_model = "" if tc_provenance == "human" else (item.get("discovered_by_model") or "")
            confidence_score = None if tc_provenance == "human" else item.get("confidence_score")
        defaults = {
            "source_target_id": item["source_target_id"],
            "target_id": item["target_id"],
            "kind": item["kind"],
            "summary": item["summary"],
            "summary_uz": item.get("summary_uz") or "",
            "summary_ru": item.get("summary_ru") or "",
            "summary_en": item.get("summary_en") or "",
            "source_title": item["source_title"],
            "source_url": item["source_url"],
            "source_date": parse_date(item["source_date"]) if item.get("source_date") else None,
            "reviewed_on": parse_date(item["reviewed_on"]) if item.get("reviewed_on") else None,
            "source_locator": item.get("source_locator") or "",
            "evidence_basis": item.get("evidence_basis") or "",
            "promo_code": item.get("promo_code") or "",
            "is_high_risk": bool(item.get("is_high_risk")),
            "risk_flag_reason": item.get("risk_flag_reason") or "",
            "discovered_by_model": discovered_by_model,
            "confidence_score": confidence_score,
            "status": tc_status,
            "provenance": tc_provenance,
            "evidence_quote": item.get("evidence_quote") or "",
            "reviewed_by": item.get("reviewed_by") or "",
            "source_check": item.get("source_check") or "unchecked",
            "source_checked_at": (
                parse_datetime(item["source_checked_at"]) if item.get("source_checked_at") else None
            ),
            "source_status_changed_at": (
                parse_datetime(item["source_status_changed_at"]) if item.get("source_status_changed_at") else None
            ),
        }
        if decision:
            defaults.update(decision)
        TargetConnection.objects.update_or_create(slug=item["slug"], defaults=defaults)

    for item in monitors_data:
        creator_id = item.get("creator_id") if item.get("creator_id") in profile_slugs else None
        if item.get("is_feed") and creator_id is None:
            continue
        existing = CreatorPreviewMonitor.objects.filter(url=item["url"]).first()
        if existing is None:
            CreatorPreviewMonitor.objects.create(
                url=item["url"],
                creator_id=creator_id,
                platform=item.get("platform") or "telegram",
                is_feed=bool(item.get("is_feed")),
                enabled=bool(item.get("enabled", True)),
                interval_hours=int(item.get("interval_hours") or 72),
                checked_at=parse_datetime(item["checked_at"]) if item.get("checked_at") else None,
                succeeded_at=parse_datetime(item["succeeded_at"]) if item.get("succeeded_at") else None,
                next_check_at=(
                    parse_datetime(item["next_check_at"])
                    if item.get("next_check_at")
                    else parse_datetime("2026-11-15T00:00:00+00:00")
                ),
                status=item.get("status") or "unchecked",
                http_status=item.get("http_status"),
                baseline_hash=item.get("baseline_hash") or "",
                latest_hash=item.get("latest_hash") or "",
                failures=int(item.get("failures") or 0),
            )
        else:
            existing.creator_id = creator_id
            existing.platform = item.get("platform") or existing.platform
            existing.is_feed = bool(item.get("is_feed"))
            existing.enabled = bool(item.get("enabled", True))
            existing.interval_hours = int(item.get("interval_hours") or existing.interval_hours)
            update_fields = ["creator", "platform", "is_feed", "enabled", "interval_hours"]
            if not existing.latest_hash and item.get("status") == "unchecked":
                existing.status = "unchecked"
                existing.checked_at = None
                existing.succeeded_at = None
                update_fields.extend(["status", "checked_at", "succeeded_at"])
            existing.save(update_fields=update_fields)

    for item in reviews_data:
        if item["creator_id"] not in profile_slugs:
            continue
        CreatorPreviewSourceReview.objects.update_or_create(
            creator_id=item["creator_id"],
            surface=item["surface"],
            source_url=item["source_url"],
            from_on=parse_date(item["from_on"]),
            through_on=parse_date(item["through_on"]),
            defaults={
                "checked_on": parse_date(item["checked_on"]),
                "status": item["status"],
                "items_checked": item.get("items_checked"),
                "note": item.get("note") or "",
            },
        )

    posts_by_url: dict[str, SocialPostIngest] = {}
    for item in posts_data:
        creator_id = item.get("creator_id") if item.get("creator_id") in profile_slugs else None
        post, _ = SocialPostIngest.objects.update_or_create(
            source_url=item["source_url"],
            defaults={
                "platform": item["platform"],
                "creator_id": creator_id,
                "author_handle": item.get("author_handle") or "",
                "source_date": parse_date(item["source_date"]) if item.get("source_date") else None,
                "raw_text": item.get("raw_text") or "",
                "media_urls": item.get("media_urls") or [],
                "mentioned_handles": item.get("mentioned_handles") or [],
                "external_links": item.get("external_links") or [],
                "content_hash": item["content_hash"],
                "pipeline_status": item.get("pipeline_status") or SocialPostIngest.PipelineStatus.TRIAGED,
                "routing_tier": item.get("routing_tier") or SocialPostIngest.RoutingTier.NONE,
                "routing_reason": item.get("routing_reason") or "",
                "confidence_score": item.get("confidence_score"),
                "extracted_entities": item.get("extracted_entities") or [],
                "extracted_connections": item.get("extracted_connections") or [],
                "risk_signals": item.get("risk_signals") or [],
                "created_at": parse_datetime(item["created_at"]) if item.get("created_at") else None,
                "processed_at": parse_datetime(item["processed_at"]) if item.get("processed_at") else None,
            },
        )
        posts_by_url[post.source_url] = post

    for item in runs_data:
        run_id = UUID(item["id"])
        PipelineRunLog.objects.update_or_create(
            id=run_id,
            defaults={
                "trigger": item.get("trigger") or "snapshot_sync",
                "platforms": item.get("platforms") or [],
                "status": item.get("status") or PipelineRunLog.Status.COMPLETED,
                "posts_ingested": int(item.get("posts_ingested") or 0),
                "entities_discovered": int(item.get("entities_discovered") or 0),
                "connections_mapped": int(item.get("connections_mapped") or 0),
                "high_risk_flagged": int(item.get("high_risk_flagged") or 0),
                "primary_calls": int(item.get("primary_calls") or 0),
                "fallback_calls": int(item.get("fallback_calls") or 0),
                "total_cost_usd": Decimal(str(item.get("total_cost_usd") or "0")),
                "started_at": parse_datetime(item["started_at"]),
                "finished_at": parse_datetime(item["finished_at"]) if item.get("finished_at") else None,
                "notes": item.get("notes") or "",
            },
        )

    for item in ai_logs_data:
        log_id = UUID(item["id"])
        post = posts_by_url.get(item.get("ingest_source_url") or "")
        AIUsageLog.objects.update_or_create(
            id=log_id,
            defaults={
                "ingest_post": post,
                "model_name": item["model_name"],
                "tier": item["tier"],
                "routing_reason": item.get("routing_reason") or "routine_scrape",
                "prompt_tokens": int(item.get("prompt_tokens") or 0),
                "completion_tokens": int(item.get("completion_tokens") or 0),
                "thought_tokens": int(item.get("thought_tokens") or 0),
                "cached_tokens": int(item.get("cached_tokens") or 0),
                "total_tokens": int(item.get("total_tokens") or 0),
                "estimated_cost_usd": Decimal(str(item.get("estimated_cost_usd") or "0")),
                "latency_ms": int(item.get("latency_ms") or 0),
                "status": item.get("status") or AIUsageLog.Status.SUCCESS,
                "confidence": item.get("confidence"),
                "entities_found": int(item.get("entities_found") or 0),
                "connections_found": int(item.get("connections_found") or 0),
                "error_message": item.get("error_message") or "",
                "created_at": parse_datetime(item["created_at"]),
            },
        )

    pipeline._cleanup_and_merge_seed_data()
    if schema_version == 1 or missing_status:
        review.backfill_review_state()
    _bootstrap_admin_from_env()

    return {
        "profiles": CreatorPreviewProfile.objects.count(),
        "targets": CreatorPreviewTarget.objects.count(),
        "connections": CreatorPreviewConnection.objects.count(),
        "target_connections": TargetConnection.objects.count(),
        "monitors": CreatorPreviewMonitor.objects.count(),
        "source_reviews": CreatorPreviewSourceReview.objects.count(),
        "ingested_posts": SocialPostIngest.objects.count(),
        "ai_logs": AIUsageLog.objects.count(),
    }


class Command(BaseCommand):
    help = "Export or synchronize the verified creator preview snapshot for local and Railway deployments."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--export",
            action="store_true",
            help="Export the current database into the committed creator_network.json snapshot.",
        )
        parser.add_argument(
            "--no-prune",
            action="store_true",
            help="Upsert snapshot entries without deleting extra existing profiles/targets/connections.",
        )
        parser.add_argument(
            "--snapshot",
            default=str(SNAPSHOT_PATH),
            help="Optional custom path to a preview snapshot JSON file.",
        )

    def handle(self, *args, **options) -> None:
        path = Path(options["snapshot"])
        if options["export"]:
            counts = export_preview_snapshot(path)
            self.stdout.write(self.style.SUCCESS(f"Exported snapshot to {path}: {counts}"))
            return

        if not (settings.CREATOR_PREVIEW or settings.HOSTED_CREATOR_PREVIEW):
            raise CommandError(
                "Preview snapshot sync requires ORTIDA_CREATOR_PREVIEW=1 or ORTIDA_HOSTED_CREATOR_PREVIEW=1.",
            )
        if not path.is_file():
            raise CommandError(f"Snapshot file not found: {path}")

        counts = sync_preview_snapshot(path, prune=not options["no_prune"])
        self.stdout.write(self.style.SUCCESS(f"Synchronized preview database: {counts}"))
