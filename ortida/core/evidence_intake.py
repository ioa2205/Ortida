"""Private evidence staging and checking for the local synthetic rehearsal."""

import hashlib
from datetime import timedelta
from functools import partial
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from .evidence_checks import (
    MAX_EVIDENCE_BYTES,
    MAX_EVIDENCE_FILES,
    MIME_BY_SUFFIX,
    format_is_safe,
    scan_clean,
)
from .models import EvidenceAsset, SourceItem, SourcePolicy

REHEARSAL_RETENTION_HOURS = 168


def require_local_intake():
    host = settings.DATABASES["default"].get("HOST")
    if (settings.ORTIDA_MODE != "synthetic" or not settings.DEBUG or settings.ON_RAILWAY
            or host not in {None, "", "localhost", "127.0.0.1", "::1"}):
        raise ValidationError("Evidence intake requires a local synthetic rehearsal.")


def lock_source(source_id):
    source = SourceItem.objects.select_for_update().get(pk=source_id)
    policy = SourcePolicy.objects.select_for_update().get(pk=source.policy_id)
    if not source.is_synthetic or not policy.is_synthetic:
        raise ValidationError("Use a synthetic source and source policy.")
    return source, policy


def require_rights(policy, parent, now):
    if not policy.permits("can_store_original", at=now):
        raise ValidationError("The current source policy must permit private storage.")
    if parent and (parent.policy_id != policy.pk or parent.parent_id or parent.state != EvidenceAsset.State.CLEARED
                   or parent.retain_until <= now or not policy.permits("can_publish_excerpt", at=now)):
        raise ValidationError("A derivative needs a cleared original and current excerpt rights.")


def read_upload(upload):
    payload = bytearray()
    for chunk in upload.chunks(65536):
        if len(payload) + len(chunk) > MAX_EVIDENCE_BYTES:
            raise ValidationError("Each file must contain at most 20 MB.")
        payload.extend(chunk)
    if not payload:
        raise ValidationError("An evidence file cannot be empty.")
    return bytes(payload)


def store_bytes(key, payload):
    saved_key = default_storage.save(key, ContentFile(payload))
    if saved_key != key:
        default_storage.delete(saved_key)
        raise OSError("The private evidence key is already in use.")


def stage_evidence(source_id, files, locators, *, rights_ref, retention_hours=REHEARSAL_RETENTION_HOURS,
                   parent_id=None, redaction_note=""):
    require_local_intake()
    if not 1 <= len(files) <= MAX_EVIDENCE_FILES or len(locators) != len(files):
        raise ValidationError("Supply one to five files and a locator for each file.")
    if not 1 <= retention_hours <= REHEARSAL_RETENTION_HOURS:
        raise ValidationError("Rehearsal retention must be between 1 and 168 hours.")
    if bool(parent_id) != bool(redaction_note.strip()):
        raise ValidationError("A derivative needs a parent and a redaction note.")
    fields = [MIME_BY_SUFFIX.get(Path(upload.name).suffix.casefold()) for upload in files]
    if None in fields:
        raise ValidationError("Choose a PDF, JPEG or PNG file.")

    staged = []
    created_keys = []
    try:
        with transaction.atomic(durable=True):
            source, policy = lock_source(source_id)
            parent = EvidenceAsset.objects.select_for_update().get(pk=parent_id, source=source) if parent_id else None
            now = timezone.now()
            require_rights(policy, parent, now)
            retain_until = min(now + timedelta(hours=retention_hours), policy.review_due)
            if parent:
                retain_until = min(retain_until, parent.retain_until)
            for upload, locator, mime in zip(files, locators, fields, strict=True):
                payload = read_upload(upload)
                digest = hashlib.sha256(payload).hexdigest()
                if parent and digest == parent.sha256:
                    raise ValidationError("Supply separately prepared derivative bytes.")
                values = {"source": source, "policy": policy, "parent": parent, "mime_type": mime,
                          "byte_size": len(payload), "sha256": digest, "locator": locator.strip(),
                          "rights_ref": rights_ref.strip(), "redaction_note": redaction_note.strip()}
                asset = EvidenceAsset.objects.filter(**values, retain_until__gt=now).order_by("created_at").first()
                if asset is None:
                    asset = EvidenceAsset(**values, retain_until=retain_until)
                    asset.full_clean()
                    asset.save(force_insert=True)
                    created_keys.append(asset.quarantine_key)
                    store_bytes(asset.quarantine_key, payload)
                staged.append(asset)
    except Exception:
        for key in created_keys:
            default_storage.delete(key)
        raise
    return staged


def read_blob(key):
    with default_storage.open(key, "rb") as handle:
        return handle.read(MAX_EVIDENCE_BYTES + 1)


def process_evidence(asset_id, *, scanner_port=3310):
    require_local_intake()
    if not 1 <= scanner_port <= 65535:
        raise ValidationError("Choose a valid loopback scanner port.")
    with transaction.atomic(durable=True):
        source_id = EvidenceAsset.objects.values_list("source_id", flat=True).get(pk=asset_id)
        source, policy = lock_source(source_id)
        asset = EvidenceAsset.objects.select_for_update().get(pk=asset_id, source=source)
        parent = EvidenceAsset.objects.select_for_update().get(pk=asset.parent_id) if asset.parent_id else None
        now = timezone.now()
        require_rights(policy, parent, now)
        if asset.policy_id != policy.pk or asset.retain_until <= now:
            raise ValidationError("The asset is expired or its policy has changed.")
        if asset.state != EvidenceAsset.State.QUARANTINED:
            return asset

        payload = read_blob(asset.quarantine_key)
        if len(payload) != asset.byte_size or hashlib.sha256(payload).hexdigest() != asset.sha256:
            asset.rejection_code = "integrity"
        elif not scan_clean(payload, scanner_port):
            asset.rejection_code = "malware"
        elif not format_is_safe(payload, asset.mime_type):
            asset.rejection_code = "format"

        now = timezone.now()
        require_rights(policy, parent, now)
        if asset.retain_until <= now:
            raise ValidationError("The asset expired during processing.")
        if asset.rejection_code:
            asset.state = EvidenceAsset.State.REJECTED
            transaction.on_commit(partial(default_storage.delete, asset.cleared_key), robust=True)
        else:
            # A prior interrupted promotion can leave a private copy at the same key.
            if not default_storage.exists(asset.cleared_key) or read_blob(asset.cleared_key) != payload:
                default_storage.delete(asset.cleared_key)
                store_bytes(asset.cleared_key, payload)
            asset.state = EvidenceAsset.State.CLEARED
        asset.checked_at = now
        asset.save(update_fields=["state", "checked_at", "rejection_code"])
        transaction.on_commit(partial(default_storage.delete, asset.quarantine_key), robust=True)
        return asset


def purge_expired_evidence(*, limit=100):
    require_local_intake()
    if not 1 <= limit <= 100:
        raise ValidationError("Choose a purge limit from 1 to 100.")
    removed = 0
    children = EvidenceAsset.objects.filter(parent_id=OuterRef("pk"))
    while removed < limit:
        with transaction.atomic(durable=True):
            asset = (EvidenceAsset.objects.select_for_update(skip_locked=True)
                     .filter(retain_until__lte=timezone.now()).filter(~Exists(children))
                     .order_by("retain_until", "pk").first())
            if asset is None:
                break
            default_storage.delete(asset.quarantine_key)
            default_storage.delete(asset.cleared_key)
            asset.delete()
            removed += 1
    return removed
