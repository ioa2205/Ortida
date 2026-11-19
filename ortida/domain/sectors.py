"""Strictly typed sector and domain taxonomy for Ortida."""

from __future__ import annotations

from typing import Final

SECTOR_CHOICES: Final[tuple[tuple[str, str], ...]] = (
    ("real_estate", "Real estate & developers"),
    ("fintech", "Fintech, banks & finance"),
    ("edtech", "Education & courses"),
    ("retail", "Retail & delivery"),
    ("telecom", "Telecom & digital"),
    ("auto_travel", "Auto & travel"),
    ("food", "Food & hospitality"),
    ("beauty", "Beauty & consumer goods"),
    ("media", "Media, events & agencies"),
    ("other", "Other"),
)

SECTOR_SLUGS: Final[frozenset[str]] = frozenset(slug for slug, _ in SECTOR_CHOICES)

FLAGSHIP_SECTORS: Final[tuple[str, ...]] = (
    "real_estate",
    "fintech",
    "edtech",
    "retail",
    "telecom",
    "auto_travel",
    "food",
    "beauty",
)


def normalize_sector(value: str | None) -> str:
    """Return a valid sector slug, defaulting to 'other'."""
    cleaned = (value or "").strip().lower()
    return cleaned if cleaned in SECTOR_SLUGS else "other"
