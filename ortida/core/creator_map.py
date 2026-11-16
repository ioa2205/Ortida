from collections import Counter, defaultdict
from datetime import date

from django.core.exceptions import ValidationError

from .i18n import (
    PREVIEW_BASES,
    PREVIEW_KINDS,
    PREVIEW_RECORD_STATUSES,
    PREVIEW_RELATIONS,
    PREVIEW_SOURCE_STATES,
    RISK_LABELS,
)
from .identity import search_key
from .models import (
    PUBLIC_STATUSES,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    TargetConnection,
)
from .preview_refresh import source_url


def record_view(connection, monitors=None):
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
    return {
        "id": connection.slug,
        "kind": connection.kind,
        "kind_label": PREVIEW_RELATIONS[connection.kind],
        "creator": connection.creator,
        "target": connection.target,
        "source": f"creator-{connection.creator_id}",
        "destination": f"target-{connection.target_id}",
        "source_slug": connection.creator.slug,
        "target_slug": connection.target.slug,
        "source_name": connection.creator.display_name,
        "target_name": connection.target.display_name,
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
        "summary": connection.summary,
        "source_url": connection.source_url,
        "source_title": connection.source_title,
        "source_date": connection.source_date,
        "reviewed_on": connection.reviewed_on if connection.status == "reviewed" else None,
        "source_locator": connection.source_locator,
        "evidence_basis": PREVIEW_BASES.get(connection.evidence_basis),
        "disclosure": connection.disclosure,
        "offer": connection.offer,
        "monitor": monitor,
        "source_status": PREVIEW_SOURCE_STATES.get(monitor.status if monitor else "manual_check"),
        "source_changed": bool(monitor and monitor.baseline_hash and monitor.latest_hash != monitor.baseline_hash),
    }


def target_record_view(connection, monitors=None):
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
    return {
        "id": connection.slug,
        "kind": connection.kind,
        "kind_label": PREVIEW_RELATIONS[connection.kind],
        "creator": connection.source_target,
        "target": connection.target,
        "source": f"target-{connection.source_target_id}",
        "destination": f"target-{connection.target_id}",
        "source_slug": connection.source_target.slug,
        "target_slug": connection.target.slug,
        "source_name": connection.source_target.display_name,
        "target_name": connection.target.display_name,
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
        "summary": connection.summary,
        "source_url": connection.source_url,
        "source_title": connection.source_title,
        "source_date": connection.source_date,
        "reviewed_on": connection.reviewed_on if connection.status == "reviewed" else None,
        "source_locator": connection.source_locator,
        "evidence_basis": PREVIEW_BASES.get(connection.evidence_basis),
        "disclosure": "",
        "offer": "",
        "monitor": monitor,
        "source_status": PREVIEW_SOURCE_STATES.get(monitor.status if monitor else "manual_check"),
        "source_changed": bool(monitor and monitor.baseline_hash and monitor.latest_hash != monitor.baseline_hash),
    }


def preview_records():
    monitors = {monitor.url: monitor for monitor in CreatorPreviewMonitor.objects.filter(is_feed=False, enabled=True)}
    records = [
        record_view(connection, monitors)
        for connection in CreatorPreviewConnection.objects.filter(status__in=PUBLIC_STATUSES).select_related(
            "creator", "target",
        )
    ]
    records.extend(
        target_record_view(connection, monitors)
        for connection in TargetConnection.objects.filter(status__in=PUBLIC_STATUSES).select_related(
            "source_target", "target",
        )
    )
    return records


def preview_query(params):
    query = {"q": params.get("q", "")[:120].strip(), "kind": params.get("kind", ""),
             "from": params.get("from", ""), "to": params.get("to", ""),
             "undated": params.get("undated", "1") != "0", "focus": params.get("focus", "")[:180],
             "risk": params.get("risk", "") in {"1", "true", "high"}}
    if query["kind"] and query["kind"] not in PREVIEW_RELATIONS:
        raise ValidationError({"kind": "Choose an available relationship type."})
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
        if term and term not in search_key(f"{record['creator'].display_name} {record['target'].display_name} {record['summary']}"):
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


def map_context():
    profiles = list(CreatorPreviewProfile.objects.all())
    records = preview_records()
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
    links = [{"id": f"link-{source}--{target}--{kind}", "source": source, "target": target,
              "kind": kind, "records": items, "first": items[0],
              "high_risk": any(item["is_high_risk"] for item in items)}
             for (source, target, kind), items in grouped.items()]

    nodes = [
        {"id": f"creator-{profile.slug}", "name": profile.display_name, "kind": "creator",
         "profile": profile, "risk_level": profile.risk_level,
         "platform": profile.platform, "handle": profile.handle,
         "specialty": profile.specialty,
         "telegram_url": f"https://t.me/s/{profile.handle}" if profile.platform == "telegram" else "",
         "telegram_handle": profile.handle if profile.platform == "telegram" else "",
         "instagram_url": profile.account_url if profile.platform == "instagram" else "",
         "instagram_handle": profile.handle if profile.platform == "instagram" else "",
         "high_risk": profile.risk_level in {"high_risk", "investigated"},
         "lookup": search_key(f"{profile.display_name} {profile.handle} {profile.specialty}")}
        for profile in profiles
    ]
    nodes.extend(
        {"id": f"target-{target.slug}", "name": target.display_name,
         "kind": target.kind, "target": target, "risk_level": target.risk_level,
         "platform": "", "handle": target.slug,
         "specialty": target.risk_category or (target.metadata or {}).get("sector", "") or (target.metadata or {}).get("focus", ""),
         "telegram_url": (target.metadata or {}).get("telegram_url", ""),
         "telegram_handle": (target.metadata or {}).get("telegram_handle", ""),
         "instagram_url": (target.metadata or {}).get("instagram_url", ""),
         "instagram_handle": (target.metadata or {}).get("instagram_handle", ""),
         "high_risk": target.risk_level in {"high_risk", "investigated"},
         "lookup": search_key(
             f"{target.display_name} {target.risk_category} "
             f"{(target.metadata or {}).get('telegram_handle', '')} {(target.metadata or {}).get('instagram_handle', '')}"
         )}
        for target in sorted(targets.values(), key=lambda target: target.display_name.casefold())
    )
    prefix_map = {
        "creator": "CRE", "investigated": "INV", "learning_center": "EDU",
        "it_course": "CRS", "educator": "MNT", "promo_network": "NET",
        "company": "COM", "brand": "BRD", "agency": "AGY", "media": "MED",
        "public_figure": "PUB", "organization": "ORG", "event": "EVT",
    }
    for idx, node in enumerate(nodes, 1):
        node["code"] = f"{prefix_map.get(node['kind'], 'ENT')}-{idx:04d}"
        node["records"] = by_node[node["id"]]
        node["kind_label"] = PREVIEW_KINDS.get(node["kind"], node["kind"])
        node["counterpart_count"] = len({
            r["destination"] if r["source"] == node["id"] else r["source"]
            for r in node["records"]
        })
        years = [r["source_date"].year for r in node["records"] if r.get("source_date")]
        if years:
            y_min, y_max = min(years), max(years)
            node["year_span"] = f"{y_min}–{y_max}" if y_min != y_max else str(y_min)
        else:
            node["year_span"] = ""
        if not node.get("high_risk") and any(r.get("is_high_risk") for r in node["records"]):
            node["risk_alert"] = True
        else:
            node["risk_alert"] = False

    kinds = Counter(node["kind"] for node in nodes)
    relations = Counter(record["kind"] for record in records)
    featured = [next((record for record in records if record["kind"] == kind), None)
                for kind in ("high_risk_promo", "campaign", "teaches_at", "promotion", "collaboration")]
    return {
        "nodes": nodes,
        "records": records,
        "links": links,
        "featured": [record for record in featured if record][:4],
        "kind_counts": [(kind, label, kinds[kind]) for kind, label in PREVIEW_KINDS.items() if kinds[kind]],
        "relation_counts": [(kind, label, relations[kind]) for kind, label in PREVIEW_RELATIONS.items() if relations[kind]],
        "high_risk_count": sum(1 for record in records if record["is_high_risk"]),
        "source_count": len({record["source_url"] for record in records}),
        "graph": {
            "nodes": [{"id": node["id"], "label": node["name"], "kind": node["kind"],
                       "code": node["code"],
                       "risk_level": node["risk_level"], "high_risk": node["high_risk"],
                       "platform": node.get("platform", ""), "specialty": node.get("specialty", ""),
                       "year_span": node["year_span"],
                       "degree": len({(r["source"], r["destination"]) for r in node["records"]})} for node in nodes],
            "edges": [{"id": link["id"], "source": link["source"], "target": link["target"], "kind": link["kind"],
                       "kind_label": str(PREVIEW_RELATIONS.get(link["kind"], link["kind"])).upper(),
                       "high_risk": link["high_risk"],
                       "records": [{"id": r["id"], "date": r["source_date"].isoformat() if r["source_date"] else "",
                                    "url": r["source_url"], "high_risk": r["is_high_risk"],
                                    "lookup": search_key(
                                        f"{r['creator'].display_name} {r['target'].display_name} {r['summary']}")}
                                   for r in link["records"]]} for link in links],
        },
    }
