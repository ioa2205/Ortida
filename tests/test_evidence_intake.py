import hashlib
import json
from datetime import timedelta
from io import BytesIO, StringIO

import pikepdf
import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import CommandError, call_command
from django.utils import timezone
from PIL import Image

from ortida.core import evidence_intake as intake
from ortida.core.evidence_checks import MAX_EVIDENCE_BYTES, EvidenceCheckUnavailable, format_is_safe
from ortida.core.models import EvidenceAsset, SourceItem, SourcePolicy


@pytest.fixture
def source(transactional_db, settings, tmp_path):
    settings.DEBUG = True
    settings.ON_RAILWAY = False
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {"location": tmp_path / "private"}},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    now = timezone.now()
    policy = SourcePolicy.objects.create(
        name="Fixture", domain="example.org", source_class="synthetic", owner_ref="fixture-editor",
        terms_ref="fixture-terms", legal_basis_ref="fixture-basis", scope="Fictional test files", active=True,
        review_due=now + timedelta(days=30), can_store_original=True, can_publish_excerpt=True,
        refresh_rule="Fixture only", deletion_rule="Expire after the rehearsal",
    )
    return SourceItem.objects.create(policy=policy, external_id="fixture", title="Synthetic source",
                                     publisher="Fixture", original_language="en", captured_at=now, last_checked_at=now)


def picture(image_format="PNG", color="blue"):
    output = BytesIO()
    Image.new("RGB", (12, 12), color=color).save(output, format=image_format)
    return output.getvalue()


def pdf_bytes(*, active=False):
    output = BytesIO()
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        if active:
            pdf.Root.OpenAction = pikepdf.Dictionary(S=pikepdf.Name.JavaScript, JS=pikepdf.String("1 + 1"))
        pdf.save(output, object_stream_mode=pikepdf.ObjectStreamMode.generate)
    return output.getvalue()


def stage(source, payload, name="fixture.png", **options):
    return intake.stage_evidence(source.pk, [ContentFile(payload, name=name)], ["Page or frame 1"],
                                 rights_ref="synthetic fixture permission", **options)[0]


def test_cli_stages_and_checks_supported_files_without_exposing_originals(source, tmp_path, client, monkeypatch):
    payloads = [picture(), picture("JPEG"), pdf_bytes()]
    paths = [tmp_path / name for name in ("original.png", "image.jpeg", "document.pdf")]
    for path, payload in zip(paths, payloads, strict=True):
        path.write_bytes(payload)
    args = ["stage", str(source.pk), *(str(path) for path in paths), "--rights-ref", "fixture rights"]
    for locator in ("Frame 1", "Frame 2", "Page 1"):
        args.extend(["--locator", locator])
    output = StringIO()
    call_command("evidence_intake", *args, stdout=output)
    rows = json.loads(output.getvalue())
    assert len(rows) == 3 and all(row["state"] == "quarantined" for row in rows)
    output = StringIO()
    call_command("evidence_intake", *args, stdout=output)
    assert json.loads(output.getvalue()) == rows

    scanned = []

    def scan(payload, port):
        scanned.append(payload)
        assert port == 3310
        return True

    monkeypatch.setattr(intake, "scan_clean", scan)
    for row, payload in zip(rows, payloads, strict=True):
        asset = EvidenceAsset.objects.get(pk=row["id"])
        assert asset.sha256 == hashlib.sha256(payload).hexdigest()
        assert default_storage.exists(asset.quarantine_key)
        assert not default_storage.exists(asset.cleared_key)
        if asset.mime_type == "image/png":
            default_storage.save(asset.cleared_key, ContentFile(b"interrupted private copy"))
        output = StringIO()
        call_command("evidence_intake", "check", row["id"], stdout=output)
        assert json.loads(output.getvalue())[0]["state"] == "cleared"
        assert intake.read_blob(asset.cleared_key) == payload
        assert not default_storage.exists(asset.quarantine_key)
        assert client.get(f"/media/private/{asset.cleared_key}").status_code == 404
        assert client.get(f"/{asset.cleared_key}").status_code == 404
        assert intake.process_evidence(asset.pk).state == "cleared"
    assert scanned == payloads


def test_unavailable_scanner_is_retryable_and_malware_never_reaches_parser(source, monkeypatch):
    asset = stage(source, picture())

    def unavailable(*args):
        raise EvidenceCheckUnavailable("Scanner offline")

    def parser(*args):
        raise AssertionError("The parser must run only after a clean scan")

    monkeypatch.setattr(intake, "scan_clean", unavailable)
    monkeypatch.setattr(intake, "format_is_safe", parser)
    with pytest.raises(CommandError, match="Scanner offline"):
        call_command("evidence_intake", "check", str(asset.pk), stdout=StringIO())
    asset.refresh_from_db()
    assert asset.state == "quarantined" and default_storage.exists(asset.quarantine_key)
    monkeypatch.setattr(intake, "scan_clean", lambda *_: False)
    assert intake.process_evidence(asset.pk).rejection_code == "malware"
    assert not default_storage.exists(asset.quarantine_key)
    assert not default_storage.exists(asset.cleared_key)


def test_mislabeled_and_active_uploads_are_rejected(source, monkeypatch):
    monkeypatch.setattr(intake, "scan_clean", lambda *_: True)
    for payload, filename in [(b"<html>fixture</html>", "fixture.png"), (pdf_bytes(active=True), "fixture.pdf")]:
        asset = stage(source, payload, filename)
        result = intake.process_evidence(asset.pk)
        assert (result.state, result.rejection_code) == ("rejected", "format")
        assert not default_storage.exists(asset.cleared_key)
    assert not format_is_safe(picture() + b"trailing fixture", "image/png")


def test_batch_limits_roll_back_metadata_and_files(source, tmp_path):
    files = [ContentFile(picture(), name="one.png"), ContentFile(b"x" * (MAX_EVIDENCE_BYTES + 1), name="two.png")]
    with pytest.raises(ValidationError, match="20 MB"):
        intake.stage_evidence(source.pk, files, ["One", "Two"], rights_ref="fixture rights")
    with pytest.raises(ValidationError, match="one to five"):
        intake.stage_evidence(source.pk, [files[0]] * 6, ["One"] * 6, rights_ref="fixture rights")
    with pytest.raises(ValidationError, match="PDF, JPEG or PNG"):
        stage(source, b"fixture", "fixture.svg")
    assert not EvidenceAsset.objects.exists()
    assert not any(path.is_file() for path in (tmp_path / "private").rglob("*"))


def test_redacted_derivative_has_separate_private_bytes_and_expires_with_parent(source, monkeypatch):
    monkeypatch.setattr(intake, "scan_clean", lambda *_: True)
    original = stage(source, picture(), retention_hours=1)
    with pytest.raises(ValidationError, match="cleared original"):
        stage(source, picture(color="black"), parent_id=original.pk, redaction_note="Contact detail masked")
    original = intake.process_evidence(original.pk)
    derivative = stage(source, picture(color="black"), parent_id=original.pk, redaction_note="Contact detail masked")
    derivative = intake.process_evidence(derivative.pk)
    assert derivative.parent_id == original.pk and derivative.redaction_note == "Contact detail masked"
    assert derivative.retain_until == original.retain_until
    assert original.cleared_key.startswith("evidence/originals/")
    assert derivative.cleared_key.startswith("evidence/derivatives/")
    assert intake.purge_expired_evidence() == 0
    EvidenceAsset.objects.update(retain_until=timezone.now() - timedelta(seconds=1))
    assert intake.purge_expired_evidence() == 2
    assert not EvidenceAsset.objects.exists()
    assert not default_storage.exists(original.cleared_key)
    assert not default_storage.exists(derivative.cleared_key)


def test_policy_revocation_and_hosted_mode_keep_intake_closed(source, settings):
    asset = stage(source, picture())
    source.policy.can_store_original = False
    source.policy.save(update_fields=["can_store_original"])
    with pytest.raises(ValidationError, match="permit private storage"):
        intake.process_evidence(asset.pk)
    assert default_storage.exists(asset.quarantine_key)
    settings.ON_RAILWAY = True
    with pytest.raises(CommandError, match="local synthetic rehearsal"):
        call_command("evidence_intake", "purge-expired", stdout=StringIO())
