import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID

from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from ortida.domain.taxonomy import PREDICATES

from .identity import alias_targets_at, name_matches, search_key, visible_profiles_at
from .models import DatasetPublication, PublicationClock
from .services import project_public_revisions, public_revisions

FACETS = {
    "entity_kind": {"person", "brand", "product", "organization"}, "predicate": set(PREDICATES),
    "evidence_basis": {"direct_observation", "explicit_disclosure", "primary_documentation"},
    "compensation_kind": {"unknown", "unspecified_commercial", "non_cash", "cash", "mixed"},
    "financial_stage": {"not_established", "fee_agreed", "payment_recorded"},
    "dispute": {"none", "open", "resolved"},
    "source_availability": {"available", "changed", "unavailable", "access_restricted", "not_rechecked"},
}


@dataclass
class ExplorerQuery:
    q: str = ""
    focus: str = ""
    start: date | None = None
    end: date | None = None
    date_mode: str = "event"
    date_match: str = "possible"
    include_undated: bool = False
    dataset_version: int = 0
    sort: str = "event"
    limit: int = 50
    cursor: str = ""
    facets: dict = field(default_factory=dict)

    @classmethod
    def parse(cls, params):
        clock = PublicationClock.objects.get(pk=1)
        errors = {}
        allowed = {*FACETS, "q", "focus", "from", "to", "date_mode", "date_match", "include_undated", "dataset_version", "sort", "limit", "cursor", "view", "selected", "locale", "timezone"}
        for key in params:
            if key not in allowed:
                errors[key] = "Unsupported filter; no silent reinterpretation."
            if key not in FACETS and len(params.getlist(key)) > 1:
                errors[key] = "This filter accepts a single value."
        result = cls(q=params.get("q", "").strip(), focus=params.get("focus", ""), cursor=params.get("cursor", ""))
        if len(result.q) > 240 or len(result.cursor) > 2000:
            errors["q"] = "Query/cursor exceeds its size limit."
        if result.focus:
            try:
                result.focus = str(UUID(result.focus))
            except ValueError:
                errors["focus"] = "Invalid entity ID."
        for key, attr in (("from", "start"), ("to", "end")):
            if params.get(key):
                try:
                    raw = params[key]
                    if len(raw) != 10:
                        raise ValueError
                    parsed = date.fromisoformat(raw)
                    if parsed.isoformat() != raw:
                        raise ValueError
                    setattr(result, attr, parsed)
                except ValueError:
                    errors[key] = "Use an ISO calendar date."
        if result.start and result.end and result.start > result.end:
            errors["to"] = "End date must be on or after start date."
        for key, options, default in (("date_mode", {"event", "published"}, "event"), ("date_match", {"possible", "definite"}, "possible"), ("sort", {"event", "published", "relevance"}, "event")):
            value = params.get(key, default)
            if value not in options:
                errors[key] = "Invalid choice."
            setattr(result, key, value)
        undated = params.get("include_undated", "false")
        if undated not in {"true", "false"}:
            errors["include_undated"] = "Use true or false."
        result.include_undated = undated == "true"
        if params.get("timezone", "Asia/Tashkent") != "Asia/Tashkent":
            errors["timezone"] = "This implementation currently supports Asia/Tashkent only."
        try:
            version = params.get("dataset_version", "latest")
            result.dataset_version = clock.version if version == "latest" else int(version)
            result.limit = int(params.get("limit", "50"))
            if not 0 <= result.dataset_version <= clock.version or not 1 <= result.limit <= 100:
                raise ValueError
        except ValueError:
            errors["dataset_version"] = "Version or page limit is outside the allowed range."
        for facet, options in FACETS.items():
            values = sorted(set(v for v in params.getlist(facet) if v))
            if not set(values).issubset(options):
                errors[facet] = "Invalid filter choice."
            if values:
                result.facets[facet] = values
        if errors:
            raise ValidationError(errors)
        if result.focus:
            resolved = visible_profiles_at(result.dataset_version).filter(pk=result.focus).values_list("resolved_id", flat=True).first()
            if resolved:
                result.focus = str(resolved)
        return result

    def normalized(self):
        return {"q": self.q, "focus": self.focus, "from": self.start.isoformat() if self.start else None,
                "to": self.end.isoformat() if self.end else None, "date_mode": self.date_mode,
                "date_match": self.date_match, "include_undated": self.include_undated,
                "dataset_version": self.dataset_version, "sort": self.sort, **self.facets}

    @property
    def query_hash(self):
        return hashlib.sha256(json.dumps(self.normalized(), sort_keys=True).encode()).hexdigest()[:24]


def query_records(query):
    records = public_revisions(query.dataset_version)
    if query.focus:
        records = records.filter(Q(resolved_subject_id=query.focus) | Q(resolved_object_id=query.focus))
    records = project_public_revisions(records)
    selected = []
    term = search_key(query.q)
    alias_targets = alias_targets_at(query.dataset_version, term) if term else set()
    for revision in records:
        if term and not (
            term in search_key(revision.assertion.reference)
            or name_matches(term, revision.public_subject)
            or name_matches(term, revision.public_object)
            or revision.public_subject.pk in alias_targets or revision.public_object.pk in alias_targets
        ):
            continue
        citations = list(revision.citations.all())
        matches = True
        for facet, values in query.facets.items():
            if facet == "predicate":
                matches &= revision.predicate in values
            elif facet == "entity_kind":
                matches &= revision.subject.kind in values or revision.object.kind in values
            elif facet == "source_availability":
                matches &= any(c.source.availability in values for c in citations)
            else:
                default = "none" if facet == "dispute" else "unknown" if facet == "compensation_kind" else "not_established" if facet == "financial_stage" else "direct_observation"
                matches &= revision.details.get(facet, default) in values
        if not matches:
            continue
        if query.date_mode == "event":
            if not revision.time_value.matches(query.start, query.end, query.include_undated, query.date_match == "definite"):
                continue
        elif query.start or query.end:
            events = DatasetPublication.objects.filter(revision__assertion=revision.assertion, version__lte=query.dataset_version)
            if not any((query.start is None or timezone.localtime(event.created_at).date() >= query.start)
                       and (query.end is None or timezone.localtime(event.created_at).date() <= query.end) for event in events):
                continue
        selected.append(revision)
    if query.sort == "published":
        selected.sort(key=lambda r: (r.publication.version, str(r.pk)), reverse=True)
    elif query.sort == "relevance" and term:
        selected.sort(key=lambda r: (search_key(r.public_subject.original_name) != term and search_key(r.public_object.original_name) != term, r.assertion.reference))
    else:
        selected.sort(key=lambda r: (r.time_value.bounds() is None, -(r.time_value.bounds()[0].toordinal()) if r.time_value.bounds() else 0, r.assertion.reference))
    return selected


def paginate(records, query):
    offset = 0
    if query.cursor:
        try:
            cursor = signing.loads(query.cursor, salt="ortida.explorer.cursor", max_age=86400)
            if cursor["query"] != query.query_hash or cursor["version"] != query.dataset_version or type(cursor["offset"]) is not int or cursor["offset"] < 0:
                raise ValueError
            offset = cursor["offset"]
        except (signing.BadSignature, ValueError, KeyError, TypeError) as exc:
            raise ValidationError({"cursor": "Cursor expired, invalid or belongs to another query; restart pagination."}) from exc
    page = records[offset:offset + query.limit]
    next_cursor = signing.dumps({"query": query.query_hash, "version": query.dataset_version, "offset": offset + query.limit}, salt="ortida.explorer.cursor") if offset + query.limit < len(records) else None
    return page, next_cursor


def query_metadata(query):
    return {"dataset_version": query.dataset_version, "methodology_version": "1.0",
            "restriction_epoch": PublicationClock.objects.get(pk=1).restriction_epoch,
            "query_hash": query.query_hash, "normalized_filters": query.normalized(),
            "generated_at": datetime.now(tz=timezone.get_current_timezone()).isoformat(),
            "coverage": {"mode": "synthetic", "market_completeness": None},
            "warnings": ["Fictional demonstration records. No real-world claim or platform-wide coverage."]}
