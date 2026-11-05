from collections import Counter, defaultdict
from datetime import date

from django.core.exceptions import ValidationError

from .i18n import PREVIEW_BASES, PREVIEW_KINDS, PREVIEW_RELATIONS, PREVIEW_SOURCE_STATES
from .identity import search_key
from .models import CreatorPreviewConnection, CreatorPreviewMonitor, CreatorPreviewProfile
from .preview_refresh import source_url


def record_view(connection, monitors=None):
    monitor = (monitors or {}).get(source_url(connection.source_url))
    return {
        "id": connection.slug,
        "kind": connection.kind,
        "kind_label": PREVIEW_RELATIONS[connection.kind],
        "creator": connection.creator,
        "target": connection.target,
        "source": f"creator-{connection.creator_id}",
        "destination": f"target-{connection.target_id}",
        "summary": connection.summary,
        "source_url": connection.source_url,
        "source_title": connection.source_title,
        "source_date": connection.source_date,
        "reviewed_on": connection.reviewed_on,
        "source_locator": connection.source_locator,
        "evidence_basis": PREVIEW_BASES.get(connection.evidence_basis),
        "disclosure": connection.disclosure,
        "offer": connection.offer,
        "monitor": monitor,
        "source_status": PREVIEW_SOURCE_STATES.get(monitor.status if monitor else "manual_check"),
        "source_changed": bool(monitor and monitor.baseline_hash and monitor.latest_hash != monitor.baseline_hash),
    }


def preview_records():
    monitors = {monitor.url: monitor for monitor in CreatorPreviewMonitor.objects.filter(is_feed=False, enabled=True)}
    return [record_view(connection, monitors)
            for connection in CreatorPreviewConnection.objects.select_related("creator", "target")]


def preview_query(params):
    query = {"q": params.get("q", "")[:120].strip(), "kind": params.get("kind", ""),
             "from": params.get("from", ""), "to": params.get("to", ""),
             "undated": params.get("undated", "1") != "0", "focus": params.get("focus", "")[:180]}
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
    by_node = defaultdict(list)
    for record in records:
        by_node[record["source"]].append(record)
        by_node[record["destination"]].append(record)

    grouped = defaultdict(list)
    for record in records:
        grouped[(record["source"], record["destination"], record["kind"])].append(record)
    links = [{"id": f"link-{source}--{target}--{kind}", "source": source, "target": target,
              "kind": kind, "records": items, "first": items[0]}
             for (source, target, kind), items in grouped.items()]

    nodes = [
        {"id": f"creator-{profile.slug}", "name": profile.display_name, "kind": "creator",
         "profile": profile, "lookup": search_key(f"{profile.display_name} {profile.handle}")}
        for profile in profiles
    ]
    nodes.extend(
        {"id": f"target-{target.slug}", "name": target.display_name,
         "kind": target.kind, "target": target, "lookup": search_key(target.display_name)}
        for target in sorted(targets.values(), key=lambda target: target.display_name.casefold())
    )
    for node in nodes:
        node["records"] = by_node[node["id"]]
        node["kind_label"] = PREVIEW_KINDS[node["kind"]]

    kinds = Counter(node["kind"] for node in nodes)
    relations = Counter(record["kind"] for record in records)
    featured = [next((record for record in records if record["kind"] == kind), None)
                for kind in ("campaign", "promotion", "collaboration", "credit")]
    return {
        "nodes": nodes,
        "records": records,
        "links": links,
        "featured": [record for record in featured if record],
        "kind_counts": [(kind, label, kinds[kind]) for kind, label in PREVIEW_KINDS.items() if kinds[kind]],
        "relation_counts": [(kind, label, relations[kind]) for kind, label in PREVIEW_RELATIONS.items() if relations[kind]],
        "source_count": len({record["source_url"] for record in records}),
        "graph": {
            "nodes": [{"id": node["id"], "label": node["name"], "kind": node["kind"],
                       "degree": len({(r["source"], r["destination"]) for r in node["records"]})} for node in nodes],
            "edges": [{"id": link["id"], "source": link["source"], "target": link["target"], "kind": link["kind"],
                       "records": [{"id": r["id"], "date": r["source_date"].isoformat() if r["source_date"] else "",
                                    "url": r["source_url"], "lookup": search_key(
                                        f"{r['creator'].display_name} {r['target'].display_name} {r['summary']}")}
                                   for r in link["records"]]} for link in links],
        },
    }
