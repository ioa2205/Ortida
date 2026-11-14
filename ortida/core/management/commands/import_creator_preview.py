import json
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from ortida.core.models import CreatorPreviewConnection, CreatorPreviewProfile, CreatorPreviewTarget
from ortida.core.preview_triage import preview_source_identity

FIELDS = {"slug", "display_name", "platform", "handle", "source_title", "source_url", "checked_on"}
OPTIONAL_PROFILE_FIELDS = {"category", "specialty", "risk_level"}
TARGET_FIELDS = {"slug", "display_name", "kind"}
OPTIONAL_TARGET_FIELDS = {"risk_level", "risk_category", "risk_summary", "metadata"}
CONNECTION_FIELDS = {"slug", "creator_id", "target_id", "kind", "summary", "source_title", "source_url", "source_date"}
DETAIL_FIELDS = {
    "reviewed_on", "source_locator", "evidence_basis", "disclosure", "offer",
    "is_high_risk", "risk_flag_reason", "discovered_by_model", "confidence_score",
}
TARGET_KINDS = {
    "promotion": {
        "brand", "company", "agency", "event", "organization",
        "it_course", "learning_center", "promo_network", "investigated",
    },
    "campaign": {"brand", "company", "organization", "learning_center", "promo_network", "investigated"},
    "collaboration": {
        "brand", "company", "organization", "public_figure", "educator",
        "learning_center", "promo_network", "investigated",
    },
    "credit": {"media"},
    "award": {"event"},
    "contact": {"agency", "promo_network"},
    "founding": {"brand", "company", "organization", "agency", "learning_center", "promo_network", "media"},
    "teaches_at": {"learning_center", "organization"},
    "instructs_course": {"it_course", "learning_center"},
    "offers_course": {"it_course", "learning_center", "organization"},
    "network_member": {"promo_network", "agency"},
    "high_risk_promo": {"investigated", "company", "brand", "promo_network", "organization"},
    "affiliated_with": {"company", "brand", "organization", "public_figure", "learning_center", "investigated"},
}


def load_manifest(path, fields):
    if path.stat().st_size > 1_000_000:
        raise ValueError("Limit the manifest to 1 MB.")
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    if (not isinstance(manifest, dict) or set(manifest) != {"schema_version", *fields}
            or type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
            or any(not isinstance(manifest[field], list) or not manifest[field] for field in fields)):
        raise ValueError(f"Expected schema_version 1 and nonempty arrays for {', '.join(fields)}.")
    return manifest


def text_fields(item, fields, label, *, optional_date=None):
    if not isinstance(item, dict) or set(item) != fields:
        raise ValueError(f"{label} requires the expected fields.")
    values = {}
    for key, value in item.items():
        if key == optional_date and value is None:
            values[key] = None
        elif isinstance(value, str) and value.strip():
            values[key] = value.strip()
        else:
            raise ValueError(f"{label} requires text for {key}.")
    return values


def check_source(url, label, source_date):
    parsed = urlsplit(url)
    if (parsed.username is not None or parsed.password is not None or "\\" in url
            or any(c.isspace() for c in url)):
        raise ValueError(f"{label} needs a public HTTPS source URL without credentials.")
    if source_date and source_date > timezone.localdate():
        raise ValueError(f"{label} has a source date in the future.")


def load_profiles(path):
    manifest = load_manifest(path, ("profiles",))
    profiles = {}
    handles = set()
    for number, item in enumerate(manifest["profiles"], 1):
        if not isinstance(item, dict) or not FIELDS <= item.keys() or item.keys() - FIELDS - OPTIONAL_PROFILE_FIELDS:
            raise ValueError(f"Profile {number} requires the expected fields.")
        core_values = text_fields({k: item[k] for k in FIELDS}, FIELDS, f"Profile {number}")
        optional = {k: item[k] for k in OPTIONAL_PROFILE_FIELDS if k in item}
        if any(not isinstance(v, str) for v in optional.values()):
            raise ValueError(f"Profile {number} optional fields must be strings.")
        values = {**core_values, **optional}
        profile = CreatorPreviewProfile(**values)
        profile.full_clean(validate_unique=False, validate_constraints=False)
        check_source(profile.source_url, f"Profile {number}", profile.checked_on)
        account = (profile.platform, profile.handle.casefold())
        if profile.slug in profiles or account in handles:
            raise ValueError(f"Profile {number} duplicates a slug or platform handle.")
        profiles[profile.slug] = {key: getattr(profile, key) for key in (FIELDS - {"slug"}) | optional.keys()}
        handles.add(account)
    return profiles


def observation_key(creator_id, target_id, kind, source_url):
    return creator_id, target_id, kind, preview_source_identity(source_url)


def load_connections(path, creator_ids):
    manifest = load_manifest(path, ("targets", "connections"))
    targets = {}
    for number, item in enumerate(manifest["targets"], 1):
        if not isinstance(item, dict) or not TARGET_FIELDS <= item.keys() or item.keys() - TARGET_FIELDS - OPTIONAL_TARGET_FIELDS:
            raise ValueError(f"Target {number} requires the expected fields.")
        values = text_fields({k: item[k] for k in TARGET_FIELDS}, TARGET_FIELDS, f"Target {number}")
        optional = {k: item[k] for k in OPTIONAL_TARGET_FIELDS if k in item}
        values.update(optional)
        target = CreatorPreviewTarget(**values)
        target.full_clean(validate_unique=False, validate_constraints=False)
        if target.slug in targets:
            raise ValueError(f"Target {number} duplicates a slug.")
        targets[target.slug] = {
            "display_name": target.display_name,
            "kind": target.kind,
            **{k: getattr(target, k) for k in optional},
        }

    connections = {}
    sources = set()
    for number, item in enumerate(manifest["connections"], 1):
        label = f"Connection {number}"
        if not isinstance(item, dict) or not CONNECTION_FIELDS <= item.keys() or item.keys() - CONNECTION_FIELDS - DETAIL_FIELDS:
            raise ValueError(f"{label} requires the expected fields.")
        values = text_fields({key: item[key] for key in CONNECTION_FIELDS}, CONNECTION_FIELDS,
                             label, optional_date="source_date")
        details = {key: item[key] for key in DETAIL_FIELDS if key in item}
        for key, value in details.items():
            if key == "is_high_risk":
                if not isinstance(value, bool):
                    raise ValueError(f"{label} requires a boolean for is_high_risk.")
            elif key == "confidence_score":
                if not isinstance(value, (int, float)):
                    raise ValueError(f"{label} requires a numeric confidence_score.")
            elif not isinstance(value, str):
                raise ValueError(f"{label} requires text for evidence details.")
        values.update(details)
        connection = CreatorPreviewConnection(**values)
        connection.full_clean(exclude={"creator", "target"}, validate_unique=False, validate_constraints=False)
        if connection.creator_id not in creator_ids or connection.target_id not in targets:
            raise ValueError(f"{label} must reference a listed creator and target.")
        if targets[connection.target_id]["kind"] not in TARGET_KINDS[connection.kind]:
            raise ValueError(f"{label} uses an incompatible target type.")
        if connection.kind == "founding" and not (
            connection.reviewed_on and connection.evidence_basis and connection.source_locator.strip()
        ):
            raise ValueError(f"{label} needs a checked source and exact locator for the founding role.")
        check_source(connection.source_url, label, connection.source_date)
        check_source(connection.source_url, label, connection.reviewed_on)
        if connection.reviewed_on and connection.source_date and connection.reviewed_on < connection.source_date:
            raise ValueError(f"{label} cannot have been reviewed before the source was published.")
        source = observation_key(connection.creator_id, connection.target_id, connection.kind, connection.source_url)
        if connection.slug in connections or source in sources:
            raise ValueError(f"{label} duplicates a slug or source.")
        sources.add(source)
        connections[connection.slug] = {key: getattr(connection, key) for key in (CONNECTION_FIELDS - {"slug"}) | details.keys()}
    return targets, connections


def check_existing_observations(connections):
    proposed = {observation_key(row["creator_id"], row["target_id"], row["kind"], row["source_url"]): slug
                for slug, row in connections.items()}
    creator_ids = {key[0] for key in proposed}
    existing = CreatorPreviewConnection.objects.filter(creator_id__in=creator_ids).exclude(pk__in=connections)
    for slug, *fields in existing.order_by().values_list("slug", "creator_id", "target_id", "kind", "source_url").iterator():
        incoming = proposed.get(observation_key(*fields))
        if incoming:
            raise ValueError(f"Connection {incoming} repeats a stored source. Update the existing record {slug}.")


class Command(BaseCommand):
    help = "Load checked public profiles and optional connections into the creator preview."

    def add_arguments(self, parser):
        parser.add_argument("manifest", type=Path)
        parser.add_argument("--connections", type=Path)

    def handle(self, *args, **options):
        if not (settings.CREATOR_PREVIEW or settings.HOSTED_CREATOR_PREVIEW):
            raise CommandError("Enable ORTIDA_CREATOR_PREVIEW locally or ORTIDA_HOSTED_CREATOR_PREVIEW on Railway.")
        try:
            profiles = load_profiles(options["manifest"])
            targets, connections = {}, {}
            if options["connections"]:
                targets, connections = load_connections(options["connections"], profiles)
            with transaction.atomic():
                for slug, fields in sorted(profiles.items()):
                    CreatorPreviewProfile.objects.update_or_create(slug=slug, defaults=fields)
                # Every imported connection references a profile locked above until commit.
                check_existing_observations(connections)
                for slug, fields in sorted(targets.items()):
                    CreatorPreviewTarget.objects.update_or_create(slug=slug, defaults=fields)
                for slug, fields in sorted(connections.items()):
                    CreatorPreviewConnection.objects.update_or_create(slug=slug, defaults=fields)
        except (OSError, ValueError, ValidationError, IntegrityError) as exc:
            raise CommandError(f"Creator manifest rejected: {exc}") from exc
        self.stdout.write(self.style.SUCCESS(f"Imported {len(profiles)} public creator profiles."))
        if connections:
            self.stdout.write(self.style.SUCCESS(f"Imported {len(connections)} sourced connections."))
