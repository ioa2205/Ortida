import json
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from ortida.core.models import CreatorPreviewProfile

FIELDS = {"slug", "display_name", "platform", "handle", "source_title", "source_url", "checked_on"}


def load_profiles(path):
    if path.stat().st_size > 1_000_000:
        raise ValueError("Limit the manifest to 1 MB.")
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    if (not isinstance(manifest, dict) or set(manifest) != {"schema_version", "profiles"}
            or type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
            or not isinstance(manifest["profiles"], list) or not manifest["profiles"]):
        raise ValueError("Expected schema_version 1 and a nonempty profiles array.")

    profiles = {}
    handles = set()
    for number, item in enumerate(manifest["profiles"], 1):
        if not isinstance(item, dict) or set(item) != FIELDS or not all(isinstance(value, str) for value in item.values()):
            raise ValueError(f"Profile {number} requires the expected text fields.")
        profile = CreatorPreviewProfile(**{key: value.strip() for key, value in item.items()})
        profile.full_clean(validate_unique=False, validate_constraints=False)
        url = urlsplit(profile.source_url)
        if (url.username is not None or url.password is not None or "\\" in profile.source_url
                or any(c.isspace() for c in profile.source_url)):
            raise ValueError(f"Profile {number} needs a public HTTPS source URL without credentials.")
        if profile.checked_on > timezone.localdate():
            raise ValueError(f"Profile {number} has a source check date in the future.")
        account = (profile.platform, profile.handle.casefold())
        if profile.slug in profiles or account in handles:
            raise ValueError(f"Profile {number} duplicates a slug or platform handle.")
        profiles[profile.slug] = {key: getattr(profile, key) for key in FIELDS - {"slug"}}
        handles.add(account)
    return profiles


class Command(BaseCommand):
    help = "Load a checked manifest of public account references into the local creator directory."

    def add_arguments(self, parser):
        parser.add_argument("manifest", type=Path)

    def handle(self, *args, **options):
        if not settings.CREATOR_PREVIEW:
            raise CommandError("Set ORTIDA_CREATOR_PREVIEW=1 in local development first.")
        try:
            profiles = load_profiles(options["manifest"])
            with transaction.atomic():
                for slug, fields in sorted(profiles.items()):
                    CreatorPreviewProfile.objects.update_or_create(slug=slug, defaults=fields)
        except (OSError, ValueError, ValidationError, IntegrityError) as exc:
            raise CommandError(f"Creator manifest rejected: {exc}") from exc
        self.stdout.write(self.style.SUCCESS(f"Imported {len(profiles)} public creator profiles."))
