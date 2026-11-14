"""Tiered Gemini AI routing, structured extraction, and token/cost telemetry."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.utils.text import slugify

from . import preview_gemini
from .models import AIUsageLog, CreatorPreviewConnection, CreatorPreviewTarget, SocialPostIngest
from .risk_watchlist import WATCHLISTED_ENTITIES, detect_complexity_signals, detect_risk_signals

ONE_MILLION = Decimal("1000000")
COST_QUANT = Decimal("0.000001")

# Published/configured per-1M token USD pricing used for observability estimates.
MODEL_PRICING: dict[str, dict[str, Decimal]] = {
    "gemini-3.5-flash-lite": {
        "input": Decimal("0.075"),
        "output": Decimal("0.30"),
        "cached": Decimal("0.01875"),
    },
    "gemini-3.1-flash-lite": {
        "input": Decimal("0.075"),
        "output": Decimal("0.30"),
        "cached": Decimal("0.01875"),
    },
    "gemini-3.8-flash": {
        "input": Decimal("0.30"),
        "output": Decimal("1.20"),
        "cached": Decimal("0.075"),
    },
    "gemini-4-hydrogen": {
        "input": Decimal("0.30"),
        "output": Decimal("1.20"),
        "cached": Decimal("0.075"),
    },
}

# Canonical handle/alias -> (slug, display_name, kind) lookup for high-precision multi-platform resolution.
KNOWN_TARGET_ALIASES: dict[str, tuple[str, str, str]] = {
    "one23_uz": ("one23", "ONE23", "brand"),
    "one23": ("one23", "ONE23", "brand"),
    "nrg_bi_uz": ("nrg-bi", "NRG-BI", "brand"),
    "nrg-bi": ("nrg-bi", "NRG-BI", "brand"),
    "purebyliil": ("pure-by-liil", "Pure by Liil", "brand"),
    "liil.store": ("pure-by-liil", "Pure by Liil", "brand"),
    "lesailesuz": ("les-ailes", "Les Ailes", "brand"),
    "kapitalbank.uz": ("kapitalbank", "Kapitalbank", "brand"),
    "colgate.uzbekistan": ("colgate", "Colgate", "brand"),
    "papajohnsuzbekistan": ("papa-johns-uzbekistan", "Papa Johns Uzbekistan", "brand"),
    "asialuxe.travel": ("asialuxe-travel", "Asialuxe Travel", "brand"),
    "asialuxe": ("asialuxe-travel", "Asialuxe Travel", "brand"),
    "englifyschool": ("englify", "Englify", "learning_center"),
    "sariqbola_pizza": ("sariqbola-pizza", "Sariqbola Pizza", "brand"),
    "ac_inomarka": ("ac-inomarka", "AC Inomarka", "brand"),
    "dr.althea_cis": ("dr-althea", "Dr. Althea", "brand"),
    "dr.alrhea": ("dr-althea", "Dr. Althea", "brand"),
    "yunga.tashkent": ("yunga-tashkent", "Yunga Tashkent", "brand"),
    "belbal_uz": ("belbal-uz", "Belbal", "brand"),
    "itv.uz": ("itv", "iTV", "brand"),
    "gosht.uz": ("gosht-group", "Gōsht Group", "organization"),
    "mahalla_by_gosht": ("gosht-group", "Gōsht Group", "organization"),
    "contact.school.uz": ("contact-school", "Contact School", "learning_center"),
    "uzummarket": ("uzum-market", "Uzum Market", "company"),
    "uzum_market": ("uzum-market", "Uzum Market", "company"),
    "pdp": ("pdp-academy", "PDP Academy", "learning_center"),
    "pdpuz": ("pdp-academy", "PDP Academy", "learning_center"),
    "pdp-academy": ("pdp-academy", "PDP Academy", "learning_center"),
    "click": ("click", "Click", "company"),
    "clickuz": ("click", "Click", "company"),
    "click-uz": ("click", "Click", "company"),
    "profsoyuz": ("profsoyuz-creator-network", "Profsoyuz", "promo_network"),
    "profsoyuz-creator-network": ("profsoyuz-creator-network", "Profsoyuz", "promo_network"),
    "foydali": ("foydali", "Foydali", "promo_network"),
    "foydali-promo-network": ("foydali", "Foydali", "promo_network"),
    "latmedia": ("latmedia", "LATMEDIA", "promo_network"),
    "latmedia-agency": ("latmedia", "LATMEDIA", "promo_network"),
    "najottalim": ("najot-talim", "Najot Ta'lim", "learning_center"),
    "mohirdev": ("mohirdev", "Mohirdev", "learning_center"),
    "rahimovschool": ("rahimov-school", "Rahimov School", "learning_center"),
    "artelelectronics": ("artel", "Artel", "brand"),
    "uzcard": ("uzcard", "UZCARD", "brand"),
    "aroma_parfum": ("aroma-parfum", "Aroma Parfum", "brand"),
    "aromaparfum.uz": ("aroma-parfum", "Aroma Parfum", "brand"),
    "azimcik_rek": ("azimcik-rek", "Azimchik Reklama Desk", "agency"),
    "iman": ("iman-invest", "Iman Invest", "investigated"),
    "imanum": ("iman-invest", "Iman Invest", "investigated"),
    "imaninvest": ("iman-invest", "Iman Invest", "investigated"),
    "iman_invest": ("iman-invest", "Iman Invest", "investigated"),
    "imanumapp": ("iman-invest", "Iman Invest", "investigated"),
    "iman_community": ("iman-invest", "Iman Invest", "investigated"),
    "iman.uz": ("iman-invest", "Iman Invest", "investigated"),
    "iman.invest": ("iman-invest", "Iman Invest", "investigated"),
    "imarat_development": ("imarat-development", "Imarat Development", "investigated"),
    "imaratdevelopment": ("imarat-development", "Imarat Development", "investigated"),
    "sergeli.city": ("imarat-development", "Imarat Development", "investigated"),
    "imarat.uz": ("imarat-development", "Imarat Development", "investigated"),
    "imarat_uz": ("imarat-development", "Imarat Development", "investigated"),
}

NON_COMMERCIAL_MENTION_STOPWORDS = frozenset({
    "abdukarim_mirzayev_kanali",
    "abdukarim_mirzayev_tv",
    "abdukarimmirzayev",
    "abdukarimmirzayev_admin",
    "abdukarimmirzayev-admin",
    "abdukarimmirzayevrasmiytolov_bot",
    "manager_shadiya",
    "manager-shadiya",
    "skartariss",
    "gazyoqbot",
    "sharoit_bot",
    "iivuz",
    "fuqarolar_uz",
    "na_begu",
    "gafurovumid",
    "poyqadam",
    "poyqadam_uz",
    "musaffo_tour",
    "musaffo-tour",
    "musaffotour",
    "onesec_uzb",
    "onesec-uzb",
    "trolluz",
    "kurbanoffnet",
    "xushnudbek",
    "subyektiv",
    "subyektivuz",
    "texnoplov",
    "konkurs-promo-syndicate",
})
_GENERIC_REJECTED_SLUGS = frozenset({
    "entity",
    "company",
    "organization",
    "target",
    "unknown",
    "none",
    "null",
})
_CYRILLIC_TO_LATIN = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "zh",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu",
    "я": "ya", "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h", "і": "i",
})
_COMMERCIAL_MENTION_CUE_RE = re.compile(
    r"(?:#ad\b|reklama|hamkor|sponsor|partner|founder|ambassador|\bceo\b|co-founder|"
    r"promo(?:kod)?|skidka|aksiya|kurs|academy|school|ta['’]?lim|основател|партн)",
    re.IGNORECASE,
)


def _transliterate_cyrillic(text: str) -> str:
    """Transliterate Russian/Uzbek Cyrillic text into ASCII-friendly Latin characters."""
    return (text or "").lower().translate(_CYRILLIC_TO_LATIN)


def _is_noisy_mention_handle(handle_or_slug: str) -> bool:
    """Return True if a handle/slug represents a bot, admin desk, self-signature, or civic noise."""
    cleaned = (handle_or_slug or "").strip().lstrip("@").casefold()
    if not cleaned:
        return True
    normalized_slug = slugify(_transliterate_cyrillic(cleaned))
    hyphen_variant = normalized_slug.replace("_", "-")
    underscore_variant = normalized_slug.replace("-", "_")
    if (
        cleaned in NON_COMMERCIAL_MENTION_STOPWORDS
        or cleaned.replace("_", "-") in NON_COMMERCIAL_MENTION_STOPWORDS
        or normalized_slug in NON_COMMERCIAL_MENTION_STOPWORDS
        or hyphen_variant in NON_COMMERCIAL_MENTION_STOPWORDS
        or underscore_variant in NON_COMMERCIAL_MENTION_STOPWORDS
        or normalized_slug in _GENERIC_REJECTED_SLUGS
    ):
        return True
    if (
        cleaned.endswith(("_bot", "bot", "_admin", "admin"))
        or hyphen_variant.endswith(("-bot", "-admin"))
    ):
        return True
    return False


def _safe_entity_slug(raw_slug: str, raw_name: str) -> str:
    """Generate a valid Latin slug from entity fields while rejecting placeholder slugs."""
    for candidate in (raw_slug, raw_name):
        translit = _transliterate_cyrillic(str(candidate or "").strip().lstrip("@"))
        slug = slugify(translit)[:80]
        if slug and len(slug) >= 3 and slug not in _GENERIC_REJECTED_SLUGS and not _is_noisy_mention_handle(slug):
            return slug
    return ""

VALID_TARGET_KINDS = {choice for choice, _ in CreatorPreviewTarget.Kind.choices}
VALID_CONNECTION_KINDS = {choice for choice, _ in CreatorPreviewConnection.Kind.choices}
VALID_RISK_LEVELS = {"none", "watch", "elevated", "high_risk", "investigated"}

PIPELINE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "confidence": {"type": "NUMBER"},
        "requires_deep_analysis": {"type": "BOOLEAN"},
        "entities": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "slug": {"type": "STRING"},
                    "display_name": {"type": "STRING"},
                    "kind": {"type": "STRING"},
                    "parent_name": {"type": "STRING"},
                    "risk_level": {"type": "STRING"},
                    "risk_category": {"type": "STRING"},
                    "specialty": {"type": "STRING"},
                },
                "required": ["display_name", "kind", "risk_level"],
            },
        },
        "connections": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "source_name": {"type": "STRING"},
                    "source_kind": {"type": "STRING"},
                    "target_name": {"type": "STRING"},
                    "target_kind": {"type": "STRING"},
                    "kind": {"type": "STRING"},
                    "summary": {"type": "STRING"},
                    "is_high_risk": {"type": "BOOLEAN"},
                    "risk_flag_reason": {"type": "STRING"},
                    "disclosure": {"type": "STRING"},
                    "offer": {"type": "STRING"},
                    "confidence": {"type": "NUMBER"},
                },
                "required": ["source_name", "target_name", "target_kind", "kind", "summary"],
            },
        },
        "risk_assessment": {
            "type": "OBJECT",
            "properties": {
                "is_high_risk": {"type": "BOOLEAN"},
                "risk_level": {"type": "STRING"},
                "risk_category": {"type": "STRING"},
                "summary": {"type": "STRING"},
            },
            "required": ["is_high_risk", "risk_level"],
        },
    },
    "required": ["confidence", "requires_deep_analysis", "entities", "connections", "risk_assessment"],
}

SYSTEM_PROMPT = (
    "You are an investigative relationship-mapping extractor for public Uzbek, Russian, and English social posts "
    "(Telegram, Instagram, YouTube, TikTok, and publisher articles across 2021-2026).\n"
    "Extract only entities and relationships explicitly supported by the provided text:\n"
    "- Entity kinds: public_figure, educator, company, brand, organization, agency, event, media, "
    "it_course, learning_center, promo_network, investigated. Do NOT include the post author/creator itself as an entity.\n"
    "- Connection kinds: promotion, campaign, collaboration, credit, award, contact, founding, "
    "teaches_at, instructs_course, offers_course, network_member, high_risk_promo, affiliated_with.\n"
    "- Risk levels: none, watch, elevated, high_risk, investigated.\n"
    "- Pay close attention to Instagram Reel co-authors, profile bio founders/ambassadors, IT courses, learning centers, "
    "educators (who teaches what and where), promotional giveaway rings, and financial controversies or investigated "
    "entities such as Imarat Development or Iman Invest.\n"
    "- Never invent facts. Set confidence below 0.70 and requires_deep_analysis=true whenever disclosures are vague, "
    "entities span multi-hop ownership/instruction chains, or financial risk requires closer verification."
)


def primary_model_name() -> str:
    return getattr(settings, "GEMINI_PRIMARY_MODEL", "gemini-3.5-flash-lite")


def fallback_model_name() -> str:
    return getattr(settings, "GEMINI_FALLBACK_MODEL", "gemini-3.8-flash")


def _pricing_for(model_name: str) -> dict[str, Decimal]:
    if model_name in MODEL_PRICING:
        return MODEL_PRICING[model_name]
    if "lite" in model_name.casefold():
        return MODEL_PRICING["gemini-3.5-flash-lite"]
    return MODEL_PRICING["gemini-3.8-flash"]


def calculate_cost_usd(
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
    thought_tokens: int = 0,
    cached_tokens: int = 0,
) -> Decimal:
    """Compute estimated USD cost from token counts for a Gemini model."""
    rates = _pricing_for(model_name)
    billable_prompt = max(0, prompt_tokens - max(0, cached_tokens))
    billable_output = max(0, completion_tokens) + max(0, thought_tokens)
    cost = (
        (Decimal(billable_prompt) / ONE_MILLION) * rates["input"]
        + (Decimal(max(0, cached_tokens)) / ONE_MILLION) * rates["cached"]
        + (Decimal(billable_output) / ONE_MILLION) * rates["output"]
    )
    return cost.quantize(COST_QUANT)


def estimate_fallback_equivalent_cost(
    prompt_tokens: int,
    completion_tokens: int,
    thought_tokens: int = 0,
    cached_tokens: int = 0,
) -> Decimal:
    """Estimate what a request would have cost had all calls gone to Gemini Flash 3.8."""
    return calculate_cost_usd(
        fallback_model_name(),
        prompt_tokens,
        completion_tokens,
        thought_tokens=thought_tokens,
        cached_tokens=cached_tokens,
    )


def decide_route(
    text: str,
    *,
    mentions: list[str] | None = None,
    local_cues: list[dict] | None = None,
    force_tier: str | None = None,
) -> tuple[str, str, dict[str, Any]]:
    """Determine initial routing tier ('primary' vs 'fallback') and primary reason."""
    complexity = detect_complexity_signals(text, mentions=mentions, local_cues=local_cues)
    reasons: list[str] = list(complexity.get("reasons", []))
    if force_tier in {"primary", "fallback"}:
        return force_tier, reasons[0] if reasons else f"forced_{force_tier}", complexity
    if complexity.get("is_high_risk"):
        return "fallback", "high_risk_scandal", complexity
    if complexity.get("is_ambiguous"):
        return "fallback", "ambiguous_context", complexity
    if complexity.get("is_multi_hop"):
        return "fallback", "multi_hop_chain", complexity
    return "primary", "routine_scrape", complexity


def build_pipeline_request(
    text: str,
    *,
    author_name: str = "",
    author_handle: str = "",
    platform: str = "telegram",
    mentions: list[str] | None = None,
    tier: str = "primary",
) -> bytes:
    """Serialize a structured-output Gemini generateContent payload."""
    metadata_line = f"Platform: {platform}"
    if author_name or author_handle:
        metadata_line += f" | Author: {author_name} (@{author_handle})".strip()
    if mentions:
        metadata_line += f" | Mentions: {', '.join(mentions[:12])}"

    thinking_level = "low" if tier == "fallback" else "minimal"
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": f"{metadata_line}\n\nPost text:\n{text[:6000]}"},
                ],
            },
        ],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 2048,
            "responseMimeType": "application/json",
            "responseSchema": PIPELINE_SCHEMA,
            "thinkingConfig": {"thinkingLevel": thinking_level},
        },
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()


def _normalize_target_kind(kind: str) -> str:
    cleaned = slugify(kind).replace("-", "_")
    if cleaned in VALID_TARGET_KINDS:
        return cleaned
    aliases = {
        "influencer": "public_figure",
        "blogger": "public_figure",
        "creator": "public_figure",
        "course": "it_course",
        "bootcamp": "it_course",
        "academy": "learning_center",
        "school": "learning_center",
        "teacher": "educator",
        "instructor": "educator",
        "scandal": "investigated",
    }
    return aliases.get(cleaned, "company")


def _normalize_connection_kind(kind: str) -> str:
    cleaned = slugify(kind).replace("-", "_")
    if cleaned in VALID_CONNECTION_KINDS:
        return cleaned
    aliases = {
        "teaches": "teaches_at",
        "instructor": "instructs_course",
        "course": "offers_course",
        "scandal_promo": "high_risk_promo",
        "risk_promo": "high_risk_promo",
        "affiliate": "affiliated_with",
        "promo": "promotion",
        "founder": "founding",
        "ambassador": "campaign",
        "coauthor": "collaboration",
    }
    return aliases.get(cleaned, "promotion")


def _normalize_risk_level(level: str) -> str:
    cleaned = slugify(level).replace("-", "_")
    if cleaned in VALID_RISK_LEVELS:
        return cleaned
    aliases = {
        "low": "watch",
        "medium": "elevated",
        "moderate": "elevated",
        "high": "high_risk",
        "critical": "investigated",
        "severe": "investigated",
    }
    return aliases.get(cleaned, "none")


def _compatible_connection_kind(conn_kind: str, target_kind: str) -> str:
    """Ensure connection kind and target kind satisfy CreatorPreviewConnection validation invariants."""
    if target_kind == "media":
        return "credit" if conn_kind not in {"founding"} else conn_kind
    if target_kind == "event":
        return "award"
    if conn_kind == "credit" and target_kind != "media":
        return "collaboration"
    if conn_kind == "award" and target_kind != "event":
        return "campaign"
    if conn_kind == "contact" and target_kind not in {"agency", "promo_network"}:
        return "promotion"
    if conn_kind == "teaches_at" and target_kind not in {"learning_center", "organization"}:
        return "instructs_course" if target_kind == "it_course" else "collaboration"
    if conn_kind in {"instructs_course", "offers_course"} and target_kind not in {"it_course", "learning_center", "organization"}:
        return "promotion"
    if conn_kind == "network_member" and target_kind not in {"promo_network", "agency"}:
        return "collaboration"
    return conn_kind


def _resolve_canonical_alias(raw_name_or_slug: str) -> tuple[str, str, str] | None:
    key = raw_name_or_slug.lstrip("@").strip().casefold()
    if key in KNOWN_TARGET_ALIASES:
        return KNOWN_TARGET_ALIASES[key]
    slug_key = slugify(key)
    if slug_key in KNOWN_TARGET_ALIASES:
        return KNOWN_TARGET_ALIASES[slug_key]
    return None


def _sanitize_ai_output(
    parsed: dict[str, Any],
    *,
    author_name: str = "",
    author_handle: str = "",
) -> dict[str, Any]:
    confidence = float(parsed.get("confidence") or 0.5)
    confidence = max(0.0, min(1.0, confidence))
    requires_deep = bool(parsed.get("requires_deep_analysis"))
    author_keys = {
        slugify(author_name),
        slugify(author_handle),
        author_handle.lstrip("@").casefold(),
    } - {""}

    entities: list[dict[str, str]] = []
    seen_entity_slugs: set[str] = set()
    for raw in parsed.get("entities") or []:
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("display_name") or "").strip()[:120]
        if not name:
            continue
        raw_slug = str(raw.get("slug") or name)
        alias = _resolve_canonical_alias(raw_slug) or _resolve_canonical_alias(name)
        if alias is not None:
            slug, name, default_kind = alias
            target_kind = default_kind
        else:
            if _is_noisy_mention_handle(raw_slug) or _is_noisy_mention_handle(name):
                continue
            slug = _safe_entity_slug(raw_slug, name)
            target_kind = _normalize_target_kind(str(raw.get("kind") or "company"))
        if not slug or slug in author_keys or name.lstrip("@").casefold() in author_keys:
            continue
        if slug in seen_entity_slugs:
            continue
        seen_entity_slugs.add(slug)
        entities.append({
            "slug": slug,
            "display_name": name,
            "kind": target_kind,
            "parent_name": str(raw.get("parent_name") or "").strip()[:120],
            "risk_level": _normalize_risk_level(str(raw.get("risk_level") or "none")),
            "risk_category": str(raw.get("risk_category") or "").strip()[:40],
            "specialty": str(raw.get("specialty") or "").strip()[:120],
        })

    connections: list[dict[str, Any]] = []
    for raw in parsed.get("connections") or []:
        if not isinstance(raw, dict):
            continue
        source_name = str(raw.get("source_name") or "").strip()[:120]
        target_name = str(raw.get("target_name") or "").strip()[:120]
        summary = str(raw.get("summary") or "").strip()[:1200]
        if not source_name or not target_name or not summary:
            continue
        alias = _resolve_canonical_alias(target_name)
        if alias is not None:
            _t_slug, target_name, target_kind = alias
        else:
            if _is_noisy_mention_handle(target_name) or not _safe_entity_slug(target_name, target_name):
                continue
            target_kind = _normalize_target_kind(str(raw.get("target_kind") or "company"))
        if slugify(_transliterate_cyrillic(target_name)) in author_keys:
            continue
        conn_kind = _compatible_connection_kind(
            _normalize_connection_kind(str(raw.get("kind") or "promotion")),
            target_kind,
        )
        is_high_risk = bool(raw.get("is_high_risk")) or conn_kind == "high_risk_promo"
        connections.append({
            "source_name": source_name,
            "source_kind": str(raw.get("source_kind") or "creator").strip()[:24],
            "target_name": target_name,
            "target_kind": target_kind,
            "kind": conn_kind,
            "summary": summary,
            "is_high_risk": is_high_risk,
            "risk_flag_reason": str(raw.get("risk_flag_reason") or "").strip()[:280],
            "disclosure": str(raw.get("disclosure") or "").strip()[:120],
            "offer": str(raw.get("offer") or "").strip()[:240],
            "confidence": max(0.0, min(1.0, float(raw.get("confidence") or confidence))),
        })

    raw_risk = parsed.get("risk_assessment") if isinstance(parsed.get("risk_assessment"), dict) else {}
    risk_assessment = {
        "is_high_risk": bool(raw_risk.get("is_high_risk")),
        "risk_level": _normalize_risk_level(str(raw_risk.get("risk_level") or "none")),
        "risk_category": str(raw_risk.get("risk_category") or "").strip()[:40],
        "summary": str(raw_risk.get("summary") or "").strip()[:400],
    }

    return {
        "confidence": confidence,
        "requires_deep_analysis": requires_deep,
        "entities": entities,
        "connections": connections,
        "risk_assessment": risk_assessment,
    }


def extract_rule_based_structure(
    text: str,
    *,
    author_name: str = "",
    author_handle: str = "",
    platform: str = "telegram",
    mentions: list[str] | None = None,
    known_targets: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Deterministic local extractor for entities, IT courses/educators, promo rings, and risk signals."""
    lower = text.casefold()
    source_label = author_name or (f"@{author_handle}" if author_handle else "Source channel")
    risk_signals = detect_risk_signals(text, mentions)
    complexity = detect_complexity_signals(text, mentions=mentions)
    is_founder_cue = bool(re.search(r"(?i)\b(?:founder|co-founder|основатель|asoschisi|ceo)\b", lower))
    is_ambassador_cue = bool(re.search(r"(?i)\b(?:ambassador|амбассадор|elchisi)\b", lower))
    is_coauthor_cue = "coauthor" in lower or "collaborator" in lower

    entities: list[dict[str, str]] = []
    connections: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    seen_edges: set[tuple[str, str, str]] = set()

    def add_entity(entity: dict[str, str]) -> None:
        if entity["slug"] and entity["slug"] not in seen_slugs:
            seen_slugs.add(entity["slug"])
            entities.append(entity)

    def add_connection(conn: dict[str, Any]) -> None:
        key = (
            slugify(conn["source_name"]),
            slugify(conn["target_name"]),
            conn["kind"],
        )
        if key[0] and key[1] and key not in seen_edges:
            seen_edges.add(key)
            connections.append(conn)

    # 1. Watchlisted high-risk entities (e.g., Imarat Development, Iman Invest)
    for sig in risk_signals:
        slug = sig.get("slug") or ""
        if slug and slug in WATCHLISTED_ENTITIES:
            info = WATCHLISTED_ENTITIES[slug]
            add_entity({
                "slug": slug,
                "display_name": info["display_name"],
                "kind": info["kind"],
                "parent_name": "",
                "risk_level": info["risk_level"],
                "risk_category": info["risk_category"],
                "specialty": "",
            })
            conn_kind = "network_member" if info["kind"] == "promo_network" else "high_risk_promo"
            add_connection({
                "source_name": source_label,
                "source_kind": "creator",
                "target_name": info["display_name"],
                "target_kind": info["kind"],
                "kind": conn_kind,
                "summary": f"{source_label} referenced or promoted {info['display_name']} ({sig['reason']}).",
                "is_high_risk": info["risk_level"] in {"high_risk", "investigated"},
                "risk_flag_reason": sig["reason"][:280],
                "disclosure": "",
                "offer": "",
                "confidence": 0.9,
            })

    # 1b. Canonical alias lookup across mentions
    matched_targets: list[dict[str, str]] = []
    for raw_mention in list(mentions or []):
        alias = _resolve_canonical_alias(raw_mention)
        if alias is None:
            continue
        a_slug, a_name, a_kind = alias
        entity_payload = {
            "slug": a_slug,
            "display_name": a_name,
            "kind": a_kind,
            "parent_name": "",
            "risk_level": "none",
            "risk_category": "",
            "specialty": "",
        }
        add_entity(entity_payload)
        matched_targets.append(entity_payload)
        conn_kind = "promotion"
        if a_kind == "agency" and ("rek" in a_slug or "реклама" in lower):
            conn_kind = "contact"
        elif is_founder_cue:
            conn_kind = "founding"
        elif is_ambassador_cue:
            conn_kind = "campaign"
        elif is_coauthor_cue:
            conn_kind = "collaboration"
        elif a_kind == "learning_center" and complexity.get("is_educator_course"):
            conn_kind = "teaches_at"
        conn_kind = _compatible_connection_kind(conn_kind, a_kind)
        add_connection({
            "source_name": source_label,
            "source_kind": "creator",
            "target_name": a_name,
            "target_kind": a_kind,
            "kind": conn_kind,
            "summary": f"{source_label} published {platform} evidence linking to {a_name}.",
            "is_high_risk": False,
            "risk_flag_reason": "",
            "disclosure": "",
            "offer": "",
            "confidence": 0.88,
        })

    # 2. Match known catalog targets (brands, learning centers, IT courses, educators, companies)
    for target in known_targets or []:
        t_name = target["display_name"]
        t_slug = target["slug"]
        t_kind = target["kind"]
        name_hit = bool(re.search(rf"(?<!\w){re.escape(t_name.casefold())}(?!\w)", lower))
        handle_hit = any(
            m.lstrip("@").casefold().replace(".", "").replace("_", "")
            == t_slug.replace("-", "")
            for m in (mentions or [])
        )
        if name_hit or handle_hit:
            entity_payload = {
                "slug": t_slug,
                "display_name": t_name,
                "kind": t_kind,
                "parent_name": "",
                "risk_level": target.get("risk_level", "none"),
                "risk_category": target.get("risk_category", ""),
                "specialty": "",
            }
            add_entity(entity_payload)
            matched_targets.append(entity_payload)

            conn_kind = "promotion"
            if t_kind == "learning_center" and complexity.get("is_educator_course"):
                conn_kind = "teaches_at"
            elif t_kind == "it_course":
                conn_kind = "instructs_course" if complexity.get("is_educator_course") else "promotion"
            elif t_kind == "promo_network":
                conn_kind = "network_member"
            elif entity_payload["risk_level"] in {"high_risk", "investigated"}:
                conn_kind = "high_risk_promo"
            elif t_kind == "public_figure":
                conn_kind = "collaboration"
            elif is_founder_cue:
                conn_kind = "founding"
            elif is_ambassador_cue:
                conn_kind = "campaign"
            conn_kind = _compatible_connection_kind(conn_kind, t_kind)

            add_connection({
                "source_name": source_label,
                "source_kind": "creator",
                "target_name": t_name,
                "target_kind": t_kind,
                "kind": conn_kind,
                "summary": f"{source_label} published {platform} content connecting to {t_name}.",
                "is_high_risk": entity_payload["risk_level"] in {"high_risk", "investigated"},
                "risk_flag_reason": target.get("risk_summary", "")[:280]
                if entity_payload["risk_level"] in {"high_risk", "investigated"}
                else "",
                "disclosure": "",
                "offer": "",
                "confidence": 0.78,
            })

    # 3. Link educators/courses to learning centers if both appear in the same post
    courses = [e for e in entities if e["kind"] == "it_course"]
    centers = [e for e in entities if e["kind"] == "learning_center"]
    educators = [e for e in entities if e["kind"] == "educator"]
    for center in centers:
        for course in courses:
            add_connection({
                "source_name": center["display_name"],
                "source_kind": "learning_center",
                "target_name": course["display_name"],
                "target_kind": "it_course",
                "kind": "offers_course",
                "summary": f"{center['display_name']} offers {course['display_name']} mentioned alongside {source_label}.",
                "is_high_risk": False,
                "risk_flag_reason": "",
                "disclosure": "",
                "offer": "",
                "confidence": 0.76,
            })
        for educator in educators:
            add_connection({
                "source_name": educator["display_name"],
                "source_kind": "educator",
                "target_name": center["display_name"],
                "target_kind": "learning_center",
                "kind": "teaches_at",
                "summary": f"{educator['display_name']} teaches at {center['display_name']}.",
                "is_high_risk": False,
                "risk_flag_reason": "",
                "disclosure": "",
                "offer": "",
                "confidence": 0.76,
            })

    # 4. Discovered external @mentions not yet matched to known targets
    if not matched_targets and _COMMERCIAL_MENTION_CUE_RE.search(text):
        for handle in (mentions or [])[:4]:
            cleaned = handle.lstrip("@")
            if (
                not cleaned
                or cleaned.casefold() == author_handle.casefold()
                or _is_noisy_mention_handle(cleaned)
            ):
                continue
            slug_val = _safe_entity_slug(cleaned, cleaned)
            if not slug_val:
                continue
            mention_kind = "learning_center" if any(
                kw in cleaned.casefold() for kw in ("academy", "school", "ta'lim", "talim", "edu", "pdp", "najot")
            ) else "company"
            display = cleaned.replace("_", " ").replace(".", " ").title()
            add_entity({
                "slug": slug_val,
                "display_name": display,
                "kind": mention_kind,
                "parent_name": "",
                "risk_level": "none",
                "risk_category": "",
                "specialty": "",
            })
            add_connection({
                "source_name": source_label,
                "source_kind": "creator",
                "target_name": display,
                "target_kind": mention_kind,
                "kind": "teaches_at" if mention_kind == "learning_center" and complexity.get("is_educator_course") else "promotion",
                "summary": f"{source_label} mentioned @{cleaned} on {platform}.",
                "is_high_risk": False,
                "risk_flag_reason": "",
                "disclosure": "",
                "offer": "",
                "confidence": 0.62,
            })

    highest_risk = "none"
    for rank in ("investigated", "high_risk", "elevated", "watch"):
        if any(sig.get("risk_level") == rank for sig in risk_signals):
            highest_risk = rank
            break

    return {
        "confidence": 0.85 if (entities or risk_signals) else 0.55,
        "requires_deep_analysis": bool(complexity.get("reasons")) and not entities,
        "entities": entities,
        "connections": connections,
        "risk_assessment": {
            "is_high_risk": bool(risk_signals),
            "risk_level": highest_risk,
            "risk_category": risk_signals[0]["risk_category"] if risk_signals else "",
            "summary": "; ".join(s["reason"] for s in risk_signals[:3]),
        },
    }


@dataclass
class RoutedAnalysisResult:
    """Outcome of tiered Gemini / fallback / rule analysis for one ingested post."""

    tier_used: str
    model_used: str
    routing_reason: str
    escalated: bool = False
    used_ai: bool = False
    structured: dict[str, Any] = field(default_factory=dict)
    usage_logs: list[AIUsageLog] = field(default_factory=list)
    total_cost_usd: Decimal = Decimal("0.000000")
    total_tokens: int = 0
    error: str = ""


def _record_usage_log(
    *,
    ingest_post: SocialPostIngest | None,
    model_name: str,
    tier: str,
    routing_reason: str,
    usage: dict[str, Any] | None,
    latency_ms: int,
    status: str,
    confidence: float | None = None,
    entities_found: int = 0,
    connections_found: int = 0,
    error_message: str = "",
    persist: bool = True,
) -> AIUsageLog:
    usage = usage or {}
    prompt_tokens = int(usage.get("promptTokenCount") or 0)
    completion_tokens = int(usage.get("candidatesTokenCount") or 0)
    thought_tokens = int(usage.get("thoughtsTokenCount") or 0)
    cached_tokens = int(usage.get("cachedContentTokenCount") or 0)
    total_tokens = int(
        usage.get("totalTokenCount") or (prompt_tokens + completion_tokens + thought_tokens),
    )
    cost = calculate_cost_usd(
        model_name,
        prompt_tokens,
        completion_tokens,
        thought_tokens=thought_tokens,
        cached_tokens=cached_tokens,
    )
    kwargs = dict(
        ingest_post=ingest_post,
        model_name=model_name,
        tier=tier,
        routing_reason=routing_reason[:64],
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        thought_tokens=thought_tokens,
        cached_tokens=cached_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=cost,
        latency_ms=max(0, latency_ms),
        status=status,
        confidence=confidence,
        entities_found=min(32767, max(0, entities_found)),
        connections_found=min(32767, max(0, connections_found)),
        error_message=error_message[:280],
    )
    if persist:
        return AIUsageLog.objects.create(**kwargs)
    return AIUsageLog(**kwargs)


def _merge_with_rules(ai_output: dict[str, Any], rule_output: dict[str, Any]) -> dict[str, Any]:
    """Combine AI findings with deterministic watchlist & risk detections."""
    entities_by_slug = {e["slug"]: e for e in ai_output.get("entities", [])}
    for ent in rule_output.get("entities", []):
        if ent["slug"] not in entities_by_slug:
            entities_by_slug[ent["slug"]] = ent
        elif ent.get("risk_level") in {"high_risk", "investigated"}:
            entities_by_slug[ent["slug"]]["risk_level"] = ent["risk_level"]
            entities_by_slug[ent["slug"]]["risk_category"] = ent.get("risk_category", "")

    connections = list(ai_output.get("connections", []))
    seen_edges = {
        (slugify(c["source_name"]), slugify(c["target_name"]), c["kind"]) for c in connections
    }
    for conn in rule_output.get("connections", []):
        key = (slugify(conn["source_name"]), slugify(conn["target_name"]), conn["kind"])
        if key not in seen_edges:
            seen_edges.add(key)
            connections.append(conn)

    risk = dict(ai_output.get("risk_assessment") or {})
    rule_risk = rule_output.get("risk_assessment") or {}
    if rule_risk.get("is_high_risk"):
        risk["is_high_risk"] = True
        if risk.get("risk_level", "none") in {"none", "watch"}:
            risk["risk_level"] = rule_risk.get("risk_level", "high_risk")
        if not risk.get("risk_category"):
            risk["risk_category"] = rule_risk.get("risk_category", "")
        if not risk.get("summary"):
            risk["summary"] = rule_risk.get("summary", "")

    return {
        "confidence": ai_output.get("confidence", rule_output.get("confidence", 0.5)),
        "requires_deep_analysis": ai_output.get("requires_deep_analysis", False),
        "entities": list(entities_by_slug.values()),
        "connections": connections,
        "risk_assessment": risk,
    }


def route_and_analyze(
    text: str,
    *,
    ingest_post: SocialPostIngest | None = None,
    author_name: str = "",
    author_handle: str = "",
    platform: str = "telegram",
    mentions: list[str] | None = None,
    local_cues: list[dict] | None = None,
    known_targets: list[dict[str, str]] | None = None,
    api_key: str = "",
    use_ai: bool = True,
    force_tier: str | None = None,
    budget_state: dict[str, int] | None = None,
    max_primary: int | None = None,
    max_fallback: int | None = None,
    persist_logs: bool = True,
) -> RoutedAnalysisResult:
    """Analyze a social post using Gemini 3.5 Flash Lite primary routing and Flash 3.8 escalation/fallback."""
    rule_output = extract_rule_based_structure(
        text,
        author_name=author_name,
        author_handle=author_handle,
        platform=platform,
        mentions=mentions,
        known_targets=known_targets,
    )
    initial_tier, reason, _complexity = decide_route(
        text, mentions=mentions, local_cues=local_cues, force_tier=force_tier,
    )

    if not use_ai or not api_key:
        return RoutedAnalysisResult(
            tier_used="none",
            model_used="rules-only",
            routing_reason=reason,
            used_ai=False,
            structured=rule_output,
        )

    budgets = budget_state if budget_state is not None else {"primary": 0, "fallback": 0}
    logs: list[AIUsageLog] = []
    primary_model = primary_model_name()
    fallback_model = fallback_model_name()
    chosen_tier = initial_tier

    # Respect primary budget cap if exhausted; escalate if fallback budget permits.
    if chosen_tier == "primary" and max_primary is not None and budgets.get("primary", 0) >= max_primary:
        chosen_tier = "fallback"
        reason = "primary_budget_cap"

    if chosen_tier == "fallback":
        if max_fallback is not None and budgets.get("fallback", 0) >= max_fallback:
            return RoutedAnalysisResult(
                tier_used="none",
                model_used="rules-only",
                routing_reason="fallback_budget_exhausted",
                used_ai=False,
                structured=rule_output,
            )
        budgets["fallback"] = budgets.get("fallback", 0) + 1
        body = build_pipeline_request(
            text, author_name=author_name, author_handle=author_handle,
            platform=platform, mentions=mentions, tier="fallback",
        )
        try:
            parsed, usage, latency_ms = preview_gemini.generate_raw(body, api_key, model=fallback_model)
            sanitized = _merge_with_rules(
                _sanitize_ai_output(parsed, author_name=author_name, author_handle=author_handle),
                rule_output,
            )
            log = _record_usage_log(
                ingest_post=ingest_post,
                model_name=fallback_model,
                tier=AIUsageLog.Tier.FALLBACK,
                routing_reason=reason,
                usage=usage,
                latency_ms=latency_ms,
                status=AIUsageLog.Status.SUCCESS,
                confidence=sanitized["confidence"],
                entities_found=len(sanitized["entities"]),
                connections_found=len(sanitized["connections"]),
                persist=persist_logs,
            )
            logs.append(log)
            return RoutedAnalysisResult(
                tier_used="fallback",
                model_used=fallback_model,
                routing_reason=reason,
                used_ai=True,
                structured=sanitized,
                usage_logs=logs,
                total_cost_usd=log.estimated_cost_usd,
                total_tokens=log.total_tokens,
            )
        except preview_gemini.InferenceError as exc:
            log = _record_usage_log(
                ingest_post=ingest_post,
                model_name=fallback_model,
                tier=AIUsageLog.Tier.FALLBACK,
                routing_reason=reason,
                usage=None,
                latency_ms=0,
                status=AIUsageLog.Status.FAILED,
                error_message=str(exc),
                persist=persist_logs,
            )
            logs.append(log)
            return RoutedAnalysisResult(
                tier_used="fallback",
                model_used=fallback_model,
                routing_reason=reason,
                used_ai=False,
                structured=rule_output,
                usage_logs=logs,
                error=str(exc),
            )

    # Primary tier execution (Gemini 3.5 Flash Lite), with automatic escalation to Flash 3.8 when needed.
    budgets["primary"] = budgets.get("primary", 0) + 1
    body = build_pipeline_request(
        text, author_name=author_name, author_handle=author_handle,
        platform=platform, mentions=mentions, tier="primary",
    )
    primary_sanitized: dict[str, Any] | None = None
    escalate_reason = ""
    try:
        parsed, usage, latency_ms = preview_gemini.generate_raw(body, api_key, model=primary_model)
        primary_sanitized = _merge_with_rules(
            _sanitize_ai_output(parsed, author_name=author_name, author_handle=author_handle),
            rule_output,
        )
        discovered_risk = (
            primary_sanitized["risk_assessment"].get("is_high_risk")
            or any(c.get("is_high_risk") for c in primary_sanitized["connections"])
        )
        if primary_sanitized["confidence"] < 0.75:
            escalate_reason = "low_confidence_escalation"
        elif primary_sanitized["requires_deep_analysis"]:
            escalate_reason = "deep_analysis_escalation"
        elif discovered_risk and primary_sanitized["confidence"] < 0.85:
            escalate_reason = "discovered_risk_escalation"

        primary_status = (
            AIUsageLog.Status.ESCALATED if escalate_reason else AIUsageLog.Status.SUCCESS
        )
        primary_log = _record_usage_log(
            ingest_post=ingest_post,
            model_name=primary_model,
            tier=AIUsageLog.Tier.PRIMARY,
            routing_reason=reason,
            usage=usage,
            latency_ms=latency_ms,
            status=primary_status,
            confidence=primary_sanitized["confidence"],
            entities_found=len(primary_sanitized["entities"]),
            connections_found=len(primary_sanitized["connections"]),
            persist=persist_logs,
        )
        logs.append(primary_log)
    except preview_gemini.InferenceError as exc:
        escalate_reason = "failed_primary_escalation"
        primary_log = _record_usage_log(
            ingest_post=ingest_post,
            model_name=primary_model,
            tier=AIUsageLog.Tier.PRIMARY,
            routing_reason=reason,
            usage=None,
            latency_ms=0,
            status=AIUsageLog.Status.FAILED,
            error_message=str(exc),
            persist=persist_logs,
        )
        logs.append(primary_log)

    if not escalate_reason and primary_sanitized is not None:
        return RoutedAnalysisResult(
            tier_used="primary",
            model_used=primary_model,
            routing_reason=reason,
            used_ai=True,
            structured=primary_sanitized,
            usage_logs=logs,
            total_cost_usd=sum((entry.estimated_cost_usd for entry in logs), Decimal("0.000000")),
            total_tokens=sum(entry.total_tokens for entry in logs),
        )

    # Check fallback budget before escalating from primary to Flash 3.8.
    can_escalate = max_fallback is None or budgets.get("fallback", 0) < max_fallback
    if not can_escalate:
        fallback_struct = primary_sanitized if primary_sanitized is not None else rule_output
        return RoutedAnalysisResult(
            tier_used="primary" if primary_sanitized is not None else "none",
            model_used=primary_model if primary_sanitized is not None else "rules-only",
            routing_reason=escalate_reason or reason,
            used_ai=primary_sanitized is not None,
            structured=fallback_struct,
            usage_logs=logs,
            total_cost_usd=sum((entry.estimated_cost_usd for entry in logs), Decimal("0.000000")),
            total_tokens=sum(entry.total_tokens for entry in logs),
        )

    budgets["fallback"] = budgets.get("fallback", 0) + 1
    fallback_body = build_pipeline_request(
        text, author_name=author_name, author_handle=author_handle,
        platform=platform, mentions=mentions, tier="fallback",
    )
    try:
        fb_parsed, fb_usage, fb_latency_ms = preview_gemini.generate_raw(
            fallback_body, api_key, model=fallback_model,
        )
        fb_sanitized = _merge_with_rules(
            _sanitize_ai_output(fb_parsed, author_name=author_name, author_handle=author_handle),
            rule_output,
        )
        fb_log = _record_usage_log(
            ingest_post=ingest_post,
            model_name=fallback_model,
            tier=AIUsageLog.Tier.FALLBACK,
            routing_reason=escalate_reason,
            usage=fb_usage,
            latency_ms=fb_latency_ms,
            status=AIUsageLog.Status.SUCCESS,
            confidence=fb_sanitized["confidence"],
            entities_found=len(fb_sanitized["entities"]),
            connections_found=len(fb_sanitized["connections"]),
            persist=persist_logs,
        )
        logs.append(fb_log)
        return RoutedAnalysisResult(
            tier_used="both",
            model_used=fallback_model,
            routing_reason=escalate_reason,
            escalated=True,
            used_ai=True,
            structured=fb_sanitized,
            usage_logs=logs,
            total_cost_usd=sum((entry.estimated_cost_usd for entry in logs), Decimal("0.000000")),
            total_tokens=sum(entry.total_tokens for entry in logs),
        )
    except preview_gemini.InferenceError as exc:
        fb_log = _record_usage_log(
            ingest_post=ingest_post,
            model_name=fallback_model,
            tier=AIUsageLog.Tier.FALLBACK,
            routing_reason=escalate_reason,
            usage=None,
            latency_ms=0,
            status=AIUsageLog.Status.FAILED,
            error_message=str(exc),
            persist=persist_logs,
        )
        logs.append(fb_log)
        best_struct = primary_sanitized if primary_sanitized is not None else rule_output
        return RoutedAnalysisResult(
            tier_used="primary" if primary_sanitized is not None else "none",
            model_used=fallback_model,
            routing_reason=escalate_reason,
            escalated=True,
            used_ai=primary_sanitized is not None,
            structured=best_struct,
            usage_logs=logs,
            total_cost_usd=sum((entry.estimated_cost_usd for entry in logs), Decimal("0.000000")),
            total_tokens=sum(entry.total_tokens for entry in logs),
            error=str(exc),
        )
