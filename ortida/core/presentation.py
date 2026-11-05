from django.utils import timezone
from django.utils.formats import date_format

from ortida.domain.temporal import DateValue

from .i18n import LABELS, PREDICATE_LABELS


def present_revision(revision, locale="en"):
    subject, target = revision.public_subject, revision.public_object
    stage = revision.details.get("financial_stage", "not_established")
    temporal = revision.time_value
    bounds = temporal.bounds()
    financial = revision.predicate in {"promoted", "commercial_engagement"}
    unknowns = []
    if revision.predicate == "promoted":
        unknowns.append(str(LABELS["cash_unknown"] if revision.details.get("compensation_kind") == "non_cash" else LABELS["compensation_unknown"]))
    elif revision.predicate == "commercial_engagement":
        if stage != "payment_recorded":
            unknowns.append(str(LABELS["payment_completion_unknown"]))
        if not revision.details.get("money"):
            unknowns.append(str(LABELS["amount_unknown"]))
    else:
        unknowns.append(str(LABELS["scope_boundary"]))
    field_labels = {"subject": LABELS["subject"], "object": LABELS["target"], "predicate": LABELS["relationship"],
        "time": LABELS["dates"], "scope": LABELS["scope"], "details.financial_stage": LABELS["financial_stage"],
        "details.compensation_kind": LABELS["compensation"], "details.disclosure": LABELS["explicit_disclosure"],
        "details.financial_documentation": LABELS["primary_documentation"],
        "details.money": LABELS["amount"], "details.ownership_basis": LABELS["ownership_basis"], "details.share": LABELS["share"]}
    fields_in_claim = {"subject", "object", "predicate", "time", "scope"} | {f"details.{key}" for key in revision.details}
    citations = []
    for citation in revision.citations.all():
        source = citation.source
        fields = [f for f in citation.fields if f in fields_in_claim]
        citations.append({"id": str(citation.pk), "source_id": str(source.pk), "title": source.title,
            "publisher": source.publisher, "language": source.original_language, "stance": citation.stance,
            "fields": fields, "field_labels": list(dict.fromkeys(str(field_labels.get(f, f)) for f in fields)),
            "locator": citation.locator, "excerpt": citation.excerpt if citation.public_excerpt else None,
            "source_published_date": source.published_date, "source_published_label": DateValue.parse(source.published_date).label,
            "captured_at": source.captured_at.isoformat(), "captured_display": date_format(timezone.localtime(source.captured_at), "DATETIME_FORMAT"),
            "availability": source.availability,
            "original_url": source.url if source.original_inspectable and source.url.startswith("https://") else None})
    return {"id": str(revision.assertion_id), "revision_id": str(revision.pk), "reference": revision.assertion.reference,
        "revision": revision.number, "predicate": revision.predicate, "predicate_label": str(PREDICATE_LABELS[revision.predicate]),
        "subject": {"id": str(subject.pk), "name": subject.name(locale), "kind": subject.kind},
        "object": {"id": str(target.pk), "name": target.name(locale), "kind": target.kind},
        "event_label": str(LABELS["undated"]) if temporal.kind == "unknown" else temporal.label,
        "month": bounds[0].strftime("%Y-%m") if bounds else str(LABELS["undated"]),
        "temporal": revision.temporal, "scope": revision.scope, "narrative": revision.narrative,
        "financial_stage": stage if financial else None,
        "financial_label": str(LABELS["payment_unknown"] if stage == "not_established" else LABELS[stage]) if financial else None,
        "unknowns": unknowns,
        "evidence_basis": revision.details.get("evidence_basis", "direct_observation"),
        "evidence_label": str(LABELS[revision.details.get("evidence_basis", "direct_observation")]),
        "published_at": revision.published_at.isoformat(),
        "published_display": date_format(timezone.localtime(revision.published_at), "DATETIME_FORMAT"),
        "synthetic": True, "citations": citations,
    }
