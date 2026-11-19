"""Multilingual Uzbek Latin, Uzbek Cyrillic, and Russian search normalization."""

from __future__ import annotations

import unicodedata

APOSTROPHES = str.maketrans({c: "'" for c in "ʻ‘’ʼ`´"})
CYRILLIC = dict(
    zip(
        "абвгдеёзийклмнопрстуфхцэьыъ",
        ["a", "b", "v", "g", "d", "e", "yo", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "x", "ts", "e", "", "i", ""],
        strict=True,
    )
)
CYRILLIC.update({
    "ў": "o'",
    "қ": "q",
    "ғ": "g'",
    "ҳ": "h",
    "ж": "j",
    "ч": "ch",
    "ш": "sh",
    "щ": "shch",
    "ю": "yu",
    "я": "ya",
})


def search_key(value: str) -> str:
    """Normalize names, handles, and Uzbek Cyrillic/Latin text for matching."""
    text = unicodedata.normalize("NFKC", value or "").casefold().translate(APOSTROPHES)
    return " ".join("".join(CYRILLIC.get(c, c) for c in text).split())
