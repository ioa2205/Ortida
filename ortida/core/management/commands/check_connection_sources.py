"""Management command to re-check public Telegram sources for stored connections."""

from __future__ import annotations

from django.core.management.base import BaseCommand

from ortida.core import preview_sources, source_check


class Command(BaseCommand):
    help = "Re-check connection source URLs oldest-first and record source_check results."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--limit", type=int, default=50, help="Maximum number of connections to check.")

    def handle(self, *args, **options) -> None:
        limit = max(1, int(options["limit"]))
        counts = source_check.run_source_checks(limit=limit, fetch_fn=preview_sources.public_fetch)
        summary = ", ".join(f"{key}={counts[key]}" for key in ("quote_found", "target_named", "not_found", "unsupported"))
        self.stdout.write(f"Source checks complete: {summary}")
