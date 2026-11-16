"""Management command to backfill connection review state and clean legacy automatic labels."""

from __future__ import annotations

from django.core.management.base import BaseCommand

from ortida.core import review


class Command(BaseCommand):
    help = "Backfill connection provenance/status and remove unverified risk flags and coverage rows."

    def handle(self, *args, **options) -> None:
        counts = review.backfill_review_state()
        summary = ", ".join(f"{key}={value}" for key, value in counts.items())
        self.stdout.write(self.style.SUCCESS(f"Backfilled review state: {summary}"))
