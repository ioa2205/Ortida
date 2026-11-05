import json
from contextlib import ExitStack
from pathlib import Path
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from ortida.core.evidence_checks import MAX_EVIDENCE_FILES, EvidenceCheckUnavailable
from ortida.core.evidence_intake import (
    REHEARSAL_RETENTION_HOURS,
    process_evidence,
    purge_expired_evidence,
    require_local_intake,
    stage_evidence,
)
from ortida.core.models import EvidenceAsset, SourceItem


class Command(BaseCommand):
    help = "Stage, check or expire private evidence for the local synthetic rehearsal."

    def add_arguments(self, parser):
        actions = parser.add_subparsers(dest="action", required=True)
        stage = actions.add_parser("stage")
        stage.add_argument("source_id", type=UUID)
        stage.add_argument("files", type=Path, nargs="+")
        stage.add_argument("--locator", action="append", required=True)
        stage.add_argument("--rights-ref", required=True)
        stage.add_argument("--retention-hours", type=int, default=REHEARSAL_RETENTION_HOURS)
        stage.add_argument("--parent", type=UUID)
        stage.add_argument("--redaction-note", default="")
        check = actions.add_parser("check")
        check.add_argument("asset_id", type=UUID)
        check.add_argument("--scanner-port", type=int, default=3310)
        purge = actions.add_parser("purge-expired")
        purge.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        try:
            require_local_intake()
            if options["action"] == "stage":
                paths = options["files"]
                if not 1 <= len(paths) <= MAX_EVIDENCE_FILES or not all(path.is_file() for path in paths):
                    raise ValidationError("Supply one to five local files.")
                with ExitStack() as stack:
                    files = [File(stack.enter_context(path.open("rb")), name=path.name) for path in paths]
                    assets = stage_evidence(options["source_id"], files, options["locator"],
                                            rights_ref=options["rights_ref"], retention_hours=options["retention_hours"],
                                            parent_id=options["parent"], redaction_note=options["redaction_note"])
            elif options["action"] == "check":
                assets = [process_evidence(options["asset_id"], scanner_port=options["scanner_port"])]
            else:
                self.stdout.write(json.dumps({"removed": purge_expired_evidence(limit=options["limit"])}))
                return
        except (EvidenceAsset.DoesNotExist, SourceItem.DoesNotExist) as exc:
            raise CommandError("The requested source or asset is unavailable.") from exc
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        except EvidenceCheckUnavailable as exc:
            raise CommandError(str(exc)) from exc
        except OSError as exc:
            raise CommandError("Private evidence storage could not complete the operation.") from exc

        self.stdout.write(json.dumps([{"id": str(asset.pk), "state": asset.state, "rejection": asset.rejection_code}
                                      for asset in assets]))
