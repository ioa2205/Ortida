"""Management command to check data integrity invariants on preview connections and profiles."""

from __future__ import annotations

import sys

from django.core.management.base import BaseCommand

from ortida.core import preview_triage, relation_rules
from ortida.core.models import (
    PUBLIC_STATUSES,
    CreatorPreviewConnection,
    CreatorPreviewMonitor,
    CreatorPreviewProfile,
    CreatorPreviewSourceReview,
    LocalizedSummaryMixin,
    SocialPostIngest,
    TargetConnection,
)
from ortida.core.relation_rules import AUTO_ACCEPT_KINDS

_DEAD_MIRROR_HOSTS = ("salda.ws",)


def _load_normalized_posts_by_url(urls: set[str]) -> dict[str, list[str]]:
    if not urls:
        return {}
    posts_by_url: dict[str, list[str]] = {}
    for source_url, raw_text in SocialPostIngest.objects.filter(source_url__in=urls).values_list(
        "source_url", "raw_text"
    ):
        posts_by_url.setdefault(source_url, []).append(preview_triage.normalize(raw_text))
    return posts_by_url


def _audit_connection_queryset(rows, posts_by_url: dict[str, list[str]]) -> list[str]:
    violations: list[str] = []
    for row in rows:
        is_public = row.status in PUBLIC_STATUSES
        quote = (row.evidence_quote or "").strip()
        reviewed_by = (row.reviewed_by or "").strip()
        model_name = (row.discovered_by_model or "").strip()

        if is_public and row.provenance in ("model", "rules") and not quote:
            violations.append(f"A1 {row.slug} public {row.provenance} row has empty evidence_quote")

        if is_public and row.provenance == "model" and quote:
            norm_quote = preview_triage.normalize(quote)
            candidates = posts_by_url.get(row.source_url, [])
            if not candidates or not any(norm_quote in post_text for post_text in candidates):
                violations.append(
                    f"A2 {row.slug} public model quote missing from SocialPostIngest ({row.source_url or 'no-url'})"
                )

        if row.reviewed_on is not None and row.provenance != "human" and not reviewed_by:
            violations.append(f"A3 {row.slug} reviewed_on set on provenance={row.provenance} without reviewed_by")

        if row.provenance == "human" and model_name:
            violations.append(f"A4 {row.slug} human row has non-empty discovered_by_model={model_name}")

        if row.is_high_risk and not reviewed_by:
            violations.append(f"A6 {row.slug} is_high_risk=True without reviewed_by")

        if row.status == "accepted" and row.kind not in AUTO_ACCEPT_KINDS:
            violations.append(f"A9 {row.slug} status=accepted with non-auto-accept kind={row.kind}")

        if is_public:
            if not (row.summary_uz or "").strip() or not (row.summary_ru or "").strip():
                violations.append(f"A10 {row.slug} public row missing localized summary_uz or summary_ru")
            elif LocalizedSummaryMixin._is_generic_bot_summary(row.summary_uz) or LocalizedSummaryMixin._is_generic_bot_summary(row.summary_ru):
                violations.append(f"A10 {row.slug} public row contains generic bot summary stub")

            target = getattr(row, "target", None)
            if target is not None:
                if isinstance(row, CreatorPreviewConnection) and not relation_rules.kind_allowed(row.kind, target.kind):
                    violations.append(f"A11 {row.slug} incompatible public kind={row.kind} for target.kind={target.kind}")
                if target.merged_into_id is not None:
                    violations.append(f"A12 {row.slug} public row points to merged target {target.slug}")

            if isinstance(row, TargetConnection) and row.source_target_id == row.target_id:
                violations.append(f"A12 {row.slug} self-loop target connection")

            url_low = (row.source_url or "").lower()
            if any(host in url_low for host in _DEAD_MIRROR_HOSTS):
                violations.append(f"A12 {row.slug} public row uses dead mirror URL {row.source_url}")

    return violations


def collect_audit_violations() -> list[str]:
    """Return formatted `CODE slug detail` violation lines for all failed invariants A1-A12."""
    creator_rows = list(CreatorPreviewConnection.objects.select_related("target").all())
    target_rows = list(TargetConnection.objects.select_related("source_target", "target").all())
    all_conn_rows = creator_rows + target_rows

    model_public_urls = {
        row.source_url
        for row in all_conn_rows
        if row.status in PUBLIC_STATUSES and row.provenance == "model" and row.source_url
    }
    posts_by_url = _load_normalized_posts_by_url(model_public_urls)

    violations = _audit_connection_queryset(all_conn_rows, posts_by_url)

    for profile in CreatorPreviewProfile.objects.exclude(risk_level="none"):
        violations.append(f"A5 {profile.slug} profile has risk_level={profile.risk_level}")

    for review_row in CreatorPreviewSourceReview.objects.filter(
        items_checked__in=[48, 64],
        note__startswith="Multi-year",
    ):
        violations.append(
            f"A7 {review_row.creator_id}:{review_row.surface}:{review_row.pk} fabricated Multi-year source review"
        )

    for monitor in CreatorPreviewMonitor.objects.filter(status="available", latest_hash=""):
        violations.append(f"A8 {monitor.url} available monitor has empty latest_hash")

    return violations


class Command(BaseCommand):
    help = "Verify data integrity invariants A1-A12 across preview connections, profiles, and monitors."

    def handle(self, *args, **options) -> None:
        violations = collect_audit_violations()
        for line in violations:
            self.stdout.write(line)
        if violations:
            sys.exit(1)
