from collections import Counter, defaultdict

from .i18n import PREVIEW_KINDS, PREVIEW_RELATIONS
from .identity import search_key
from .models import CreatorPreviewConnection, CreatorPreviewProfile


def record_view(connection):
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
    }


def map_context():
    connections = list(CreatorPreviewConnection.objects.select_related("creator", "target"))
    profiles = list(CreatorPreviewProfile.objects.all())
    targets = {connection.target_id: connection.target for connection in connections}
    records = [record_view(connection) for connection in connections]
    by_node = defaultdict(list)
    for record in records:
        by_node[record["source"]].append(record)
        by_node[record["destination"]].append(record)

    nodes = [
        {"id": f"creator-{profile.slug}", "name": profile.display_name, "kind": "creator",
         "profile": profile, "lookup": search_key(f"{profile.display_name} {profile.handle}")}
        for profile in profiles
    ]
    nodes.extend(
        {"id": f"target-{target.slug}", "name": target.display_name,
         "kind": target.kind, "lookup": search_key(target.display_name)}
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
        "featured": [record for record in featured if record],
        "kind_counts": [(kind, label, kinds[kind]) for kind, label in PREVIEW_KINDS.items() if kinds[kind]],
        "relation_counts": [(kind, label, relations[kind]) for kind, label in PREVIEW_RELATIONS.items() if relations[kind]],
        "source_count": len({record["source_url"] for record in records}),
        "graph": {
            "nodes": [{"id": node["id"], "label": node["name"], "kind": node["kind"],
                       "degree": len(node["records"])} for node in nodes],
            "edges": [{"id": f"record-{record['id']}", "source": record["source"], "target": record["destination"],
                       "kind": record["kind"]} for record in records],
        },
    }
