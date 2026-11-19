"""Query, aggregation, comparison, and graph builders for Ortida public pages."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

from django.core.exceptions import ValidationError

from ortida.domain.sectors import FLAGSHIP_SECTORS

from .i18n import (
    PREVIEW_BASES,
    PREVIEW_KINDS,
    PREVIEW_RECORD_STATUSES,
    PREVIEW_RELATIONS,
    PREVIEW_SOURCE_STATES,
    RISK_LABELS,
    SECTOR_LABELS,
)
from .identity import search_key
from .models import (
    PUBLIC_STATUSES,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
    RecordResponse,
    TargetConnection,
)

AD_KINDS = frozenset({"promotion", "campaign", "high_risk_promo"})
OWN_VENTURE_KINDS = frozenset({"founding", "affiliated_with"})


def initials_for(name: str) -> str:
    """Return a clean 1–2 character monogram for avatar circles (handles Uzbek o‘/g‘ cleanly)."""
    cleaned = (name or "").replace("‘", "").replace("'", "").replace("’", "").strip()
    parts = [p for p in cleaned.replace(".", " ").replace("-", " ").split() if p and p[0].isalnum()]
    if not parts:
        return "OR"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[1][0]).upper()


def entity_verdict(name: str, stats: dict[str, int], *, is_creator: bool, locale: str = "uz") -> str:
    """Return a single neutral, strictly factual plain-language summary for a creator or brand."""
    total = stats.get("total", 0)
    partners = stats.get("counterparts", 0)
    disclosed = stats.get("disclosed", 0)
    own = stats.get("own_ventures", 0)
    if total == 0:
        if locale == "ru":
            return f"По профилю {name} пока нет опубликованных записей."
        if locale == "en":
            return f"No public records are logged for {name} yet."
        return f"{name} bo‘yicha hozircha ochiq dalil qayd etilmagan."

    if locale == "ru":
        if is_creator:
            parts = [f"Зафиксировано {total} записей с участием {partners} брендов и организаций."]
            if own:
                parts.append(f"Из них {own} — собственные проекты или основательские связи.")
            if disclosed:
                parts.append(f"Пометка рекламы указана в {disclosed} публикациях.")
            else:
                parts.append("Явная пометка «реклама» в этих публикациях не зафиксирована.")
            return " ".join(parts)
        parts = [f"{name} упоминается в {total} записях у {partners} авторов."]
        if disclosed:
            parts.append(f"Пометка рекламы есть в {disclosed} из {total} записей.")
        else:
            parts.append("Ни в одной записи не зафиксирована явная пометка рекламы.")
        return " ".join(parts)

    if locale == "en":
        if is_creator:
            parts = [f"{total} documented records across {partners} brands and organizations."]
            if own:
                parts.append(f"{own} linked as own ventures or founder roles.")
            if disclosed:
                parts.append(f"Explicit ad label recorded in {disclosed} entries.")
            else:
                parts.append("No explicit ad disclosure label recorded in these entries.")
            return " ".join(parts)
        parts = [f"{name} appears in {total} documented records across {partners} creators."]
        if disclosed:
            parts.append(f"Explicit ad disclosure appears in {disclosed} of {total} entries.")
        else:
            parts.append("No explicit ad disclosure label was recorded in these entries.")
        return " ".join(parts)

    if is_creator:
        parts = [f"{partners} ta brend va tashkilot bo‘yicha {total} ta ochiq dalil qayd etilgan."]
        if own:
            parts.append(f"Shundan {own} tasi — o‘z biznesi yoki asoschilik bog‘liqligi.")
        if disclosed:
            parts.append(f"{disclosed} ta postda rasmiy reklama belgisi bor.")
        else:
            parts.append("Ushbu postlarda rasmiy reklama belgisi qayd etilmagan.")
        return " ".join(parts)

    parts = [f"{partners} nafar bloger tomonidan {total} ta postda targ‘ib qilingan."]
    if disclosed:
        parts.append(f"Shundan {disclosed} tasida rasmiy reklama belgisi ko‘rsatilgan.")
    else:
        parts.append("Birortasida rasmiy reklama belgisi qayd etilmagan.")
    return " ".join(parts)


def source_url(url: str) -> str:
    return (url or "").split("#", 1)[0]


def _source_alert_state(connection, monitor) -> tuple[bool, bool, str]:
    """Return (is_changed, is_unavailable, state_key) combining source_check and monitor status."""
    sc = getattr(connection, "source_check", "unchecked") or "unchecked"
    mon_status = monitor.status if monitor else ""
    mon_changed = bool(monitor and monitor.baseline_hash and monitor.latest_hash and monitor.latest_hash != monitor.baseline_hash)
    if sc == "not_found" or mon_status == "unavailable":
        return False, True, "not_found"
    if mon_changed or mon_status == "changed":
        return True, False, "changed"
    if sc in {"quote_found", "target_named"}:
        return False, False, sc
    if mon_status in {"available", "ok"}:
        return False, False, "available"
    if sc == "unsupported":
        return False, False, "unsupported"
    return False, False, mon_status or "manual_check"


def record_view(connection, monitors=None, locale: str = "uz"):
    monitor = (monitors or {}).get(source_url(connection.source_url))
    target_risk = getattr(connection.target, "risk_level", "none")
    creator_risk = getattr(connection.creator, "risk_level", "none")
    is_high_risk = bool(
        getattr(connection, "is_high_risk", False)
        or target_risk in {"high_risk", "investigated"}
        or creator_risk in {"high_risk", "investigated"}
    )
    risk_level = (
        target_risk
        if target_risk in {"investigated", "high_risk", "elevated", "watch"}
        else ("high_risk" if is_high_risk else "none")
    )
    summary_text, summary_lang = connection.localized_summary(locale)
    is_changed, is_unavailable, state_key = _source_alert_state(connection, monitor)
    sector = getattr(connection.target, "sector", "other") or "other"
    return {
        "id": connection.slug,
        "kind": connection.kind,
        "kind_label": PREVIEW_RELATIONS.get(connection.kind, connection.kind),
        "creator": connection.creator,
        "target": connection.target,
        "source": f"creator-{connection.creator_id}",
        "destination": f"target-{connection.target_id}",
        "source_slug": connection.creator.slug,
        "target_slug": connection.target.slug,
        "source_name": connection.creator.display_name,
        "target_name": connection.target.display_name,
        "sector": sector,
        "sector_label": SECTOR_LABELS.get(sector, sector),
        "source_is_target": False,
        "is_target_edge": False,
        "is_high_risk": is_high_risk,
        "risk_level": risk_level,
        "risk_label": RISK_LABELS.get(risk_level, ""),
        "risk_flag_reason": getattr(connection, "risk_flag_reason", ""),
        "status": connection.status,
        "status_label": PREVIEW_RECORD_STATUSES.get(connection.status, connection.status),
        "provenance": connection.provenance,
        "evidence_quote": connection.evidence_quote,
        "reviewed_by": connection.reviewed_by,
        "summary": summary_text,
        "summary_lang": summary_lang,
        "source_url": connection.source_url,
        "source_title": connection.source_title,
        "source_date": connection.source_date,
        "reviewed_on": connection.reviewed_on if connection.status == "reviewed" else None,
        "source_locator": connection.source_locator,
        "evidence_basis": PREVIEW_BASES.get(connection.evidence_basis),
        "disclosure": connection.disclosure,
        "has_disclosure": bool((connection.disclosure or "").strip()),
        "offer": connection.offer,
        "promo_code": connection.promo_code,
        "monitor": monitor,
        "source_check": connection.source_check,
        "source_checked_at": connection.source_checked_at,
        "source_status_changed_at": connection.source_status_changed_at,
        "source_state_key": state_key,
        "source_status": PREVIEW_SOURCE_STATES.get(state_key, PREVIEW_SOURCE_STATES["manual_check"]),
        "source_changed": is_changed,
        "source_unavailable": is_unavailable,
    }


def target_record_view(connection, monitors=None, locale: str = "uz"):
    monitor = (monitors or {}).get(source_url(connection.source_url))
    src_risk = getattr(connection.source_target, "risk_level", "none")
    dst_risk = getattr(connection.target, "risk_level", "none")
    is_high_risk = bool(
        connection.is_high_risk
        or src_risk in {"high_risk", "investigated"}
        or dst_risk in {"high_risk", "investigated"}
    )
    risk_level = (
        dst_risk
        if dst_risk in {"investigated", "high_risk", "elevated", "watch"}
        else src_risk
        if src_risk in {"investigated", "high_risk", "elevated", "watch"}
        else ("high_risk" if is_high_risk else "none")
    )
    summary_text, summary_lang = connection.localized_summary(locale)
    is_changed, is_unavailable, state_key = _source_alert_state(connection, monitor)
    sector = getattr(connection.target, "sector", "other") or "other"
    return {
        "id": connection.slug,
        "kind": connection.kind,
        "kind_label": PREVIEW_RELATIONS.get(connection.kind, connection.kind),
        "creator": connection.source_target,
        "target": connection.target,
        "source": f"target-{connection.source_target_id}",
        "destination": f"target-{connection.target_id}",
        "source_slug": connection.source_target.slug,
        "target_slug": connection.target.slug,
        "source_name": connection.source_target.display_name,
        "target_name": connection.target.display_name,
        "sector": sector,
        "sector_label": SECTOR_LABELS.get(sector, sector),
        "source_is_target": True,
        "is_target_edge": True,
        "is_high_risk": is_high_risk,
        "risk_level": risk_level,
        "risk_label": RISK_LABELS.get(risk_level, ""),
        "risk_flag_reason": connection.risk_flag_reason,
        "status": connection.status,
        "status_label": PREVIEW_RECORD_STATUSES.get(connection.status, connection.status),
        "provenance": connection.provenance,
        "evidence_quote": connection.evidence_quote,
        "reviewed_by": connection.reviewed_by,
        "summary": summary_text,
        "summary_lang": summary_lang,
        "source_url": connection.source_url,
        "source_title": connection.source_title,
        "source_date": connection.source_date,
        "reviewed_on": connection.reviewed_on if connection.status == "reviewed" else None,
        "source_locator": connection.source_locator,
        "evidence_basis": PREVIEW_BASES.get(connection.evidence_basis),
        "disclosure": "",
        "has_disclosure": False,
        "offer": "",
        "promo_code": connection.promo_code,
        "monitor": monitor,
        "source_check": connection.source_check,
        "source_checked_at": connection.source_checked_at,
        "source_status_changed_at": connection.source_status_changed_at,
        "source_state_key": state_key,
        "source_status": PREVIEW_SOURCE_STATES.get(state_key, PREVIEW_SOURCE_STATES["manual_check"]),
        "source_changed": is_changed,
        "source_unavailable": is_unavailable,
    }


def preview_records(locale: str = "uz"):
    monitors = {
        monitor.url: monitor
        for monitor in CreatorPreviewMonitor.objects.filter(is_feed=False, enabled=True)
    }
    records = [
        record_view(connection, monitors, locale=locale)
        for connection in CreatorPreviewConnection.objects.filter(
            status__in=PUBLIC_STATUSES,
            target__merged_into__isnull=True,
        ).select_related("creator", "target")
    ]
    records.extend(
        target_record_view(connection, monitors, locale=locale)
        for connection in TargetConnection.objects.filter(
            status__in=PUBLIC_STATUSES,
            source_target__merged_into__isnull=True,
            target__merged_into__isnull=True,
        ).select_related("source_target", "target")
    )
    records.sort(key=lambda r: (r["source_date"] is not None, r["source_date"] or date.min, r["id"]), reverse=True)
    return records


def preview_query(params):
    query = {
        "q": params.get("q", "")[:120].strip(),
        "kind": params.get("kind", ""),
        "sector": params.get("sector", ""),
        "disclosure": params.get("disclosure", ""),
        "from": params.get("from", ""),
        "to": params.get("to", ""),
        "undated": params.get("undated", "1") != "0",
        "focus": params.get("focus", "")[:180],
        "risk": params.get("risk", "") in {"1", "true", "high"},
    }
    if query["kind"] and query["kind"] not in PREVIEW_RELATIONS:
        raise ValidationError({"kind": "Choose an available relationship type."})
    if query["sector"] and query["sector"] not in SECTOR_LABELS:
        raise ValidationError({"sector": "Choose an available sector."})
    if query["disclosure"] and query["disclosure"] not in {"yes", "no"}:
        raise ValidationError({"disclosure": "Choose a valid disclosure filter."})
    try:
        start = date.fromisoformat(query["from"]) if query["from"] else None
        end = date.fromisoformat(query["to"]) if query["to"] else None
        if start and start.isoformat() != query["from"] or end and end.isoformat() != query["to"]:
            raise ValueError
        if start and end and start > end:
            raise ValueError
    except ValueError as exc:
        raise ValidationError({"date": "Choose a valid, ordered date range."}) from exc
    return query


def filter_preview_records(records, query):
    term = search_key(query["q"])
    results = []
    for record in records:
        if query["focus"] and query["focus"] not in {record["source"], record["destination"]}:
            continue
        if query.get("risk") and not record.get("is_high_risk"):
            continue
        if query["kind"] and record["kind"] != query["kind"]:
            continue
        if query.get("sector") and record.get("sector") != query["sector"]:
            continue
        if query.get("disclosure") == "yes" and not record.get("has_disclosure"):
            continue
        if query.get("disclosure") == "no" and record.get("has_disclosure"):
            continue
        if term:
            haystack = search_key(
                f"{record['source_name']} {record['target_name']} {record['summary']} "
                f"{record.get('evidence_quote', '')} {record.get('promo_code', '')} {record.get('offer', '')}"
            )
            if term not in haystack:
                continue
        day = record["source_date"]
        if day is None:
            if not query["undated"]:
                continue
        else:
            if query["from"] and day.isoformat() < query["from"]:
                continue
            if query["to"] and day.isoformat() > query["to"]:
                continue
        results.append(record)
    return results


def entity_fact_strip(records: list[dict], *, self_node_id: str | None = None) -> dict[str, int]:
    """Compute neutral, verifiable 4-number fact strip for any creator or brand dossier."""
    ad_records = [r for r in records if r["kind"] in AD_KINDS]
    if self_node_id:
        counterpart_ids = {
            r["destination"] if r["source"] == self_node_id else r["source"]
            for r in records
        }
    else:
        counterpart_ids = {
            r["destination"] if not r["source_is_target"] else r["source"]
            for r in records
        }
    return {
        "total": len(records),
        "ads_total": len(ad_records),
        "disclosed": sum(1 for r in records if r["has_disclosure"]),
        "own_ventures": sum(1 for r in records if r["kind"] in OWN_VENTURE_KINDS),
        "unavailable_or_changed": sum(1 for r in records if r["source_unavailable"] or r["source_changed"]),
        "counterparts": len(counterpart_ids),
    }


def campaign_waves(records: list[dict], *, min_creators: int = 2, limit: int = 8, locale: str = "uz") -> list[dict]:
    """Return commercial brands promoted across multiple distinct creators (filtering out awards/shows)."""
    by_target: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        if rec["source_is_target"]:
            continue
        if rec["kind"] in {"award", "credit"}:
            continue
        if rec["target"].kind in {"event"}:
            continue
        by_target[rec["target_slug"]].append(rec)

    waves = []
    for slug, items in by_target.items():
        creators = {}
        for item in items:
            creators[item["source_slug"]] = item["creator"]
        if len(creators) < min_creators:
            continue
        target = items[0]["target"]
        dates = [item["source_date"] for item in items if item["source_date"]]
        disclosed_count = sum(1 for item in items if item["has_disclosure"])
        rec_count = len(items)
        disclosed_pct = round((disclosed_count / rec_count) * 100) if rec_count else 0
        creator_list = list(creators.values())
        chips = [
            {
                "name": c.display_name,
                "initials": initials_for(c.display_name),
                "slug": c.slug,
                "tone": f"t{(idx % 4) + 1}",
            }
            for idx, c in enumerate(creator_list[:4])
        ]
        # Prefer commercial brands over media shows when sorting
        is_media_show = target.kind == "media"
        waves.append({
            "target": target,
            "slug": slug,
            "name": target.display_name,
            "sector": target.sector,
            "sector_label": SECTOR_LABELS.get(target.sector, target.sector),
            "creator_count": len(creators),
            "creators": creator_list[:6],
            "creator_chips": chips,
            "extra_creators": max(0, len(creator_list) - 4),
            "record_count": rec_count,
            "disclosed_count": disclosed_count,
            "disclosed_pct": disclosed_pct,
            "disclosed_svg_w": max(0, round((disclosed_pct / 100) * 100)),
            "verdict": entity_verdict(
                target.display_name,
                {"total": rec_count, "counterparts": len(creators), "disclosed": disclosed_count, "own_ventures": 0},
                is_creator=False,
                locale=locale,
            ),
            "latest_date": max(dates) if dates else None,
            "earliest_date": min(dates) if dates else None,
            "is_media_show": is_media_show,
        })
    waves.sort(
        key=lambda w: (not w["is_media_show"], w["creator_count"], w["record_count"], w["latest_date"] or date.min),
        reverse=True,
    )
    return waves[:limit]


def homepage_signal_cards(records: list[dict], waves: list[dict]) -> dict:
    """Structured real-data payload driving the animated Design C homepage visual story frames."""
    top_wave = waves[0] if waves else None
    burst = None
    if top_wave:
        burst = {
            "brand": top_wave["name"],
            "slug": top_wave["slug"],
            "sector": str(top_wave["sector_label"]),
            "creator_count": top_wave["creator_count"],
            "record_count": top_wave["record_count"],
            "disclosed_count": top_wave["disclosed_count"],
            "creators": [c.display_name for c in top_wave["creators"][:8]],
        }

    own_pairs = []
    seen_own_creators: set[str] = set()
    for r in records:
        if r["kind"] in OWN_VENTURE_KINDS and not r["source_is_target"]:
            if r["source_slug"] not in seen_own_creators:
                seen_own_creators.add(r["source_slug"])
                own_pairs.append({"a": r["source_name"], "b": r["target_name"], "own": True})
        if len(own_pairs) >= 2:
            break
    # Fallback if only 1 distinct founder exists
    if len(own_pairs) < 2:
        for r in records:
            if r["kind"] in OWN_VENTURE_KINDS and not r["source_is_target"]:
                item = {"a": r["source_name"], "b": r["target_name"], "own": True}
                if item not in own_pairs:
                    own_pairs.append(item)
            if len(own_pairs) >= 2:
                break
    # Pick a crisp, short contrasting third-party promotion pair in the middle
    contrast_pair = None
    for r in records:
        if r["kind"] in AD_KINDS and not r["source_is_target"] and len(r["target_name"]) <= 16:
            contrast_pair = {"a": r["source_name"], "b": r["target_name"], "own": False}
            break
    if contrast_pair is None:
        for r in records:
            if r["kind"] in AD_KINDS and not r["source_is_target"]:
                contrast_pair = {"a": r["source_name"], "b": r["target_name"], "own": False}
                break
    own_visual = []
    if own_pairs:
        own_visual.append(own_pairs[0])
    if contrast_pair:
        own_visual.append(contrast_pair)
    if len(own_pairs) > 1:
        own_visual.append(own_pairs[1])

    return {
        "burst": burst,
        "own_pairs": own_visual,
    }


def sector_summary(records: list[dict]) -> list[dict]:
    """Count public targets and records per flagship sector (skipping empty sectors)."""
    rec_counts: Counter = Counter()
    target_sets: dict[str, set[str]] = defaultdict(set)
    for rec in records:
        sec = rec.get("sector", "other")
        rec_counts[sec] += 1
        target_sets[sec].add(rec["target_slug"])

    rows = []
    for slug in FLAGSHIP_SECTORS:
        if rec_counts[slug]:
            rows.append({
                "slug": slug,
                "label": SECTOR_LABELS[slug],
                "record_count": rec_counts[slug],
                "brand_count": len(target_sets[slug]),
            })
    return rows


def shared_brands_for_target(target_slug: str, records: list[dict], *, limit: int = 6) -> list[dict]:
    """2-hop overlap: brands promoted by the same creators who promoted target_slug."""
    creators_of_target = {
        rec["source_slug"]
        for rec in records
        if not rec["source_is_target"] and rec["target_slug"] == target_slug
    }
    if not creators_of_target:
        return []
    overlap: dict[str, set[str]] = defaultdict(set)
    target_objs: dict[str, CreatorPreviewTarget] = {}
    for rec in records:
        if rec["source_is_target"]:
            continue
        if rec["source_slug"] in creators_of_target and rec["target_slug"] != target_slug:
            if rec["kind"] == "award":
                continue
            overlap[rec["target_slug"]].add(rec["source_slug"])
            target_objs[rec["target_slug"]] = rec["target"]
    ranked = sorted(overlap.items(), key=lambda pair: (-len(pair[1]), target_objs[pair[0]].display_name.casefold()))
    return [
        {"target": target_objs[slug], "shared_count": len(cset), "slug": slug}
        for slug, cset in ranked[:limit]
    ]


def monthly_timeline(records: list[dict]) -> list[dict]:
    """Group dated records by YYYY-MM for visual campaign timeline strips."""
    counts: Counter = Counter()
    for rec in records:
        if rec["source_date"]:
            counts[rec["source_date"].strftime("%Y-%m")] += 1
    if not counts:
        return []
    peak = max(counts.values())
    buckets = []
    for month, count in sorted(counts.items()):
        pct = max(12, round((count / peak) * 100))
        svg_h = max(8, round((pct / 100) * 64))
        buckets.append({
            "month": month,
            "count": count,
            "pct": pct,
            "svg_h": svg_h,
            "svg_y": 64 - svg_h,
        })
    return buckets


def changed_or_vanished_records(records: list[dict]) -> list[dict]:
    """Return public records whose source URL changed or became unavailable."""
    flagged = [r for r in records if r["source_unavailable"] or r["source_changed"]]
    flagged.sort(
        key=lambda r: (
            r["source_status_changed_at"] is not None,
            r["source_date"] or date.min,
            r["id"],
        ),
        reverse=True,
    )
    return flagged


def offer_records(records: list[dict], query_text: str = "") -> list[dict]:
    """Return public records containing a documented promo code or commercial offer."""
    term = search_key(query_text)
    rows = []
    for rec in records:
        if not (rec.get("promo_code") or rec.get("offer")):
            continue
        if term:
            haystack = search_key(
                f"{rec['source_name']} {rec['target_name']} {rec.get('promo_code', '')} {rec.get('offer', '')} {rec['summary']}"
            )
            if term not in haystack:
                continue
        rows.append(rec)
    return rows


def resolve_compare_entity(token: str, records: list[dict]):
    """Resolve 'creator:<slug>' or 'brand:<slug>' into a structured comparison profile."""
    kind, _, slug = (token or "").partition(":")
    if kind == "creator" and slug:
        obj = CreatorPreviewProfile.objects.filter(pk=slug).first()
        if obj is None:
            return None
        ent_records = [r for r in records if not r["source_is_target"] and r["source_slug"] == slug]
        counterparts = {r["target_slug"]: r["target"] for r in ent_records}
        return {
            "token": f"creator:{slug}",
            "kind": "creator",
            "slug": slug,
            "name": obj.display_name,
            "subtitle": f"{obj.get_platform_display()} · @{obj.handle}",
            "records": ent_records,
            "counterparts": counterparts,
            "stats": entity_fact_strip(ent_records, self_node_id=f"creator-{slug}"),
        }
    if kind == "brand" and slug:
        obj = CreatorPreviewTarget.objects.filter(pk=slug, merged_into__isnull=True).first()
        if obj is None:
            return None
        ent_records = [
            r for r in records
            if r["target_slug"] == slug or (r["source_is_target"] and r["source_slug"] == slug)
        ]
        counterparts = {}
        for r in ent_records:
            if not r["source_is_target"] and r["target_slug"] == slug:
                counterparts[r["source_slug"]] = r["creator"]
        return {
            "token": f"brand:{slug}",
            "kind": "brand",
            "slug": slug,
            "name": obj.display_name,
            "subtitle": SECTOR_LABELS.get(obj.sector, obj.sector),
            "records": ent_records,
            "counterparts": counterparts,
            "stats": entity_fact_strip(ent_records, self_node_id=f"target-{slug}"),
        }
    return None


def map_context(locale: str = "uz"):
    """Build archival network map nodes, edges, and dynamic filters (zero empty nodes or dead presets)."""
    records = preview_records(locale=locale)
    active_creator_slugs = {r["source_slug"] for r in records if not r["source_is_target"]}
    profiles = list(CreatorPreviewProfile.objects.filter(slug__in=active_creator_slugs))
    targets = {record["target"].pk: record["target"] for record in records}
    for record in records:
        if record.get("source_is_target"):
            targets[record["creator"].pk] = record["creator"]

    by_node = defaultdict(list)
    for record in records:
        by_node[record["source"]].append(record)
        by_node[record["destination"]].append(record)

    grouped = defaultdict(list)
    for record in records:
        grouped[(record["source"], record["destination"], record["kind"])].append(record)
    links = [
        {
            "id": f"link-{source}--{target}--{kind}",
            "source": source,
            "target": target,
            "kind": kind,
            "records": items,
            "first": items[0],
            "high_risk": any(item["is_high_risk"] for item in items),
        }
        for (source, target, kind), items in grouped.items()
    ]

    nodes = [
        {
            "id": f"creator-{profile.slug}",
            "name": profile.display_name,
            "kind": "creator",
            "profile": profile,
            "risk_level": profile.risk_level,
            "platform": profile.platform,
            "handle": profile.handle,
            "specialty": profile.specialty,
            "telegram_url": f"https://t.me/s/{profile.handle}" if profile.platform == "telegram" else "",
            "telegram_handle": profile.handle if profile.platform == "telegram" else "",
            "instagram_url": profile.account_url if profile.platform == "instagram" else "",
            "instagram_handle": profile.handle if profile.platform == "instagram" else "",
            "high_risk": profile.risk_level in {"high_risk", "investigated"},
            "lookup": search_key(f"{profile.display_name} {profile.handle} {profile.specialty}"),
        }
        for profile in profiles
    ]
    nodes.extend(
        {
            "id": f"target-{target.slug}",
            "name": target.display_name,
            "kind": target.kind,
            "sector": target.sector,
            "target": target,
            "risk_level": target.risk_level,
            "platform": "",
            "handle": target.slug,
            "specialty": str(SECTOR_LABELS.get(target.sector, "")),
            "telegram_url": (target.metadata or {}).get("telegram_url", ""),
            "telegram_handle": (target.metadata or {}).get("telegram_handle", ""),
            "instagram_url": (target.metadata or {}).get("instagram_url", ""),
            "instagram_handle": (target.metadata or {}).get("instagram_handle", ""),
            "high_risk": target.risk_level in {"high_risk", "investigated"},
            "lookup": search_key(
                f"{target.display_name} {' '.join(target.aliases or [])} "
                f"{(target.metadata or {}).get('telegram_handle', '')} {(target.metadata or {}).get('instagram_handle', '')}"
            ),
        }
        for target in sorted(targets.values(), key=lambda target: target.display_name.casefold())
    )

    for node in nodes:
        node["records"] = by_node[node["id"]]
        node["initials"] = initials_for(node["name"])
        node["kind_label"] = PREVIEW_KINDS.get(node["kind"], node["kind"])
        node["counterpart_count"] = len({
            r["destination"] if r["source"] == node["id"] else r["source"]
            for r in node["records"]
        })
        node["disclosed_count"] = sum(1 for r in node["records"] if r["has_disclosure"])
        node["own_count"] = sum(1 for r in node["records"] if r["kind"] in OWN_VENTURE_KINDS)
        node["promo_count"] = sum(1 for r in node["records"] if r.get("promo_code"))
        node["is_wave_brand"] = node["kind"] != "creator" and node["counterpart_count"] >= 2
        node["url"] = (
            f"/{locale}/creators/{node['profile'].slug}"
            if node.get("profile")
            else f"/{locale}/brands/{node['target'].slug}"
        )
        dates = [r["source_date"] for r in node["records"] if r.get("source_date")]
        if dates:
            y_min, y_max = min(d.year for d in dates), max(d.year for d in dates)
            node["year_span"] = f"{y_min}–{y_max}" if y_min != y_max else str(y_min)
            node["first_date"] = min(dates).isoformat()
        else:
            node["year_span"] = ""
            node["first_date"] = ""

    kinds = Counter(node["kind"] for node in nodes)
    relations = Counter(record["kind"] for record in records)

    # Smart Uzbekistan consumer featured picks (prefer active local creator-brand records)
    uz_records = [r for r in records if not r["source_is_target"] and r["target_slug"] not in {"binance"}]
    pool = uz_records or records
    featured = []
    seen_feat_targets: set[str] = set()
    for kind in ("campaign", "promotion", "founding", "collaboration"):
        match = next(
            (r for r in pool if r["kind"] == kind and r["target_slug"] not in seen_feat_targets),
            None,
        )
        if match:
            featured.append(match)
            seen_feat_targets.add(match["target_slug"])

    dated_months = sorted({r["source_date"].strftime("%Y-%m") for r in records if r.get("source_date")})

    return {
        "nodes": nodes,
        "records": records,
        "links": links,
        "featured": featured[:4],
        "kind_counts": [(kind, label, kinds[kind]) for kind, label in PREVIEW_KINDS.items() if kinds[kind]],
        "relation_counts": [(kind, label, relations[kind]) for kind, label in PREVIEW_RELATIONS.items() if relations[kind]],
        "sector_counts": sector_summary(records),
        "high_risk_count": sum(1 for record in records if record["is_high_risk"]),
        "source_count": len({record["source_url"] for record in records}),
        "wave_brand_count": sum(1 for n in nodes if n["is_wave_brand"]),
        "own_count": sum(1 for r in records if r["kind"] in OWN_VENTURE_KINDS),
        "promo_count": sum(1 for r in records if r.get("promo_code")),
        "disclosed_count": sum(1 for r in records if r["has_disclosure"]),
        "graph": {
            "months": dated_months,
            "nodes": [
                {
                    "id": node["id"],
                    "label": node["name"],
                    "initials": node["initials"],
                    "kind": node["kind"],
                    "kind_label": str(node["kind_label"]),
                    "sector": node.get("sector", ""),
                    "sector_label": str(SECTOR_LABELS.get(node.get("sector", ""), "")) if node.get("sector") else "",
                    "risk_level": node["risk_level"],
                    "high_risk": node["high_risk"],
                    "platform": node.get("platform", ""),
                    "specialty": node.get("specialty", ""),
                    "year_span": node["year_span"],
                    "first_date": node["first_date"],
                    "record_count": len(node["records"]),
                    "counterpart_count": node["counterpart_count"],
                    "disclosed_count": node["disclosed_count"],
                    "own_count": node["own_count"],
                    "promo_count": node["promo_count"],
                    "is_wave_brand": node["is_wave_brand"],
                    "url": node["url"],
                    "degree": len({(r["source"], r["destination"]) for r in node["records"]}),
                }
                for node in nodes
            ],
            "edges": [
                {
                    "id": link["id"],
                    "source": link["source"],
                    "target": link["target"],
                    "kind": link["kind"],
                    "kind_label": str(PREVIEW_RELATIONS.get(link["kind"], link["kind"])),
                    "high_risk": link["high_risk"],
                    "is_own": link["kind"] in OWN_VENTURE_KINDS,
                    "has_disclosure": any(r["has_disclosure"] for r in link["records"]),
                    "has_promo": any(bool(r.get("promo_code")) for r in link["records"]),
                    "promo_codes": [r["promo_code"] for r in link["records"] if r.get("promo_code")],
                    "sector": link["first"].get("sector", "other"),
                    "earliest_date": min(
                        (r["source_date"].isoformat() for r in link["records"] if r.get("source_date")),
                        default="",
                    ),
                    "records": [
                        {
                            "id": r["id"],
                            "date": r["source_date"].isoformat() if r["source_date"] else "",
                            "month": r["source_date"].strftime("%Y-%m") if r["source_date"] else "",
                            "url": r["source_url"],
                            "high_risk": r["is_high_risk"],
                            "has_disclosure": r["has_disclosure"],
                            "promo_code": r.get("promo_code", ""),
                            "sector": r.get("sector", "other"),
                            "lookup": search_key(
                                f"{r['source_name']} {r['target_name']} {r['summary']} {r.get('promo_code', '')}"
                            ),
                        }
                        for r in link["records"]
                    ],
                }
                for link in links
            ],
        },
    }


def ego_graph_for_entity(entity_node_id: str, records: list[dict], *, locale: str = "uz") -> dict:
    """Compact 1-hop ego graph JSON for embedding directly on Creator and Brand dossiers."""
    filtered = [r for r in records if r["source"] == entity_node_id or r["destination"] == entity_node_id]
    node_map: dict[str, dict] = {}
    edge_groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)

    for r in filtered:
        edge_groups[(r["source"], r["destination"], r["kind"])].append(r)
        if r["source"] not in node_map:
            node_map[r["source"]] = {
                "id": r["source"],
                "label": r["source_name"],
                "initials": initials_for(r["source_name"]),
                "kind": r["creator"].kind if r["source_is_target"] else "creator",
                "platform": "" if r["source_is_target"] else r["creator"].platform,
                "focus": r["source"] == entity_node_id,
                "url": f"/{locale}/brands/{r['source_slug']}" if r["source_is_target"] else f"/{locale}/creators/{r['source_slug']}",
            }
        if r["destination"] not in node_map:
            node_map[r["destination"]] = {
                "id": r["destination"],
                "label": r["target_name"],
                "initials": initials_for(r["target_name"]),
                "kind": r["target"].kind,
                "platform": "",
                "focus": r["destination"] == entity_node_id,
                "url": f"/{locale}/brands/{r['target_slug']}",
            }

    edges = [
        {
            "id": f"e-{src}--{dst}--{kind}",
            "source": src,
            "target": dst,
            "kind": kind,
            "is_own": kind in OWN_VENTURE_KINDS,
            "has_disclosure": any(item["has_disclosure"] for item in items),
            "count": len(items),
            "label": str(PREVIEW_RELATIONS.get(kind, kind)) + (f" ×{len(items)}" if len(items) > 1 else ""),
            "url": f"/{locale}/records/{items[0]['id']}",
        }
        for (src, dst, kind), items in edge_groups.items()
    ]
    return {"nodes": list(node_map.values()), "edges": edges}


def published_responses_for(connection_slug: str, *, is_target_edge: bool = False) -> list[RecordResponse]:
    qs = RecordResponse.objects.filter(status=RecordResponse.Status.PUBLISHED)
    if is_target_edge:
        return list(qs.filter(target_connection_id=connection_slug).order_by("published_at", "created_at"))
    return list(qs.filter(creator_connection_id=connection_slug).order_by("published_at", "created_at"))
