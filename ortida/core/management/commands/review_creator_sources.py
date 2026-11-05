import json
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from ortida.core.models import CreatorPreviewProfile, CreatorPreviewSourceReview
from ortida.core.preview_coverage import load_reviews, primary_review, save_reviews


class Command(BaseCommand):
    help = "List the local roster's source review work, or import scoped checks from observed results."

    def add_arguments(self, parser):
        parser.add_argument("--import", dest="manifest", type=Path)
        parser.add_argument("--days", type=int, default=90)
        parser.add_argument("--due", action="store_true", help="Limit the worklist to accounts due for a review.")

    def handle(self, *args, **options):
        if not settings.CREATOR_PREVIEW:
            raise CommandError("Set ORTIDA_CREATOR_PREVIEW=1 in local development first.")
        if options["manifest"]:
            try:
                rows = load_reviews(options["manifest"])
                saved = save_reviews(rows)
            except (OSError, ValueError, ValidationError) as exc:
                raise CommandError(f"Review manifest rejected: {exc}") from exc
            self.stdout.write(f"Recorded {saved} source review(s); {len(rows) - saved} superseded by newer checks.")
            return

        if not 1 <= options["days"] <= 366:
            raise CommandError("Choose --days from 1 to 366.")
        through_on = timezone.localdate()
        from_on = through_on - timedelta(days=options["days"] - 1)
        work = []
        for profile in CreatorPreviewProfile.objects.prefetch_related("source_reviews"):
            last = primary_review(profile)
            needs_backfill = last is None or last.status != "checked" or last.from_on > from_on
            due_on = (through_on if needs_backfill else last.checked_on + timedelta(days=3)) if last else None
            ad_profiles = {}
            for review in profile.source_reviews.all():
                if review.surface == CreatorPreviewSourceReview.Surface.INSTAGRAM_ADS:
                    ad_profiles.setdefault(review.source_url, review.checked_on + timedelta(days=3)
                                           if review.status == "checked" else through_on)
            if options["due"] and not needs_backfill and due_on and due_on > through_on and all(
                next_due > through_on for next_due in ad_profiles.values()
            ):
                continue
            work.append({
                "creator_id": profile.pk, "display_name": profile.display_name, "platform": profile.platform,
                "handle": profile.handle, "account_url": profile.account_url, "identity_source": profile.source_url,
                "identity_checked_on": profile.checked_on.isoformat(),
                "primary_status": last.status if last else "unreviewed",
                "backfill_needed": needs_backfill,
                "last_checked_on": last.checked_on.isoformat() if last else None,
                "next_due_on": due_on.isoformat() if due_on else None,
                "advertising_accounts": [{"url": url, "next_due_on": due.isoformat()} for url, due in ad_profiles.items()],
                "source_reviews": profile.source_reviews.count(),
            })
        self.stdout.write(json.dumps({"schema_version": 1, "from_on": from_on.isoformat(),
                                      "through_on": through_on.isoformat(), "accounts": work}, ensure_ascii=False))
