from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from ortida.domain.temporal import DateValue

from .i18n import LABELS, PREDICATE_LABELS


def public_details(revision):
    """Expose only the typed attributes that belong to the published predicate."""
    allowed = {
        "promoted": {"promotion_signals", "compensation_kind", "disclosure"},
        "commercial_engagement": {"compensation_kind", "disclosure", "financial_documentation", "money"},
        "owns_equity_in": {"ownership_basis", "share", "share_class"},
        "public_ad_contract": {"contract_id", "procurement_stage"},
    }.get(revision.predicate, set())
    details = {key: value for key, value in revision.details.items() if key in allowed}
    if details.get("money") is not None:
        details["money"] = {key: details["money"][key] for key in ("amount", "currency", "value_type", "vat")}
    return details


def detail_facts(details):
    facts = []
    compensation = details.get("compensation_kind", "unknown")
    if compensation != "unknown":
        labels = {"unspecified_commercial": _("Commercial consideration unspecified"), "non_cash": _("Non-cash"),
                  "cash": _("Cash"), "mixed": _("Cash and non-cash")}
        facts.append({"label": str(LABELS["compensation"]), "value": labels[compensation]})
    for key, label in (("disclosure", LABELS["explicit_disclosure"]),
                       ("financial_documentation", LABELS["primary_documentation"]),
                       ("share_class", _("Share class")), ("contract_id", _("Contract or lot identifier"))):
        if details.get(key):
            facts.append({"label": str(label), "value": details[key]})
    money = details.get("money")
    if money:
        vat = {"included": _("VAT included"), "excluded": _("VAT excluded"), "unknown": _("VAT not established"),
               "not_applicable": _("VAT not applicable")}
        facts.append({"label": str(LABELS["amount"]), "value": f"{money['amount']} {money['currency']} · {vat[money['vat']]}"})
    if details.get("ownership_basis"):
        basis = {"registered": _("Registered shareholder"), "beneficial": _("Beneficial ownership")}
        facts.append({"label": str(LABELS["ownership_basis"]), "value": basis[details["ownership_basis"]]})
        facts.append({"label": str(LABELS["share"]), "value":
                      f"{details['share']}%" if details.get("share") is not None else _("Share not established")})
    if details.get("procurement_stage"):
        stage = {"awarded": _("Award recorded"), "executed": _("Contract executed"), "amended": _("Contract amended"),
                 "cancelled": _("Contract cancelled"), "payment_recorded": str(LABELS["payment_recorded"])}
        facts.append({"label": _("Procurement stage"), "value": stage[details["procurement_stage"]]})
    return facts


def present_revision(revision, locale="en"):
    subject, target = revision.public_subject, revision.public_object
    stage = revision.details.get("financial_stage", "not_established")
    temporal = revision.time_value
    bounds = temporal.bounds()
    financial = revision.predicate in {"promoted", "commercial_engagement"}
    details = public_details(revision)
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
        "details.money": LABELS["amount"], "details.ownership_basis": LABELS["ownership_basis"], "details.share": LABELS["share"],
        "details.share_class": _("Share class"), "details.contract_id": _("Contract or lot identifier"),
        "details.procurement_stage": _("Procurement stage")}
    fields_in_claim = {"subject", "object", "predicate", "time", "scope", "details.evidence_basis"} | {f"details.{key}" for key in details}
    if financial:
        fields_in_claim.add("details.financial_stage")
    citations = []
    for citation in revision.citations.all():
        source = citation.source
        fields = [f for f in citation.fields if f in fields_in_claim]
        stances = {"supports": _("Supporting evidence"), "contradicts": _("Contradicting evidence"), "context": _("Context")}
        availability = {"available": _("Available"), "changed": _("Changed · review needed"), "unavailable": _("Unavailable"),
                        "access_restricted": _("Access limited"), "not_rechecked": _("Unchecked")}
        citations.append({"id": str(citation.pk), "source_id": str(source.pk), "title": source.title,
            "publisher": source.publisher, "language": source.original_language, "stance": citation.stance,
            "stance_label": stances[citation.stance], "availability_label": availability.get(source.availability, _("Unchecked")),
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
        "details": details, "detail_facts": detail_facts(details),
        "evidence_basis": revision.details.get("evidence_basis", "direct_observation"),
        "evidence_label": str(LABELS[revision.details.get("evidence_basis", "direct_observation")]),
        "published_at": revision.published_at.isoformat(),
        "published_display": date_format(timezone.localtime(revision.published_at), "DATETIME_FORMAT"),
        "synthetic": True, "citations": citations,
    }
