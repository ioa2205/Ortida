"""Public consumer, journalist, export, submission, and Open Graph image views for Ortida."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
from urllib.parse import quote

from django import forms
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import DatabaseError
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from . import og_cards
from .creator_map import (
    AD_KINDS,
    OWN_VENTURE_KINDS,
    campaign_waves,
    changed_or_vanished_records,
    ego_graph_for_entity,
    entity_fact_strip,
    entity_verdict,
    filter_preview_records,
    homepage_signal_cards,
    initials_for,
    map_context,
    monthly_timeline,
    offer_records,
    preview_query,
    preview_records,
    published_responses_for,
    resolve_compare_entity,
    sector_summary,
    shared_brands_for_target,
)
from .i18n import (
    LABELS,
    PREVIEW_KINDS,
    PREVIEW_RELATIONS,
    PREVIEW_SOURCE_STATES,
    RISK_LABELS,
    SECTOR_LABELS,
    set_locale,
)
from .identity import search_key
from .localization import (
    localized_review_note,
    localized_risk_summary,
    localized_source_title,
    localized_specialty,
)
from .models import (
    PUBLIC_STATUSES,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
    PublicSubmission,
    RecordResponse,
)
from .preview_coverage import primary_review
from .preview_triage import canonical_post_url


def _session_hash(request) -> str:
    if not request.session.session_key:
        request.session.create()
    return hmac.new(settings.SECRET_KEY.encode(), request.session.session_key.encode(), hashlib.sha256).hexdigest()


def _rate_limited(request, prefix: str, *, limit: int = 8) -> bool:
    owner_hash = _session_hash(request)
    addr = request.META.get("REMOTE_ADDR", "unknown")
    addr_hash = hmac.new(settings.SECRET_KEY.encode(), addr.encode(), hashlib.sha256).hexdigest()
    hour = timezone.now().strftime("%Y%m%d%H")
    blocked = False
    for ident in (owner_hash, addr_hash):
        bucket = f"{prefix}:{ident}:{hour}"
        cache.add(bucket, 0, 3600)
        blocked |= cache.incr(bucket) > limit
    return blocked


def _csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


def _og_url(request, name: str, **kwargs) -> str:
    return request.build_absolute_uri(reverse(name, kwargs=kwargs))


def _search_index_items(locale: str, records: list[dict]) -> list[dict]:
    """Lightweight autocomplete items for the homepage & global search bar."""
    creator_counts: dict[str, int] = {}
    brand_counts: dict[str, int] = {}
    for r in records:
        if not r["source_is_target"]:
            creator_counts[r["source_slug"]] = creator_counts.get(r["source_slug"], 0) + 1
        else:
            brand_counts[r["source_slug"]] = brand_counts.get(r["source_slug"], 0) + 1
        brand_counts[r["target_slug"]] = brand_counts.get(r["target_slug"], 0) + 1

    items = []
    for p in CreatorPreviewProfile.objects.all():
        items.append({
            "name": p.display_name,
            "meta": f"@{p.handle}",
            "kind_label": str(PREVIEW_KINDS["creator"]),
            "count": creator_counts.get(p.slug, 0),
            "url": reverse("creator", kwargs={"locale": locale, "slug": p.slug}),
            "lookup": search_key(f"{p.display_name} {p.handle} {p.specialty}"),
        })
    for t in CreatorPreviewTarget.objects.filter(merged_into__isnull=True):
        cnt = brand_counts.get(t.slug, 0)
        if cnt == 0:
            continue
        items.append({
            "name": t.display_name,
            "meta": str(SECTOR_LABELS.get(t.sector, "")),
            "kind_label": str(PREVIEW_KINDS.get(t.kind, t.kind)),
            "count": cnt,
            "url": reverse("brand", kwargs={"locale": locale, "slug": t.slug}),
            "lookup": search_key(f"{t.display_name} {' '.join(t.aliases or [])}"),
        })
    for r in records:
        if r.get("promo_code"):
            items.append({
                "name": f"{r['promo_code']} — {r['target_name']}",
                "meta": r["source_name"],
                "kind_label": str(LABELS["promo_code"]),
                "count": 1,
                "url": reverse("record", kwargs={"locale": locale, "slug": r["id"]}),
                "lookup": search_key(f"{r['promo_code']} {r['target_name']} {r['source_name']}"),
            })
    return items


@never_cache
@require_GET
def health(request):
    try:
        ready = CreatorPreviewConnection.objects.filter(status__in=PUBLIC_STATUSES).exists() or not settings.ON_RAILWAY
        # Confirm DB connectivity even on an empty local DB.
        CreatorPreviewProfile.objects.count()
    except DatabaseError:
        ready = False
    if not ready:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"service": "ortida", "version": "3.0", "status": "ok"})


@require_GET
def home(request):
    return redirect("locale_home", locale="uz")


def _telegram_share_url(request, title: str) -> str:
    page_url = request.build_absolute_uri()
    return f"https://t.me/share/url?url={quote(page_url, safe='')}&text={quote(title, safe='')}"


@require_GET
def locale_home(request, locale):
    """Signal Lab consumer lookup, live visual story frames, and multi-creator waves."""
    set_locale(request, locale)
    records = preview_records(locale=locale)
    waves = campaign_waves(records, min_creators=2, limit=6, locale=locale)
    sectors = sector_summary(records)
    vanished = changed_or_vanished_records(records)[:6]
    all_offers = offer_records(records)
    promo_codes_all = [r for r in all_offers if r.get("promo_code")]
    # Deduplicate homepage promo tickets by (CODE, brand) so 3 distinct codes shine on Card 3
    promo_unique: list[dict] = []
    seen_codes: set[tuple[str, str]] = set()
    for r in promo_codes_all:
        key = (r["promo_code"].strip().upper(), r["target_slug"])
        if key not in seen_codes:
            seen_codes.add(key)
            promo_unique.append(r)
    promo_codes = promo_unique or promo_codes_all
    recent = records[:8]
    active_creators = len({r["source_slug"] for r in records if not r["source_is_target"]})
    active_brands = len(
        {r["target_slug"] for r in records}
        | {r["source_slug"] for r in records if r["source_is_target"]}
    )
    disclosed_total = sum(1 for r in records if r["has_disclosure"])
    undisclosed_total = sum(1 for r in records if r["kind"] in AD_KINDS and not r["has_disclosure"])
    own_ventures_total = sum(1 for r in records if r["kind"] in OWN_VENTURE_KINDS)
    timeline = monthly_timeline(records)[-12:]
    signal_data = homepage_signal_cards(records, waves)

    # Lightweight URL index so pasting a Telegram/Instagram/YouTube link matches logged entries
    url_lookup = [
        {
            "url_norm": r["source_url"].split("?", 1)[0].rstrip("/").lower(),
            "title": f"{r['source_name']} → {r['target_name']}",
            "href": reverse("record", kwargs={"locale": locale, "slug": r["id"]}),
        }
        for r in records
        if r.get("source_url")
    ]

    return render(
        request,
        "home.html",
        {
            "records_total": len(records),
            "creators_total": active_creators,
            "brands_total": active_brands,
            "disclosed_total": disclosed_total,
            "undisclosed_total": undisclosed_total,
            "own_ventures_total": own_ventures_total,
            "promo_total": len(promo_codes_all),
            "promo_codes": promo_codes[:4],
            "waves": waves,
            "top_wave": waves[0] if waves else None,
            "sectors": sectors,
            "recent_records": recent,
            "vanished_records": vanished,
            "offer_samples": all_offers[:6],
            "timeline": timeline,
            "signal_data": signal_data,
            "url_lookup": url_lookup,
            "search_items": _search_index_items(locale, records),
            "og_title": f"Ortida — {LABELS['home_title']}",
            "og_description": str(LABELS["home_deck"]),
            "og_image": _og_url(request, "og_home", locale=locale),
        },
    )


@require_GET
def creator_detail(request, locale, slug):
    """Consumer & journalist dossier for a single creator."""
    set_locale(request, locale)
    creator = get_object_or_404(CreatorPreviewProfile.objects.prefetch_related("source_reviews"), pk=slug)
    all_records = preview_records(locale=locale)
    records = [r for r in all_records if not r["source_is_target"] and r["source_slug"] == creator.pk]
    own_ventures = [r for r in records if r["kind"] in OWN_VENTURE_KINDS]
    third_party_records = [r for r in records if r["kind"] not in OWN_VENTURE_KINDS]
    stats = entity_fact_strip(records, self_node_id=f"creator-{creator.slug}")
    if stats["ads_total"]:
        disclosed_pct = round((stats["ad_disclosed"] / stats["ads_total"]) * 100)
    elif stats["total"] and stats["disclosed"]:
        disclosed_pct = round((stats["disclosed"] / stats["total"]) * 100)
    else:
        disclosed_pct = 0
    ego_graph = ego_graph_for_entity(f"creator-{creator.slug}", all_records, locale=locale)
    partners_seen: dict[str, dict] = {}
    for r in records:
        if r["target_slug"] not in partners_seen:
            partners_seen[r["target_slug"]] = {
                "name": r["target_name"],
                "slug": r["target_slug"],
                "initials": initials_for(r["target_name"]),
                "count": 0,
            }
        partners_seen[r["target_slug"]]["count"] += 1
    partners = sorted(partners_seen.values(), key=lambda x: (-x["count"], x["name"].casefold()))[:12]
    verdict = entity_verdict(creator.display_name, stats, is_creator=True, locale=locale)
    account_reviews = list(creator.source_reviews.all())
    for rev in account_reviews:
        rev.localized_note = localized_review_note(rev.note, locale)
    return render(
        request,
        "creator.html",
        {
            "creator": creator,
            "creator_specialty": localized_specialty(creator, locale),
            "creator_source_title": localized_source_title(creator.source_title, locale),
            "account_reviews": account_reviews,
            "initials": initials_for(creator.display_name),
            "records": records,
            "own_ventures": own_ventures,
            "third_party_records": third_party_records,
            "stats": stats,
            "disclosed_pct": disclosed_pct,
            "verdict": verdict,
            "partners": partners,
            "primary_review": primary_review(creator),
            "risk_label": RISK_LABELS.get(creator.risk_level, ""),
            "counterpart_count": len({r["destination"] for r in records}),
            "dated_records": [r for r in records if r["source_date"]],
            "ego_graph": ego_graph,
            "telegram_share_url": _telegram_share_url(request, f"{creator.display_name} — Ortida"),
            "og_title": f"{creator.display_name} — Ortida",
            "og_description": verdict,
            "og_image": _og_url(request, "og_creator", locale=locale, slug=creator.slug),
        },
    )


@require_GET
def brand_detail(request, locale, slug):
    """Consumer & journalist dossier for a brand, developer, school, or organization."""
    set_locale(request, locale)
    target = get_object_or_404(
        CreatorPreviewTarget.objects.select_related("parent_target", "merged_into"),
        pk=slug,
    )
    if target.merged_into_id:
        return redirect("brand", locale=locale, slug=target.merged_into_id, permanent=True)

    all_records = preview_records(locale=locale)
    records = [
        r for r in all_records
        if r["target_slug"] == target.pk or (r["source_is_target"] and r["source_slug"] == target.pk)
    ]
    stats = entity_fact_strip(records, self_node_id=f"target-{target.slug}")
    if stats["ads_total"]:
        disclosed_pct = round((stats["ad_disclosed"] / stats["ads_total"]) * 100)
    elif stats["total"] and stats["disclosed"]:
        disclosed_pct = round((stats["disclosed"] / stats["total"]) * 100)
    else:
        disclosed_pct = 0
    timeline = monthly_timeline(records)
    shared = shared_brands_for_target(target.slug, all_records, limit=6)
    ego_graph = ego_graph_for_entity(f"target-{target.slug}", all_records, locale=locale)
    sub_targets = list(target.sub_targets.filter(merged_into__isnull=True).order_by("display_name"))

    partners_seen: dict[str, dict] = {}
    for r in records:
        if not r["source_is_target"] and r["target_slug"] == target.pk:
            if r["source_slug"] not in partners_seen:
                partners_seen[r["source_slug"]] = {
                    "name": r["source_name"],
                    "slug": r["source_slug"],
                    "initials": initials_for(r["source_name"]),
                    "count": 0,
                }
            partners_seen[r["source_slug"]]["count"] += 1
    partners = sorted(partners_seen.values(), key=lambda x: (-x["count"], x["name"].casefold()))[:12]
    verdict = entity_verdict(target.display_name, stats, is_creator=False, locale=locale)
    return render(
        request,
        "brand.html",
        {
            "target": target,
            "risk_summary": localized_risk_summary(target, locale),
            "initials": initials_for(target.display_name),
            "kind_label": PREVIEW_KINDS.get(target.kind, target.kind),
            "sector_label": SECTOR_LABELS.get(target.sector, target.sector),
            "risk_label": RISK_LABELS.get(target.risk_level, ""),
            "sub_targets": sub_targets,
            "records": records,
            "stats": stats,
            "disclosed_pct": disclosed_pct,
            "verdict": verdict,
            "partners": partners,
            "timeline": timeline,
            "shared_brands": shared,
            "ego_graph": ego_graph,
            "counterpart_count": len({
                r["source"] if r["target_slug"] == target.pk else r["destination"]
                for r in records
            }),
            "creator_partners_count": stats["creator_counterparts"],
            "dated_records": [r for r in records if r["source_date"]],
            "telegram_share_url": _telegram_share_url(request, f"{target.display_name} — Ortida"),
            "og_title": f"{target.display_name} — Ortida",
            "og_description": verdict,
            "og_image": _og_url(request, "og_brand", locale=locale, slug=target.slug),
        },
    )


class RecordResponseForm(forms.Form):
    kind = forms.ChoiceField(
        label=_("Type"),
        choices=[
            (RecordResponse.Kind.CORRECTION, _("Report a factual error")),
            (RecordResponse.Kind.OFFICIAL_REPLY, _("Official response from creator / brand")),
        ],
    )
    author_name = forms.CharField(label=_("Your name or organization (optional for error reports)"), max_length=120, required=False)
    author_role = forms.CharField(label=_("Role (e.g. Creator, PR representative)"), max_length=120, required=False)
    body = forms.CharField(
        label=_("Details"),
        min_length=15,
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    evidence_url = forms.URLField(
        label=_("Supporting link (optional, HTTPS)"),
        max_length=500,
        required=False,
        assume_scheme="https",
    )

    def clean_evidence_url(self):
        value = (self.cleaned_data.get("evidence_url") or "").strip()
        if not value:
            return ""
        try:
            return canonical_post_url(value, allow_account=True)
        except (ValueError, ValidationError) as exc:
            raise forms.ValidationError(str(exc)) from exc


@require_http_methods(["GET", "POST"])
def record_detail(request, locale, slug):
    """Shareable archival receipt page with verbatim quote, citation copy, and response form."""
    set_locale(request, locale)
    record = next((r for r in preview_records(locale=locale) if r["id"] == slug), None)
    if record is None:
        raise Http404

    form = RecordResponseForm(request.POST if request.method == "POST" else None)
    submitted_notice = request.GET.get("submitted") == "1"
    rate_error = False

    if request.method == "POST" and form.is_valid():
        if _rate_limited(request, "resp", limit=6):
            rate_error = True
        else:
            kwargs = {
                "kind": form.cleaned_data["kind"],
                "author_name": form.cleaned_data["author_name"].strip(),
                "author_role": form.cleaned_data["author_role"].strip(),
                "body": form.cleaned_data["body"].strip(),
                "evidence_url": form.cleaned_data["evidence_url"],
                "session_hash": _session_hash(request),
            }
            if record["is_target_edge"]:
                kwargs["target_connection_id"] = record["id"]
            else:
                kwargs["creator_connection_id"] = record["id"]
            RecordResponse.objects.create(**kwargs)
            return redirect(f"{reverse('record', kwargs={'locale': locale, 'slug': slug})}?submitted=1#responses")

    responses = published_responses_for(record["id"], is_target_edge=record["is_target_edge"])
    date_part = record["source_date"].isoformat() if record["source_date"] else str(LABELS["undated"])
    src_lbl, rec_lbl = (
        ("Manba", "Yozuv") if locale == "uz" else (("Источник", "Запись") if locale == "ru" else ("Source", "Record"))
    )
    citation_text = (
        f"Ortida: {record['source_name']} → {record['target_name']} ({record['kind_label']}, {date_part}). "
        f"{src_lbl}: {record['source_url']} · {rec_lbl}: {request.build_absolute_uri(reverse('record', kwargs={'locale': locale, 'slug': slug}))}"
    )
    return render(
        request,
        "creator_connection.html",
        {
            "record": record,
            "responses": responses,
            "response_form": form,
            "submitted_notice": submitted_notice,
            "rate_error": rate_error,
            "citation_text": citation_text,
            "telegram_share_url": _telegram_share_url(request, f"{record['source_name']} → {record['target_name']} · Ortida"),
            "og_title": f"{record['source_name']} → {record['target_name']} · {record['kind_label']}",
            "og_description": record["evidence_quote"] or record["summary"],
            "og_image": _og_url(request, "og_record", locale=locale, slug=record["id"]),
        },
    )


@require_GET
def creator_index(request, locale):
    """Searchable directory across creators and organizations, with type & sector filters."""
    set_locale(request, locale)
    term = request.GET.get("q", "")[:120].strip()
    kind = request.GET.get("type", "")
    sector = request.GET.get("sector", "")
    key = search_key(term.removeprefix("@"))

    profiles = CreatorPreviewProfile.objects.annotate(
        connection_count=Count("connections", filter=Q(connections__status__in=PUBLIC_STATUSES)),
    )
    targets = CreatorPreviewTarget.objects.filter(merged_into__isnull=True).select_related("parent_target").annotate(
        connection_count=Count("connections", filter=Q(connections__status__in=PUBLIC_STATUSES), distinct=True)
        + Count("outgoing_connections", filter=Q(outgoing_connections__status__in=PUBLIC_STATUSES), distinct=True)
        + Count("incoming_connections", filter=Q(incoming_connections__status__in=PUBLIC_STATUSES), distinct=True),
    )

    entities = []
    for p in profiles:
        spec = localized_specialty(p, locale)
        entities.append({
            "name": p.display_name,
            "kind": "creator",
            "kind_label": PREVIEW_KINDS["creator"],
            "sector": "",
            "sector_label": "",
            "detail": f"@{p.handle}" + (f" · {spec}" if spec else ""),
            "risk_level": p.risk_level,
            "count": p.connection_count,
            "url": reverse("creator", kwargs={"locale": locale, "slug": p.slug}),
            "search_blob": f"{p.display_name} {p.handle} {p.specialty} {spec}",
        })
    for t in targets:
        if t.connection_count == 0 and not term:
            continue
        entities.append({
            "name": t.display_name,
            "kind": t.kind,
            "kind_label": PREVIEW_KINDS.get(t.kind, t.kind),
            "sector": t.sector,
            "sector_label": SECTOR_LABELS.get(t.sector, ""),
            "detail": t.parent_target.display_name if t.parent_target else str(SECTOR_LABELS.get(t.sector, "")),
            "risk_level": t.risk_level,
            "count": t.connection_count,
            "url": reverse("brand", kwargs={"locale": locale, "slug": t.slug}),
            "search_blob": f"{t.display_name} {' '.join(t.aliases or [])} {t.sector}",
        })

    counts = {value: sum(entity["kind"] == value for entity in entities) for value in PREVIEW_KINDS}
    sector_counts = {value: sum(entity["sector"] == value for entity in entities) for value in SECTOR_LABELS}
    results = [
        entity
        for entity in entities
        if (not kind or entity["kind"] == kind)
        and (not sector or entity["sector"] == sector)
        and (not key or key in search_key(entity["search_blob"]))
    ]
    results.sort(key=lambda e: (-e["count"], search_key(e["name"])))
    return render(
        request,
        "creator_index.html",
        {
            "entities": results,
            "type_counts": [(value, label, counts[value]) for value, label in PREVIEW_KINDS.items() if counts[value]],
            "sector_counts": [(value, label, sector_counts[value]) for value, label in SECTOR_LABELS.items() if sector_counts[value]],
            "total_count": len(entities),
            "term": term,
            "entity_kind": kind,
            "selected_sector": sector,
        },
    )


def _filtered_ledger_records(request, locale: str):
    query = preview_query(request.GET)
    return query, filter_preview_records(preview_records(locale=locale), query)


@require_GET
def records_ledger(request, locale):
    """Full filterable evidence ledger with CSV & JSON exports."""
    set_locale(request, locale)
    try:
        query, records = _filtered_ledger_records(request, locale)
    except ValidationError as exc:
        return render(request, "error.html", {"errors": exc.message_dict}, status=400)
    return render(
        request,
        "creator_connections.html",
        {
            "records": records,
            "preview_query": query,
            "relation_options": PREVIEW_RELATIONS,
            "sector_options": SECTOR_LABELS,
        },
    )


@require_GET
def records_csv(request, locale):
    """Download filtered public records as formula-safe UTF-8 CSV."""
    set_locale(request, locale)
    try:
        _query, records = _filtered_ledger_records(request, locale)
    except ValidationError:
        return HttpResponse("Invalid query", status=400)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id", "source", "target", "sector", "kind", "status", "provenance",
        "source_date", "reviewed_on", "disclosure", "promo_code", "summary",
        "evidence_quote", "source_check", "source_url",
    ])
    for record in records:
        writer.writerow([
            _csv_cell(record["id"]),
            _csv_cell(record["source_name"]),
            _csv_cell(record["target_name"]),
            _csv_cell(record["sector"]),
            _csv_cell(record["kind"]),
            _csv_cell(record["status"]),
            _csv_cell(record["provenance"]),
            _csv_cell(record["source_date"].isoformat() if record["source_date"] else ""),
            _csv_cell(record["reviewed_on"].isoformat() if record["reviewed_on"] else ""),
            _csv_cell(record["disclosure"]),
            _csv_cell(record["promo_code"]),
            _csv_cell(record["summary"]),
            _csv_cell(record["evidence_quote"]),
            _csv_cell(record["source_check"]),
            _csv_cell(record["source_url"]),
        ])
    response = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="ortida-records.csv"'
    return response


@require_GET
def records_json(request, locale):
    """Download filtered public records as structured JSON."""
    set_locale(request, locale)
    try:
        _query, records = _filtered_ledger_records(request, locale)
    except ValidationError:
        return JsonResponse({"error": "Invalid query"}, status=400)

    payload = {
        "locale": locale,
        "count": len(records),
        "records": [
            {
                "id": r["id"],
                "source": r["source_name"],
                "target": r["target_name"],
                "sector": r["sector"],
                "kind": r["kind"],
                "status": r["status"],
                "provenance": r["provenance"],
                "source_date": r["source_date"].isoformat() if r["source_date"] else None,
                "reviewed_on": r["reviewed_on"].isoformat() if r["reviewed_on"] else None,
                "disclosure": r["disclosure"],
                "promo_code": r["promo_code"],
                "summary": r["summary"],
                "evidence_quote": r["evidence_quote"],
                "source_check": r["source_check"],
                "source_url": r["source_url"],
            }
            for r in records
        ],
    }
    response = JsonResponse(payload, json_dumps_params={"ensure_ascii": False, "indent": 2})
    response["Content-Disposition"] = 'attachment; filename="ortida-records.json"'
    return response


@require_GET
def offers_index(request, locale):
    """Searchable archive of documented promo codes (deduplicated with counts) and general commercial offers."""
    set_locale(request, locale)
    term = request.GET.get("q", "")[:120].strip()
    records = offer_records(preview_records(locale=locale), term)
    grouped_codes: dict[tuple[str, str], dict] = {}
    for r in records:
        if not r.get("promo_code"):
            continue
        key = (r["promo_code"].strip().upper(), r["target_slug"])
        if key not in grouped_codes:
            grouped_codes[key] = {**r, "post_count": 1}
        else:
            grouped_codes[key]["post_count"] += 1
    code_records = list(grouped_codes.values())
    other_offers = [r for r in records if not r.get("promo_code")]
    return render(
        request,
        "offers.html",
        {
            "records": records,
            "code_records": code_records,
            "code_mentions_total": sum(1 for r in records if r.get("promo_code")),
            "other_offers": other_offers,
            "term": term,
        },
    )


@require_GET
def changes_index(request, locale):
    """Public ledger of previously recorded posts whose source changed or became unavailable."""
    set_locale(request, locale)
    records = changed_or_vanished_records(preview_records(locale=locale))
    return render(request, "changes.html", {"records": records})


@require_GET
def compare_view(request, locale):
    """Side-by-side comparison of any two creators or two brands."""
    set_locale(request, locale)
    records = preview_records(locale=locale)
    token_a = request.GET.get("a", "").strip()[:100]
    token_b = request.GET.get("b", "").strip()[:100]

    entity_a = resolve_compare_entity(token_a, records) if token_a else None
    entity_b = resolve_compare_entity(token_b, records) if token_b else None

    comparison = None
    if entity_a and entity_b and entity_a["kind"] == entity_b["kind"] and entity_a["token"] != entity_b["token"]:
        keys_a = set(entity_a["counterparts"].keys())
        keys_b = set(entity_b["counterparts"].keys())
        shared_keys = sorted(keys_a & keys_b)
        only_a_keys = sorted(keys_a - keys_b)
        only_b_keys = sorted(keys_b - keys_a)
        counterpart_kind = "brand" if entity_a["kind"] == "creator" else "creator"
        comparison = {
            "counterpart_kind": counterpart_kind,
            "shared": [entity_a["counterparts"][k] for k in shared_keys],
            "only_a": [entity_a["counterparts"][k] for k in only_a_keys],
            "only_b": [entity_b["counterparts"][k] for k in only_b_keys],
        }

    # Build selector options (only entities with >= 1 public record)
    active_creators = sorted(
        {r["source_slug"]: r["creator"] for r in records if not r["source_is_target"]}.values(),
        key=lambda p: p.display_name.casefold(),
    )
    active_brands = sorted(
        {r["target_slug"]: r["target"] for r in records}.values(),
        key=lambda t: t.display_name.casefold(),
    )

    # Smart dynamic presets from actual multi-record entities
    presets = []
    if len(active_creators) >= 2:
        top_c = sorted(
            active_creators,
            key=lambda p: sum(1 for r in records if not r["source_is_target"] and r["source_slug"] == p.slug),
            reverse=True,
        )
        presets.append((f"creator:{top_c[0].slug}", f"creator:{top_c[1].slug}", f"{top_c[0].display_name} vs {top_c[1].display_name}"))
    waves = campaign_waves(records, min_creators=2, limit=4)
    if len(waves) >= 2:
        presets.append((f"brand:{waves[0]['slug']}", f"brand:{waves[1]['slug']}", f"{waves[0]['name']} vs {waves[1]['name']}"))

    return render(
        request,
        "compare.html",
        {
            "entity_a": entity_a,
            "entity_b": entity_b,
            "token_a": token_a,
            "token_b": token_b,
            "comparison": comparison,
            "active_creators": active_creators,
            "active_brands": active_brands,
            "presets": presets,
        },
    )


class PublicSubmissionForm(forms.Form):
    source_url = forms.URLField(label=_("Public post URL (HTTPS)"), max_length=500, assume_scheme="https")
    creator_hint = forms.CharField(label=_("Creator name or @handle (optional)"), max_length=120, required=False)
    brand_hint = forms.CharField(label=_("Brand or organization (optional)"), max_length=120, required=False)
    note = forms.CharField(
        label=_("What does the post show? (optional)"),
        max_length=1000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
    )

    def clean_source_url(self):
        raw = (self.cleaned_data.get("source_url") or "").strip()
        try:
            return canonical_post_url(raw, allow_account=True)
        except (ValueError, ValidationError) as exc:
            raise forms.ValidationError(str(exc)) from exc


@require_http_methods(["GET", "POST"])
def submit_tip(request, locale):
    """Public post submission form feeding the staff review queue (accepts ?url= pre-fill)."""
    set_locale(request, locale)
    prefill_url = request.GET.get("url", "").strip()[:500]
    initial = {"source_url": prefill_url} if prefill_url.startswith(("https://", "http://")) else None
    form = PublicSubmissionForm(request.POST if request.method == "POST" else None, initial=initial)
    submitted = request.GET.get("sent") == "1"
    rate_error = False
    if request.method == "POST" and form.is_valid():
        if _rate_limited(request, "tip", limit=8):
            rate_error = True
        else:
            PublicSubmission.objects.create(
                source_url=form.cleaned_data["source_url"],
                creator_hint=form.cleaned_data["creator_hint"].strip(),
                brand_hint=form.cleaned_data["brand_hint"].strip(),
                note=form.cleaned_data["note"].strip(),
                session_hash=_session_hash(request),
            )
            return redirect(f"{reverse('submit_tip', kwargs={'locale': locale})}?sent=1")
    return render(
        request,
        "submit.html",
        {"form": form, "submitted": submitted, "rate_error": rate_error},
    )


@require_GET
def creator_map(request, locale):
    """Archival interactive network map companion view."""
    set_locale(request, locale)
    try:
        query = preview_query(request.GET)
    except ValidationError as exc:
        return render(request, "error.html", {"errors": exc.message_dict}, status=400)
    return render(
        request,
        "creator_map.html",
        {**map_context(locale=locale), "preview_query": query},
    )


@require_GET
def coverage(request, locale):
    set_locale(request, locale)
    records = preview_records(locale=locale)
    known = {record["source_url"] for record in records}
    monitors = list(CreatorPreviewMonitor.objects.filter(enabled=True).select_related("creator"))
    for monitor in monitors:
        monitor.status_label = PREVIEW_SOURCE_STATES.get(monitor.status, PREVIEW_SOURCE_STATES["unchecked"])
    active_creators = len({r["source_slug"] for r in records if not r["source_is_target"]})
    active_targets = len(
        {r["target_slug"] for r in records}
        | {r["source_slug"] for r in records if r["source_is_target"]}
    )
    return render(
        request,
        "creator_coverage.html",
        {
            "records": records,
            "creator_count": active_creators or CreatorPreviewProfile.objects.count(),
            "total_profiles_count": CreatorPreviewProfile.objects.count(),
            "target_count": active_targets or CreatorPreviewTarget.objects.filter(merged_into__isnull=True).count(),
            "source_count": len(known),
            "monitors": monitors,
            "manual_records": [record for record in records if not record["monitor"]],
        },
    )


@require_GET
def creator_account_coverage(request, locale):
    set_locale(request, locale)
    profiles = CreatorPreviewProfile.objects.prefetch_related("source_reviews")
    page = Paginator(profiles, 20).get_page(request.GET.get("page"))
    accounts = []
    for profile in page:
        revs = list(profile.source_reviews.all())
        for rev in revs:
            rev.localized_note = localized_review_note(rev.note, locale)
        accounts.append((profile, primary_review(profile), revs))
    return render(request, "creator_account_coverage.html", {"page": page, "accounts": accounts})


@require_GET
def methodology(request, locale):
    set_locale(request, locale)
    return render(request, "creator_methodology.html")


# --- Open Graph dynamic PNG endpoints ---

@require_GET
def og_home_image(request, locale):
    set_locale(request, locale)
    records = preview_records(locale=locale)
    active_creators = len({r["source_slug"] for r in records if not r["source_is_target"]})
    active_brands = len(
        {r["target_slug"] for r in records}
        | {r["source_slug"] for r in records if r["source_is_target"]}
    )
    png = og_cards.render_og_card(
        kicker=str(LABELS["home_kicker"]),
        title=str(LABELS["home_title"]),
        body=str(LABELS["home_deck"]),
        stamp_text=f"{len(records)} {LABELS['count_record']}",
        stamp_tone="cobalt",
        meta_items=[
            f"{active_creators} {LABELS['count_creator']}",
            f"{active_brands} {LABELS['count_brand']}",
        ],
    )
    return HttpResponse(png, content_type="image/png")


@require_GET
def og_record_image(request, locale, slug):
    set_locale(request, locale)
    record = next((r for r in preview_records(locale=locale) if r["id"] == slug), None)
    if record is None:
        raise Http404
    if record["source_unavailable"] or record["source_changed"]:
        stamp = str(record["source_status"])
        tone = "vermilion"
    elif record["has_disclosure"]:
        stamp = str(LABELS["disclosed_stamp"])
        tone = "botanical"
    elif record["kind"] == "founding":
        stamp = str(record["kind_label"])
        tone = "ochre"
    else:
        stamp = str(LABELS["no_disclosure"])
        tone = "cobalt"
    date_text = record["source_date"].isoformat() if record["source_date"] else str(LABELS["undated"])
    meta = [date_text, str(record["sector_label"])]
    if record.get("promo_code"):
        meta.append(f"CODE: {record['promo_code']}")
    png = og_cards.render_og_card(
        kicker=str(record["kind_label"]),
        title=f"{record['source_name']} → {record['target_name']}",
        body=record["summary"],
        quote=record.get("evidence_quote", ""),
        stamp_text=stamp,
        stamp_tone=tone,
        meta_items=meta,
    )
    return HttpResponse(png, content_type="image/png")


@require_GET
def og_creator_image(request, locale, slug):
    set_locale(request, locale)
    creator = get_object_or_404(CreatorPreviewProfile, pk=slug)
    records = [r for r in preview_records(locale=locale) if not r["source_is_target"] and r["source_slug"] == slug]
    stats = entity_fact_strip(records, self_node_id=f"creator-{creator.slug}")
    png = og_cards.render_og_card(
        kicker=f"{creator.get_platform_display()} · @{creator.handle}",
        title=creator.display_name,
        body=localized_specialty(creator, locale) or str(LABELS["index_intro"]),
        stamp_text=f"{stats['total']} {LABELS['count_record']}",
        stamp_tone="cobalt",
        meta_items=[
            f"{LABELS['disclosed_count']}: {stats['disclosed']}",
            f"{LABELS['own_ventures_count']}: {stats['own_ventures']}",
        ],
    )
    return HttpResponse(png, content_type="image/png")


@require_GET
def og_brand_image(request, locale, slug):
    set_locale(request, locale)
    target = get_object_or_404(CreatorPreviewTarget, pk=slug)
    if target.merged_into_id:
        target = target.merged_into
    records = [
        r
        for r in preview_records(locale=locale)
        if r["target_slug"] == target.slug or (r["source_is_target"] and r["source_slug"] == target.slug)
    ]
    stats = entity_fact_strip(records, self_node_id=f"target-{target.slug}")
    risk_text = localized_risk_summary(target, locale)
    body = risk_text or entity_verdict(target.display_name, stats, is_creator=False, locale=locale)
    stamp_count = stats["creator_counterparts"] or stats["counterparts"]
    stamp_noun = LABELS["count_creator"] if stats["creator_counterparts"] else LABELS["count_partner"]
    png = og_cards.render_og_card(
        kicker=str(SECTOR_LABELS.get(target.sector, target.sector)),
        title=target.display_name,
        body=body,
        stamp_text=f"{stamp_count} {stamp_noun}",
        stamp_tone="ochre" if stats["creator_counterparts"] >= 3 else "cobalt",
        meta_items=[
            f"{stats['total']} {LABELS['count_record']}",
            f"{LABELS['ad_disclosure']}: {stats['disclosed']}",
        ],
    )
    return HttpResponse(png, content_type="image/png")


# --- Legacy 301 Redirects ---

@require_GET
def legacy_organization_redirect(request, locale, slug):
    set_locale(request, locale)
    return redirect("brand", locale=locale, slug=slug, permanent=True)


@require_GET
def legacy_connections_redirect(request, locale):
    set_locale(request, locale)
    url = reverse("records", kwargs={"locale": locale})
    if request.GET:
        url += f"?{request.GET.urlencode()}"
    return redirect(url, permanent=True)


@require_GET
def legacy_connection_redirect(request, locale, slug):
    set_locale(request, locale)
    return redirect("record", locale=locale, slug=slug, permanent=True)


@require_GET
def legacy_creators_redirect(request, locale):
    set_locale(request, locale)
    return redirect(f"{reverse('creator_index', kwargs={'locale': locale})}?type=creator", permanent=True)


@require_GET
def legacy_explore_redirect(request, locale):
    set_locale(request, locale)
    return redirect("locale_home", locale=locale, permanent=True)


# --- SEO: robots.txt & sitemap.xml ---

@require_GET
def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("sitemap_xml"))
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /uz/admin-dashboard\n"
        "Disallow: /ru/admin-dashboard\n"
        "Disallow: /en/admin-dashboard\n"
        "Disallow: /api/v1/admin/\n"
        "Disallow: /healthz\n"
        f"Sitemap: {sitemap_url}\n"
    )
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


@require_GET
def sitemap_xml(request):
    from xml.sax.saxutils import escape

    records = preview_records(locale="uz")
    creator_slugs = sorted({r["source_slug"] for r in records if not r["source_is_target"]})
    brand_slugs = sorted(
        {r["target_slug"] for r in records}
        | {r["source_slug"] for r in records if r["source_is_target"]}
    )
    record_slugs = [r["id"] for r in records]

    urls: list[str] = []
    for loc in ("uz", "ru", "en"):
        for path_part in ("", "index", "records", "offers", "changes", "compare", "map", "coverage", "methodology"):
            urls.append(request.build_absolute_uri(f"/{loc}/{path_part}"))
        for slug in creator_slugs:
            urls.append(request.build_absolute_uri(f"/{loc}/creators/{slug}"))
        for slug in brand_slugs:
            urls.append(request.build_absolute_uri(f"/{loc}/brands/{slug}"))
        for slug in record_slugs:
            urls.append(request.build_absolute_uri(f"/{loc}/records/{slug}"))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        lines.append(f"  <url><loc>{escape(u)}</loc></url>")
    lines.append("</urlset>")
    return HttpResponse("\n".join(lines), content_type="application/xml; charset=utf-8")
