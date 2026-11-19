"""Public read-only JSON API for verified Ortida records, creators, brands, offers, and source alerts."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .creator_map import (
    changed_or_vanished_records,
    filter_preview_records,
    offer_records,
    preview_query,
    preview_records,
)
from .identity import search_key
from .models import PUBLIC_STATUSES, CreatorPreviewProfile, CreatorPreviewTarget


def _safe_locale(raw: str | None) -> str:
    return raw if raw in {"uz", "ru", "en"} else "uz"


def _serialize_record(record: dict) -> dict:
    return {
        "id": record["id"],
        "source_slug": record["source_slug"],
        "source_name": record["source_name"],
        "source_is_organization": record["source_is_target"],
        "target_slug": record["target_slug"],
        "target_name": record["target_name"],
        "sector": record["sector"],
        "kind": record["kind"],
        "status": record["status"],
        "provenance": record["provenance"],
        "summary": record["summary"],
        "summary_lang": record["summary_lang"],
        "evidence_quote": record["evidence_quote"],
        "disclosure": record["disclosure"],
        "has_disclosure": record["has_disclosure"],
        "offer": record["offer"],
        "promo_code": record["promo_code"],
        "source_date": record["source_date"].isoformat() if record["source_date"] else None,
        "reviewed_on": record["reviewed_on"].isoformat() if record["reviewed_on"] else None,
        "source_title": record["source_title"],
        "source_url": record["source_url"],
        "source_locator": record["source_locator"],
        "source_check": record["source_check"],
        "source_unavailable": record["source_unavailable"],
        "source_changed": record["source_changed"],
    }


@extend_schema(
    operation_id="v1_records_list",
    parameters=[
        OpenApiParameter("locale", str),
        OpenApiParameter("q", str),
        OpenApiParameter("kind", str),
        OpenApiParameter("sector", str),
        OpenApiParameter("disclosure", str),
        OpenApiParameter("from", str),
        OpenApiParameter("to", str),
    ],
    responses={200: dict},
)
@api_view(["GET"])
@permission_classes([AllowAny])
def records_list(request):
    locale = _safe_locale(request.query_params.get("locale"))
    try:
        query = preview_query(request.query_params)
        records = filter_preview_records(preview_records(locale=locale), query)
    except ValidationError as exc:
        return Response({"code": "invalid_query", "errors": exc.message_dict}, status=400)
    return Response({
        "locale": locale,
        "count": len(records),
        "results": [_serialize_record(r) for r in records],
    })


@extend_schema(operation_id="v1_record_detail", responses={200: dict, 404: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def record_detail(request, slug: str):
    locale = _safe_locale(request.query_params.get("locale"))
    record = next((r for r in preview_records(locale=locale) if r["id"] == slug), None)
    if record is None:
        return Response({"code": "not_found"}, status=404)
    return Response(_serialize_record(record))


@extend_schema(operation_id="v1_creators_list", parameters=[OpenApiParameter("q", str)], responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def creators_list(request):
    term = search_key(request.query_params.get("q", ""))
    qs = CreatorPreviewProfile.objects.annotate(
        record_count=Count("connections", filter=Q(connections__status__in=PUBLIC_STATUSES)),
    )
    rows = []
    for p in qs:
        if term and term not in search_key(f"{p.display_name} {p.handle} {p.specialty}"):
            continue
        rows.append({
            "slug": p.slug,
            "display_name": p.display_name,
            "platform": p.platform,
            "handle": p.handle,
            "account_url": p.account_url,
            "category": p.category,
            "specialty": p.specialty,
            "record_count": p.record_count,
            "checked_on": p.checked_on.isoformat(),
        })
    return Response({"count": len(rows), "results": rows})


@extend_schema(
    operation_id="v1_brands_list",
    parameters=[OpenApiParameter("q", str), OpenApiParameter("sector", str)],
    responses={200: dict},
)
@api_view(["GET"])
@permission_classes([AllowAny])
def brands_list(request):
    term = search_key(request.query_params.get("q", ""))
    sector = request.query_params.get("sector", "").strip()
    qs = CreatorPreviewTarget.objects.filter(merged_into__isnull=True).annotate(
        record_count=Count("connections", filter=Q(connections__status__in=PUBLIC_STATUSES), distinct=True)
        + Count("outgoing_connections", filter=Q(outgoing_connections__status__in=PUBLIC_STATUSES), distinct=True)
        + Count("incoming_connections", filter=Q(incoming_connections__status__in=PUBLIC_STATUSES), distinct=True),
    )
    if sector:
        qs = qs.filter(sector=sector)
    rows = []
    for t in qs:
        if t.record_count == 0:
            continue
        if term and term not in search_key(f"{t.display_name} {' '.join(t.aliases or [])}"):
            continue
        rows.append({
            "slug": t.slug,
            "display_name": t.display_name,
            "kind": t.kind,
            "sector": t.sector,
            "parent_slug": t.parent_target_id,
            "aliases": t.aliases or [],
            "record_count": t.record_count,
        })
    return Response({"count": len(rows), "results": rows})


@extend_schema(operation_id="v1_offers_list", parameters=[OpenApiParameter("q", str)], responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def offers_list(request):
    locale = _safe_locale(request.query_params.get("locale"))
    rows = offer_records(preview_records(locale=locale), request.query_params.get("q", ""))
    return Response({"locale": locale, "count": len(rows), "results": [_serialize_record(r) for r in rows]})


@extend_schema(operation_id="v1_changes_list", responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def changes_list(request):
    locale = _safe_locale(request.query_params.get("locale"))
    rows = changed_or_vanished_records(preview_records(locale=locale))
    return Response({"locale": locale, "count": len(rows), "results": [_serialize_record(r) for r in rows]})
