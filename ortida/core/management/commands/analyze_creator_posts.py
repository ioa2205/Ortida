"""Turn supplied source material into research leads for the loopback preview."""

import hashlib
import json
import os
from dataclasses import asdict
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from ortida.core import preview_gemini as gemini
from ortida.core.models import (
    CreatorPreviewInference,
    CreatorPreviewLead,
    CreatorPreviewProfile,
    CreatorPreviewTarget,
)
from ortida.core.preview_media import load_media
from ortida.core.preview_triage import (
    CHANNELS,
    TextInput,
    canonical_post_url,
    clean_text,
    local_cues,
    priority_for,
    resolved_locally,
    target_patterns,
)

MAX_MANIFEST_BYTES = 1_000_000
POST_FIELDS = {"creator_id", "source_url", "source_date", "caption", "notes", "media", "origin", "permission_ref"}


def load_manifest(path, targets):
    with path.open("rb") as stream:
        raw = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError("Limit the manifest to 1 MB.")
    manifest = json.loads(raw.decode("utf-8-sig"))
    if (not isinstance(manifest, dict) or not manifest.keys() <= {"schema_version", "posts", "aliases"}
            or type(manifest.get("schema_version")) is not int or manifest["schema_version"] != 1
            or not isinstance(manifest.get("posts"), list) or not 1 <= len(manifest["posts"]) <= 100):
        raise ValueError("Supply schema_version 1 and 1–100 posts.")
    aliases = manifest.get("aliases", {})
    if not isinstance(aliases, dict) or not aliases.keys() <= targets.keys():
        raise ValueError("Alias keys must be existing target slugs.")
    for entries in aliases.values():
        if (not isinstance(entries, list) or len(entries) > 20
                or any(not isinstance(alias, str) or not 3 <= len(alias.strip()) <= 120 for alias in entries)):
            raise ValueError("Give up to 20 literal aliases per target.")
    return manifest["posts"], target_patterns(targets, aliases)


def load_post(post, directory):
    if (not isinstance(post, dict) or not post.keys() <= POST_FIELDS
            or not isinstance(post.get("creator_id"), str) or len(post["creator_id"]) > 80):
        raise ValueError("Each post needs an existing creator_id and source_url.")
    source_date = post.get("source_date")
    if source_date is not None:
        if not isinstance(source_date, str) or len(source_date) != 10:
            raise ValueError("Use YYYY-MM-DD or null for source_date.")
        source_date = date.fromisoformat(source_date)
        if source_date > timezone.localdate():
            raise ValueError("The source date cannot be in the future.")
    caption = post.get("caption", "")
    notes = post.get("notes", [])
    if not isinstance(caption, str) or len(caption) > 4_000 or not isinstance(notes, list) or len(notes) > 8:
        raise ValueError("Supply up to 4,000 caption characters and eight notes.")
    inputs = [TextInput("caption", "", caption.strip())] if caption.strip() else []
    for note in notes:
        if (not isinstance(note, dict) or set(note) != {"channel", "locator", "text"}
                or note["channel"] not in CHANNELS[1:] or not isinstance(note["locator"], str)
                or not 1 <= len(note["locator"].strip()) <= 100 or not isinstance(note["text"], str)
                or not 1 <= len(note["text"].strip()) <= 1_000):
            raise ValueError("Notes need a supported evidence channel, locator and text.")
        inputs.append(TextInput(note["channel"], clean_text(note["locator"]), note["text"].strip()))
    profile_evidence = any(unit.channel in {"bio", "profile_link"} for unit in inputs)
    url = canonical_post_url(post.get("source_url"), allow_account=profile_evidence)
    if len(url) > 500:
        raise ValueError("The normalized URL exceeds the length limit.")
    origin = post.get("origin", "reviewer_notes")
    permission = post.get("permission_ref", "")
    if (origin not in ("reviewer_notes", "creator_original") or not isinstance(permission, str)
            or len(permission) > 200):
        raise ValueError("Use reviewer_notes or creator_original as the input origin.")
    cleared = origin == "creator_original" and bool(permission.strip())
    if post.get("media") and not cleared:
        raise ValueError("Media needs creator_original and a recorded permission_ref for this material.")
    media = load_media(post.get("media", []), directory)
    if not inputs and not media:
        raise ValueError("Supply caption text, source notes or cleared local media.")
    return url, source_date, inputs, media, cleared


class Command(BaseCommand):
    help = "Analyze local post evidence and queue review leads. Gemini is optional and never publishes map records."

    def add_arguments(self, parser):
        parser.add_argument("manifest", type=Path)
        parser.add_argument("--gemini", action="store_true", help="Use Gemini for unresolved, cleared originals.")
        parser.add_argument("--max-calls", type=int, default=3, help="Cap new paid calls for this run (0–20).")

    def handle(self, *args, **options):
        if not settings.CREATOR_PREVIEW:
            raise CommandError("Set ORTIDA_CREATOR_PREVIEW=1 in local development first.")
        remaining = options["max_calls"]
        if not 0 <= remaining <= 20:
            raise CommandError("Choose --max-calls from 0 to 20.")
        api_key = ""
        if options["gemini"] and remaining:
            api_key = os.environ.get("GEMINI_API_KEY", "").strip()
            if not api_key or os.environ.get("ORTIDA_GEMINI_PAID") != "1":
                raise CommandError("Set GEMINI_API_KEY and ORTIDA_GEMINI_PAID=1 for a billing-enabled project.")
        manifest = options["manifest"].resolve()
        creators = set(CreatorPreviewProfile.objects.values_list("pk", flat=True))
        targets = dict(CreatorPreviewTarget.objects.values_list("pk", "display_name"))
        try:
            posts, patterns = load_manifest(manifest, targets)
        except (OSError, ValueError) as exc:
            raise CommandError(f"Manifest rejected: {exc}") from exc
        saved = attempted = reused = rejected = 0
        for number, post in enumerate(posts, start=1):
            try:
                url, source_date, inputs, media, cleared = load_post(post, manifest.parent)
                creator_id = post["creator_id"]
                if creator_id not in creators:
                    raise ValueError("Import the referenced creator before analyzing their sources.")
            except (OSError, ValueError, ValidationError) as exc:
                rejected += 1
                self.stderr.write(f"Post {number}: {exc}")
                continue

            cues = local_cues(inputs, patterns)
            inference = None
            if cleared and not resolved_locally(cues):
                key, body, texts = gemini.prepare_request(inputs, media)
                inference = CreatorPreviewInference.objects.filter(pk=key).first()
                if inference is None and api_key and remaining:
                    inference, reserved = CreatorPreviewInference.objects.get_or_create(
                        key=key, defaults={"model": gemini.GEMINI_MODEL},
                    )
                    if reserved:
                        remaining -= 1
                        attempted += 1
                        if not self.extract(inference, body, api_key, texts, media, number):
                            remaining = 0
                    elif inference.status == "complete":
                        reused += 1
                elif inference and inference.status == "complete":
                    reused += 1
                if inference and inference.status == "complete":
                    cues += gemini.model_cues(inference.cues, inputs, media, patterns)

            input_hash = hashlib.sha256(json.dumps({
                "texts": [asdict(unit) for unit in inputs],
                "media": [(hashlib.sha256(asset.data).hexdigest(), asset.offset) for asset in media],
            }, ensure_ascii=False).encode()).hexdigest()
            channels = {unit.channel for unit in inputs}
            channels.update("video" if asset.duration else "image" for asset in media)
            CreatorPreviewLead.objects.update_or_create(creator_id=creator_id, source_url=url, defaults={
                "source_date": source_date, "input_hash": input_hash, "channels": sorted(channels),
                "cues": cues, "priority": priority_for(cues), "inference": inference, "checked_at": timezone.now(),
            })
            saved += 1

        self.stdout.write(f"Saved {saved} lead(s). Gemini attempts: {attempted}. Cached results reused: {reused}.")
        if rejected:
            raise CommandError(f"Rejected {rejected} invalid post(s). Valid leads are saved.")

    def extract(self, inference, body, api_key, texts, media, number):
        try:
            findings = gemini.grounded_findings(gemini.generate(body, api_key), texts, media)
        except gemini.InferenceError as exc:
            inference.status = "failed"
            inference.save(update_fields=["status"])
            self.stderr.write(f"Post {number}: {exc} Lead remains available for manual review.")
            return False
        inference.status = "complete"
        inference.cues = findings
        inference.save(update_fields=["status", "cues"])
        return True
