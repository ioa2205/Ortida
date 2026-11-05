from collections import defaultdict

from django.core.exceptions import ValidationError

from .i18n import PREDICATE_LABELS


def graph_data(records, query, locale="en", *, node_limit=75, edge_limit=150):
    if not query.focus:
        raise ValidationError({"focus": "Select an entity for one-hop exploration."})
    if not 1 <= node_limit <= 200 or not 1 <= edge_limit <= 400:
        raise ValidationError("Graph exceeds the hard 200-node/400-edge budget.")
    entities, groups = {}, defaultdict(list)
    for revision in records:
        for entity in (revision.public_subject, revision.public_object):
            entities[str(entity.pk)] = entity
        groups[(str(revision.public_subject.pk), revision.predicate, str(revision.public_object.pk))].append(revision)
    node_ids = sorted(entities, key=lambda id: (id != query.focus, entities[id].original_name, id))[:node_limit]
    included = set(node_ids)
    edges = []
    for (subject, predicate, target), members in sorted(groups.items()):
        if subject not in included or target not in included or len(edges) >= edge_limit:
            continue
        bases = {m.details.get("evidence_basis", "direct_observation") for m in members}
        edges.append({"data": {"id": f"{subject}:{predicate}:{target}", "source": subject, "target": target,
            "label": str(PREDICATE_LABELS[predicate]), "predicate": predicate,
            "record_ids": [str(m.assertion_id) for m in members], "count": len(members),
            "evidence_basis": next(iter(bases)) if len(bases) == 1 else "mixed_evidence"}})
    nodes = [{"data": {"id": id, "label": entities[id].name(locale), "kind": entities[id].kind,
                       "focus": id == query.focus}} for id in node_ids]
    return {"nodes": nodes, "edges": edges, "total_nodes": len(entities), "total_edges": len(groups),
            "displayed_nodes": len(nodes), "displayed_edges": len(edges),
            "truncated": len(nodes) < len(entities) or len(edges) < len(groups), "depth": 1}
