"""Dynamic server-rendered archival Open Graph PNG cards for Telegram & social sharing."""

from __future__ import annotations

import io
import textwrap
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CARD_W = 1200
CARD_H = 630

# Tashkent Archival Gazette palette
PAPER = (246, 243, 236)
SURFACE = (255, 253, 249)
TINT = (236, 231, 220)
INK = (22, 22, 20)
MUTED = (92, 88, 79)
RULE = (215, 208, 194)
COBALT = (27, 67, 110)
VERMILION = (181, 61, 36)
BOTANICAL = (31, 94, 59)
OCHRE = (143, 98, 20)

_BASE = Path(__file__).resolve().parents[2]

_FONT_CANDIDATES = {
    "serif_bold": [
        _BASE / "static" / "fonts" / "IBMPlexSerif-Bold.ttf",
        Path("/usr/share/fonts/truetype/ibm-plex/IBMPlexSerif-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"),
        Path("C:/Windows/Fonts/georgiab.ttf"),
    ],
    "serif": [
        _BASE / "static" / "fonts" / "IBMPlexSerif-Regular.ttf",
        Path("/usr/share/fonts/truetype/ibm-plex/IBMPlexSerif-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
        Path("C:/Windows/Fonts/georgia.ttf"),
    ],
    "sans_bold": [
        _BASE / "static" / "fonts" / "IBMPlexSans-SemiBold.ttf",
        Path("/usr/share/fonts/truetype/ibm-plex/IBMPlexSans-SemiBold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
    ],
    "sans": [
        _BASE / "static" / "fonts" / "IBMPlexSans-Regular.ttf",
        Path("/usr/share/fonts/truetype/ibm-plex/IBMPlexSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
    ],
    "mono": [
        _BASE / "static" / "fonts" / "IBMPlexMono-Regular.ttf",
        Path("/usr/share/fonts/truetype/ibm-plex/IBMPlexMono-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        Path("C:/Windows/Fonts/consola.ttf"),
    ],
}


@lru_cache(maxsize=32)
def _load_font(role: str, size: int):
    for candidate in _FONT_CANDIDATES.get(role, ()):
        if candidate.is_file():
            try:
                return ImageFont.truetype(str(candidate), size=size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def _clean_glyphs(text: str) -> str:
    """Replace arrows/symbols missing from classic serif fonts (e.g. Georgia) with archival typography."""
    return (text or "").replace("→", "—").replace("←", "—").replace("↗", "")


def _wrap_lines(text: str, width: int, max_lines: int) -> list[str]:
    clean = " ".join(_clean_glyphs(text).split())
    if not clean:
        return []
    lines = textwrap.wrap(clean, width=width, break_long_words=False, break_on_hyphens=False)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" .,:;") + "…"
    return lines


def render_og_card(
    *,
    kicker: str,
    title: str,
    body: str,
    stamp_text: str = "",
    stamp_tone: str = "cobalt",
    meta_items: list[str] | None = None,
    quote: str = "",
    footer_right: str = "ortida.uz",
) -> bytes:
    """Render a crisp 1200x630 archival-paper PNG card suitable for Telegram & web previews."""
    img = Image.new("RGB", (CARD_W, CARD_H), PAPER)
    draw = ImageDraw.Draw(img)

    # Outer archival paper frame
    pad = 44
    draw.rectangle([pad, pad, CARD_W - pad, CARD_H - pad], fill=SURFACE, outline=RULE, width=2)
    # Heavy newspaper top rule
    draw.rectangle([pad, pad, CARD_W - pad, pad + 6], fill=INK)

    f_masthead = _load_font("serif_bold", 26)
    f_mono = _load_font("mono", 18)
    f_mono_sm = _load_font("mono", 16)
    f_title = _load_font("serif_bold", 48)
    f_body = _load_font("sans", 24)
    f_quote = _load_font("serif", 22)

    # Masthead bar
    x0 = pad + 42
    x1 = CARD_W - pad - 42
    y = pad + 28
    draw.text((x0, y), "ORTIDA.", fill=INK, font=f_masthead)
    draw.text((x0 + 132, y + 6), kicker.upper()[:52], fill=COBALT, font=f_mono)

    if stamp_text:
        tone_color = {
            "cobalt": COBALT,
            "vermilion": VERMILION,
            "botanical": BOTANICAL,
            "ochre": OCHRE,
        }.get(stamp_tone, COBALT)
        stamp_label = stamp_text.upper()[:34]
        bbox = draw.textbbox((0, 0), stamp_label, font=f_mono_sm)
        sw = (bbox[2] - bbox[0]) + 24
        sh = (bbox[3] - bbox[1]) + 14
        sx0 = x1 - sw
        sy0 = y + 1
        draw.rectangle([sx0, sy0, x1, sy0 + sh], outline=tone_color, width=2)
        draw.text((sx0 + 12, sy0 + 5), stamp_label, fill=tone_color, font=f_mono_sm)

    y += 50
    draw.line([(x0, y), (x1, y)], fill=RULE, width=1)

    # Title
    y += 28
    for line in _wrap_lines(title, width=36, max_lines=2):
        draw.text((x0, y), line, fill=INK, font=f_title)
        y += 58

    # Optional verbatim quote well
    if quote:
        y += 12
        q_lines = _wrap_lines(f"«{quote}»", width=66, max_lines=2)
        q_h = 26 + len(q_lines) * 30
        draw.rectangle([x0, y, x1, y + q_h], fill=TINT)
        draw.rectangle([x0, y, x0 + 5, y + q_h], fill=COBALT)
        qy = y + 13
        for line in q_lines:
            draw.text((x0 + 20, qy), line, fill=INK, font=f_quote)
            qy += 30
        y += q_h + 18
    else:
        y += 12

    # Body summary
    body_max = 2 if quote else 4
    for line in _wrap_lines(body, width=68, max_lines=body_max):
        draw.text((x0, y), line, fill=MUTED, font=f_body)
        y += 34

    # Footer metadata strip
    footer_y = CARD_H - pad - 68
    draw.line([(x0, footer_y), (x1, footer_y)], fill=RULE, width=1)
    meta_line = "  ·  ".join(item for item in (meta_items or []) if item)[:84]
    draw.text((x0, footer_y + 20), meta_line, fill=MUTED, font=f_mono_sm)

    fr_bbox = draw.textbbox((0, 0), footer_right, font=f_mono)
    fr_w = fr_bbox[2] - fr_bbox[0]
    draw.text((x1 - fr_w, footer_y + 18), footer_right, fill=INK, font=f_mono)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
