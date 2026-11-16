import csv
import hashlib
import hmac
import io
import sys
from collections import defaultdict

from django import forms
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import DatabaseError
from django.db.models import Case, Count, F, Q, Value, When
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .creator_map import filter_preview_records, map_context, preview_query, preview_records
from .graph import graph_data
from .i18n import (
    LABELS,
    LEAD_CHANNELS,
    LEAD_CUES,
    LEAD_PRIORITY,
    MEDIA_REVIEW_FILTERS,
    PREDICATE_LABELS,
    PREVIEW_KINDS,
    PREVIEW_RELATIONS,
    PREVIEW_SOURCE_STATES,
    RISK_LABELS,
    creator_preview_available,
    local_creator_preview_available,
    set_locale,
)
from .identity import search_key, visible_entities, visible_profiles_at
from .models import (
    PUBLIC_STATUSES,
    Assertion,
    CorrectionCase,
    CoverageWindow,
    CreatorPreviewCandidate,
    CreatorPreviewConnection,
    CreatorPreviewLead,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
    DatasetPublication,
    PublicationClock,
)
from .presentation import present_revision
from .preview_coverage import primary_review
from .query import ExplorerQuery, paginate, query_metadata, query_records
from .services import project_public_revisions, public_record, public_revisions


@never_cache
@require_GET
def health(request):
    try:
        ready = PublicationClock.objects.filter(pk=1).exists()
        if ready and settings.HOSTED_CREATOR_PREVIEW:
            ready = CreatorPreviewConnection.objects.filter(status__in=PUBLIC_STATUSES).exists()
    except DatabaseError:
        ready = False
    if not ready:
        return JsonResponse({"status": "unavailable"}, status=503)
    mode = "creator-preview" if settings.HOSTED_CREATOR_PREVIEW else settings.ORTIDA_MODE
    return JsonResponse({"service": "ortida", "mode": mode, "status": "ok"})


@require_GET
def home(request):
    return redirect("creator_map" if creator_preview_available(request) else "explore", locale="uz")


@require_GET
def locale_home(request, locale):
    set_locale(request, locale)
    return redirect("creator_map" if creator_preview_available(request) else "explore", locale=locale)


@require_GET
def creator_map(request, locale):
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    try:
        query = preview_query(request.GET)
    except ValidationError as exc:
        return render(request, "error.html", {"errors": exc.message_dict}, status=400)
    return render(request, "creator_map.html", {**map_context(), "preview_query": query, "creator_page": True})


@require_GET
def creator_connection(request, locale, slug):
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    record = next((record for record in preview_records() if record["id"] == slug), None)
    if record is None:
        raise Http404
    return render(request, "creator_connection.html", {"record": record, "creator_page": True})


@require_GET
def creators(request, locale):
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    profiles = CreatorPreviewProfile.objects.annotate(
        connection_count=Count("connections", filter=Q(connections__status__in=PUBLIC_STATUSES)),
    )
    platform = request.GET.get("platform", "")
    if platform in CreatorPreviewProfile.Platform.values:
        profiles = profiles.filter(platform=platform)
    term = request.GET.get("q", "")[:120].strip()
    key = search_key(term.removeprefix("@"))
    matches = [profile for profile in profiles if key in search_key(profile.display_name) or key in profile.handle.casefold()]
    return render(request, "creators.html", {"creators": matches, "creator_page": True, "term": term,
        "platform": platform, "platforms": CreatorPreviewProfile.Platform.choices})


@require_GET
def creator_detail(request, locale, slug):
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    creator = get_object_or_404(CreatorPreviewProfile.objects.prefetch_related("source_reviews"), pk=slug)
    records = [record for record in preview_records() if not record["source_is_target"] and record["creator"].pk == creator.pk]
    return render(request, "creator.html", {"creator": creator, "records": records, "creator_page": True,
        "primary_review": primary_review(creator),
        "risk_label": RISK_LABELS.get(creator.risk_level, ""),
        "content_lead_count": creator.leads.count() if local_creator_preview_available(request) else 0,
        "counterpart_count": len({record["destination"] for record in records}),
        "dated_records": [record for record in records if record["source_date"]]})


@require_GET
def creator_index(request, locale):
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    term = request.GET.get("q", "")[:120].strip()
    kind = request.GET.get("type", "")
    key = search_key(term.removeprefix("@"))
    profiles = CreatorPreviewProfile.objects.annotate(
        connection_count=Count("connections", filter=Q(connections__status__in=PUBLIC_STATUSES)),
    )
    targets = CreatorPreviewTarget.objects.select_related("parent_target").annotate(
        connection_count=Count("connections", filter=Q(connections__status__in=PUBLIC_STATUSES), distinct=True)
        + Count("outgoing_connections", filter=Q(outgoing_connections__status__in=PUBLIC_STATUSES), distinct=True)
        + Count("incoming_connections", filter=Q(incoming_connections__status__in=PUBLIC_STATUSES), distinct=True),
    )
    entities = [{"name": p.display_name, "kind": "creator", "kind_label": PREVIEW_KINDS["creator"],
                 "detail": f"@{p.handle}" + (f" · {p.specialty}" if p.specialty else ""),
                 "risk_level": p.risk_level,
                 "count": p.connection_count,
                 "url": reverse("creator", kwargs={"locale": locale, "slug": p.slug})} for p in profiles]
    entities.extend({"name": p.display_name, "kind": p.kind, "kind_label": PREVIEW_KINDS.get(p.kind, p.kind),
                     "detail": p.parent_target.display_name if p.parent_target else RISK_LABELS.get(p.risk_level, "") if p.risk_level != "none" else "",
                     "risk_level": p.risk_level,
                     "count": p.connection_count,
                     "url": reverse("creator_organization", kwargs={"locale": locale, "slug": p.slug})}
                    for p in targets)
    counts = {value: sum(entity["kind"] == value for entity in entities) for value in PREVIEW_KINDS}
    results = [entity for entity in entities if (not kind or entity["kind"] == kind)
               and key in search_key(f"{entity['name']} {entity.get('detail', '')}")]
    return render(request, "creator_index.html", {"entities": sorted(results, key=lambda e: search_key(e["name"])),
        "type_counts": [(value, label, counts[value]) for value, label in PREVIEW_KINDS.items() if counts[value]],
        "total_count": len(entities), "term": term, "entity_kind": kind, "creator_page": True})


@require_GET
def creator_organization(request, locale, slug):
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    target = get_object_or_404(CreatorPreviewTarget.objects.select_related("parent_target"), pk=slug)
    records = [
        record
        for record in preview_records()
        if record["target"].pk == target.pk or (record["source_is_target"] and record["creator"].pk == target.pk)
    ]
    return render(request, "creator_organization.html", {
        "target": target,
        "kind_label": PREVIEW_KINDS.get(target.kind, target.kind),
        "risk_label": RISK_LABELS.get(target.risk_level, ""),
        "sub_targets": list(target.sub_targets.all()),
        "records": records,
        "creator_page": True,
        "counterpart_count": len({
            record["source"] if record["target"].pk == target.pk else record["destination"]
            for record in records
        }),
        "dated_records": [record for record in records if record["source_date"]],
    })


def _csv_cell(value: object) -> str:
    """Prefix CSV cells starting with spreadsheet formula triggers."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


def _filtered_ledger_records(request):
    query = preview_query(request.GET)
    return query, filter_preview_records(preview_records(), query)


@require_GET
def creator_connections(request, locale):
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    try:
        query, records = _filtered_ledger_records(request)
    except ValidationError as exc:
        return render(request, "error.html", {"errors": exc.message_dict}, status=400)
    return render(request, "creator_connections.html", {"records": records, "preview_query": query,
        "relation_options": PREVIEW_RELATIONS, "creator_page": True})


@require_GET
def creator_connections_csv(request, locale):
    """Download filtered public connection records as CSV."""
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    try:
        _query, records = _filtered_ledger_records(request)
    except ValidationError:
        return HttpResponse("Invalid query", status=400)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "source",
            "target",
            "kind",
            "status",
            "provenance",
            "source_date",
            "reviewed_on",
            "evidence_quote",
            "source_url",
        ]
    )
    for record in records:
        writer.writerow(
            [
                _csv_cell(record["id"]),
                _csv_cell(record["source_name"]),
                _csv_cell(record["target_name"]),
                _csv_cell(record["kind"]),
                _csv_cell(record["status"]),
                _csv_cell(record["provenance"]),
                _csv_cell(record["source_date"].isoformat() if record["source_date"] else ""),
                _csv_cell(record["reviewed_on"].isoformat() if record["reviewed_on"] else ""),
                _csv_cell(record["evidence_quote"]),
                _csv_cell(record["source_url"]),
            ]
        )

    response = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="connections.csv"'
    return response


@require_GET
def explore(request, locale):
    set_locale(request, locale)
    if creator_preview_available(request) and "pytest" not in sys.modules and not request.GET:
        return redirect("creator_map", locale=locale)
    try:
        query = ExplorerQuery.parse(request.GET)
        all_records = query_records(query)
        records, next_cursor = paginate(all_records, query)
        view = request.GET.get("view", "list")
        if view not in {"list", "map", "timeline"}:
            raise ValidationError({"view": "Choose list, map or timeline."})
    except ValidationError as exc:
        return render(request, "error.html", {"errors": exc.message_dict}, status=400)
    rows = [present_revision(r, locale) for r in records]
    selected = next((r for r in rows if r["id"] == request.GET.get("selected")), rows[0] if rows else None)
    groups = defaultdict(list)
    for row in rows:
        key = row["published_at"][:7] if query.date_mode == "published" else row["month"]
        groups[key].append(row)
    graph = graph_data(all_records, query, locale) if view == "map" and query.focus else None
    entities = visible_profiles_at(query.dataset_version).filter(pk=F("resolved_id")).order_by("original_name")
    return render(request, "explore.html", {"query": query, "rows": rows, "total": len(all_records),
        "view": view, "spotlight": selected, "timeline_groups": list(groups.items()), "graph": graph,
        "entities": [{"id": str(e.pk), "name": e.name(locale), "kind": e.kind} for e in entities],
        "predicate_options": PREDICATE_LABELS, "basis_options": {key: LABELS[key] for key in ("direct_observation", "explicit_disclosure", "primary_documentation")},
        "meta": query_metadata(query), "next_cursor": next_cursor})


@never_cache
@require_GET
def entity_detail(request, locale, entity_id):
    set_locale(request, locale)
    params = request.GET.copy()
    params["focus"] = str(entity_id)
    try:
        query = ExplorerQuery.parse(params)
    except ValidationError as exc:
        return render(request, "error.html", {"errors": exc.message_dict}, status=400)
    entity = get_object_or_404(visible_profiles_at(query.dataset_version), pk=entity_id)
    if entity.resolved_id != entity.pk:
        destination = reverse("entity", kwargs={"locale": locale, "entity_id": entity.resolved_id})
        if request.GET:
            destination += f"?{request.GET.urlencode()}"
        return redirect(destination)
    records = query_records(query)
    return render(request, "profile.html", {"entity": entity, "entity_name": entity.name(locale),
        "rows": [present_revision(r, locale) for r in records], "meta": query_metadata(query),
        "windows": entity.coverage_windows.all()})


@require_GET
def record_detail(request, locale, assertion_id, number=None):
    set_locale(request, locale)
    public_assertion = Assertion.objects.filter(pk=assertion_id, revisions__publication__isnull=False).distinct().first()
    if public_assertion and public_assertion.restricted:
        return render(request, "restricted.html", {"reference": public_assertion.reference}, status=410)
    version = None
    if number is not None:
        publication = DatasetPublication.objects.filter(revision__assertion_id=assertion_id, revision__number=number).first()
        if not publication:
            raise Http404
        version = publication.version
    revision = public_record(assertion_id, version)
    if revision is None:
        raise Http404
    return render(request, "record.html", {"row": present_revision(revision, locale), "historical": number is not None,
        "history": DatasetPublication.objects.filter(revision__assertion_id=assertion_id).order_by("version").select_related("revision")})


@require_GET
def source_detail(request, locale, source_id):
    set_locale(request, locale)
    records = project_public_revisions(public_revisions().filter(citations__source_id=source_id).distinct())
    rows = [present_revision(r, locale) for r in records]
    citations = {c["id"]: c for row in rows for c in row["citations"] if c["source_id"] == str(source_id)}
    if not citations:
        raise Http404
    return render(request, "source.html", {"citations": list(citations.values()), "rows": rows})


@require_GET
def coverage(request, locale):
    set_locale(request, locale)
    if creator_preview_available(request):
        records = preview_records()
        known = {record["source_url"] for record in records}
        monitors = list(CreatorPreviewMonitor.objects.filter(enabled=True).select_related("creator"))
        for monitor in monitors:
            monitor.status_label = PREVIEW_SOURCE_STATES.get(monitor.status, PREVIEW_SOURCE_STATES["unchecked"])
        data = {"creator_page": True, "records": records,
            "creator_count": CreatorPreviewProfile.objects.count(), "target_count": CreatorPreviewTarget.objects.count(),
            "source_count": len(known), "monitors": monitors,
            "manual_records": [record for record in records if not record["monitor"]]}
        if local_creator_preview_available(request):
            data["candidates"] = CreatorPreviewCandidate.objects.exclude(url__in=known).select_related(
                "monitor__creator").order_by("-source_date")
            data["content_lead_count"] = CreatorPreviewLead.objects.count()
        return render(request, "creator_coverage.html", data)
    windows = CoverageWindow.objects.filter(entity_id__in=visible_entities(), is_synthetic=True).select_related("entity")
    return render(request, "coverage.html", {"windows": windows})


@never_cache
@require_GET
def creator_account_coverage(request, locale):
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    profiles = CreatorPreviewProfile.objects.prefetch_related("source_reviews")
    page = Paginator(profiles, 20).get_page(request.GET.get("page"))
    accounts = [(profile, primary_review(profile)) for profile in page]
    return render(request, "creator_account_coverage.html", {"creator_page": True, "page": page, "accounts": accounts})


@never_cache
@require_GET
def creator_content_leads(request, locale):
    if not local_creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    creator_id = request.GET.get("creator", "")
    priority = request.GET.get("priority", "")
    media_review = request.GET.get("media", "")
    profiles = CreatorPreviewProfile.objects.all()
    if ((creator_id and not profiles.filter(pk=creator_id).exists()) or (priority and priority not in LEAD_PRIORITY)
            or (media_review and media_review not in MEDIA_REVIEW_FILTERS)):
        return render(request, "error.html", {"errors": {LABELS["filters"]: [LABELS["error"]]},
                                              "creator_page": True,
                                              "recovery_url": reverse("creator_content_leads", kwargs={"locale": locale})},
                      status=400)
    queue = CreatorPreviewLead.objects.select_related("creator", "inference").order_by(
        Case(When(priority="review_first", then=Value(0)), When(priority="possible", then=Value(1)), default=Value(2)),
        "-checked_at", "-pk",
    )
    if creator_id:
        queue = queue.filter(creator_id=creator_id)
    if priority:
        queue = queue.filter(priority=priority)
    if media_review == "needed":
        queue = queue.filter(media_review__in=["unknown", "pending", "partial"])
    elif media_review:
        queue = queue.filter(media_review=media_review)
    page = Paginator(queue, 25).get_page(request.GET.get("page"))
    slugs = {slug for lead in page for cue in lead.cues for slug in cue["targets"]}
    targets = CreatorPreviewTarget.objects.in_bulk(slugs)
    for lead in page:
        lead.channel_labels = [LEAD_CHANNELS[channel] for channel in lead.channels]
        lead.priority_label = LEAD_PRIORITY[lead.priority]
        for cue in lead.cues:
            cue["label"] = LEAD_CUES[cue["kind"]]
            cue["channel_label"] = LEAD_CHANNELS[cue["channel"]]
            cue["matched_targets"] = [targets[slug] for slug in cue["targets"] if slug in targets]
    return render(request, "creator_content_leads.html", {"creator_page": True, "page": page,
        "profiles": profiles, "selected_creator": creator_id, "selected_priority": priority,
        "selected_media": media_review, "media_filters": MEDIA_REVIEW_FILTERS.items(),
        "priorities": LEAD_PRIORITY.items()})


@require_GET
def methodology(request, locale):
    set_locale(request, locale)
    if creator_preview_available(request):
        return render(request, "creator_methodology.html", {"creator_page": True})
    return render(request, "methodology.html")


class CorrectionForm(forms.Form):
    disputed_field = forms.ChoiceField(label=_("Disputed field"), choices=[("identity", _("Identity / account")), ("meaning", _("Relationship / compensation")), ("date", _("Date / scope")), ("evidence", _("Evidence / rights")), ("other", _("Other"))])
    explanation = forms.CharField(label=_("Explanation"), min_length=20, max_length=2000, widget=forms.Textarea(attrs={"rows": 6}))


def session_hash(request):
    if not request.session.session_key:
        request.session.create()
    return hmac.new(settings.SECRET_KEY.encode(), request.session.session_key.encode(), hashlib.sha256).hexdigest()


@require_http_methods(["GET", "POST"])
def correction(request, locale, assertion_id):
    set_locale(request, locale)
    revision = public_record(assertion_id)
    if revision is None:
        raise Http404
    form = CorrectionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        owner_hash = session_hash(request)
        address_hash = hmac.new(settings.SECRET_KEY.encode(), request.META.get("REMOTE_ADDR", "unknown").encode(), hashlib.sha256).hexdigest()
        rate_limited = False
        for identifier in (owner_hash, address_hash):
            bucket = f"case:{identifier}:{timezone.now().strftime('%Y%m%d%H')}"
            cache.add(bucket, 0, 3600)
            rate_limited |= cache.incr(bucket) > 5
        if rate_limited:
            return render(request, "error.html", {"errors": {"request": ["Please try again after this hour; your form was not submitted."]}}, status=429)
        case = CorrectionCase.objects.create(assertion=revision.assertion, session_hash=owner_hash, **form.cleaned_data)
        return redirect("receipt", locale=locale, case_id=case.pk)
    return render(request, "correction.html", {"form": form, "row": present_revision(revision, locale)})


@require_GET
def receipt(request, locale, case_id):
    set_locale(request, locale)
    if not request.session.session_key:
        raise Http404
    case = get_object_or_404(CorrectionCase, pk=case_id, session_hash=session_hash(request))
    return render(request, "receipt.html", {"case": case})
