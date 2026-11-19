"""Staff review queue: connections triage, target merge tool, public tips, and official replies."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import review
from .admin_dashboard import admin_dashboard_authorized
from .i18n import set_locale
from .models import (
    CreatorPreviewConnection,
    CreatorPreviewTarget,
    PublicSubmission,
    RecordResponse,
    TargetConnection,
)

STATUS_TABS = ("candidate", "reviewed", "accepted", "rejected", "all")
PROVENANCES = ("human", "seed", "rules", "model", "tip")
PAGE_SIZES = (25, 50, 100)
KIND_LABELS = dict(CreatorPreviewConnection.Kind.choices)
MAX_ITEMS_PER_DECISION = 500


@dataclass(frozen=True)
class Filters:
    status: str = "candidate"
    table: str = "all"
    provenance: str = ""
    kind: str = ""
    entity: str = ""
    q: str = ""
    sort: str = "oldest"
    per_page: int = 50
    page: int = 1

    @classmethod
    def from_params(cls, params) -> Filters:
        def _int(name: str, default: int) -> int:
            try:
                return int(params.get(name, default))
            except (TypeError, ValueError):
                return default

        per_page = _int("per_page", 50)
        return cls(
            status=params.get("status") if params.get("status") in STATUS_TABS else "candidate",
            table=params.get("table") if params.get("table") in ("creator", "target") else "all",
            provenance=params.get("provenance") if params.get("provenance") in PROVENANCES else "",
            kind=params.get("kind") if params.get("kind") in KIND_LABELS else "",
            entity=(params.get("entity") or "").strip()[:100],
            q=(params.get("q") or "").strip()[:120],
            sort="newest" if params.get("sort") == "newest" else "oldest",
            per_page=per_page if per_page in PAGE_SIZES else 50,
            page=max(1, _int("page", 1)),
        )

    def query(self, **changes) -> str:
        values = {**self.__dict__, **changes}
        defaults = Filters().__dict__
        return urlencode({k: v for k, v in values.items() if v != defaults[k]})


def _filtered_rows(f: Filters) -> list:
    creator_qs = CreatorPreviewConnection.objects.select_related("creator", "target")
    target_qs = TargetConnection.objects.select_related("source_target", "target")
    if f.status != "all":
        creator_qs = creator_qs.filter(status=f.status)
        target_qs = target_qs.filter(status=f.status)
    if f.provenance:
        creator_qs = creator_qs.filter(provenance=f.provenance)
        target_qs = target_qs.filter(provenance=f.provenance)
    if f.kind:
        creator_qs = creator_qs.filter(kind=f.kind)
        target_qs = target_qs.filter(kind=f.kind)
    if f.entity:
        creator_qs = creator_qs.filter(Q(creator_id=f.entity) | Q(target_id=f.entity))
        target_qs = target_qs.filter(Q(source_target_id=f.entity) | Q(target_id=f.entity))
    if f.q:
        text = (
            Q(summary__icontains=f.q) | Q(evidence_quote__icontains=f.q)
            | Q(slug__icontains=f.q) | Q(source_url__icontains=f.q) | Q(target__display_name__icontains=f.q)
        )
        creator_qs = creator_qs.filter(text | Q(creator__display_name__icontains=f.q))
        target_qs = target_qs.filter(text | Q(source_target__display_name__icontains=f.q))
    rows = []
    if f.table != "target":
        rows += [("creator", row) for row in creator_qs]
    if f.table != "creator":
        rows += [("target", row) for row in target_qs]
    dated = sorted(
        (item for item in rows if item[1].source_date),
        key=lambda item: (item[1].source_date, item[1].slug),
        reverse=f.sort == "newest",
    )
    undated = sorted((item for item in rows if not item[1].source_date), key=lambda item: item[1].slug)
    return dated + undated


def _names(target) -> list[str]:
    return [n.casefold() for n in [target.display_name, *(target.aliases or [])] if n and len(n) >= 3]


def _checks(row, table: str = "creator") -> list[dict[str, str]]:
    from . import relation_rules

    checks = []
    quote = (row.evidence_quote or "").casefold()
    if not quote:
        checks.append({"level": "bad", "text": "No quote saved"})
    elif not any(name in quote for name in _names(row.target)):
        checks.append({"level": "bad", "text": f"Quote doesn't name {row.target.display_name}"})
    if table == "creator" and not relation_rules.kind_allowed(row.kind, row.target.kind):
        checks.append({"level": "bad", "text": f"Incompatible kind ({row.kind} -> {row.target.kind})"})
    if not (row.summary_uz or "").strip() or not (row.summary_ru or "").strip():
        checks.append({"level": "info", "text": "Needs UZ/RU summary"})
    source_check = row.source_check or "unchecked"
    if source_check == "quote_found":
        checks.append({"level": "good", "text": "Quote found on source"})
    elif source_check == "target_named":
        checks.append({"level": "good", "text": "Source names the organization"})
    elif source_check == "not_found":
        checks.append({"level": "bad", "text": "Source no longer shows it"})
    elif source_check == "unsupported":
        checks.append({"level": "info", "text": "Source can't be auto-checked"})
    else:
        checks.append({"level": "info", "text": "Source not re-checked"})
    return checks


def _serialize(table: str, row, locale: str) -> dict[str, object]:
    if table == "creator":
        source_name = row.creator.display_name
        source_page = reverse("creator", kwargs={"locale": locale, "slug": row.creator_id})
    else:
        source_name = row.source_target.display_name
        source_page = reverse("brand", kwargs={"locale": locale, "slug": row.source_target_id})
    return {
        "key": f"{table}:{row.slug}",
        "table": table,
        "slug": row.slug,
        "source_name": source_name,
        "source_page": source_page,
        "target_name": row.target.display_name,
        "target_page": reverse("brand", kwargs={"locale": locale, "slug": row.target_id}),
        "kind": row.kind,
        "kind_label": KIND_LABELS.get(row.kind, row.kind),
        "provenance": row.provenance,
        "status": row.status,
        "status_label": review.STATUS_LABELS.get(row.status, row.status),
        "reviewed_by": row.reviewed_by,
        "source_date": row.source_date,
        "source_url": row.source_url,
        "source_host": urlsplit(row.source_url).netloc.removeprefix("www."),
        "evidence_quote": row.evidence_quote,
        "summary": row.summary,
        "checks": _checks(row, table=table),
    }


def _top_entities(limit: int = 12) -> list[dict[str, object]]:
    counts: Counter = Counter()
    names: dict[str, str] = {}
    for row in CreatorPreviewConnection.objects.filter(status="candidate").select_related("target"):
        counts[row.target_id] += 1
        names[row.target_id] = row.target.display_name
    for row in TargetConnection.objects.filter(status="candidate").select_related("source_target", "target"):
        for target in {row.source_target, row.target}:
            counts[target.slug] += 1
            names[target.slug] = target.display_name
    return [{"slug": slug, "name": names[slug], "count": n} for slug, n in counts.most_common(limit)]


def _update_payload(row, table: str) -> dict[str, object]:
    return {
        "key": f"{table}:{row.slug}",
        "status": row.status,
        "status_label": review.STATUS_LABELS.get(row.status, row.status),
        "reviewed_by": row.reviewed_by,
    }


def _safe_next(request, fallback: str) -> str:
    target = request.POST.get("next") or ""
    if target.startswith(fallback) and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return fallback


def _redirect_with_notice(request, locale: str, message: str, anchor: str = "queue"):
    base = reverse("admin_review", kwargs={"locale": locale})
    target = _safe_next(request, base)
    return redirect(f"{target}{'&' if '?' in target else '?'}{urlencode({'notice': message})}#{anchor}")


def _decide(request, locale: str):
    wants_json = "application/json" in request.headers.get("Accept", "")

    def fail(message: str, status: int):
        if wants_json:
            return JsonResponse({"error": message}, status=status)
        return HttpResponse(message, status=status)

    if not request.user.is_authenticated:
        return fail("Sign in to record a review decision.", 403)

    action_type = request.POST.get("action_type", "connection")

    if action_type == "merge_targets":
        dup = request.POST.get("duplicate_slug", "").strip()
        surv = request.POST.get("survivor_slug", "").strip()
        try:
            res = review.merge_targets(dup, surv, request.user)
        except ValueError as exc:
            return fail(str(exc), 400)
        msg = (
            f"Merged '{dup}' into '{surv}' "
            f"(moved {res['moved_creator_connections'] + res['moved_target_connections']} links)."
        )
        return _redirect_with_notice(request, locale, msg, anchor="merge-tool")

    if action_type == "moderate_submission":
        try:
            review.moderate_submission(request.POST.get("submission_id"), request.POST.get("decision", ""), request.user)
        except ValueError as exc:
            return fail(str(exc), 400)
        return _redirect_with_notice(request, locale, "Updated public submission.", anchor="community-tips")

    if action_type == "moderate_response":
        try:
            review.moderate_response(request.POST.get("response_id"), request.POST.get("decision", ""), request.user)
        except ValueError as exc:
            return fail(str(exc), 400)
        return _redirect_with_notice(request, locale, "Updated record response.", anchor="community-replies")

    decision = request.POST.get("decision", "")
    items = []
    for key in request.POST.getlist("item")[:MAX_ITEMS_PER_DECISION]:
        table, _, slug = key.partition(":")
        items.append((table, slug))
    if not items:
        return fail("Select at least one connection.", 400)
    try:
        rows = review.decide_many(items, decision, request.user)
    except ValueError as exc:
        return fail(str(exc), 400)

    verb = {"accept": "Accepted", "reject": "Rejected", "reopen": "Moved back to waiting"}[decision]
    message = f"{verb}: {len(rows)} connection{'s' if len(rows) != 1 else ''}."
    if wants_json:
        return JsonResponse({
            "message": message,
            "updated": [_update_payload(row, table) for row, (table, _) in zip(rows, items, strict=True)],
            "counts": review.status_counts(),
        })
    return _redirect_with_notice(request, locale, message, anchor="queue")


@never_cache
@require_http_methods(["GET", "POST"])
def review_queue_view(request, locale):
    """Unified staff moderation workspace: connections, target merges, tips, and replies."""
    if not admin_dashboard_authorized(request):
        raise Http404
    set_locale(request, locale)
    if request.method == "POST":
        return _decide(request, locale)

    f = Filters.from_params(request.GET)
    rows = _filtered_rows(f)
    total = len(rows)
    pages = max(1, -(-total // f.per_page))
    page = min(f.page, pages)
    start = (page - 1) * f.per_page
    items = [_serialize(table, row, locale) for table, row in rows[start:start + f.per_page]]
    kinds_in_use = sorted(
        set(CreatorPreviewConnection.objects.values_list("kind", flat=True))
        | set(TargetConnection.objects.values_list("kind", flat=True))
    )
    counts = review.status_counts()
    active_targets = list(CreatorPreviewTarget.objects.filter(merged_into__isnull=True).order_by("display_name"))
    pending_submissions = list(PublicSubmission.objects.filter(status=PublicSubmission.Status.PENDING)[:30])
    pending_responses = list(
        RecordResponse.objects.filter(status=RecordResponse.Status.PENDING)
        .select_related("creator_connection__creator", "creator_connection__target", "target_connection__source_target", "target_connection__target")[:30]
    )
    return render(
        request,
        "admin_review.html",
        {
            "f": f,
            "items": items,
            "total": total,
            "page": page,
            "pages": pages,
            "first_index": start + 1 if total else 0,
            "last_index": start + len(items),
            "prev_query": f.query(page=page - 1) if page > 1 else None,
            "next_query": f.query(page=page + 1) if page < pages else None,
            "status_tabs": [
                (s, "All" if s == "all" else review.STATUS_LABELS[s], f.query(status=s, page=1), counts.get(s, 0))
                for s in STATUS_TABS
            ],
            "kinds": [(k, KIND_LABELS.get(k, k)) for k in kinds_in_use],
            "provenances": [
                ("human", "Hand-researched"),
                ("seed", "Seed list"),
                ("rules", "Rules"),
                ("model", "Gemini"),
                ("tip", "Public tip"),
            ],
            "page_sizes": PAGE_SIZES,
            "top_entities": [{**e, "query": f.query(entity=e["slug"], page=1)} for e in _top_entities()],
            "clear_entity_query": f.query(entity="", page=1),
            "active_targets": active_targets,
            "pending_submissions": pending_submissions,
            "pending_responses": pending_responses,
            "can_review": request.user.is_authenticated,
            "notice": request.GET.get("notice", "")[:240],
        },
    )
