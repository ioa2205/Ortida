"""Read bounded, operator-supplied media. These inputs never trigger a download."""

import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

MAX_MEDIA_BYTES = 8_000_000
MAX_VIDEO_SECONDS = 45


@dataclass(frozen=True)
class MediaInput:
    mime_type: str
    data: bytes
    offset: int
    duration: float = 0


def video_duration(data):
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "pipe", "-f", "mov",
             "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", "-i", "pipe:0"],
            input=data, capture_output=True, timeout=12, check=True,
        )
        metadata = json.loads(result.stdout)
        duration = float(metadata["format"]["duration"])
        streams = metadata["streams"]
        video = [stream for stream in streams if stream["codec_type"] == "video"]
        if len(video) != 1 or max(video[0]["width"], video[0]["height"]) > 4096:
            raise ValueError
    except FileNotFoundError as exc:
        raise ValueError("Install FFprobe to validate an MP4 clip.") from exc
    except (subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("Provide a readable MP4 clip with one video stream up to 4096 pixels.") from exc
    if not math.isfinite(duration) or not 0 < duration <= MAX_VIDEO_SECONDS:
        raise ValueError(f"Trim video to a clip of {MAX_VIDEO_SECONDS} seconds or less.")
    return duration


def load_media(items, directory):
    if not isinstance(items, list) or len(items) > 4:
        raise ValueError("Supply up to four local media files.")
    directory = directory.resolve()
    remaining_bytes = MAX_MEDIA_BYTES
    total_duration = 0
    media = []
    for item in items:
        if (not isinstance(item, dict) or not item.keys() <= {"file", "offset_seconds"}
                or not isinstance(item.get("file"), str)):
            raise ValueError("Each media item needs a relative file path.")
        relative = Path(item["file"])
        path = (directory / relative).resolve()
        if relative.is_absolute() or relative.drive or not path.is_relative_to(directory) or not path.is_file():
            raise ValueError("Keep media files in the manifest directory or one of its subdirectories.")
        offset = item.get("offset_seconds", 0)
        if type(offset) is not int or not 0 <= offset <= 86_400:
            raise ValueError("Clip offsets must be whole seconds in the original video.")
        with path.open("rb") as handle:
            data = handle.read(remaining_bytes + 1)
        remaining_bytes -= len(data)
        if remaining_bytes < 0:
            raise ValueError("Keep combined media below 8 MB per post.")
        if path.suffix.lower() == ".mp4" and data[4:8] == b"ftyp":
            duration = video_duration(data)
            total_duration += duration
            if total_duration > MAX_VIDEO_SECONDS:
                raise ValueError(f"Keep the total clip duration under {MAX_VIDEO_SECONDS} seconds per post.")
            media.append(MediaInput("video/mp4", data, offset, duration))
        elif offset:
            raise ValueError("Only video clips can have a time offset.")
        elif path.suffix.lower() in {".jpeg", ".jpg"} and data.startswith(b"\xff\xd8\xff"):
            media.append(MediaInput("image/jpeg", data, 0))
        elif path.suffix.lower() == ".png" and data.startswith(b"\x89PNG\r\n\x1a\n"):
            media.append(MediaInput("image/png", data, 0))
        else:
            raise ValueError("Supply a JPEG, PNG or MP4 file with a matching file signature.")
    return media
