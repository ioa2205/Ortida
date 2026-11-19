"""Celery background tasks for automated social ingestion and source availability checks."""

from __future__ import annotations

from celery import shared_task
from django.core.management import call_command

from . import pipeline


@shared_task(name="ortida.core.run_scheduled_social_pipeline")
def run_scheduled_social_pipeline(
    platforms: list[str] | None = None,
    auto_map: bool = True,
    use_ai: bool = True,
    max_primary: int = 30,
    max_fallback: int = 12,
) -> dict[str, object]:
    """Scheduled task to ingest social posts, route through tiered Gemini, and stage candidates."""
    run_log = pipeline.run_pipeline(
        platforms=platforms,
        auto_map=auto_map,
        use_ai=use_ai,
        max_primary=max_primary,
        max_fallback=max_fallback,
        trigger="celery_schedule",
    )
    return {
        "run_id": str(run_log.id),
        "status": run_log.status,
        "posts_ingested": run_log.posts_ingested,
        "entities_discovered": run_log.entities_discovered,
        "connections_mapped": run_log.connections_mapped,
        "high_risk_flagged": run_log.high_risk_flagged,
        "primary_calls": run_log.primary_calls,
        "fallback_calls": run_log.fallback_calls,
        "total_cost_usd": str(run_log.total_cost_usd),
    }


@shared_task(name="ortida.core.check_sources_task")
def check_sources_task(limit: int = 60) -> str:
    """Re-verify oldest public Telegram/source URLs and flag vanished/changed posts."""
    call_command("check_connection_sources", limit=limit)
    return "checked"
