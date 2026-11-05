"""Scan quarantined bytes and validate allowed formats in a bounded child process."""

import os
import socket
import struct
import subprocess
import sys
import warnings
from io import BytesIO
from pathlib import Path
from time import monotonic

MAX_EVIDENCE_BYTES = 20_000_000
MAX_EVIDENCE_FILES = 5
MIME_BY_SUFFIX = {".pdf": "application/pdf", ".jpeg": "image/jpeg", ".jpg": "image/jpeg", ".png": "image/png"}
MAX_PIXELS = 16_000_000


class EvidenceCheckUnavailable(RuntimeError):
    """A retryable failure. The file stays in quarantine."""


def scan_clean(payload, port):
    deadline = monotonic() + 20
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=20) as conn:
            def remaining():
                timeout = deadline - monotonic()
                if timeout <= 0:
                    raise TimeoutError
                conn.settimeout(timeout)

            remaining()
            conn.sendall(b"zINSTREAM\x00")
            for offset in range(0, len(payload), 65536):
                chunk = payload[offset:offset + 65536]
                remaining()
                conn.sendall(struct.pack("!I", len(chunk)) + chunk)
            remaining()
            conn.sendall(b"\x00" * 4)
            response = bytearray()
            while b"\x00" not in response and len(response) < 4096:
                remaining()
                chunk = conn.recv(4096 - len(response))
                if not chunk:
                    break
                response.extend(chunk)
    except OSError as exc:
        raise EvidenceCheckUnavailable("The local malware scanner is unavailable.") from exc

    if response == b"stream: OK\x00":
        return True
    if response.startswith(b"stream: ") and response.endswith(b" FOUND\x00") and response.count(b"\x00") == 1:
        return False
    raise EvidenceCheckUnavailable("The local malware scanner returned an incomplete or failed check.")


def format_is_safe(payload, mime_type):
    command = [sys.executable, "-I", str(Path(__file__).resolve()), mime_type]
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
    try:
        result = subprocess.run(command, input=payload, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=env, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise EvidenceCheckUnavailable("The evidence format check could not finish.") from exc
    if result.returncode in {0, 2}:
        return result.returncode == 0
    raise EvidenceCheckUnavailable("The evidence format checker failed.")


def validate_pdf(payload):
    import pikepdf

    if not payload.startswith(b"%PDF-") or not payload.rstrip().endswith(b"%%EOF"):
        return False
    active_keys = {
        "/A", "/AA", "/AF", "/AcroForm", "/Collection", "/EF", "/EmbeddedFiles", "/JavaScript", "/JS",
        "/OpenAction", "/RichMediaContent", "/RichMediaSettings", "/XFA", "/3DD",
    }
    active_types = {
        "/3D", "/Action", "/EmbeddedFile", "/FileAttachment", "/Filespec", "/GoToE", "/GoToR", "/ImportData",
        "/JavaScript", "/Launch", "/Movie", "/Rendition", "/RichMedia", "/Screen", "/Sound", "/SubmitForm",
        "/URI", "/Widget",
    }
    try:
        with pikepdf.Pdf.open(BytesIO(payload), attempt_recovery=False) as pdf:
            if pdf.is_encrypted or len(pdf.objects) > 20_000 or not 1 <= len(pdf.pages) <= 1000:
                return False
            pending = [pdf.trailer, *pdf.objects]
            seen = set()
            inspected = 0
            while pending:
                node = pending.pop()
                inspected += 1
                if inspected + len(pending) > 100_000:
                    return False
                if not isinstance(node, (pikepdf.Dictionary, pikepdf.Array, pikepdf.Stream)):
                    continue
                if node.is_indirect:
                    if node.objgen in seen:
                        continue
                    seen.add(node.objgen)
                if isinstance(node, pikepdf.Array):
                    pending.extend(node)
                    continue
                if isinstance(node, pikepdf.Stream):
                    node = node.stream_dict
                    if "/F" in node:
                        return False
                if active_keys.intersection(node.keys()):
                    return False
                for key, value in node.items():
                    if key in {"/Type", "/Subtype", "/S"} and isinstance(value, pikepdf.Name) and str(value) in active_types:
                        return False
                    pending.append(value)
            return not pdf.get_warnings()
    except (pikepdf.PdfError, ValueError, TypeError):
        return False


def validate_image(payload, image_format):
    from PIL import Image

    end_marker = b"\xff\xd9" if image_format == "JPEG" else b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
    if not payload.endswith(end_marker):
        return False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(payload), formats=[image_format]) as image:
                if image.width * image.height > MAX_PIXELS or getattr(image, "n_frames", 1) != 1:
                    return False
                image.verify()
            with Image.open(BytesIO(payload), formats=[image_format]) as image:
                image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombWarning, Image.DecompressionBombError):
        return False
    return True


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    mime = sys.argv[1]
    data = sys.stdin.buffer.read(MAX_EVIDENCE_BYTES + 1)
    if not 1 <= len(data) <= MAX_EVIDENCE_BYTES or mime not in MIME_BY_SUFFIX.values():
        sys.exit(2)
    valid = validate_pdf(data) if mime == "application/pdf" else validate_image(data, mime.split("/")[1].upper())
    sys.exit(0 if valid else 2)
