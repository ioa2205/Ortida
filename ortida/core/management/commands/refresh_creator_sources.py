import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, close_old_connections, transaction

from ortida.core.models import CreatorPreviewConnection, CreatorPreviewMonitor, CreatorPreviewProfile
from ortida.core.preview_refresh import check_monitor, claim_monitor, source_url


class Command(BaseCommand):
    help = "Check due creator preview sources and collect commercial candidates without publishing connections."

    def add_arguments(self, parser):
        parser.add_argument("--configure", type=Path, help="Explicit local feed configuration JSON")
        parser.add_argument("--watch", action="store_true", help="Continue checking due sources once per minute")
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        if not (settings.CREATOR_PREVIEW or settings.HOSTED_CREATOR_PREVIEW):
            raise CommandError("Enable ORTIDA_CREATOR_PREVIEW locally or ORTIDA_HOSTED_CREATOR_PREVIEW on Railway.")
        if settings.HOSTED_CREATOR_PREVIEW and options["watch"]:
            raise CommandError("Use a one-shot scheduled command for hosted source checks.")
        if not 1 <= options["limit"] <= 100:
            raise CommandError("Choose a request limit from 1 to 100.")
        if options["configure"]:
            self.configure(options["configure"])
        while True:
            checked = candidates = 0
            try:
                close_old_connections()
                for _ in range(options["limit"]):
                    monitor = claim_monitor()
                    if monitor is None:
                        break
                    status, added = check_monitor(monitor)
                    checked += 1
                    candidates += added
                    self.stdout.write(f"{monitor.url} {status}")
            except DatabaseError as exc:
                if not options["watch"]:
                    raise CommandError("Source refresh could not reach its database.") from exc
                self.stderr.write("Database unavailable. Retrying on the next worker tick.")
                self.stderr.flush()
            if checked:
                self.stdout.write(f"Checked {checked} sources; collected {candidates} new review candidates.")
                self.stdout.flush()
            if not options["watch"]:
                return
            time.sleep(60)

    def configure(self, path):
        try:
            if path.stat().st_size > 100_000:
                raise ValueError("Limit configuration to 100 KB.")
            config = json.loads(path.read_text(encoding="utf-8-sig"))
            if (not isinstance(config, dict) or set(config) != {"schema_version", "feeds"}
                    or type(config["schema_version"]) is not int or config["schema_version"] != 1
                    or not isinstance(config["feeds"], list) or len(config["feeds"]) > 20):
                raise ValueError("Expected schema_version 1 and a feeds list.")
            with transaction.atomic():
                for item in config["feeds"]:
                    if (not isinstance(item, dict) or set(item) != {"url", "creator_id", "interval_hours"}
                            or not isinstance(item["url"], str)
                            or not re.fullmatch(r"https://t\.me/s/[A-Za-z0-9_]+", item["url"])
                            or type(item["interval_hours"]) is not int or not 24 <= item["interval_hours"] <= 168
                            or not CreatorPreviewProfile.objects.filter(pk=item["creator_id"]).exists()):
                        raise ValueError("Each feed needs an attributed public channel URL and a 24–168 hour interval.")
                    CreatorPreviewMonitor.objects.update_or_create(url=item["url"], defaults={
                        "creator_id": item["creator_id"], "interval_hours": item["interval_hours"], "is_feed": True,
                    })
                sources = CreatorPreviewConnection.objects.exclude(source_locator__startswith="Embedded YouTube")
                for url in sources.values_list("source_url", flat=True).distinct():
                    clean = source_url(url)
                    parsed = urlsplit(clean)
                    if (parsed.hostname == "t.me" and re.fullmatch(r"/s/[A-Za-z0-9_]+/[0-9]+", parsed.path)
                            or parsed.hostname in {"marketing.uz", "minio.tbcbank.uz"} and parsed.path.endswith(".pdf")):
                        CreatorPreviewMonitor.objects.get_or_create(url=clean)
        except (OSError, ValueError, TypeError) as exc:
            raise CommandError(f"Refresh configuration rejected: {exc}") from exc
