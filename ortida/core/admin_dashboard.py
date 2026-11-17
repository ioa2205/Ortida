"""Admin observability dashboard, metrics aggregation, analytics beacon API, and pipeline triggers."""

from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal

from django import forms
from django.contrib.auth import authenticate, login, logout
from django.db.models import Count, Max, Min, Q, Sum
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import ai_router, analytics, pipeline, review
from .i18n import RISK_LABELS, creator_preview_available, local_creator_preview_available, set_locale
from .models import (
    AIUsageLog,
    AnalyticsEvent,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewSourceReview,
    CreatorPreviewTarget,
    EditorialMembership,
    PipelineRunLog,
    SocialPostIngest,
    TargetConnection,
)

RANGE_DELTAS: dict[str, dt.timedelta | None] = {
    "24h": dt.timedelta(hours=24),
    "7d": dt.timedelta(days=7),
    "30d": dt.timedelta(days=30),
    "all": None,
}


def admin_dashboard_authorized(request) -> bool:
    """Permit admin dashboard access on local preview loopback or for authenticated superusers/editors."""
    if local_creator_preview_available(request):
        return True
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return EditorialMembership.objects.filter(user=user).exists()


def _window_cutoff(range_key: str) -> tuple[str, dt.datetime | None]:
    normalized = range_key if range_key in RANGE_DELTAS else "7d"
    delta = RANGE_DELTAS[normalized]
    return normalized, (timezone.now() - delta if delta is not None else None)


def _pct(part: int, whole: int) -> int:
    if whole <= 0:
        return 0
    return max(0, min(100, round((part / whole) * 100)))


def _serialize_review_item(row, *, table: str, source_name: str) -> dict[str, object]:
    """Serialize one candidate connection for the operator review queue."""
    return {
        "table": table,
        "slug": row.slug,
        "source": source_name,
        "creator": source_name if table == "creator" else "",
        "target": row.target.display_name,
        "kind": row.kind,
        "evidence_quote": row.evidence_quote,
        "summary": row.summary,
        "source_url": row.source_url,
        "provenance": row.provenance,
        "source_date": row.source_date.isoformat() if row.source_date else "",
    }


def _review_queue_sort_key(row, table: str) -> tuple[object, ...]:
    checked_ts = row.source_checked_at.timestamp() if row.source_checked_at else float("inf")
    date_ord = row.source_date.toordinal() if row.source_date else 999_999_999
    return (date_ord, checked_ts, table, row.slug)


def _collect_review_queue(limit: int = 50) -> list[dict[str, object]]:
    """Return the oldest candidate rows across creator and target connections."""
    creator_rows = list(
        CreatorPreviewConnection.objects.filter(status="candidate")
        .select_related("creator", "target")
        .order_by("source_date", "source_checked_at", "slug")[:limit]
    )
    target_rows = list(
        TargetConnection.objects.filter(status="candidate")
        .select_related("source_target", "target")
        .order_by("source_date", "source_checked_at", "slug")[:limit]
    )
    combined: list[tuple[tuple[object, ...], dict[str, object]]] = [
        (
            _review_queue_sort_key(row, "creator"),
            _serialize_review_item(row, table="creator", source_name=row.creator.display_name),
        )
        for row in creator_rows
    ] + [
        (
            _review_queue_sort_key(row, "target"),
            _serialize_review_item(row, table="target", source_name=row.source_target.display_name),
        )
        for row in target_rows
    ]
    combined.sort(key=lambda item: item[0])
    return [item for _, item in combined[:limit]]


def collect_admin_metrics(range_key: str = "7d") -> dict:
    """Aggregate AI usage/costs, pipeline telemetry, high-risk watchlist, and user analytics."""
    range_key, cutoff = _window_cutoff(range_key)

    ai_qs = AIUsageLog.objects.all()
    events_qs = AnalyticsEvent.objects.all()
    if cutoff is not None:
        ai_qs = ai_qs.filter(created_at__gte=cutoff)
        events_qs = events_qs.filter(created_at__gte=cutoff)

    # 1. AI Token & Cost Metrics (Flash Lite vs Flash 3.8)
    primary_agg = ai_qs.filter(tier=AIUsageLog.Tier.PRIMARY).aggregate(
        calls=Count("id"),
        escalated=Count("id", filter=Q(status=AIUsageLog.Status.ESCALATED)),
        failed=Count("id", filter=Q(status=AIUsageLog.Status.FAILED)),
        prompt_tokens=Sum("prompt_tokens"),
        completion_tokens=Sum("completion_tokens"),
        cached_tokens=Sum("cached_tokens"),
        total_tokens=Sum("total_tokens"),
        connections_found=Sum("connections_found"),
        latency_sum=Sum("latency_ms"),
        cost_usd=Sum("estimated_cost_usd"),
    )
    fallback_agg = ai_qs.filter(tier=AIUsageLog.Tier.FALLBACK).aggregate(
        calls=Count("id"),
        failed=Count("id", filter=Q(status=AIUsageLog.Status.FAILED)),
        prompt_tokens=Sum("prompt_tokens"),
        completion_tokens=Sum("completion_tokens"),
        thought_tokens=Sum("thought_tokens"),
        cached_tokens=Sum("cached_tokens"),
        total_tokens=Sum("total_tokens"),
        connections_found=Sum("connections_found"),
        latency_sum=Sum("latency_ms"),
        cost_usd=Sum("estimated_cost_usd"),
    )

    p_calls = int(primary_agg["calls"] or 0)
    f_calls = int(fallback_agg["calls"] or 0)
    total_calls = p_calls + f_calls
    p_tokens = int(primary_agg["total_tokens"] or 0)
    f_tokens = int(fallback_agg["total_tokens"] or 0)
    total_tokens = p_tokens + f_tokens
    p_prompt = int(primary_agg["prompt_tokens"] or 0)
    f_prompt = int(fallback_agg["prompt_tokens"] or 0)
    total_cached = int(primary_agg["cached_tokens"] or 0) + int(fallback_agg["cached_tokens"] or 0)
    cache_hit_rate_pct = _pct(total_cached, p_prompt + f_prompt)
    escalation_rate_pct = _pct(f_calls, total_calls)
    primary_avg_latency_ms = round(int(primary_agg["latency_sum"] or 0) / p_calls) if p_calls else 0
    fallback_avg_latency_ms = round(int(fallback_agg["latency_sum"] or 0) / f_calls) if f_calls else 0
    p_cost = primary_agg["cost_usd"] or Decimal("0.000000")
    f_cost = fallback_agg["cost_usd"] or Decimal("0.000000")
    total_cost = p_cost + f_cost
    p_conns = int(primary_agg["connections_found"] or 0)
    f_conns = int(fallback_agg["connections_found"] or 0)
    primary_cost_per_conn = (p_cost / Decimal(p_conns)).quantize(Decimal("0.000001")) if p_conns else Decimal("0.000000")
    fallback_cost_per_conn = (f_cost / Decimal(f_conns)).quantize(Decimal("0.000001")) if f_conns else Decimal("0.000000")

    all_fallback_equiv = ai_router.estimate_fallback_equivalent_cost(
        p_prompt,
        int(primary_agg["completion_tokens"] or 0),
        cached_tokens=int(primary_agg["cached_tokens"] or 0),
    )
    savings_usd = max(Decimal("0.000000"), all_fallback_equiv - p_cost)

    routing_breakdown = list(
        ai_qs.values("routing_reason", "tier")
        .annotate(
            calls=Count("id"),
            tokens=Sum("total_tokens"),
            cost=Sum("estimated_cost_usd"),
        )
        .order_by("-calls", "routing_reason")[:10]
    )
    recent_ai_logs = list(ai_qs.select_related("ingest_post")[:12])

    # 2. Pipeline Status & Platform Ingestion Telemetry
    recent_runs = list(PipelineRunLog.objects.all()[:8])
    latest_run = recent_runs[0] if recent_runs else None
    platform_breakdown = list(
        SocialPostIngest.objects.values("platform")
        .annotate(
            total=Count("id"),
            mapped=Count("id", filter=Q(pipeline_status=SocialPostIngest.PipelineStatus.MAPPED)),
            queued=Count("id", filter=Q(pipeline_status=SocialPostIngest.PipelineStatus.QUEUED)),
            escalated=Count("id", filter=Q(routing_tier__in=["fallback", "both"])),
        )
        .order_by("-total", "platform")
    )
    monitors_qs = CreatorPreviewMonitor.objects.filter(enabled=True)
    monitors_summary = {
        "total": monitors_qs.count(),
        "ok": monitors_qs.filter(status__in=["ok", "ready", "available"]).count(),
        "errors": monitors_qs.filter(failures__gt=0).count(),
        "items": list(monitors_qs.select_related("creator")[:10]),
    }

    graph_totals = {
        "profiles": CreatorPreviewProfile.objects.count(),
        "targets": CreatorPreviewTarget.objects.count(),
        "creator_connections": CreatorPreviewConnection.objects.count(),
        "target_connections": TargetConnection.objects.count(),
        "educators_and_courses": CreatorPreviewTarget.objects.filter(
            kind__in=["it_course", "learning_center", "educator"],
        ).count(),
        "ingested_posts": SocialPostIngest.objects.count(),
        "source_reviews": CreatorPreviewSourceReview.objects.count(),
    }

    year_breakdown = []
    for yr in (2021, 2022, 2023, 2024, 2025, 2026):
        c_cnt = (
            CreatorPreviewConnection.objects.filter(source_date__year=yr).count()
            + TargetConnection.objects.filter(source_date__year=yr).count()
        )
        p_cnt = SocialPostIngest.objects.filter(source_date__year=yr).count()
        year_breakdown.append({
            "year": yr,
            "connections": c_cnt,
            "ingested_posts": p_cnt,
        })

    profiles_annotated = list(
        CreatorPreviewProfile.objects.annotate(
            connections_count=Count("connections", distinct=True),
            ingested_count=Count("ingested_posts", distinct=True),
            reviews_count=Count("source_reviews", distinct=True),
            min_year=Min("connections__source_date__year"),
            max_year=Max("connections__source_date__year"),
            review_min_year=Min("source_reviews__from_on__year"),
            review_max_year=Max("source_reviews__through_on__year"),
        ).order_by("-connections_count", "display_name")
    )
    profile_coverage = []
    multi_year_profiles = 0
    for prof in profiles_annotated:
        years = [
            y
            for y in (prof.min_year, prof.max_year, prof.review_min_year, prof.review_max_year)
            if y is not None
        ]
        if years:
            earliest, latest = min(years), max(years)
            year_span = f"{earliest}–{latest}" if earliest != latest else str(earliest)
            if earliest < 2026:
                multi_year_profiles += 1
        else:
            year_span = "2022–2026"
        profile_coverage.append({
            "slug": prof.slug,
            "display_name": prof.display_name,
            "platform": prof.platform,
            "handle": prof.handle,
            "category": prof.category,
            "specialty": prof.specialty or "General creator & public profile",
            "risk_level": prof.risk_level,
            "connections": int(prof.connections_count or 0),
            "ingested_posts": int(prof.ingested_count or 0),
            "source_reviews": int(prof.reviews_count or 0),
            "year_span": year_span,
        })
    graph_totals["multi_year_profiles"] = multi_year_profiles

    # 3. High-Risk & Scandal Watchlist (Imarat Development, Iman Invest, Promo Rings)
    watch_targets = list(
        CreatorPreviewTarget.objects.filter(
            risk_level__in=["investigated", "high_risk", "elevated", "watch"],
        )
        .annotate(
            creator_links=Count("connections", distinct=True),
            target_links=Count("incoming_connections", distinct=True)
            + Count("outgoing_connections", distinct=True),
        )
        .order_by("-creator_links", "-target_links", "display_name")
    )
    for target in watch_targets:
        target.risk_label = RISK_LABELS.get(target.risk_level, target.risk_level)

    high_risk_creator_edges = list(
        CreatorPreviewConnection.objects.filter(is_high_risk=True)
        .select_related("creator", "target")[:10]
    )
    high_risk_target_edges = list(
        TargetConnection.objects.filter(is_high_risk=True)
        .select_related("source_target", "target")[:10]
    )

    # 4. User Analytics & Engagement
    fifteen_mins_ago = timezone.now() - dt.timedelta(minutes=15)
    active_15m = (
        AnalyticsEvent.objects.filter(created_at__gte=fifteen_mins_ago)
        .values("session_hash")
        .distinct()
        .count()
    )
    active_window = events_qs.values("session_hash").distinct().count()
    event_counts_raw = {
        row["event_type"]: row["count"]
        for row in events_qs.values("event_type").annotate(count=Count("id"))
    }
    page_views = int(event_counts_raw.get(AnalyticsEvent.EventType.PAGE_VIEW, 0))
    node_clicks = int(event_counts_raw.get(AnalyticsEvent.EventType.NODE_CLICK, 0))
    connection_clicks = int(event_counts_raw.get(AnalyticsEvent.EventType.CONNECTION_CLICK, 0))
    source_clicks = int(event_counts_raw.get(AnalyticsEvent.EventType.SOURCE_CLICK, 0))
    filter_applies = int(event_counts_raw.get(AnalyticsEvent.EventType.FILTER_APPLY, 0))
    search_count = int(event_counts_raw.get(AnalyticsEvent.EventType.SEARCH_QUERY, 0))
    total_clicks = node_clicks + connection_clicks + source_clicks + filter_applies

    top_queries = list(
        events_qs.filter(event_type=AnalyticsEvent.EventType.SEARCH_QUERY)
        .exclude(search_term="")
        .values("search_term")
        .annotate(count=Count("id"))
        .order_by("-count", "search_term")[:10]
    )
    top_pages = list(
        events_qs.filter(event_type=AnalyticsEvent.EventType.PAGE_VIEW)
        .values("path")
        .annotate(count=Count("id"))
        .order_by("-count", "path")[:8]
    )

    conn_map = {}
    high_risk_conn_slugs: set[str] = set()
    for c in CreatorPreviewConnection.objects.select_related("creator", "target"):
        conn_map[c.slug] = f"{c.creator.display_name} -> {c.target.display_name}"
        if c.is_high_risk:
            high_risk_conn_slugs.add(c.slug)
    for c in TargetConnection.objects.select_related("source_target", "target"):
        conn_map[c.slug] = f"{c.source_target.display_name} -> {c.target.display_name}"
        if c.is_high_risk:
            high_risk_conn_slugs.add(c.slug)

    top_connections_raw = list(
        events_qs.exclude(connection_slug="")
        .values("connection_slug")
        .annotate(views=Count("id"))
        .order_by("-views", "connection_slug")[:25]
    )
    top_connections = [
        {
            "slug": row["connection_slug"],
            "label": conn_map.get(row["connection_slug"], row["connection_slug"]),
            "views": row["views"],
            "is_high_risk": row["connection_slug"] in high_risk_conn_slugs,
        }
        for row in top_connections_raw[:10]
    ]
    top_high_risk_connections = [
        {
            "slug": row["connection_slug"],
            "label": conn_map.get(row["connection_slug"], row["connection_slug"]),
            "views": row["views"],
        }
        for row in top_connections_raw
        if row["connection_slug"] in high_risk_conn_slugs
    ][:6]

    entity_map = {p.slug: (p.display_name, p.category) for p in CreatorPreviewProfile.objects.all()}
    entity_map.update({t.slug: (t.display_name, t.kind) for t in CreatorPreviewTarget.objects.all()})
    top_entities_raw = list(
        events_qs.exclude(entity_slug="")
        .values("entity_slug")
        .annotate(views=Count("id"))
        .order_by("-views", "entity_slug")[:25]
    )
    top_entities = [
        {
            "slug": row["entity_slug"],
            "label": entity_map.get(row["entity_slug"], (row["entity_slug"], ""))[0],
            "kind": entity_map.get(row["entity_slug"], ("", ""))[1],
            "views": row["views"],
        }
        for row in top_entities_raw[:10]
    ]
    top_educators_courses = [
        {
            "slug": row["entity_slug"],
            "label": entity_map[row["entity_slug"]][0],
            "kind": entity_map[row["entity_slug"]][1],
            "views": row["views"],
        }
        for row in top_entities_raw
        if row["entity_slug"] in entity_map
        and entity_map[row["entity_slug"]][1] in {"it_course", "learning_center", "educator"}
    ][:6]
    evidence_ctr_pct = _pct(source_clicks, page_views)

    return {
        "range": range_key,
        "ai": {
            "primary_model": ai_router.primary_model_name(),
            "fallback_model": ai_router.fallback_model_name(),
            "total_calls": total_calls,
            "primary_calls": p_calls,
            "fallback_calls": f_calls,
            "primary_pct": _pct(p_calls, total_calls),
            "fallback_pct": _pct(f_calls, total_calls),
            "cache_hit_rate_pct": cache_hit_rate_pct,
            "escalation_rate_pct": escalation_rate_pct,
            "primary_avg_latency_ms": primary_avg_latency_ms,
            "fallback_avg_latency_ms": fallback_avg_latency_ms,
            "primary_cost_per_connection": primary_cost_per_conn,
            "fallback_cost_per_connection": fallback_cost_per_conn,
            "escalated_calls": int(primary_agg["escalated"] or 0),
            "failed_calls": int(primary_agg["failed"] or 0) + int(fallback_agg["failed"] or 0),
            "primary_tokens": p_tokens,
            "fallback_tokens": f_tokens,
            "total_tokens": total_tokens,
            "primary_cost_usd": p_cost,
            "fallback_cost_usd": f_cost,
            "total_cost_usd": total_cost,
            "savings_usd": savings_usd,
            "routing_breakdown": routing_breakdown,
            "recent_logs": recent_ai_logs,
        },
        "pipeline": {
            "latest_run": latest_run,
            "recent_runs": recent_runs,
            "platforms": platform_breakdown,
            "monitors": monitors_summary,
            "graph": graph_totals,
            "year_breakdown": year_breakdown,
            "profile_coverage": profile_coverage,
        },
        "risk": {
            "watchlist": watch_targets,
            "high_risk_creator_edges": high_risk_creator_edges,
            "high_risk_target_edges": high_risk_target_edges,
            "flagged_connections_total": (
                CreatorPreviewConnection.objects.filter(is_high_risk=True).count()
                + TargetConnection.objects.filter(is_high_risk=True).count()
            ),
        },
        "review_queue": _collect_review_queue(),
        "analytics": {
            "active_visitors_15m": active_15m,
            "active_visitors_window": active_window,
            "page_views": page_views,
            "node_clicks": node_clicks,
            "connection_clicks": connection_clicks,
            "source_clicks": source_clicks,
            "filter_applies": filter_applies,
            "total_clicks": total_clicks,
            "evidence_ctr_pct": evidence_ctr_pct,
            "search_queries_count": search_count,
            "top_queries": top_queries,
            "top_pages": top_pages,
            "top_connections": top_connections,
            "top_high_risk_connections": top_high_risk_connections,
            "top_entities": top_entities,
            "top_educators_courses": top_educators_courses,
        },
    }


class AdminLoginForm(forms.Form):
    """Operator sign-in form for accessing the Admin Dashboard on hosted deployments."""

    username = forms.CharField(
        max_length=150,
        label=gettext_lazy("Username"),
        widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True}),
    )
    password = forms.CharField(
        label=gettext_lazy("Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


@never_cache
@require_http_methods(["GET", "POST"])
def admin_login(request, locale):
    """Authenticate an active superuser or EditorialMembership operator for the admin dashboard."""
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    # Local preview visitors are authorized without an account; they still need this form to review.
    if request.user.is_authenticated and admin_dashboard_authorized(request):
        return redirect("admin_dashboard", locale=locale)

    form = AdminLoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        username = form.cleaned_data["username"].strip()
        password = form.cleaned_data["password"]
        user = authenticate(request, username=username, password=password)
        if (
            user is not None
            and user.is_active
            and (user.is_superuser or EditorialMembership.objects.filter(user=user).exists())
        ):
            login(request, user)
            request.session.cycle_key()
            request.session.set_expiry(dt.timedelta(hours=8))
            return redirect("admin_dashboard", locale=locale)
        form.add_error(None, gettext_lazy("Check your username and password."))

    return render(request, "admin_login.html", {"form": form, "creator_page": True})


@never_cache
@require_POST
def admin_logout(request, locale):
    """End an operator's authenticated session and return to the creator network map."""
    if not creator_preview_available(request):
        raise Http404
    set_locale(request, locale)
    logout(request)
    return redirect("creator_map", locale=locale)


@never_cache
@require_http_methods(["GET", "POST"])
def admin_dashboard(request, locale):
    """Render the full-observability Admin Dashboard and process manual pipeline triggers."""
    if not admin_dashboard_authorized(request):
        raise Http404
    set_locale(request, locale)

    if request.method == "POST":
        action = request.POST.get("action", "")
        notice = ""
        if action == "seed_expanded":
            counts = pipeline.seed_expanded_network()
            notice = (
                f"Synced expanded network: +{counts['profiles']} profiles, "
                f"+{counts['targets']} entities, +{counts['connections']} links, "
                f"+{counts['target_connections']} multi-hop links."
            )
        elif action == "run_pipeline":
            raw_platforms = request.POST.getlist("platforms") or ["telegram", "instagram", "youtube", "tiktok", "web"]
            use_ai = request.POST.get("use_ai", "0") == "1"
            run_log = pipeline.run_pipeline(
                platforms=raw_platforms,
                auto_map=True,
                use_ai=use_ai,
                max_primary=40,
                max_fallback=6,
                since_year=2021,
                trigger="admin_ui",
            )
            notice = (
                f"Pipeline {run_log.status}: ingested {run_log.posts_ingested}, "
                f"mapped {run_log.connections_mapped}, high-risk {run_log.high_risk_flagged}, "
                f"AI cost ${run_log.total_cost_usd}."
            )
        elif action == "review":
            # The local preview opens this page without an account, but a decision needs a named reviewer.
            if not request.user.is_authenticated:
                return HttpResponse("Sign in to record a review decision.", status=403)
            table = request.POST.get("table", "")
            slug = request.POST.get("slug", "")
            decision = request.POST.get("decision", "")
            try:
                review.decide(table, slug, decision, request.user)
            except ValueError as exc:
                return HttpResponse(str(exc), status=400)
            notice = f"Marked {table}:{slug} as {decision}ed."
        base_url = reverse("admin_dashboard", kwargs={"locale": locale})
        selected_range = request.GET.get("range", "7d")
        return redirect(f"{base_url}?range={selected_range}&notice={notice}")

    metrics = collect_admin_metrics(request.GET.get("range", "7d"))
    return render(
        request,
        "admin_dashboard.html",
        {
            "metrics": metrics,
            "notice": request.GET.get("notice", "")[:240],
            "ranges": [("24h", "24h"), ("7d", "7d"), ("30d", "30d"), ("all", "All")],
            "can_review": request.user.is_authenticated,
            "creator_page": True,
        },
    )


@never_cache
@require_GET
def admin_metrics_api(request):
    """JSON observability endpoint returning AI cost/tokens, pipeline status, and visitor analytics."""
    if not admin_dashboard_authorized(request):
        raise Http404
    metrics = collect_admin_metrics(request.GET.get("range", "7d"))
    payload = {
        "range": metrics["range"],
        "ai": {
            "primary_model": metrics["ai"]["primary_model"],
            "fallback_model": metrics["ai"]["fallback_model"],
            "total_calls": metrics["ai"]["total_calls"],
            "primary_calls": metrics["ai"]["primary_calls"],
            "fallback_calls": metrics["ai"]["fallback_calls"],
            "cache_hit_rate_pct": metrics["ai"]["cache_hit_rate_pct"],
            "escalation_rate_pct": metrics["ai"]["escalation_rate_pct"],
            "primary_avg_latency_ms": metrics["ai"]["primary_avg_latency_ms"],
            "fallback_avg_latency_ms": metrics["ai"]["fallback_avg_latency_ms"],
            "primary_cost_per_connection": str(metrics["ai"]["primary_cost_per_connection"]),
            "fallback_cost_per_connection": str(metrics["ai"]["fallback_cost_per_connection"]),
            "escalated_calls": metrics["ai"]["escalated_calls"],
            "failed_calls": metrics["ai"]["failed_calls"],
            "primary_tokens": metrics["ai"]["primary_tokens"],
            "fallback_tokens": metrics["ai"]["fallback_tokens"],
            "total_tokens": metrics["ai"]["total_tokens"],
            "primary_cost_usd": str(metrics["ai"]["primary_cost_usd"]),
            "fallback_cost_usd": str(metrics["ai"]["fallback_cost_usd"]),
            "total_cost_usd": str(metrics["ai"]["total_cost_usd"]),
            "savings_usd": str(metrics["ai"]["savings_usd"]),
        },
        "pipeline": {
            "graph": metrics["pipeline"]["graph"],
            "platforms": metrics["pipeline"]["platforms"],
            "year_breakdown": metrics["pipeline"]["year_breakdown"],
            "profile_coverage_count": len(metrics["pipeline"]["profile_coverage"]),
            "monitors_total": metrics["pipeline"]["monitors"]["total"],
            "monitors_ok": metrics["pipeline"]["monitors"]["ok"],
            "monitors_errors": metrics["pipeline"]["monitors"]["errors"],
            "latest_run": (
                {
                    "id": str(metrics["pipeline"]["latest_run"].id),
                    "status": metrics["pipeline"]["latest_run"].status,
                    "posts_ingested": metrics["pipeline"]["latest_run"].posts_ingested,
                    "connections_mapped": metrics["pipeline"]["latest_run"].connections_mapped,
                }
                if metrics["pipeline"]["latest_run"]
                else None
            ),
        },
        "risk": {
            "watchlist": [
                {
                    "slug": t.slug,
                    "display_name": t.display_name,
                    "kind": t.kind,
                    "risk_level": t.risk_level,
                    "creator_links": t.creator_links,
                    "target_links": t.target_links,
                }
                for t in metrics["risk"]["watchlist"]
            ],
            "flagged_connections_total": metrics["risk"]["flagged_connections_total"],
        },
        "analytics": {
            "active_visitors_15m": metrics["analytics"]["active_visitors_15m"],
            "active_visitors_window": metrics["analytics"]["active_visitors_window"],
            "page_views": metrics["analytics"]["page_views"],
            "node_clicks": metrics["analytics"]["node_clicks"],
            "connection_clicks": metrics["analytics"]["connection_clicks"],
            "source_clicks": metrics["analytics"]["source_clicks"],
            "filter_applies": metrics["analytics"]["filter_applies"],
            "total_clicks": metrics["analytics"]["total_clicks"],
            "evidence_ctr_pct": metrics["analytics"]["evidence_ctr_pct"],
            "search_queries_count": metrics["analytics"]["search_queries_count"],
            "top_queries": metrics["analytics"]["top_queries"],
            "top_connections": metrics["analytics"]["top_connections"],
            "top_high_risk_connections": metrics["analytics"]["top_high_risk_connections"],
            "top_entities": metrics["analytics"]["top_entities"],
            "top_educators_courses": metrics["analytics"]["top_educators_courses"],
        },
    }
    return JsonResponse(payload)


@csrf_exempt
@require_POST
def analytics_event_api(request):
    """Lightweight privacy-preserving endpoint accepting client map click and filter beacons."""
    if len(request.body) > 4096:
        return JsonResponse({"error": "Payload too large."}, status=400)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "Invalid JSON."}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({"error": "Invalid JSON object."}, status=400)

    event_type = str(data.get("event_type") or "")
    if event_type not in analytics.ALLOWED_EVENT_TYPES:
        return JsonResponse({"error": "Unsupported event_type."}, status=400)

    analytics.record_event(
        request,
        event_type=event_type,
        path=str(data.get("path") or "/"),
        locale=str(data.get("locale") or "en"),
        entity_slug=str(data.get("entity_slug") or ""),
        connection_slug=str(data.get("connection_slug") or ""),
        search_term=str(data.get("search_term") or ""),
        metadata=data.get("metadata") if isinstance(data.get("metadata"), dict) else {},
    )
    return JsonResponse({"recorded": True}, status=201)
