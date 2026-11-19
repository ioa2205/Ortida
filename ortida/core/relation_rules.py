"""Shared relation taxonomy, allowed endpoint types, and review/stance constants."""

from __future__ import annotations

TARGET_KINDS = {
    "promotion": {
        "brand", "company", "agency", "event", "organization",
        "it_course", "learning_center", "promo_network", "investigated",
    },
    "campaign": {"brand", "company", "organization", "learning_center", "promo_network", "investigated", "media"},
    "collaboration": {
        "brand", "company", "organization", "public_figure", "educator",
        "learning_center", "promo_network", "investigated",
    },
    "credit": {"media"},
    "award": {"event"},
    "contact": {"agency", "promo_network"},
    "founding": {"brand", "company", "organization", "agency", "learning_center", "promo_network", "media"},
    "teaches_at": {"learning_center", "organization"},
    "instructs_course": {"it_course", "learning_center"},
    "offers_course": {"it_course", "learning_center", "organization"},
    "network_member": {"promo_network", "agency"},
    "high_risk_promo": {"investigated", "company", "brand", "promo_network", "organization"},
    "affiliated_with": {"company", "brand", "organization", "public_figure", "learning_center", "investigated"},
}

MODEL_KINDS = ("promotion", "campaign", "collaboration", "contact", "founding", "teaches_at", "instructs_course")
AUTO_ACCEPT_KINDS = ("promotion", "collaboration")
RELATION_STANCES = ("promotes", "own_project")          # a relationship exists
NON_RELATION_STANCES = ("news_or_commentary", "criticism", "mention_only")


def kind_allowed(kind: str, target_kind: str) -> bool:
    return kind in TARGET_KINDS and target_kind in TARGET_KINDS[kind]
