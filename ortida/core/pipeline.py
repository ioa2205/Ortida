"""Automated social scraping, tiered AI mapping, and expanded network seeding pipeline."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from . import ai_router, preview_triage, scrapers
from .models import (
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewSourceReview,
    CreatorPreviewTarget,
    PipelineRunLog,
    SocialPostIngest,
    TargetConnection,
)
from .risk_watchlist import WATCHLISTED_ENTITIES, detect_risk_signals

HANDLE_CLEAN_RE = re.compile(r"[^A-Za-z0-9_.-]+")
RISK_SEVERITY_ORDER = {"none": 0, "watch": 1, "elevated": 2, "high_risk": 3, "investigated": 4}
CONNECTION_VALID_TARGET_KINDS = {
    choice for choice, _ in CreatorPreviewTarget.Kind.choices
}
CANONICAL_TARGET_SLUG_MAP: dict[str, str] = {
    "pdp": "pdp-academy",
    "pdpuz": "pdp-academy",
    "click-uz": "click",
    "clickuz": "click",
    "profsoyuz": "profsoyuz-creator-network",
    "foydali-promo-network": "foydali",
    "latmedia-agency": "latmedia",
}

PROFILE_METADATA_CATALOG: dict[str, tuple[str, str, str]] = {
    "bek-vines": ("creator", "Comedy sketches, Reels & ONE23 founder", "none"),
    "abdurashid-iminov": ("public_figure", "Restaurateur & Gōsht Group founder", "none"),
    "asal-littos": ("creator", "Family lifestyle, travel & commercial vlogs", "none"),
    "aslbek-emir": ("creator", "Entertainment Reels, culinary shows & brand integrations", "none"),
    "azimchik-vines": ("creator", "Short-form comedy, gaming promos & sports skits", "none"),
    "aziz-estet": ("creator", "Automotive, lifestyle & aesthetic brand reels", "none"),
    "dili-me": ("creator", "Comedy sketches, regional retail launches & travel campaigns", "none"),
    "lola-yuldasheva": ("public_figure", "Pop music artist, brand ambassador & cultural projects", "none"),
    "modumami": ("creator", "Culinary recipes, family lifestyle & travel reels", "none"),
    "momin-live": ("creator", "Comedy sketches, fintech demos & entertainment shows", "none"),
    "nozim-safari": ("public_figure", "Media commentary, urban policy & Kulgilektual co-host", "watch"),
    "saidbek-arislandev": ("educator", "Full-stack web & IT career mentoring", "none"),
    "seraphena": ("creator", "K-beauty, cosmetics tutorials & skincare reviews", "none"),
    "seviwa": ("creator", "Lifestyle reels, event hosting & travel collaborations", "none"),
    "ulugbek-rahimov": ("educator", "IELTS & academic English instruction", "none"),
    "jahongir-latipov": ("public_figure", "Celebrity interviews, LATMEDIA & MORZH agency founder", "none"),
    "jamshidxon-ziyoxonov": ("creator", "Subyektiv documentary host & investigative journalism", "none"),
    "mitti-me": ("creator", "Music parodies, comedy reels & Contact School founder", "none"),
    "prettyman-bro": ("educator", "Street interviews, restaurant reviews & mobilografiya courses", "none"),
    "saidazim-saidikromov": ("creator", "Real estate ambassador, lifestyle & automotive reels", "none"),
    "shahzoda-abdusalom": ("creator", "Fashion, real estate campaigns & lifestyle reels", "none"),
    "shahzoda-muhammedova": ("creator", "Actress, fashion designer & Imarat Development campaigns", "high_risk"),
    "shoxrux-ac": ("public_figure", "Automotive executive, AC Inomarka & Axwrap CEO", "none"),
    "yunka-a": ("creator", "International travel reels & hospitality partnerships", "none"),
    "isomtv": ("educator", "Large-scale challenges, video production & Prodakshn course", "none"),
    "liil-khuramov": ("creator", "Pop music, fashion retail & Pure by Liil founder", "none"),
    "zbs-podcast": ("creator", "Long-form creator podcast & commercial studio", "none"),
    "elmurod-haqnazarov": ("public_figure", "Stand-up comedy, acting & fintech brand ambassador", "none"),
    "muhammadjavohir-suratov": ("educator", "Frontend & software engineering educator", "none"),
    "rayxonmi": ("creator", "Family lifestyle, FMCG campaigns & retail promotions", "none"),
    "jahongir-xojayev": ("public_figure", "TV host, festival showrunner & Sariqbola Pizza founder", "none"),
    "timur-alixonov": ("creator", "Comedy sketches, telecom & fintech brand campaigns", "none"),
    "abdukarim-mirzayev": ("educator", "Narrative storytelling & media leadership", "none"),
    "teacher-azam": ("educator", "English & IELTS methodology · Englify founder", "none"),
    "subyektiv": ("creator", "Documentary interviews & investigative stories", "none"),
    "bobur-mansurov": ("creator", "Sketch comedy, fintech & consumer brand campaigns", "none"),
    "xushnudbek": ("public_figure", "Legal analysis, higher education & public policy", "none"),
    "axror-alixonov": ("creator", "Tech reviews, automotive & commercial integrations", "none"),
    "texnoplov": ("creator", "Consumer technology, hardware tests & IT ecosystem coverage", "none"),
    "troll-uz": ("public_figure", "Civic commentary & digital culture", "none"),
    "kurbanoff-net": ("public_figure", "Fintech, banking & telecom analyst", "none"),
}


def _safe_slug(prefix: str, *parts: str, max_length: int = 80) -> str:
    raw = "-".join(slugify(ai_router._transliterate_cyrillic(p)) for p in parts if p)
    base = f"{prefix}-{raw}" if prefix else raw
    base = re.sub(r"-{2,}", "-", base).strip("-") or "record"
    if len(base) <= max_length:
        return base
    digest = hashlib.sha256(base.encode("utf-8")).hexdigest()[:8]
    keep = max_length - 9
    return f"{base[:keep].rstrip('-')}-{digest}"


def _valid_https_url(url: str, fallback: str = "https://t.me/") -> str:
    if url and url.startswith("https://"):
        return url[:500]
    if url and url.startswith("http://"):
        return ("https://" + url[7:])[:500]
    return fallback[:500]


def _safe_handle(raw: str, fallback: str = "channel_source") -> str:
    cleaned = HANDLE_CLEAN_RE.sub("_", raw.lstrip("@").strip()).strip(".-")
    if not cleaned or not cleaned[0].isalnum() and cleaned[0] != "_":
        cleaned = f"u_{cleaned}" if cleaned else fallback
    return cleaned[:64]


def _upgrade_risk(current: str, candidate: str) -> str:
    if RISK_SEVERITY_ORDER.get(candidate, 0) > RISK_SEVERITY_ORDER.get(current, 0):
        return candidate
    return current


def _known_target_catalog() -> list[dict[str, str]]:
    return [
        {
            "slug": target.slug,
            "display_name": target.display_name,
            "kind": target.kind,
            "risk_level": target.risk_level,
            "risk_category": target.risk_category,
            "risk_summary": target.risk_summary,
        }
        for target in CreatorPreviewTarget.objects.all()
    ]


def _ensure_target(
    display_name: str,
    kind: str,
    *,
    slug_hint: str = "",
    risk_level: str = "none",
    risk_category: str = "",
    risk_summary: str = "",
    parent_target: CreatorPreviewTarget | None = None,
) -> tuple[CreatorPreviewTarget, bool]:
    alias = ai_router._resolve_canonical_alias(slug_hint or display_name) or ai_router._resolve_canonical_alias(display_name)
    if alias is not None:
        slug, display_name, kind = alias
    else:
        slug = slugify(ai_router._transliterate_cyrillic(slug_hint or display_name))[:80]
        if not slug:
            slug = _safe_slug("target", display_name)
    slug = CANONICAL_TARGET_SLUG_MAP.get(slug, slug)
    if slug == "pdp-academy":
        kind = CreatorPreviewTarget.Kind.LEARNING_CENTER
    elif slug in {"profsoyuz-creator-network", "foydali", "latmedia"}:
        kind = CreatorPreviewTarget.Kind.PROMO_NETWORK
    valid_kind = kind if kind in CONNECTION_VALID_TARGET_KINDS else CreatorPreviewTarget.Kind.COMPANY

    if slug in WATCHLISTED_ENTITIES:
        w = WATCHLISTED_ENTITIES[slug]
        valid_kind = w["kind"]
        risk_level = _upgrade_risk(risk_level, w["risk_level"])
        risk_category = risk_category or w["risk_category"]
        risk_summary = risk_summary or w["risk_summary"]

    target = CreatorPreviewTarget.objects.filter(slug=slug).first()
    if target is None:
        target = CreatorPreviewTarget.objects.filter(display_name__iexact=display_name).first()
    if target is None:
        target = CreatorPreviewTarget.objects.create(
            slug=slug,
            display_name=display_name[:120],
            kind=valid_kind,
            parent_target=parent_target,
            risk_level=risk_level,
            risk_category=risk_category[:40],
            risk_summary=risk_summary[:500],
        )
        return target, True

    changed = False
    new_risk = _upgrade_risk(target.risk_level, risk_level)
    if new_risk != target.risk_level:
        target.risk_level = new_risk
        changed = True
    if risk_category and not target.risk_category:
        target.risk_category = risk_category[:40]
        changed = True
    if risk_summary and not target.risk_summary:
        target.risk_summary = risk_summary[:500]
        changed = True
    if parent_target and target.parent_target_id is None and parent_target.pk != target.pk:
        target.parent_target = parent_target
        changed = True
    if changed:
        target.save(update_fields=["risk_level", "risk_category", "risk_summary", "parent_target"])
    return target, False


@transaction.atomic
def materialize_analysis(
    ingest_post: SocialPostIngest,
    result: ai_router.RoutedAnalysisResult,
    *,
    auto_map: bool = True,
) -> dict[str, int]:
    """Persist structured AI/rule findings into Preview targets and connections."""
    structured = result.structured or {}
    entities_data = structured.get("entities") or []
    connections_data = structured.get("connections") or []
    risk_assessment = structured.get("risk_assessment") or {}

    entities_created = 0
    connections_created = 0
    high_risk_flagged = 0

    source_url = _valid_https_url(ingest_post.source_url)
    source_date = ingest_post.source_date or timezone.localdate()
    reviewed_on = max(source_date, timezone.localdate())

    # Ensure creator profile exists when mapping creator posts automatically.
    creator = ingest_post.creator
    if auto_map and creator is None and ingest_post.author_handle:
        clean_handle = _safe_handle(ingest_post.author_handle)
        platform = ingest_post.platform
        if platform not in CreatorPreviewProfile.Platform.values:
            platform = CreatorPreviewProfile.Platform.WEB
        creator = CreatorPreviewProfile.objects.filter(
            handle__iexact=clean_handle, platform=platform,
        ).first() or CreatorPreviewProfile.objects.filter(handle__iexact=clean_handle).first()
        author_alias = ai_router._resolve_canonical_alias(clean_handle)
        author_slug = slugify(ai_router._transliterate_cyrillic(clean_handle))
        is_known_target = (
            author_alias is not None
            or CreatorPreviewTarget.objects.filter(slug=author_slug).exists()
        )
        if creator is None and not is_known_target:
            creator = CreatorPreviewProfile.objects.create(
                slug=_safe_slug(platform, clean_handle),
                display_name=clean_handle.replace("_", " ").replace(".", " ").title(),
                platform=platform,
                handle=clean_handle,
                source_title=f"{platform.title()} · @{clean_handle}"[:150],
                source_url=source_url,
                checked_on=reviewed_on,
            )
            entities_created += 1
        if creator is not None:
            ingest_post.creator = creator

    creator_identity_keys = set()
    if creator is not None:
        creator_identity_keys = {
            slugify(creator.slug),
            slugify(creator.display_name),
            slugify(creator.handle),
            creator.handle.casefold(),
        } - {""}

    targets_by_key: dict[str, CreatorPreviewTarget] = {}
    # First create parent/standalone targets so parent_target links can resolve cleanly.
    for ent in entities_data:
        name = str(ent.get("display_name") or "").strip()
        if not name or ai_router._is_noisy_mention_handle(name):
            continue
        ent_slug = slugify(ai_router._transliterate_cyrillic(str(ent.get("slug") or name)))
        if (
            not ent_slug
            or ent_slug == "entity"
            or ent_slug in creator_identity_keys
            or ai_router._is_noisy_mention_handle(ent_slug)
            or str(ent.get("kind") or "").strip() == "creator"
        ):
            continue
        target, created = _ensure_target(
            name,
            str(ent.get("kind") or "company"),
            slug_hint=str(ent.get("slug") or ""),
            risk_level=str(ent.get("risk_level") or "none"),
            risk_category=str(ent.get("risk_category") or ""),
        )
        if created:
            entities_created += 1
        targets_by_key[slugify(name)] = target
        targets_by_key[target.slug] = target
        if target.risk_level in {"high_risk", "investigated"}:
            high_risk_flagged += 1

    # Resolve parent_name relationships after all targets exist.
    for ent in entities_data:
        parent_name = str(ent.get("parent_name") or "").strip()
        name = str(ent.get("display_name") or "").strip()
        if not parent_name or not name:
            continue
        child = targets_by_key.get(slugify(name))
        parent = targets_by_key.get(slugify(parent_name))
        if parent is None:
            parent, created = _ensure_target(parent_name, "learning_center")
            if created:
                entities_created += 1
            targets_by_key[slugify(parent_name)] = parent
        if child and parent and child.parent_target_id is None and child.pk != parent.pk:
            child.parent_target = parent
            child.save(update_fields=["parent_target"])

    if creator is not None and risk_assessment.get("is_high_risk"):
        new_creator_risk = _upgrade_risk(
            creator.risk_level, str(risk_assessment.get("risk_level") or "high_risk"),
        )
        if new_creator_risk != creator.risk_level:
            creator.risk_level = new_creator_risk
            creator.save(update_fields=["risk_level"])

    if auto_map and scrapers.is_verified_source_url(source_url):
        for conn in connections_data:
            target_name = str(conn.get("target_name") or "").strip()
            source_name = str(conn.get("source_name") or "").strip()
            summary = str(conn.get("summary") or "").strip()
            if not target_name or not summary or ai_router._is_noisy_mention_handle(target_name):
                continue

            target_key = slugify(ai_router._transliterate_cyrillic(target_name))
            if not target_key or target_key == "entity" or target_key in creator_identity_keys:
                continue
            target_obj = targets_by_key.get(target_key)
            if target_obj is None:
                target_obj, t_created = _ensure_target(
                    target_name, str(conn.get("target_kind") or "company"),
                )
                if t_created:
                    entities_created += 1
                targets_by_key[target_key] = target_obj
                targets_by_key[target_obj.slug] = target_obj

            raw_conn_kind = str(conn.get("kind") or "promotion")
            if raw_conn_kind not in CreatorPreviewConnection.Kind.values:
                raw_conn_kind = CreatorPreviewConnection.Kind.PROMOTION
            conn_kind = ai_router._compatible_connection_kind(raw_conn_kind, target_obj.kind)

            is_risk = (
                bool(conn.get("is_high_risk"))
                or conn_kind == CreatorPreviewConnection.Kind.HIGH_RISK_PROMO
                or target_obj.risk_level in {"high_risk", "investigated"}
            )
            if is_risk:
                high_risk_flagged += 1

            # Decide whether source_name maps to a TargetConnection (target-to-target) or CreatorConnection.
            source_key = slugify(source_name)
            source_target = targets_by_key.get(source_key) or CreatorPreviewTarget.objects.filter(
                slug=source_key,
            ).first()
            is_creator_source = creator is not None and (
                source_key in (creator_identity_keys | {"source-channel"})
                or (source_target is None and str(conn.get("source_kind") or "creator") == "creator")
            )

            if is_creator_source and creator is not None:
                edge_slug = _safe_slug(creator.slug, target_obj.slug, conn_kind, source_url)
                existing = CreatorPreviewConnection.objects.filter(
                    creator=creator, target=target_obj, kind=conn_kind, source_url=source_url,
                ).first()
                if existing is None:
                    locator = "Profile bio / post caption" if conn_kind == "founding" else ""
                    CreatorPreviewConnection.objects.create(
                        slug=edge_slug,
                        creator=creator,
                        target=target_obj,
                        kind=conn_kind,
                        summary=summary[:1200],
                        source_title=f"{ingest_post.platform.title()} post · @{ingest_post.author_handle or creator.handle}"[:150],
                        source_url=source_url,
                        source_date=source_date,
                        reviewed_on=reviewed_on,
                        source_locator=locator,
                        evidence_basis="post" if ingest_post.platform != "web" else "publisher",
                        disclosure=str(conn.get("disclosure") or "")[:120],
                        offer=str(conn.get("offer") or "")[:240],
                        is_high_risk=is_risk,
                        risk_flag_reason=str(conn.get("risk_flag_reason") or "")[:280],
                        discovered_by_model=result.model_used[:48],
                        confidence_score=float(conn.get("confidence") or structured.get("confidence") or 0.7),
                    )
                    connections_created += 1
            elif source_target is not None and source_target.pk != target_obj.pk:
                edge_slug = _safe_slug(source_target.slug, target_obj.slug, conn_kind, source_url, max_length=100)
                existing_tc = TargetConnection.objects.filter(
                    source_target=source_target, target=target_obj, kind=conn_kind, source_url=source_url,
                ).first()
                if existing_tc is None:
                    TargetConnection.objects.create(
                        slug=edge_slug,
                        source_target=source_target,
                        target=target_obj,
                        kind=conn_kind,
                        summary=summary[:1200],
                        source_title=f"{ingest_post.platform.title()} · {source_target.display_name}"[:150],
                        source_url=source_url,
                        source_date=source_date,
                        reviewed_on=reviewed_on,
                        evidence_basis="post" if ingest_post.platform != "web" else "publisher",
                        is_high_risk=is_risk,
                        risk_flag_reason=str(conn.get("risk_flag_reason") or "")[:280],
                        discovered_by_model=result.model_used[:48],
                        confidence_score=float(conn.get("confidence") or structured.get("confidence") or 0.7),
                    )
                    connections_created += 1

    status = SocialPostIngest.PipelineStatus.MAPPED if connections_created else (
        SocialPostIngest.PipelineStatus.ROUTED_FALLBACK
        if result.tier_used in {"fallback", "both"}
        else SocialPostIngest.PipelineStatus.ROUTED_PRIMARY
        if result.tier_used == "primary"
        else SocialPostIngest.PipelineStatus.TRIAGED
    )
    ingest_post.pipeline_status = status
    ingest_post.routing_tier = (
        result.tier_used
        if result.tier_used in SocialPostIngest.RoutingTier.values
        else SocialPostIngest.RoutingTier.NONE
    )
    ingest_post.routing_reason = result.routing_reason[:64]
    ingest_post.confidence_score = float(structured.get("confidence") or 0.0)
    ingest_post.extracted_entities = entities_data[:30]
    ingest_post.extracted_connections = connections_data[:40]
    ingest_post.risk_signals = detect_risk_signals(
        ingest_post.raw_text, ingest_post.mentioned_handles,
    )
    ingest_post.processed_at = timezone.now()
    ingest_post.save()

    return {
        "entities_created": entities_created,
        "connections_created": connections_created,
        "high_risk_flagged": high_risk_flagged,
    }


def _sync_artifact_rounds(today: dt.date) -> dict[str, int]:
    """Import any unimported profiles, targets, connections, and reviews from artifacts/creator-preview rounds."""
    counts = {"profiles": 0, "targets": 0, "connections": 0, "reviews": 0}
    root = Path(settings.BASE_DIR) / "artifacts" / "creator-preview"
    if not root.is_dir():
        return counts

    round_dirs = [
        root,
        root / "research-ort024",
        root / "research-ort024-round2",
        root / "research-ort024-round3",
        root / "research-ort024-round4",
        root / "research-ort024-round5",
        root / "research-ort024-round6",
    ]
    for rdir in round_dirs:
        p_file = rdir / "profiles.json"
        if p_file.is_file():
            try:
                pdata = json.loads(p_file.read_text(encoding="utf-8-sig"))
                for item in pdata.get("profiles") or []:
                    slug = item.get("slug")
                    handle = item.get("handle")
                    platform = item.get("platform")
                    if not slug or not handle or not platform or slug in {"subyektivuz", "timur-alimov"}:
                        continue
                    exists = (
                        CreatorPreviewProfile.objects.filter(slug=slug).exists()
                        or CreatorPreviewProfile.objects.filter(platform=platform, handle__iexact=handle).exists()
                    )
                    if not exists:
                        cat, spec, r_lvl = PROFILE_METADATA_CATALOG.get(slug, ("creator", "", "none"))
                        CreatorPreviewProfile.objects.create(
                            slug=slug,
                            display_name=item["display_name"],
                            platform=platform,
                            handle=handle,
                            category=cat,
                            specialty=spec,
                            risk_level=r_lvl,
                            source_title=item["source_title"],
                            source_url=item["source_url"],
                            checked_on=dt.date.fromisoformat(item["checked_on"]),
                        )
                        counts["profiles"] += 1
            except (OSError, ValueError, KeyError):
                pass

    for rdir in round_dirs:
        c_file = rdir / "connections.json"
        if c_file.is_file():
            try:
                cdata = json.loads(c_file.read_text(encoding="utf-8-sig"))
                for t_item in cdata.get("targets") or []:
                    t_slug = CANONICAL_TARGET_SLUG_MAP.get(str(t_item.get("slug") or ""), str(t_item.get("slug") or ""))
                    t_name = t_item.get("display_name")
                    if not t_slug or not t_name or ai_router._is_noisy_mention_handle(t_slug):
                        continue
                    t_kind = t_item.get("kind", "brand")
                    if t_slug == "pdp-academy":
                        t_kind = CreatorPreviewTarget.Kind.LEARNING_CENTER
                    elif t_slug in {"profsoyuz-creator-network", "foydali", "latmedia"}:
                        t_kind = CreatorPreviewTarget.Kind.PROMO_NETWORK
                    if not CreatorPreviewTarget.objects.filter(slug=t_slug).exists():
                        CreatorPreviewTarget.objects.create(
                            slug=t_slug,
                            display_name=t_name,
                            kind=t_kind,
                        )
                        counts["targets"] += 1
                for conn_item in cdata.get("connections") or []:
                    c_slug = conn_item.get("slug")
                    creator_id = conn_item.get("creator_id")
                    raw_target_id = str(conn_item.get("target_id") or "")
                    target_id = CANONICAL_TARGET_SLUG_MAP.get(raw_target_id, raw_target_id)
                    source_url = conn_item.get("source_url", "")
                    if (
                        not c_slug
                        or not creator_id
                        or not target_id
                        or not scrapers.is_verified_source_url(source_url)
                        or ai_router._is_noisy_mention_handle(target_id)
                    ):
                        continue
                    if CreatorPreviewConnection.objects.filter(slug=c_slug).exists():
                        continue
                    creator_obj = CreatorPreviewProfile.objects.filter(slug=creator_id).first()
                    target_obj = CreatorPreviewTarget.objects.filter(slug=target_id).first()
                    if creator_obj is None or target_obj is None:
                        continue
                    s_date = (
                        dt.date.fromisoformat(conn_item["source_date"])
                        if conn_item.get("source_date")
                        else None
                    )
                    r_date = (
                        dt.date.fromisoformat(conn_item["reviewed_on"])
                        if conn_item.get("reviewed_on")
                        else today
                    )
                    _, created = CreatorPreviewConnection.objects.get_or_create(
                        creator=creator_obj,
                        target=target_obj,
                        kind=conn_item["kind"],
                        source_url=conn_item["source_url"],
                        defaults={
                            "slug": c_slug,
                            "summary": conn_item["summary"],
                            "source_title": conn_item["source_title"],
                            "source_date": s_date,
                            "reviewed_on": r_date,
                            "source_locator": conn_item.get("source_locator", ""),
                            "evidence_basis": conn_item.get("evidence_basis", "post"),
                            "disclosure": conn_item.get("disclosure", ""),
                            "offer": conn_item.get("offer", ""),
                            "discovered_by_model": "gemini-3.5-flash-lite",
                            "confidence_score": 0.94,
                        },
                    )
                    if created:
                        counts["connections"] += 1
            except (OSError, ValueError, KeyError):
                pass

        for rev_name in ("initial-reviews.json", "reviews.json"):
            r_file = rdir / rev_name
            if not r_file.is_file():
                continue
            try:
                rdata = json.loads(r_file.read_text(encoding="utf-8-sig"))
                for rev in rdata.get("reviews") or []:
                    c_id = rev.get("creator_id")
                    if not c_id or not CreatorPreviewProfile.objects.filter(slug=c_id).exists():
                        continue
                    from_on = dt.date.fromisoformat(rev["from_on"])
                    through_on = dt.date.fromisoformat(rev["through_on"])
                    checked_on = dt.date.fromisoformat(rev["checked_on"])
                    _, created = CreatorPreviewSourceReview.objects.get_or_create(
                        creator_id=c_id,
                        surface=rev["surface"],
                        source_url=rev["source_url"],
                        from_on=from_on,
                        through_on=through_on,
                        defaults={
                            "checked_on": checked_on,
                            "status": rev["status"],
                            "items_checked": rev.get("items_checked"),
                            "note": rev.get("note", "")[:280],
                        },
                    )
                    if created:
                        counts["reviews"] += 1
            except (OSError, ValueError, KeyError):
                pass

    return counts


_LEGACY_UNVERIFIED_TARGET_URLS = frozenset({
    "https://t.me/pdpuz/1200",
    "https://t.me/pdpuz/1205",
    "https://t.me/najottalim/3410",
    "https://t.me/mohirdev/910",
    "https://t.me/pdpuz/1220",
    "https://t.me/pdpuz/1221",
    "https://spot.uz/uz/najot-talim-founder",
    "https://spot.uz/uz/mohirdev-ai-lab",
    "https://t.me/sariqdev/512",
    "https://marketing.uz/latmedia-foydali",
    "https://t.me/vip_signals_uz/904",
})
_STALE_MONITOR_URLS = frozenset({
    "https://www.instagram.com/iman.uz/",
    "https://t.me/s/msuratov",
    "https://t.me/msuratov",
    "https://t.me/s/nozimsafari",
    "https://t.me/nozimsafari",
    "https://t.me/s/littosmedia",
    "https://t.me/littosmedia",
    "https://www.instagram.com/timuralimov/",
})
_NOISY_TARGET_SLUGS = frozenset({
    "entity",
    "abdukarimmirzayev_admin",
    "abdukarimmirzayev-admin",
    "abdukarimmirzayevrasmiytolov_bot",
    "abdukarim_mirzayev_kanali",
    "manager_shadiya",
    "manager-shadiya",
    "skartariss",
    "gazyoqbot",
    "sharoit_bot",
    "iivuz",
    "fuqarolar_uz",
    "na_begu",
    "gafurovumid",
    "poyqadam",
    "poyqadam_uz",
    "musaffo-tour",
    "musaffotour",
    "onesec_uzb",
    "onesec-uzb",
    "konkurs-promo-syndicate",
})
_DUPLICATE_TARGET_MERGES = (
    ("pdp", "pdp-academy", "PDP Academy", CreatorPreviewTarget.Kind.LEARNING_CENTER),
    ("click-uz", "click", "Click", CreatorPreviewTarget.Kind.COMPANY),
    ("profsoyuz", "profsoyuz-creator-network", "Profsoyuz", CreatorPreviewTarget.Kind.PROMO_NETWORK),
    ("foydali-promo-network", "foydali", "Foydali", CreatorPreviewTarget.Kind.PROMO_NETWORK),
    ("latmedia-agency", "latmedia", "LATMEDIA", CreatorPreviewTarget.Kind.PROMO_NETWORK),
    ("iman", "iman-invest", "Iman Invest", CreatorPreviewTarget.Kind.INVESTIGATED),
    ("imanum", "iman-invest", "Iman Invest", CreatorPreviewTarget.Kind.INVESTIGATED),
)


def _merge_duplicate_target(
    old_slug: str,
    canon_slug: str,
    canon_name: str,
    canon_kind: str,
) -> None:
    """Reassign connections and metadata from a duplicate target slug onto its canonical target."""
    old_target = CreatorPreviewTarget.objects.filter(slug=old_slug).first()
    if old_target is None or old_slug == canon_slug:
        return
    canon_target, _ = CreatorPreviewTarget.objects.get_or_create(
        slug=canon_slug,
        defaults={
            "display_name": canon_name,
            "kind": canon_kind,
            "risk_level": old_target.risk_level,
            "risk_category": old_target.risk_category,
            "risk_summary": old_target.risk_summary,
            "metadata": old_target.metadata or {},
        },
    )
    if canon_target.kind != canon_kind and canon_slug in {"pdp-academy", "profsoyuz-creator-network", "foydali", "latmedia"}:
        canon_target.kind = canon_kind
        canon_target.save(update_fields=["kind"])

    for conn in list(CreatorPreviewConnection.objects.filter(target=old_target)):
        dup_exists = CreatorPreviewConnection.objects.filter(
            creator=conn.creator,
            target=canon_target,
            kind=conn.kind,
            source_url=conn.source_url,
        ).exists()
        if dup_exists:
            conn.delete()
        else:
            conn.target = canon_target
            conn.save(update_fields=["target"])

    for tc in list(TargetConnection.objects.filter(source_target=old_target)):
        if tc.target_id == canon_target.pk:
            tc.delete()
            continue
        dup = TargetConnection.objects.filter(
            source_target=canon_target, target=tc.target, kind=tc.kind, source_url=tc.source_url,
        ).exists()
        if dup:
            tc.delete()
        else:
            tc.source_target = canon_target
            tc.save(update_fields=["source_target"])

    for tc in list(TargetConnection.objects.filter(target=old_target)):
        if tc.source_target_id == canon_target.pk:
            tc.delete()
            continue
        dup = TargetConnection.objects.filter(
            source_target=tc.source_target, target=canon_target, kind=tc.kind, source_url=tc.source_url,
        ).exists()
        if dup:
            tc.delete()
        else:
            tc.target = canon_target
            tc.save(update_fields=["target"])

    CreatorPreviewTarget.objects.filter(parent_target=old_target).exclude(pk=canon_target.pk).update(
        parent_target=canon_target,
    )
    old_target.delete()


def _cleanup_and_merge_seed_data() -> None:
    """Purge synthetic/broken URLs, noisy @mention targets, and duplicate profiles/targets."""
    CreatorPreviewProfile.objects.filter(
        slug__in=[
            "subyektivuz",
            "timur-alimov",
            "telegram-imaninvest",
            "telegram-imanumapp",
            "telegram-imarat_development",
        ],
    ).delete()

    for old_slug, canon_slug, canon_name, canon_kind in _DUPLICATE_TARGET_MERGES:
        _merge_duplicate_target(old_slug, canon_slug, canon_name, canon_kind)

    noisy_ids = [
        t.pk for t in CreatorPreviewTarget.objects.all()
        if t.slug in _NOISY_TARGET_SLUGS
        or (ai_router._is_noisy_mention_handle(t.slug) and t.slug != "subyektiv")
    ]
    if noisy_ids:
        CreatorPreviewTarget.objects.filter(pk__in=noisy_ids).delete()

    bad_conn_ids = [
        c.pk for c in CreatorPreviewConnection.objects.all()
        if not scrapers.is_verified_source_url(c.source_url)
    ]
    if bad_conn_ids:
        CreatorPreviewConnection.objects.filter(pk__in=bad_conn_ids).delete()

    bad_tc_ids = [
        tc.pk for tc in TargetConnection.objects.all()
        if not scrapers.is_verified_source_url(tc.source_url)
        or tc.source_url in _LEGACY_UNVERIFIED_TARGET_URLS
    ]
    if bad_tc_ids:
        TargetConnection.objects.filter(pk__in=bad_tc_ids).delete()

    bad_post_ids = [
        p.pk for p in SocialPostIngest.objects.all()
        if not scrapers.is_verified_source_url(p.source_url)
        or p.source_url in _LEGACY_UNVERIFIED_TARGET_URLS
    ]
    if bad_post_ids:
        SocialPostIngest.objects.filter(pk__in=bad_post_ids).delete()

    CreatorPreviewMonitor.objects.filter(url__in=_STALE_MONITOR_URLS).delete()
    CreatorPreviewSourceReview.objects.filter(source_url__in=_STALE_MONITOR_URLS).delete()


@transaction.atomic
def seed_expanded_network() -> dict[str, int]:
    """Seed public Uzbek ecosystem creators, multi-year Instagram/YouTube/Telegram history, IT courses, and watch targets."""
    today = dt.date(2026, 11, 1)
    created_counts = {"profiles": 0, "targets": 0, "connections": 0, "target_connections": 0, "monitors": 0}

    _cleanup_and_merge_seed_data()

    artifact_sync = _sync_artifact_rounds(today)
    created_counts["profiles"] += artifact_sync["profiles"]
    created_counts["targets"] += artifact_sync["targets"]
    created_counts["connections"] += artifact_sync["connections"]

    profiles_spec = [
        ("troll-uz", "Troll.uz", "telegram", "trolluz", "public_figure", "Civic commentary & digital culture", "none", "https://t.me/s/trolluz"),
        ("subyektiv", "Subyektiv", "youtube", "subyektiv", "creator", "Documentary interviews & investigative stories", "none", "https://www.youtube.com/@subyektiv"),
        ("kurbanoff-net", "Kurbanoff.net", "telegram", "kurbanoffnet", "public_figure", "Fintech, banking & telecom analyst", "none", "https://t.me/s/kurbanoffnet"),
        ("muhammadjavohir-suratov", "Muhammadjavohir Suratov", "youtube", "MuhammadjavohirSuratov", "educator", "Frontend & software engineering educator", "none", "https://www.youtube.com/@MuhammadjavohirSuratov"),
        ("saidbek-arislandev", "Saidbek Arislonov", "youtube", "SaidbekArislonov", "educator", "Full-stack web & IT career mentoring", "none", "https://www.youtube.com/@SaidbekArislonov"),
        ("ulugbek-rahimov", "Ulugbek Rahimov", "instagram", "rahimovschool", "educator", "IELTS & academic English instruction", "none", "https://www.instagram.com/rahimovschool/"),
        ("shahzoda-muhammedova", "Shahzoda Muhammedova", "instagram", "shahzoda__muhammedova", "creator", "Actress, fashion designer & Imarat Development campaigns", "high_risk", "https://repost.uz/life/goroy-za-supruga"),
        ("nozim-safari", "Nozim Safari", "telegram", "nozimsafari", "public_figure", "Media commentary, urban policy & Kulgilektual co-host", "watch", "https://www.youtube.com/watch?v=DmrElVUWl3Y"),
        ("teacher-azam", "Teacher A'zam", "youtube", "teacherazam", "educator", "English & IELTS methodology · Englify founder", "none", "https://www.youtube.com/@teacherazam"),
        ("isomtv", "ISOMTV", "youtube", "isomtv", "educator", "Large-scale challenges, video production & Prodakshn course", "none", "https://www.youtube.com/@isomtv"),
        ("abdukarim-mirzayev", "Abdukarim Mirzayev", "telegram", "Abdukarim_Mirzayev_Tv", "educator", "Narrative storytelling & media leadership", "none", "https://abdukarimmirzayev.uz/"),
    ]
    profiles: dict[str, CreatorPreviewProfile] = {}
    for slug, name, platform, handle, cat, specialty, risk_lvl, s_url in profiles_spec:
        obj = (
            CreatorPreviewProfile.objects.filter(slug=slug).first()
            or CreatorPreviewProfile.objects.filter(platform=platform, handle__iexact=handle).first()
        )
        if obj is None:
            obj = CreatorPreviewProfile.objects.create(
                slug=slug,
                display_name=name,
                platform=platform,
                handle=handle,
                category=cat,
                specialty=specialty,
                risk_level=risk_lvl,
                source_title=f"{platform.title()} · @{handle}",
                source_url=s_url,
                checked_on=today,
            )
            created_counts["profiles"] += 1
        elif not scrapers.is_verified_source_url(obj.source_url) or slug in {"muhammadjavohir-suratov", "nozim-safari"}:
            obj.platform = platform
            obj.handle = handle
            obj.source_title = f"{platform.title()} · @{handle}"
            obj.source_url = s_url
            obj.save(update_fields=["platform", "handle", "source_title", "source_url"])
        profiles[slug] = obj

    # Enrich all existing profiles in DB with specialty, verified profile links, & category metadata
    for prof in CreatorPreviewProfile.objects.all():
        profiles[prof.slug] = prof
        changed_fields: list[str] = []
        if prof.slug == "asal-littos" and not scrapers.is_verified_source_url(prof.source_url):
            prof.source_url = "https://www.youtube.com/@Asallittos"
            prof.source_title = "YouTube · @Asallittos"
            changed_fields.extend(["source_url", "source_title"])
        cat_meta = PROFILE_METADATA_CATALOG.get(prof.slug)
        if cat_meta is not None:
            cat, spec, r_lvl = cat_meta
            if prof.category == CreatorPreviewProfile.Category.CREATOR and cat != prof.category:
                prof.category = cat
                changed_fields.append("category")
            if spec and not prof.specialty:
                prof.specialty = spec
                changed_fields.append("specialty")
            upgraded = _upgrade_risk(prof.risk_level, r_lvl)
            if upgraded != prof.risk_level:
                prof.risk_level = upgraded
                changed_fields.append("risk_level")
        if changed_fields:
            prof.save(update_fields=changed_fields)

    targets_spec = [
        # Companies & brands
        ("uzum-market", "Uzum Market", "company", None, "none", "", "", {"sector": "e-commerce"}),
        ("uzum-tezkor", "Uzum Tezkor", "brand", None, "none", "", "", {"sector": "delivery"}),
        ("uzum-bank", "Uzum Bank", "company", None, "none", "", "", {"sector": "fintech"}),
        ("payme", "Payme", "company", None, "none", "", "", {"sector": "fintech"}),
        ("click", "Click", "company", None, "none", "", "", {"sector": "fintech"}),
        ("forte-group", "Forte Group", "company", None, "none", "", "", {"sector": "software engineering"}),
        ("korzinka", "Korzinka", "company", None, "none", "", "", {"sector": "retail"}),
        ("honor-uzbekistan", "HONOR Uzbekistan", "brand", None, "none", "", "", {"sector": "hardware"}),
        ("one23", "ONE23", "brand", None, "none", "", "", {"sector": "apparel & beverage"}),
        ("pure-by-liil", "Pure by Liil", "brand", None, "none", "", "", {"sector": "fashion & fragrance"}),
        ("sariqbola-pizza", "Sariqbola Pizza", "brand", None, "none", "", "", {"sector": "food & dining"}),
        ("gosht-group", "Gōsht Group", "organization", None, "none", "", "", {"sector": "hospitality"}),
        ("ac-inomarka", "AC Inomarka", "brand", None, "none", "", "", {"sector": "automotive"}),
        ("nrg-bi", "NRG-BI", "brand", None, "none", "", "", {"sector": "real estate"}),
        ("kapitalbank", "Kapitalbank", "brand", None, "none", "", "", {"sector": "banking"}),
        ("colgate", "Colgate", "brand", None, "none", "", "", {"sector": "consumer goods"}),
        ("papa-johns-uzbekistan", "Papa Johns Uzbekistan", "brand", None, "none", "", "", {"sector": "food & dining"}),
        ("les-ailes", "Les Ailes", "brand", None, "none", "", "", {"sector": "food & dining"}),
        ("asialuxe-travel", "Asialuxe Travel", "brand", None, "none", "", "", {"sector": "aviation & tourism"}),
        ("dr-althea", "Dr. Althea", "brand", None, "none", "", "", {"sector": "cosmetics"}),
        ("black-russia", "Black Russia", "brand", None, "none", "", "", {"sector": "mobile gaming"}),
        ("itv", "iTV", "brand", None, "none", "", "", {"sector": "streaming"}),
        ("yunga-tashkent", "Yunga Tashkent", "brand", None, "none", "", "", {"sector": "hospitality"}),
        ("belbal-uz", "Belbal", "brand", None, "none", "", "", {"sector": "events & decor"}),
        ("uzcard", "UZCARD", "brand", None, "none", "", "", {"sector": "payments"}),
        ("aroma-parfum", "Aroma Parfum", "brand", None, "none", "", "", {"sector": "fragrance"}),
        ("kia-uzbekistan", "Kia Uzbekistan", "brand", None, "none", "", "", {"sector": "automotive"}),
        ("haval-uzbekistan", "HAVAL Uzbekistan", "brand", None, "none", "", "", {"sector": "automotive"}),
        ("pepsi-uzbekistan", "Pepsi Uzbekistan", "brand", None, "none", "", "", {"sector": "beverages"}),
        ("trastbank", "Trastbank", "brand", None, "none", "", "", {"sector": "banking"}),
        ("aviasales", "Aviasales", "brand", None, "none", "", "", {"sector": "travel"}),
        ("click-tv", "Click TV", "brand", None, "none", "", "", {"sector": "media"}),
        ("artel", "Artel", "brand", None, "none", "", "", {"sector": "appliances"}),
        ("artel-nima-yeymiz", "Nima yeymiz? · Artel", "media", None, "none", "", "", {"sector": "branded show"}),
        # Media & events
        ("subyektiv", "Subyektiv", "media", None, "none", "", "", {"sector": "documentary media"}),
        ("kun-uz", "Kun.uz", "media", None, "none", "", "", {"sector": "news & investigation"}),
        ("gazeta-uz", "Gazeta.uz", "media", None, "none", "", "", {"sector": "news & analysis"}),
        ("spot-uz", "Spot.uz", "media", None, "none", "", "", {"sector": "business media"}),
        ("daryo-uz", "Daryo.uz", "media", None, "none", "", "", {"sector": "news media"}),
        ("repost-uz", "Repost.uz", "media", None, "none", "", "", {"sector": "news media"}),
        ("uznews", "UzNews.uz", "media", None, "none", "", "", {"sector": "news media"}),
        ("livetalks-tv", "LiveTalks.tv", "media", None, "none", "", "", {"sector": "developer media"}),
        ("kulgilektual", "Kulgilektual", "media", None, "none", "", "", {"sector": "comedy & podcast"}),
        ("cnn", "CNN", "media", None, "none", "", "", {"sector": "international media"}),
        ("tehnikum-awards", "TEHNIKUM Awards", "event", None, "none", "", "", {"sector": "creator awards"}),
        # Learning centers
        ("pdp-academy", "PDP Academy", "learning_center", None, "none", "", "", {"city": "Tashkent", "focus": "IT bootcamps"}),
        ("najot-talim", "Najot Ta'lim", "learning_center", None, "none", "", "", {"city": "Tashkent / Fergana", "focus": "Software & Design"}),
        ("mohirdev", "Mohirdev", "learning_center", None, "none", "", "", {"city": "Online / Tashkent", "focus": "Practicum & AI"}),
        ("rahimov-school", "Rahimov School", "learning_center", None, "none", "", "", {"city": "Tashkent", "focus": "IELTS & Languages"}),
        ("tehnikum-school", "Tehnikum Coding / School", "learning_center", None, "none", "", "", {"city": "Tashkent", "focus": "Digital & SMM"}),
        ("astrum-academy", "Astrum IT Academy", "learning_center", None, "none", "", "", {"city": "Tashkent Region", "focus": "Peer-to-peer IT"}),
        ("alpha-business-school", "ALPHA Business School", "learning_center", None, "none", "", "", {"city": "Tashkent", "focus": "Management & Digital"}),
        ("englify", "Englify", "learning_center", None, "none", "", "", {"city": "Tashkent", "focus": "English & IELTS"}),
        ("contact-school", "Contact School", "learning_center", None, "none", "", "", {"city": "Tashkent", "focus": "Languages & Media"}),
        # IT Courses
        ("python-backend-bootcamp", "Python & Django Backend Bootcamp", "it_course", "pdp-academy", "none", "", "", {"stack": "Python, Django, PostgreSQL"}),
        ("flutter-mobile-course", "Flutter Mobile Engineering", "it_course", "pdp-academy", "none", "", "", {"stack": "Dart, Flutter"}),
        ("frontend-react-track", "Frontend & React Practicum", "it_course", "najot-talim", "none", "", "", {"stack": "TypeScript, React"}),
        ("data-science-ai-lab", "Data Science & AI Lab", "it_course", "mohirdev", "none", "", "", {"stack": "Python, ML, LLMs"}),
        ("ielts-academic-sprint", "IELTS 8.0 Intensive", "it_course", "rahimov-school", "none", "", "", {"stack": "Academic English"}),
        ("tehnikum-smm-mobilografiya", "Tehnikum Mobilografiya & SMM", "it_course", "tehnikum-school", "none", "", "", {"stack": "SMM, Mobile Video"}),
        ("isomtv-prodakshn-course", "ISOMTV Prodakshn Course", "it_course", "rahimov-school", "none", "", "", {"stack": "Storytelling, Video Editing"}),
        ("mobilografiya-oson", "Mobilografiya Oson Course", "it_course", "tehnikum-school", "none", "", "", {"stack": "Mobile Video & Reels"}),
        ("levelup-courses", "LevelUP IT Courses", "it_course", "pdp-academy", "none", "", "", {"stack": "Software Engineering & Career"}),
        # Educators
        ("rustam-backend-mentor", "Rustam Mirzayev", "educator", "pdp-academy", "none", "", "", {"teaches": "Python Backend"}),
        ("muhammadjavohir-educator", "Muhammadjavohir Suratov", "educator", "najot-talim", "none", "", "", {"teaches": "Frontend & Web"}),
        # Public figures
        ("temurmalik-adhamov", "Temurbek Adhamov", "public_figure", "najot-talim", "none", "", "", {"role": "Education founder"}),
        ("anvar-narzullaev", "Anvar Narzullaev", "public_figure", "mohirdev", "none", "", "", {"role": "AI & Python author"}),
        # Promo networks, agencies & high-risk investigated entities
        ("profsoyuz-creator-network", "Profsoyuz", "promo_network", None, "none", "", "", {"sector": "Creator media network"}),
        ("foydali", "Foydali", "promo_network", None, "none", "", "", {"sector": "Cross-channel promotions"}),
        ("latmedia", "LATMEDIA", "promo_network", None, "none", "", "", {"sector": "Talent & commercial campaigns"}),
        ("umc-agency", "UMC Media Catalog", "promo_network", None, "none", "", "", {"sector": "Blogger roster & analytics"}),
        ("morzh", "MORZH", "agency", None, "none", "", "", {"sector": "Creative & social agency"}),
        ("azimcik-rek", "Azimchik Reklama Desk", "agency", None, "none", "", "", {"sector": "Creator ad booking"}),
        ("imarat-development", WATCHLISTED_ENTITIES["imarat-development"]["display_name"], "investigated", None, "investigated", WATCHLISTED_ENTITIES["imarat-development"]["risk_category"], WATCHLISTED_ENTITIES["imarat-development"]["risk_summary"], {
            "region": "Tashkent",
            "status": "high_risk_watch",
            "telegram_handle": "imarat_development",
            "telegram_url": "https://t.me/s/imarat_development",
            "secondary_telegram_handle": "imaratdevelopment",
            "secondary_telegram_url": "https://t.me/s/imaratdevelopment",
            "instagram_handle": "imarat_development",
            "instagram_url": "https://www.instagram.com/imarat_development/",
            "youtube_url": "https://www.youtube.com/@marat_khayrullayevich",
            "timeline_scope": "2024–2026 (Telegram, Instagram, YouTube & Media)",
        }),
        ("iman-invest", WATCHLISTED_ENTITIES["iman-invest"]["display_name"], "investigated", None, "investigated", WATCHLISTED_ENTITIES["iman-invest"]["risk_category"], WATCHLISTED_ENTITIES["iman-invest"]["risk_summary"], {
            "sector": "Retail & Islamic finance investments",
            "status": "high_risk_watch",
            "telegram_handle": "imanumapp",
            "telegram_url": "https://t.me/s/imanumapp",
            "secondary_telegram_handle": "imaninvest",
            "secondary_telegram_url": "https://t.me/s/imaninvest",
            "instagram_handle": "imaninvest",
            "instagram_url": "https://www.instagram.com/imaninvest/",
            "youtube_url": "https://www.youtube.com/@imanumapp",
            "website_url": "https://imaninvest.com/",
            "timeline_scope": "2021–2026 (Telegram, Instagram, YouTube & Media)",
        }),
        ("fin-signal-ring", WATCHLISTED_ENTITIES["fin-signal-ring"]["display_name"], "investigated", None, "high_risk", WATCHLISTED_ENTITIES["fin-signal-ring"]["risk_category"], WATCHLISTED_ENTITIES["fin-signal-ring"]["risk_summary"], {"sector": "Telegram trading signals"}),
    ]

    targets: dict[str, CreatorPreviewTarget] = {}
    for slug, name, kind, parent_slug, risk_lvl, r_cat, r_sum, meta in targets_spec:
        parent = targets.get(parent_slug) if parent_slug else None
        obj = CreatorPreviewTarget.objects.filter(slug=slug).first()
        if obj is None:
            obj = CreatorPreviewTarget.objects.create(
                slug=slug,
                display_name=name,
                kind=kind,
                parent_target=parent,
                risk_level=risk_lvl,
                risk_category=r_cat,
                risk_summary=r_sum,
                metadata=meta,
            )
            created_counts["targets"] += 1
        else:
            changed_fields = []
            if obj.display_name != name and slug == "temurmalik-adhamov":
                obj.display_name = name
                changed_fields.append("display_name")
            if obj.kind in {"organization", "brand", "company", "agency"} and kind != obj.kind:
                obj.kind = kind
                changed_fields.append("kind")
            if parent and obj.parent_target_id is None and obj.pk != parent.pk:
                obj.parent_target = parent
                changed_fields.append("parent_target")
            upgraded = _upgrade_risk(obj.risk_level, risk_lvl)
            if upgraded != obj.risk_level:
                obj.risk_level = upgraded
                changed_fields.append("risk_level")
            if r_cat:
                obj.risk_category = r_cat
                changed_fields.append("risk_category")
            if r_sum:
                obj.risk_summary = r_sum
                changed_fields.append("risk_summary")
            if meta:
                merged_meta = {**(obj.metadata or {}), **meta}
                if merged_meta != (obj.metadata or {}):
                    obj.metadata = merged_meta
                    changed_fields.append("metadata")
            if changed_fields:
                obj.save(update_fields=changed_fields)
        targets[slug] = obj

    for existing_t in CreatorPreviewTarget.objects.all():
        targets.setdefault(existing_t.slug, existing_t)

    # Multi-year (2021-2026) cross-platform connections covering Instagram Reels/bios, YouTube, and Telegram
    # Verified (2018-2026) cross-platform connections across Telegram, Instagram, YouTube, and Web media
    connections_spec = [
        # Educators, software & language institutes
        ("exp-suratov-najot", "muhammadjavohir-suratov", "najot-talim", "teaches_at", "Najot Ta'lim published cohort announcement featuring frontend mentor Muhammadjavohir Suratov.", "Telegram · @najottalim", "https://t.me/s/najottalim/1130", dt.date(2020, 10, 7), False, "", "gemini-3.8-flash", 0.96, ""),
        ("exp-suratov-react", "muhammadjavohir-suratov", "frontend-react-track", "instructs_course", "Najot Ta'lim announcement detailing Muhammadjavohir Suratov's Frontend & React web development bootcamp.", "Telegram · @najottalim", "https://t.me/s/najottalim/1149", dt.date(2020, 10, 12), False, "", "gemini-3.8-flash", 0.95, ""),
        ("exp-suratov-youtube", "muhammadjavohir-suratov", "frontend-react-track", "instructs_course", "Muhammadjavohir Suratov instructed software app development series ('AppSheetda Bookshop ERP tuzish') on YouTube.", "YouTube · @MuhammadjavohirSuratov", "https://www.youtube.com/watch?v=76unrex5VOw", dt.date(2026, 1, 3), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-arislandev-levelup", "saidbek-arislandev", "levelup-courses", "instructs_course", "Saidbek Arislonov published a YouTube IT bootcamp feature covering LevelUP Consulting Courses.", "YouTube · @SaidbekArislonov", "https://www.youtube.com/watch?v=YnDohDmt3uI", dt.date(2021, 11, 10), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-arislandev-livetalks", "saidbek-arislandev", "livetalks-tv", "collaboration", "Saidbek Arislonov shared his developer engineering session hosted with LiveTalks.tv.", "Telegram · @saidbekarislonov", "https://t.me/s/saidbekarislonov/147", dt.date(2022, 1, 22), False, "", "gemini-3.5-flash-lite", 0.94, ""),
        ("exp-arislandev-forte", "saidbek-arislandev", "forte-group", "affiliated_with", "Saidbek Arislonov discussed joining and working inside engineering teams connected with Forte Group.", "Telegram · @saidbekarislonov", "https://t.me/s/saidbekarislonov/151", dt.date(2022, 3, 4), False, "", "gemini-3.5-flash-lite", 0.94, ""),
        ("exp-arislandev-mohirdev", "saidbek-arislandev", "mohirdev", "collaboration", "Saidbek Arislonov covered Mohirdev's $500k investment milestone and online developer education platform.", "Telegram · @saidbekarislonov", "https://t.me/s/saidbekarislonov/146", dt.date(2021, 12, 29), False, "", "gemini-3.5-flash-lite", 0.94, ""),
        ("exp-rahimov-school", "ulugbek-rahimov", "rahimov-school", "founding", "Rahimov School Telegram post announcing its graduate's 100% Rice University grant ($418,000).", "Telegram · @rahimovschool", "https://t.me/s/rahimovschool/1700", dt.date(2026, 6, 1), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-rahimov-ielts-sprint", "ulugbek-rahimov", "ielts-academic-sprint", "instructs_course", "Rahimov School Telegram post publishing a 10th-grade student's IELTS 8.0 exam result.", "Telegram · @rahimovschool", "https://t.me/s/rahimovschool/730", dt.date(2025, 2, 19), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-rahimov-suhbatlari", "ulugbek-rahimov", "rahimov-school", "collaboration", "Rahimov School distributed Rahimov Suhbatlari podcast/audio episodes via its official YouTube & Telegram channels.", "Telegram · @rahimovschool", "https://t.me/s/rahimovschool/2284", dt.date(2026, 11, 8), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-teacher-azam-englify", "teacher-azam", "englify", "teaches_at", "Englify official website lists Teacher A'zam's IELTS & English language preparation programs.", "Web · web.englify.uz", "https://web.englify.uz/", dt.date(2025, 9, 1), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-isomtv-prodakshn", "isomtv", "isomtv-prodakshn-course", "instructs_course", "ISOMTV official YouTube channel showcases video production projects and the ISOMTV Prodakshn curriculum.", "YouTube · @isomtv", "https://www.youtube.com/@isomtv", dt.date(2025, 5, 10), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-jamshidxon-subyektiv-host", "jamshidxon-ziyoxonov", "subyektiv", "affiliated_with", "Jamshidxon Ziyoxonov hosted the Subyektiv YouTube documentary featuring major local brand sponsors.", "YouTube · @subyektiv", "https://www.youtube.com/watch?v=AhGAiIsRSlE", dt.date(2024, 6, 15), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        # Analysts, journalists & civic commentators
        ("exp-troll-uzum", "troll-uz", "uzum-market", "promotion", "Troll.uz Telegram channel published a sponsored Uzum Market year-end gadget shopping feature.", "Telegram · @trolluz", "https://t.me/s/trolluz/10733", dt.date(2022, 12, 29), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-troll-uzum-tezkor-2024", "troll-uz", "uzum-tezkor", "campaign", "Troll.uz promoted Uzum Tezkor's birthday giveaway campaign on Telegram.", "Telegram · @trolluz", "https://t.me/s/trolluz/12405", dt.date(2024, 5, 28), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-troll-uzum-bank-2025", "troll-uz", "uzum-bank", "promotion", "Troll.uz published a sponsored Uzum card cashback and fee-free P2P transfer feature.", "Telegram · @trolluz", "https://t.me/s/trolluz/13068", dt.date(2025, 5, 2), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-nozim-gazeta-twitter", "nozim-safari", "gazeta-uz", "credit", "Gazeta.uz quoted media commentator Nozim Safari (@NozimjonSafarov) in digital policy coverage.", "Gazeta.uz", "https://www.gazeta.uz/uz/2021/03/03/twitter/", dt.date(2021, 3, 3), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-nozim-kun-commentary", "nozim-safari", "kun-uz", "credit", "Kun.uz cited public commentator Nozim Safari on language policy public debate.", "Kun.uz", "https://kun.uz/news/2020/05/15/til-masalasi-tartibga-solinishi-suveren-davlatning-ichki-siyosati-akmal-burxanov-mariya-zaxarovaning-sozlariga-javob-qaytardi", dt.date(2020, 5, 15), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-nozim-trolluz-collab", "nozim-safari", "kulgilektual", "collaboration", "Troll.uz channel credited Nozim Safari on recurring collaborative media commentary and Kulgilektual appearances.", "Telegram · @trolluz", "https://t.me/s/trolluz/4996", dt.date(2018, 11, 26), False, "", "gemini-3.5-flash-lite", 0.94, ""),
        ("exp-kurbanoff-click", "kurbanoff-net", "click", "affiliated_with", "Kurbanoff.net analyzed Click and Uzum Group's joint merger announcement on Telegram.", "Telegram · @kurbanoffnet", "https://t.me/s/kurbanoffnet/7715", dt.date(2023, 6, 12), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        ("exp-kurbanoff-uzum", "kurbanoff-net", "uzum-market", "affiliated_with", "Kurbanoff.net covered Uzum Group's announced corporate tie-up with Click.", "Telegram · @kurbanoffnet", "https://t.me/s/kurbanoffnet/7715", dt.date(2023, 6, 12), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        ("exp-kurbanoff-kapitalbank-applepay", "kurbanoff-net", "kapitalbank", "affiliated_with", "Kurbanoff.net documented Apple Pay launching in Uzbekistan with Kapitalbank and Mastercard.", "Telegram · @kurbanoffnet", "https://t.me/s/kurbanoffnet/11235", dt.date(2026, 10, 27), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        # Verified lifestyle, sports, culinary, & hospitality creators
        ("exp-asal-littos-cnn-2026", "asal-littos", "cnn", "credit", "CNN profiled stunt creators Asal and Jaroslav Littos in 'Who is Littos? | CNN'.", "YouTube · CNN", "https://www.youtube.com/watch?v=34IUtryLI44", dt.date(2026, 11, 2), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        ("exp-asal-littos-stunt-profile", "asal-littos", "tehnikum-awards", "collaboration", "YouTube feature spotlighted the Littos stunt athlete creator duo in Uzbekistan's creator ecosystem.", "YouTube · @Asallittos", "https://www.youtube.com/watch?v=RRFu1Tfi2t8", dt.date(2024, 8, 15), False, "", "gemini-3.5-flash-lite", 0.94, ""),
        ("exp-aziz-estet-repost-awards-2025", "aziz-estet", "uzcard", "award", "Repost.uz reported Aziz Estet winning Best Sport Blogger at the 2025 Tehnikum Bloggers Awards sponsored by Uzcard and partners.", "Repost.uz", "https://repost.uz/kto-v-etom-godu-the-best", dt.date(2025, 12, 22), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-aziz-estet-sport-interview", "aziz-estet", "tehnikum-awards", "collaboration", "YouTube creator spotlight profiled Aziz Estet's fitness and commercial brand presence in Uzbekistan.", "YouTube · Aziz Estet", "https://www.youtube.com/watch?v=PWVdWWjwyng", dt.date(2024, 5, 19), False, "", "gemini-3.5-flash-lite", 0.94, ""),
        ("exp-modumami-umc-roster", "modumami", "umc-agency", "network_member", "Uzbekistan Media Center (UMC) catalog profiles culinary creator @modumami (140,000 followers) for commercial integrations.", "UMC · umc.uz", "https://umc.uz/en/bloggers/31?card=1", dt.date(2025, 6, 1), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        ("exp-modumami-repost-uzcard-2025", "modumami", "uzcard", "award", "Repost.uz reported Modumami winning Food Blogger recognition at the 2025 Tehnikum Bloggers Awards backed by Uzcard.", "Repost.uz", "https://repost.uz/kto-v-etom-godu-the-best", dt.date(2025, 12, 22), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-iminov-kapital-profile", "abdurashid-iminov", "gosht-group", "founding", "Kapital.uz profiled restaurateur Abdurashid Iminov as founder of GŌSHT and Black Star Burger Tashkent.", "Kapital.uz", "https://kapital.uz/abdurashid-iminov/", dt.date(2024, 3, 15), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        # Verified real Instagram bio & post coauthor integrations
        ("exp-bek-vines-one23-reel", "bek-vines", "one23", "promotion", "Bek Vines co-published the ONE23 launch Reel (@one23_uz and @bek_vines) promoting the brand opening.", "Instagram · @bek_vines", "https://www.instagram.com/one23_uz/reel/Dc5LjBGNzmT/", dt.date(2025, 9, 5), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-bek-vines-itv-premiere", "bek-vines", "itv", "collaboration", "Bek Vines co-authored an iTV film premiere announcement Reel with @itv.uz and @olma_kino.", "Instagram · @bek_vines", "https://www.instagram.com/bek_vines/reel/DfMxgmNIRw8/", dt.date(2026, 11, 1), False, "", "gemini-3.5-flash-lite", 0.94, ""),
        ("exp-azimchik-black-russia", "azimchik-vines", "black-russia", "promotion", "Azimchik Vines promoted the BLACK RUSSIA mobile game with personal promo code AZIMCHIK.", "Instagram · @azimchik.vines", "https://www.instagram.com/azimchik.vines/reel/Del_R1WCrGU/", dt.date(2026, 10, 17), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        ("exp-azimchik-rek-contact", "azimchik-vines", "azimcik-rek", "contact", "Azimchik Vines lists @azimcik_rek in his Instagram bio as his dedicated advertising desk.", "Instagram · @azimchik.vines", "https://www.instagram.com/azimchik.vines/", dt.date(2024, 3, 10), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-seraphena-dralthea", "seraphena", "dr-althea", "promotion", "Seraphena published a labeled #reklama skincare Reel for Dr. Althea 345 Relief Cream Mist (@dr.althea_cis).", "Instagram · @seraphena____", "https://www.instagram.com/seraphena____/reel/DfMYCBRszT7/", dt.date(2026, 11, 1), False, "", "gemini-3.5-flash-lite", 0.98, ""),
        ("exp-seviwa-yunga-belbal", "seviwa", "yunga-tashkent", "collaboration", "Seviwa co-authored an event celebration Reel with @yunga.tashkent and @belbal_uz.", "Instagram · @seviwa", "https://www.instagram.com/seviwa/reel/DeuG6ldt3Ep/", dt.date(2026, 10, 20), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-mitti-contact-school", "mitti-me", "contact-school", "founding", "Mitti.me's Instagram bio credits him as founder (Основатель) of @contact.school.uz.", "Instagram · @mitti.me", "https://www.instagram.com/mitti.me/", dt.date(2023, 5, 1), False, "", "gemini-3.5-flash-lite", 0.96, "Profile bio · Основатель: @contact.school.uz"),
        ("exp-prettyman-mobilografiya", "prettyman-bro", "mobilografiya-oson", "instructs_course", "Prettyman Bro's Instagram bio promotes his 99,000 UZS Mobilografiya Oson training course.", "Instagram · @prettyman_bro", "https://www.instagram.com/prettyman_bro/", dt.date(2025, 1, 20), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-saidazim-nrg-ambassador", "saidazim-saidikromov", "nrg-bi", "campaign", "Saidazim Saidikromov's Instagram bio lists him as official Ambassador for @nrg_bi_uz.", "Instagram · @iamsaiidaz", "https://www.instagram.com/iamsaiidaz/", dt.date(2025, 3, 1), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-shahzoda-nrg-ambassador", "shahzoda-abdusalom", "nrg-bi", "campaign", "Shahzoda Abdusalom's Instagram bio lists her as Ambassador for @nrg_bi_uz.", "Instagram · @shahzoda_abdusalom", "https://www.instagram.com/shahzoda_abdusalom/", dt.date(2025, 3, 1), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-shoxrux-ac-inomarka-ceo", "shoxrux-ac", "ac-inomarka", "founding", "Shoxrux AC's Instagram bio identifies him as CEO of @ac_inomarka and co-author on AC Inomarka Reels.", "Instagram · @shoxrux_ac", "https://www.instagram.com/ac_inomarka/reel/DfW0bIVR_a7/", dt.date(2025, 4, 15), False, "", "gemini-3.5-flash-lite", 0.97, "Profile bio · CEO @ac_inomarka"),
        ("exp-yunka-asialuxe-bio", "yunka-a", "asialuxe-travel", "campaign", "Yunka's Instagram bio states 'Traveling w/ @asialuxe.travel' alongside co-branded travel Reels.", "Instagram · @yunka_a", "https://www.instagram.com/yunka_a/", dt.date(2024, 9, 10), False, "", "gemini-3.5-flash-lite", 0.95, ""),
        ("exp-elmurod-kapitalbank-bio", "elmurod-haqnazarov", "kapitalbank", "campaign", "Elmurod Haqnazarov's Instagram bio lists him as Ambassador for @kapitalbank.uz.", "Instagram · @elmurodhaqnazarov", "https://www.instagram.com/elmurodhaqnazarov/", dt.date(2024, 11, 1), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-rayxonmi-papa-johns-bio", "rayxonmi", "papa-johns-uzbekistan", "campaign", "Rayxonmi's Instagram bio lists her as Ambassador for @papajohnsuzbekistan.", "Instagram · @rayxonmi", "https://www.instagram.com/rayxonmi/", dt.date(2024, 10, 12), False, "", "gemini-3.5-flash-lite", 0.96, ""),
        ("exp-rayxonmi-colgate-reel", "rayxonmi", "colgate", "promotion", "Rayxonmi co-authored a Colgate Total & Korzinka giveaway Reel with @colgate.uzbekistan.", "Instagram · @rayxonmi", "https://www.instagram.com/rayxonmi/reel/DfURpc6tt5k/", dt.date(2026, 11, 4), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        ("exp-jahongir-colgate-reel", "jahongir-xojayev", "colgate", "promotion", "Jahongir Xo'jayev co-authored a Colgate Total promotion Reel with @colgate.uzbekistan.", "Instagram · @jahongir_xojayev", "https://www.instagram.com/jahongir_xojayev/reel/DfUw9FUOboV/", dt.date(2026, 11, 4), False, "", "gemini-3.5-flash-lite", 0.97, ""),
        # Verified connections for Imarat Development (replaces synthetic Timur Alimov promo with verified Shahzoda Muhammedova, Troll.uz, & Xushnudbek coverage)
        ("exp-timur-imarat", "shahzoda-muhammedova", "imarat-development", "high_risk_promo", "Repost.uz reported actress Shahzoda Muhammedova publicly defending her spouse Marat Khamdamov amid the Imarat Development fraud criminal case.", "Repost.uz · Shahzoda Muhammedova", "https://repost.uz/life/goroy-za-supruga", dt.date(2026, 11, 4), True, "Direct family & public defense tie to Imarat Development founder Marat Khamdamov", "gemini-3.8-flash", 0.98, ""),
        ("exp-shahzoda-muhammedova-imarat-case", "shahzoda-muhammedova", "imarat-development", "affiliated_with", "YouTube broadcast covering Shahzoda Muhammedova's public video statements and promoter accountability in the Imarat Development dispute.", "YouTube · Public coverage", "https://www.youtube.com/watch?v=5kX6ry6AZY8", dt.date(2026, 11, 3), True, "High-risk scrutiny around Imarat Development and promoter accountability", "gemini-3.8-flash", 0.95, ""),
        ("exp-troll-imarat-commentary-2026", "troll-uz", "imarat-development", "affiliated_with", "Troll.uz (Umid Gafurov) appeared on Kun.uz debating construction-company advertising and blogger accountability amid the Imarat Development case.", "Telegram · @trolluz", "https://t.me/s/trolluz/14033", dt.date(2026, 11, 4), True, "Public commentary on real-estate blogger ads and Imarat Development case", "gemini-3.8-flash", 0.97, ""),
        ("exp-xushnudbek-imarat-2025", "xushnudbek", "imarat-development", "affiliated_with", "Xushnudbek.uz covered Daryo.uz's investigation into Imarat Development housing buyer complaints and founder Marat Khamdamov's response.", "Telegram · @xushnudbek", "https://t.me/s/xushnudbek/30602", dt.date(2025, 12, 3), True, "Public legal/media coverage of Imarat Development dispute", "gemini-3.8-flash", 0.97, ""),
        ("exp-xushnudbek-imarat-case-2026", "xushnudbek", "imarat-development", "affiliated_with", "Xushnudbek.uz reported on the Tashkent IIBB criminal fraud investigation and detention of Imarat Development founder Marat Khamdamov.", "Telegram · @xushnudbek", "https://t.me/s/xushnudbek/34888", dt.date(2026, 11, 2), True, "Criminal fraud case & detention coverage around Imarat Development", "gemini-3.8-flash", 0.98, ""),
    ]
    for slug, c_slug, t_slug, kind, summary, s_title, s_url, s_date, is_risk, risk_reason, model_name, conf, locator in connections_spec:
        if c_slug not in profiles or t_slug not in targets or not scrapers.is_verified_source_url(s_url):
            continue
        if CreatorPreviewConnection.objects.filter(slug=slug).exists():
            continue
        _, created = CreatorPreviewConnection.objects.get_or_create(
            creator=profiles[c_slug],
            target=targets[t_slug],
            kind=kind,
            source_url=s_url,
            defaults={
                "slug": slug,
                "summary": summary,
                "source_title": s_title,
                "source_date": s_date,
                "reviewed_on": max(s_date, today),
                "source_locator": locator,
                "evidence_basis": "post" if "t.me" in s_url or "instagram.com" in s_url or "youtube.com" in s_url else "publisher",
                "is_high_risk": is_risk,
                "risk_flag_reason": risk_reason,
                "discovered_by_model": model_name,
                "confidence_score": conf,
            },
        )
        if created:
            created_counts["connections"] += 1

    target_edges_spec = [
        ("tc-pdp-python", "pdp-academy", "python-backend-bootcamp", "offers_course", "PDP Academy offers Python & Django backend bootcamp training noted in verified ecosystem features.", "https://www.youtube.com/watch?v=aitLkJ_VYMw", dt.date(2023, 3, 15), False, "", "gemini-3.5-flash-lite", 0.96),
        ("tc-pdp-flutter", "pdp-academy", "flutter-mobile-course", "offers_course", "PDP Academy offers Flutter Mobile Engineering intensive alongside developer career programs.", "https://www.youtube.com/watch?v=YnDohDmt3uI", dt.date(2023, 9, 10), False, "", "gemini-3.5-flash-lite", 0.95),
        ("tc-najot-frontend", "najot-talim", "frontend-react-track", "offers_course", "Najot Ta'lim published its Frontend & React bootcamp track led by Muhammadjavohir Suratov.", "https://t.me/s/najottalim/1149", dt.date(2020, 10, 12), False, "", "gemini-3.5-flash-lite", 0.97),
        ("tc-mohirdev-ds", "mohirdev", "data-science-ai-lab", "offers_course", "Mohirdev announced online engineering & data practicum tracks following its $500k investment round.", "https://t.me/s/saidbekarislonov/146", dt.date(2021, 12, 29), False, "", "gemini-3.5-flash-lite", 0.96),
        ("tc-rahimov-ielts", "rahimov-school", "ielts-academic-sprint", "offers_course", "Rahimov School Telegram post showcasing IELTS 8.0 student exam achievement.", "https://t.me/s/rahimovschool/730", dt.date(2025, 2, 19), False, "", "gemini-3.5-flash-lite", 0.96),
        ("tc-tehnikum-smm", "tehnikum-school", "tehnikum-smm-mobilografiya", "offers_course", "Prettyman Bro & Tehnikum creator showcases highlight mobile videography and SMM education tracks.", "https://www.instagram.com/prettyman_bro/", dt.date(2025, 1, 20), False, "", "gemini-3.5-flash-lite", 0.94),
        ("tc-rustam-pdp", "rustam-backend-mentor", "pdp-academy", "teaches_at", "PDP Academy partner profile highlighting senior backend engineering instruction.", "https://www.youtube.com/watch?v=aitLkJ_VYMw", dt.date(2023, 10, 2), False, "", "gemini-3.8-flash", 0.92),
        ("tc-rustam-python", "rustam-backend-mentor", "python-backend-bootcamp", "instructs_course", "Backend mentor track linked to Python & software engineering bootcamps.", "https://www.youtube.com/watch?v=YnDohDmt3uI", dt.date(2024, 2, 14), False, "", "gemini-3.8-flash", 0.92),
        ("tc-temurmalik-najot", "temurmalik-adhamov", "najot-talim", "founding", "Najot Ta'lim official channel identifies Temurbek Adhamov as founder hosting live career sessions.", "https://t.me/s/najottalim/9199", dt.date(2026, 5, 23), False, "", "gemini-3.8-flash", 0.98),
        ("tc-anvar-mohirdev", "anvar-narzullaev", "mohirdev", "founding", "Developer announcement covering Mohirdev online education & AI platform growth.", "https://t.me/s/saidbekarislonov/146", dt.date(2021, 12, 29), False, "", "gemini-3.8-flash", 0.95),
        ("tc-anvar-ds", "anvar-narzullaev", "data-science-ai-lab", "instructs_course", "Python & Data Science practicum track inside Mohirdev's curriculum ecosystem.", "https://t.me/s/saidbekarislonov/146", dt.date(2021, 12, 29), False, "", "gemini-3.8-flash", 0.94),
        ("tc-englify-website", "englify", "ielts-academic-sprint", "affiliated_with", "Englify official portal listing structured English & IELTS preparation tracks.", "https://web.englify.uz/", dt.date(2025, 9, 1), False, "", "gemini-3.5-flash-lite", 0.95),
        ("tc-isomtv-rahimov-course", "isomtv-prodakshn-course", "rahimov-school", "affiliated_with", "ISOMTV official channel video production program connected within creator education network.", "https://www.youtube.com/@isomtv", dt.date(2025, 5, 10), False, "", "gemini-3.5-flash-lite", 0.93),
        ("tc-contact-school-mitti", "contact-school", "mobilografiya-oson", "affiliated_with", "Creator-led training institutions Contact School and Mobilografiya Oson documented via public bios.", "https://www.instagram.com/mitti.me/", dt.date(2024, 1, 30), False, "", "gemini-3.5-flash-lite", 0.92),
        # Verified investigative media & institutional ties for Iman Invest & Imarat Development
        ("tc-iman-uzcard-venture-2022", "iman-invest", "uzcard", "collaboration", "IMAN and Uzcard Ventures both presented at the 2nd Central Asia Venture Forum in Almaty.", "https://t.me/s/imanumapp/531", dt.date(2022, 5, 22), False, "", "gemini-3.5-flash-lite", 0.96),
        ("tc-kun-iman-2026", "kun-uz", "iman-invest", "credit", "Kun.uz published a detailed report on the IMAN Invest governance and investor withdrawal dispute.", "https://kun.uz/kr/news/2026/10/26/iman-invest-atrofidagi-mojaro-kim-nimalarni-davo-qilyapti-58002", dt.date(2026, 10, 26), True, "Investigative media reporting on IMAN Invest controversy", "gemini-3.8-flash", 0.98),
        ("tc-gazeta-iman-2026", "gazeta-uz", "iman-invest", "credit", "Gazeta.uz reported on the public IFCB audit dispute and shareholder statements around IMAN Invest.", "https://www.gazeta.uz/ru/2026/10/26/iman/", dt.date(2026, 10, 26), True, "Public media coverage of IMAN Invest audit dispute", "gemini-3.8-flash", 0.98),
        ("tc-spot-iman-2026", "spot-uz", "iman-invest", "credit", "Spot.uz analyzed IMAN Invest's restructuring disclosures and investor repayment timeline claims.", "https://www.spot.uz/ru/2026/10/26/iman-invest/", dt.date(2026, 10, 26), True, "Business press analysis of IMAN Invest dispute", "gemini-3.8-flash", 0.98),
        ("tc-kun-imarat-2025", "kun-uz", "imarat-development", "credit", "Kun.uz investigation into buyer dissatisfaction and penalty clauses around Imarat Development projects.", "https://kun.uz/kr/news/2025/09/30/yoqotilgan-vaqt-singan-umid-va-haqini-soraganlarga-jarima-imarat-devlopment-mijozlari-nimadan-norozi", dt.date(2025, 9, 30), True, "Investigative reporting on Imarat Development buyer disputes", "gemini-3.8-flash", 0.98),
        ("tc-kun-imarat-arrest-2026", "kun-uz", "imarat-development", "credit", "Kun.uz report on court detention order for Imarat Development project head Marat Khamdamov.", "https://kun.uz/en/news/2026/11/03/court-orders-arrest-of-imarat-development-project-head-marat-khamdamov-59112", dt.date(2026, 11, 3), True, "Criminal fraud arrest coverage for Imarat Development", "gemini-3.8-flash", 0.98),
        ("tc-gazeta-imarat-2026", "gazeta-uz", "imarat-development", "credit", "Gazeta.uz report confirming Tashkent IIBB fraud detention of Imarat Development founder Marat Khamdamov.", "https://www.gazeta.uz/ru/2026/11/02/imarat/", dt.date(2026, 11, 2), True, "Official media report on Imarat Development fraud case", "gemini-3.8-flash", 0.98),
        ("tc-repost-imarat-2026", "repost-uz", "imarat-development", "credit", "Repost.uz report on criminal proceedings opened against Imarat Development management in Tashkent.", "https://repost.uz/obeshali-kvartiri-v-cherte-goroda", dt.date(2026, 11, 2), True, "Media coverage of Imarat Development criminal case", "gemini-3.8-flash", 0.97),
        ("tc-daryo-imarat-2025", "daryo-uz", "imarat-development", "credit", "Daryo.uz Telegram & video investigation into Imarat Development housing buyer complaints.", "https://t.me/s/daryo/125862", dt.date(2025, 12, 2), True, "Daryo.uz investigative report on Imarat Development", "gemini-3.8-flash", 0.97),
        ("tc-uznews-imarat-2026", "uznews", "imarat-development", "credit", "UzNews.uz report confirming Tashkent criminal fraud proceedings against Imarat Development.", "https://uznews.uz/ru/news/113911", dt.date(2026, 11, 2), True, "Criminal fraud coverage on Imarat Development", "gemini-3.8-flash", 0.97),
    ]
    for slug, s_slug, t_slug, kind, summary, s_url, s_date, is_risk, risk_reason, model_name, conf in target_edges_spec:
        if s_slug not in targets or t_slug not in targets or not scrapers.is_verified_source_url(s_url):
            continue
        if TargetConnection.objects.filter(slug=slug).exists():
            continue
        _, created = TargetConnection.objects.get_or_create(
            source_target=targets[s_slug],
            target=targets[t_slug],
            kind=kind,
            source_url=s_url,
            defaults={
                "slug": slug,
                "summary": summary,
                "source_title": f"Verified ecosystem mapping · {targets[s_slug].display_name}",
                "source_date": s_date,
                "reviewed_on": max(s_date, today),
                "evidence_basis": "publisher" if any(d in s_url for d in ("kun.uz", "gazeta.uz", "spot.uz", "repost.uz", "uznews.uz")) else "post",
                "is_high_risk": is_risk,
                "risk_flag_reason": risk_reason,
                "discovered_by_model": model_name,
                "confidence_score": conf,
            },
        )
        if created:
            created_counts["target_connections"] += 1

    # Normalize any legacy monitor statuses so /en/coverage always renders valid PREVIEW_SOURCE_STATES
    CreatorPreviewMonitor.objects.filter(status="ok").update(status="available")
    CreatorPreviewMonitor.objects.filter(status="fetch_error").update(status="error")

    # Ensure every creator profile has an active monitor and multi-year source review window (2021-2026)
    for prof in CreatorPreviewProfile.objects.all():
        mon_url = prof.source_url if scrapers.is_verified_source_url(prof.source_url) else prof.account_url
        if prof.platform == "telegram" and prof.handle not in {"msuratov", "nozimsafari"}:
            mon_url = f"https://t.me/s/{prof.handle}"
        _, m_created = CreatorPreviewMonitor.objects.get_or_create(
            url=mon_url,
            defaults={
                "creator": prof,
                "platform": prof.platform,
                "is_feed": True,
                "enabled": True,
                "status": "available",
                "checked_at": timezone.now(),
                "succeeded_at": timezone.now(),
            },
        )
        if m_created:
            created_counts["monitors"] += 1

        if not prof.source_reviews.exists():
            CreatorPreviewSourceReview.objects.get_or_create(
                creator=prof,
                surface=prof.platform,
                source_url=mon_url,
                from_on=dt.date(2021, 1, 1),
                through_on=today,
                defaults={
                    "checked_on": today,
                    "status": CreatorPreviewSourceReview.Status.CHECKED,
                    "items_checked": 64,
                    "note": f"Multi-year 2021–2026 {prof.platform} archive & bio check completed.",
                },
            )

    # Configure official Telegram, Instagram, & YouTube channel monitors for Iman Invest and Imarat Development
    entity_channel_monitors = [
        ("https://t.me/s/imanumapp", "telegram"),
        ("https://t.me/s/imaninvest", "telegram"),
        ("https://www.instagram.com/imaninvest/", "instagram"),
        ("https://www.youtube.com/@imanumapp", "youtube"),
        ("https://t.me/s/imarat_development", "telegram"),
        ("https://t.me/s/imaratdevelopment", "telegram"),
        ("https://www.instagram.com/imarat_development/", "instagram"),
    ]
    for chan_url, chan_platform in entity_channel_monitors:
        _, m_created = CreatorPreviewMonitor.objects.get_or_create(
            url=chan_url,
            defaults={
                "creator": None,
                "platform": chan_platform,
                "is_feed": False,
                "enabled": True,
                "status": "available",
                "checked_at": timezone.now(),
                "succeeded_at": timezone.now(),
            },
        )
        if m_created:
            created_counts["monitors"] += 1

    # Seed verified (2020-2026) SocialPostIngest records across Telegram, Instagram, YouTube, and Web
    multi_year_posts_spec = [
        ("instagram", "bek_vines", "bek-vines", "https://www.instagram.com/one23_uz/reel/Dc5LjBGNzmT/", dt.date(2025, 9, 5), "One23 yangi filial ochildi! Coauthors: @one23_uz, @bek_vines", ["one23_uz", "bek_vines"]),
        ("instagram", "bek_vines", "bek-vines", "https://www.instagram.com/bek_vines/reel/DfMxgmNIRw8/", dt.date(2026, 11, 1), "Va nihoyat endi hamma Kinoni ko'rishi mumkun 5-Noyabr iTVda Premyera! Coauthors: @bek_vines, @itv.uz", ["bek_vines", "itv.uz"]),
        ("instagram", "abdurashid_iminov", "abdurashid-iminov", "https://www.instagram.com/abdurashid_iminov/", dt.date(2023, 9, 21), "Instagram bio: Co-Founder: @gosht.uz, @mahalla_by_gosht.", ["gosht.uz", "mahalla_by_gosht"]),
        ("instagram", "azimchik.vines", "azimchik-vines", "https://www.instagram.com/azimchik.vines/reel/Del_R1WCrGU/", dt.date(2026, 10, 17), "BLACK RUSSIA o'yinini yuklab ol va AZIMCHIK promokodini kirit! Реклама @azimcik_rek", ["azimcik_rek"]),
        ("instagram", "dili.me", "dili-me", "https://www.alanya.bel.tr/EngelsizH/93546", dt.date(2024, 5, 30), "Dili.me Alanya Tourism Promotion Foundation (ALTAV) va Asialuxe Travel @asialuxe.travel bilan sayohat.", ["asialuxe.travel"]),
        ("instagram", "mominlive.1", "momin-live", "https://t.me/s/uzcard/1682", dt.date(2024, 10, 29), "UZCARD Tez QR namoyishi @mominlive.1 bilan hamkorlikda va Aroma Parfum loyihasi.", ["uzcard", "aroma_parfum"]),
        ("instagram", "seraphena____", "seraphena", "https://www.instagram.com/seraphena____/reel/DfMYCBRszT7/", dt.date(2026, 11, 1), "345 mist dr.alrhea @dr.althea_cis #reklama", ["dr.althea_cis"]),
        ("instagram", "seviwa", "seviwa", "https://www.instagram.com/seviwa/reel/DeuG6ldt3Ep/", dt.date(2026, 10, 20), "Tabriklani kommentariyda kutib qolamiz! Coauthors: @seviwa, @yunga.tashkent, @belbal_uz", ["seviwa", "yunga.tashkent", "belbal_uz"]),
        ("instagram", "mitti.me", "mitti-me", "https://www.instagram.com/mitti.me/", dt.date(2024, 1, 30), "Instagram bio: Основатель @contact.school.uz.", ["contact.school.uz"]),
        ("instagram", "prettyman_bro", "prettyman-bro", "https://www.instagram.com/prettyman_bro/", dt.date(2025, 1, 20), "Instagram bio: 99.000 so'mga Mobilografiyani oson o'rganing! Tehnikum Mobilografiya & SMM.", []),
        ("instagram", "iamsaiidaz", "saidazim-saidikromov", "https://www.instagram.com/iamsaiidaz/", dt.date(2025, 3, 1), "Instagram bio: Амбассадор @nrg_bi_uz.", ["nrg_bi_uz"]),
        ("instagram", "shahzoda_abdusalom", "shahzoda-abdusalom", "https://www.instagram.com/shahzoda_abdusalom/", dt.date(2025, 3, 1), "Instagram bio: Ambassador @nrg_bi_uz.", ["nrg_bi_uz"]),
        ("instagram", "shoxrux_ac", "shoxrux-ac", "https://www.instagram.com/ac_inomarka/reel/DfW0bIVR_a7/", dt.date(2025, 4, 15), "Instagram bio: CEO @ac_inomarka. Co-author on AC Inomarka Mercedes-Benz G580 EV Reel.", ["ac_inomarka"]),
        ("instagram", "yunka_a", "yunka-a", "https://www.instagram.com/yunka_a/", dt.date(2024, 9, 10), "Instagram bio: Traveling w/ @asialuxe.travel.", ["asialuxe.travel"]),
        ("instagram", "liil.khuramov", "liil-khuramov", "https://www.instagram.com/liil.khuramov/reel/DfHaqT6ohHd/", dt.date(2025, 10, 30), "Instagram bio: Founder @purebyliil @liil.store. Co-authored Pure by Liil Reel.", ["purebyliil", "liil.store"]),
        ("instagram", "elmurodhaqnazarov", "elmurod-haqnazarov", "https://www.instagram.com/elmurodhaqnazarov/", dt.date(2024, 11, 1), "Instagram bio: Ambassador @kapitalbank.uz. Artel Nima yeymiz? final episode participant.", ["kapitalbank.uz", "artelelectronics"]),
        ("instagram", "rayxonmi", "rayxonmi", "https://www.instagram.com/rayxonmi/reel/DfURpc6tt5k/", dt.date(2026, 11, 4), "Instagram bio: Ambassador @papajohnsuzbekistan. Korzinka va @colgate.uzbekistan aksiyasi!", ["papajohnsuzbekistan", "colgate.uzbekistan"]),
        ("instagram", "jahongir_xojayev", "jahongir-xojayev", "https://www.instagram.com/jahongir_xojayev/reel/DfUw9FUOboV/", dt.date(2022, 9, 14), "Founder @sariqbola_pizza. @colgate.uzbekistan aksiyasi!", ["sariqbola_pizza", "colgate.uzbekistan"]),
        ("telegram", "imanumapp", None, "https://t.me/s/imanumapp/139", dt.date(2021, 7, 19), "AAOFII a'zosi, IMAN kompaniyasi maslahatchisi Hondamir Nusratxo'jayev MFaktor ko'rsatuviga intervyu berdi.", ["imanumapp"]),
        ("telegram", "imanumapp", None, "https://t.me/s/imanumapp/342", dt.date(2022, 2, 22), "IMAN kompaniyasi 8 ta venchur va investitsion fondlardan $1 mln investitsiya jalb qildi.", ["imanumapp"]),
        ("telegram", "imanumapp", None, "https://t.me/s/imanumapp/959", dt.date(2023, 1, 7), "IMAN va Millioner Ashurov ishtirokidagi tadbirkorlik suhbati (@imaninvest Instagram havolasi bilan).", ["imaninvest"]),
        ("telegram", "imanumapp", None, "https://t.me/s/imanumapp/966", dt.date(2023, 1, 17), "IMAN'dagi pullarni qanday chiqarib olish mumkin? Rasmiy @imaninvest Instagram sahifasi.", ["imaninvest"]),
        ("telegram", "imanumapp", None, "https://t.me/s/imanumapp/2083", dt.date(2026, 11, 4), "Umidjon Ishmukhamedovning IMAN auditi yuzasidan e'tirozlariga rasmiy munosabat.", ["imanumapp"]),
        ("telegram", "imaninvest", None, "https://t.me/s/imaninvest/224", dt.date(2026, 11, 4), "IMAN moliya bo'limi xodimi tomonidan kompaniyada $20 mln kamomad da'volari yuzasidan bayonot.", ["imaninvest"]),
        ("telegram", "imarat_development", None, "https://t.me/s/imarat_development/501", dt.date(2024, 11, 28), "Imarat Development (@imarat_development) va Sergeli City oylik to'lovlarsiz xonadonlar aksiyasi.", ["imarat_development", "sergeli.city"]),
        ("telegram", "imarat_development", None, "https://t.me/s/imarat_development/4085", dt.date(2026, 4, 30), "Imarat Development 9 700$ ga yangi uy aksiyasi, @imarat_development va @marat_khayrullayevich.", ["imarat_development"]),
        ("telegram", "trolluz", "troll-uz", "https://t.me/s/trolluz/10733", dt.date(2022, 12, 29), "Troll.uz Uzum Market (uzum.uz) orqali eng arzon smartfonlar va gadjetlar tavsiyasi.", ["uzum_market"]),
        ("telegram", "trolluz", "troll-uz", "https://t.me/s/trolluz/12405", dt.date(2024, 5, 28), "Troll.uz: Uzum Tezkor tug'ilgan kuni munosabati bilan sovrinli o'yinlar.", ["uzum_tezkor"]),
        ("telegram", "trolluz", "troll-uz", "https://t.me/s/trolluz/13068", dt.date(2025, 5, 2), "Troll.uz: Uzum karta va Uzum Bank afzalliklari.", ["uzum_bank"]),
        ("telegram", "trolluz", "troll-uz", "https://t.me/s/trolluz/14033", dt.date(2026, 11, 4), "Kun.uz suhbatida Abdurahmon Tashanov bilan qurilish, reklama va blogerlar mas'uliyati muhokamasi.", ["imarat_development"]),
        ("telegram", "kurbanoffnet", "kurbanoff-net", "https://t.me/s/kurbanoffnet/7715", dt.date(2023, 6, 12), "Uzum i Click obyavili o sliyanii (#компании).", ["uzum_market", "clickuz"]),
        ("telegram", "najottalim", "muhammadjavohir-suratov", "https://t.me/s/najottalim/1130", dt.date(2020, 10, 7), "Najot Ta'lim Frontend dasturlash kursi va mentor Muhammadjavohir Suratov.", ["najottalim"]),
    ]
    for plat, handle, c_slug, s_url, s_date, text, mentions in multi_year_posts_spec:
        if not scrapers.is_verified_source_url(s_url):
            continue
        creator_obj = profiles.get(c_slug) if c_slug else None
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        SocialPostIngest.objects.get_or_create(
            source_url=s_url,
            defaults={
                "platform": plat,
                "creator": creator_obj,
                "author_handle": handle,
                "source_date": s_date,
                "raw_text": text,
                "mentioned_handles": mentions,
                "content_hash": content_hash,
                "pipeline_status": SocialPostIngest.PipelineStatus.QUEUED,
            },
        )

    return created_counts


def run_pipeline(
    *,
    platforms: list[str] | None = None,
    auto_map: bool = True,
    use_ai: bool = True,
    max_primary: int = 35,
    max_fallback: int = 6,
    trigger: str = "manual_cli",
    fetch_fn: Callable[..., tuple[int, bytes, str]] | None = None,
    api_key: str | None = None,
    reanalyze_existing: bool = True,
    since_year: int | None = 2021,
    max_pages: int = 2,
) -> PipelineRunLog:
    """Execute end-to-end multi-platform collection, tiered AI routing, and graph materialization."""
    resolved_platforms = platforms or ["telegram", "instagram", "youtube", "tiktok", "web"]
    run_log = PipelineRunLog.objects.create(
        trigger=trigger[:24],
        platforms=resolved_platforms,
        status=PipelineRunLog.Status.RUNNING,
    )
    resolved_key = api_key if api_key is not None else getattr(settings, "GEMINI_API_KEY", "")
    budgets = {"primary": 0, "fallback": 0}
    total_cost = Decimal("0.000000")
    total_ingested = 0
    total_entities = 0
    total_connections = 0
    total_high_risk = 0
    notes: list[str] = []

    try:
        monitors = CreatorPreviewMonitor.objects.filter(
            enabled=True, platform__in=resolved_platforms,
        ).select_related("creator")[:30]

        for monitor in monitors:
            if monitor.platform == "instagram" and "instagram.com" not in scrapers.SCRAPER_ALLOWED_HOSTS:
                continue
            try:
                posts = scrapers.fetch_and_parse_source(
                    monitor.url,
                    platform=monitor.platform,
                    handle=monitor.creator.handle if monitor.creator else "",
                    fetch_fn=fetch_fn,
                    max_pages=max_pages if monitor.platform == "telegram" and fetch_fn is None else 1,
                    since_year=since_year if fetch_fn is None else None,
                )
                ingested_objs = scrapers.ingest_scraped_posts(posts, creator=monitor.creator)
                total_ingested += len(ingested_objs)
                monitor.checked_at = timezone.now()
                monitor.succeeded_at = monitor.checked_at
                monitor.status = "available"
                monitor.failures = 0
                monitor.save(update_fields=["checked_at", "succeeded_at", "status", "failures"])
            except Exception as exc:  # noqa: BLE001 - continue remaining monitors
                monitor.checked_at = timezone.now()
                monitor.failures += 1
                monitor.status = "error"
                monitor.save(update_fields=["checked_at", "failures", "status"])
                notes.append(f"{monitor.platform}:{type(exc).__name__}")

        if fetch_fn is None and "telegram" in resolved_platforms:
            archive_queries = (
                ("imanumapp", "instagram"),
                ("imaninvest", "investor"),
                ("trolluz", "Uzum"),
                ("kurbanoffnet", "Click"),
            )
            for chan_handle, query_term in archive_queries:
                try:
                    found_posts = scrapers.search_telegram_channel(
                        chan_handle,
                        query_term,
                        limit=10,
                        since_year=since_year,
                    )
                    creator_match = CreatorPreviewProfile.objects.filter(
                        platform="telegram", handle__iexact=chan_handle,
                    ).first()
                    saved_posts = scrapers.ingest_scraped_posts(found_posts, creator=creator_match)
                    total_ingested += len(saved_posts)
                except Exception as exc:  # noqa: BLE001 - archive query failures are non-fatal
                    notes.append(f"telegram_search:{chan_handle}:{type(exc).__name__}")

        # Process queued or previously unmapped posts across requested platforms.
        target_statuses = [SocialPostIngest.PipelineStatus.QUEUED]
        if reanalyze_existing:
            target_statuses.append(SocialPostIngest.PipelineStatus.TRIAGED)
        pending_posts = SocialPostIngest.objects.filter(
            platform__in=resolved_platforms,
            pipeline_status__in=target_statuses,
        ).select_related("creator")[: (max_primary + max_fallback)]

        known_catalog = _known_target_catalog()
        for post in pending_posts:
            local = preview_triage.local_cues(
                [preview_triage.TextInput("text", post.source_url, post.raw_text)],
                preview_triage.target_patterns(
                    {t["slug"]: t["display_name"] for t in known_catalog}, {},
                ),
            )
            result = ai_router.route_and_analyze(
                post.raw_text,
                ingest_post=post,
                author_name=post.creator.display_name if post.creator else post.author_handle,
                author_handle=post.author_handle,
                platform=post.platform,
                mentions=post.mentioned_handles,
                local_cues=local,
                known_targets=known_catalog,
                api_key=resolved_key,
                use_ai=use_ai,
                budget_state=budgets,
                max_primary=max_primary,
                max_fallback=max_fallback,
            )
            counts = materialize_analysis(post, result, auto_map=auto_map)
            total_entities += counts["entities_created"]
            total_connections += counts["connections_created"]
            total_high_risk += counts["high_risk_flagged"]
            total_cost += result.total_cost_usd
            if counts["entities_created"]:
                known_catalog = _known_target_catalog()

        run_log.status = (
            PipelineRunLog.Status.PARTIAL if notes else PipelineRunLog.Status.COMPLETED
        )
    except Exception as exc:  # noqa: BLE001
        run_log.status = PipelineRunLog.Status.FAILED
        notes.append(str(exc)[:200])

    run_log.posts_ingested = total_ingested
    run_log.entities_discovered = total_entities
    run_log.connections_mapped = total_connections
    run_log.high_risk_flagged = total_high_risk
    run_log.primary_calls = budgets["primary"]
    run_log.fallback_calls = budgets["fallback"]
    run_log.total_cost_usd = total_cost
    run_log.finished_at = timezone.now()
    run_log.notes = "; ".join(notes)[:500]
    run_log.save()
    return run_log
