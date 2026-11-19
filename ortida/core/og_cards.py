"""Dynamic server-rendered borderless Signal Lab Open Graph PNG cards for Telegram & social sharing."""

from __future__ import annotations

import io
import textwrap
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CARD_W = 1200
CARD_H = 630

# Ortida 3.0 — Signal Lab borderless graphic palette
CANVAS = (247, 247, 248)
SURFACE = (255, 255, 255)
SLAB = (20, 22, 27)
SOFT_BG = (236, 238, 242)
INK = (17, 18, 21)
MUTED = (90, 96, 108)
COBALT = (28, 78, 216)
CRIMSON = (201, 53, 43)
EMERALD = (19, 122, 84)
OCHRE = (201, 130, 22)

_BASE = Path(__file__).resolve().parents[2]

_FONT_CANDIDATES = {
    "bold": [
        _BASE / "static" / "fonts" / "Onest-Bold.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
    ],
    "regular": [
        _BASE / "static" / "fonts" / "Onest-Regular.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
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
    return (text or "").replace("→", " — ").replace("←", " — ").replace("↗", "")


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
    """Render a crisp 1200x630 borderless Signal Lab PNG card for Telegram & web previews."""
    tone_color = {
        "cobalt": COBALT,
        "vermilion": CRIMSON,
        "botanical": EMERALD,
        "ochre": OCHRE,
    }.get(stamp_tone, COBALT)

    # Saturated outer Pudding/Signal Lab color block — zero 1px outlines
    img = Image.new("RGB", (CARD_W, CARD_H), tone_color)
    draw = ImageDraw.Draw(img)

    pad = 36
    draw.rounded_rectangle([pad, pad, CARD_W - pad, CARD_H - pad], radius=28, fill=SURFACE)

    f_logo = _load_font("bold", 28)
    f_pill = _load_font("bold", 18)
    f_title = _load_font("bold", 48)
    f_body = _load_font("regular", 24)
    f_meta = _load_font("bold", 19)

    x0 = pad + 48
    x1 = CARD_W - pad - 48
    y = pad + 40

    # Clean lowercase wordmark + soft borderless kicker pill
    draw.text((x0, y), "ortida", fill=INK, font=f_logo)

    kicker_clean = _clean_glyphs(kicker)[:42]
    if kicker_clean:
        kb = draw.textbbox((0, 0), kicker_clean, font=f_pill)
        kw = (kb[2] - kb[0]) + 28
        kh = (kb[3] - kb[1]) + 14
        kx0 = x0 + 124
        draw.rounded_rectangle([kx0, y + 2, kx0 + kw, y + 2 + kh], radius=18, fill=SOFT_BG)
        draw.text((kx0 + 14, y + 6), kicker_clean, fill=MUTED, font=f_pill)

    if stamp_text:
        stamp_clean = _clean_glyphs(stamp_text)[:34]
        sb = draw.textbbox((0, 0), stamp_clean, font=f_pill)
        sw = (sb[2] - sb[0]) + 30
        sh = (sb[3] - sb[1]) + 16
        sx0 = x1 - sw
        draw.rounded_rectangle([sx0, y + 1, x1, y + 1 + sh], radius=18, fill=tone_color)
        draw.text((sx0 + 15, y + 6), stamp_clean, fill=SURFACE, font=f_pill)

    # Bold headline
    y += 74
    for line in _wrap_lines(title, width=34, max_lines=2):
        draw.text((x0, y), line, fill=INK, font=f_title)
        y += 60

    # Optional verbatim quote in a soft borderless recessed block
    if quote:
        y += 14
        q_lines = _wrap_lines(f"«{quote}»", width=62, max_lines=2)
        q_h = 28 + len(q_lines) * 32
        draw.rounded_rectangle([x0, y, x1, y + q_h], radius=16, fill=SOFT_BG)
        qy = y + 14
        for line in q_lines:
            draw.text((x0 + 22, qy), line, fill=INK, font=f_body)
            qy += 32
        y += q_h + 18
    else:
        y += 14

    # Body summary
    body_max = 2 if quote else 3
    for line in _wrap_lines(body, width=64, max_lines=body_max):
        draw.text((x0, y), line, fill=MUTED, font=f_body)
        y += 36

    # Bottom dark monolith footer bar inside the card (borderless)
    bar_h = 66
    bar_y0 = CARD_H - pad - bar_h - 24
    draw.rounded_rectangle([x0, bar_y0, x1, bar_y0 + bar_h], radius=16, fill=SLAB)
    meta_line = "  ·  ".join(_clean_glyphs(item) for item in (meta_items or []) if item)[:78]
    draw.text((x0 + 24, bar_y0 + 20), meta_line, fill=(215, 220, 228), font=f_meta)

    fr_bbox = draw.textbbox((0, 0), footer_right, font=f_meta)
    fr_w = fr_bbox[2] - fr_bbox[0]
    draw.text((x1 - fr_w - 24, bar_y0 + 20), footer_right, fill=SURFACE, font=f_meta)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
