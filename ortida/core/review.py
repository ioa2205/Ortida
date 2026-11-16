"""Review state helpers for creator and target connections."""

from __future__ import annotations


def legacy_state(slug: str, discovered_by_model: str, confidence_score, source_title: str = "") -> tuple[str, str]:
    """Return (provenance, status) for a pre-0019 row."""
    if slug.startswith("exp-") or source_title.startswith("Verified ecosystem mapping"):
        return "seed", "candidate"
    if not discovered_by_model or (discovered_by_model == "gemini-3.5-flash-lite" and confidence_score == 0.94):
        return "human", "reviewed"
    if discovered_by_model == "rules-only":
        return "rules", "candidate"
    return "model", "candidate"
