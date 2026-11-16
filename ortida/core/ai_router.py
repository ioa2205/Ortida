"""Tiered Gemini AI routing, structured extraction, and token/cost telemetry."""

from __future__ import annotations

import json
import re
from contextvars import ContextVar
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.utils.text import slugify

from . import preview_gemini, preview_triage
from .models import AIUsageLog, CreatorPreviewTarget, SocialPostIngest
from .relation_rules import MODEL_KINDS, NON_RELATION_STANCES, RELATION_STANCES, kind_allowed

ONE_MILLION = Decimal("1000000")
COST_QUANT = Decimal("0.000001")

# Published/configured per-1M token USD pricing used for observability estimates.
# USD per 1M tokens, Google pricing page, checked 2026-11-16
MODEL_PRICING: dict[str, dict[str, Decimal]] = {
    "gemini-3.5-flash-lite": {
        "input": Decimal("0.30"),
        "output": Decimal("2.50"),
        "cached": Decimal("0.03"),
    },
    "gemini-3.1-flash-lite": {
        "input": Decimal("0.25"),
        "output": Decimal("1.50"),
        "cached": Decimal("0.025"),
    },
    "gemini-3.8-flash": {
        "input": Decimal("0.75"),
        "output": Decimal("3.75"),
        "cached": Decimal("0.075"),
    },
    "gemini-4-hydrogen": {
        "input": Decimal("1.50"),
        "output": Decimal("7.50"),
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

_active_telemetry: ContextVar[dict[str, Any] | None] = ContextVar("ortida_ai_telemetry", default=None)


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

EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "connections": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "target_name": {"type": "STRING"},
                    "kind": {"type": "STRING", "enum": [*MODEL_KINDS, "none"]},
                    "stance": {"type": "STRING", "enum": [*(RELATION_STANCES + NON_RELATION_STANCES)]},
                    "quote": {"type": "STRING"},
                    "subject_is_author": {"type": "BOOLEAN"},
                },
                "required": ["target_name", "kind", "stance", "quote", "subject_is_author"],
            },
        },
    },
    "required": ["connections"],
}

VERIFY_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "supported": {"type": "BOOLEAN"},
    },
    "required": ["supported"],
}

EXTRACTION_SYSTEM_PROMPT = (
    "You read one public social media post and list commercial or professional relationships between the post's "
    "AUTHOR and other named entities. Return an item only when the post itself states or shows the relationship. "
    "For each item copy the exact words from the post that prove it into `quote`. Do not paraphrase. If the author "
    "is reporting news, warning about scams, criticising, comparing, or just mentioning a name, set `stance` "
    'accordingly and `kind` to "none". If the statement is about another person, set `subject_is_author` to false. '
    "Never guess. An empty list is a correct answer."
)

VERIFY_SYSTEM_PROMPT = (
    "You check whether a verbatim quote on its own proves the proposed relationship between the post author "
    "and the target entity. Never guess beyond the quote."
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


def _resolve_canonical_alias(raw_name_or_slug: str) -> tuple[str, str, str] | None:
    key = raw_name_or_slug.lstrip("@").strip().casefold()
    if key in KNOWN_TARGET_ALIASES:
        return KNOWN_TARGET_ALIASES[key]
    slug_key = slugify(key)
    if slug_key in KNOWN_TARGET_ALIASES:
        return KNOWN_TARGET_ALIASES[slug_key]
    return None


def _normalize_alias_key(value: str) -> str:
    return re.sub(r"[\W_]+", "", _transliterate_cyrillic(value or ""))


def resolve_target(name: str) -> CreatorPreviewTarget | None:
    """Resolve an entity name or handle to an existing CreatorPreviewTarget, or None."""
    raw = (name or "").strip()
    if not raw:
        return None
    handle_key = raw.lstrip("@").strip().casefold()
    ambiguous = preview_triage.normalize(handle_key) in preview_triage.AMBIGUOUS_NAMES

    alias = KNOWN_TARGET_ALIASES.get(handle_key)
    if alias is not None:
        target = CreatorPreviewTarget.objects.filter(slug=alias[0]).first()
        if target is not None:
            return target

    if not ambiguous:
        target = (
            CreatorPreviewTarget.objects.filter(slug=raw).first()
            or CreatorPreviewTarget.objects.filter(slug=handle_key).first()
        )
        if target is not None:
            return target
        target = CreatorPreviewTarget.objects.filter(display_name__iexact=raw).first()
        if target is not None:
            return target

    norm_input = _normalize_alias_key(raw)
    if norm_input:
        for target in CreatorPreviewTarget.objects.all():
            if any(_normalize_alias_key(str(entry)) == norm_input for entry in (target.aliases or [])):
                return target
    return None


def validate_extracted(item: dict, *, post_text: str, mentions: list[str], target) -> str:
    """Return "" if acceptable, otherwise the first failing reason code."""
    kind = item.get("kind")
    if kind not in MODEL_KINDS and kind != "none":
        return "invalid_kind"

    stance = item.get("stance")
    if stance not in RELATION_STANCES or kind == "none":
        return "stance_not_relationship"

    if item.get("subject_is_author") is not True:
        return "subject_not_author"

    norm_quote = preview_triage.normalize(str(item.get("quote") or ""))
    if len(norm_quote) < 8:
        return "quote_too_short"

    norm_text = preview_triage.normalize(post_text or "")
    if norm_quote not in norm_text:
        return "quote_not_in_text"

    if target is None:
        return "target_unresolved"

    norm_mentions = {m.lstrip("@").strip().casefold() for m in (mentions or []) if m}
    text_candidates = [target.display_name, target.slug, *(target.aliases or [])]
    in_text = any(
        (norm_cand := preview_triage.normalize(str(cand))) and norm_cand in norm_text
        for cand in text_candidates
        if cand
    )
    target_handles = {
        k.lstrip("@").strip().casefold()
        for k, v in KNOWN_TARGET_ALIASES.items()
        if v[0] == target.slug
    }
    for alias_val in target.aliases or []:
        cleaned_alias = str(alias_val).lstrip("@").strip().casefold()
        if cleaned_alias:
            target_handles.add(cleaned_alias)
    metadata = target.metadata or {}
    for meta_key in ("telegram_handle", "instagram_handle"):
        meta_val = str(metadata.get(meta_key) or "").lstrip("@").strip().casefold()
        if meta_val:
            target_handles.add(meta_val)
    if not in_text and not norm_mentions.intersection(target_handles):
        return "target_not_in_text"

    if not kind_allowed(kind, target.kind):
        return "incompatible_target_kind"

    return ""


def extract_rule_based_structure(
    text: str,
    *,
    author_name: str = "",
    author_handle: str = "",
    platform: str = "telegram",
    mentions: list[str] | None = None,
    known_targets: list[dict[str, Any]] | None = None,
) -> dict[str, list[str]]:
    """Nominate candidate target slugs from normalized text and exact handle mentions."""
    targets_list = (
        known_targets
        if known_targets is not None
        else [
            {"slug": t.slug, "display_name": t.display_name, "aliases": list(t.aliases or [])}
            for t in CreatorPreviewTarget.objects.all()
        ]
    )
    names = {t["slug"]: t["display_name"] for t in targets_list}
    aliases = {t["slug"]: list(t.get("aliases") or []) for t in targets_list}
    patterns = preview_triage.target_patterns(names, aliases)
    candidates = set(preview_triage.matching_targets(preview_triage.normalize(text or ""), patterns))

    for raw_mention in mentions or []:
        handle = raw_mention.lstrip("@").strip().casefold()
        if not handle:
            continue
        if handle in KNOWN_TARGET_ALIASES:
            candidates.add(KNOWN_TARGET_ALIASES[handle][0])
        for target in targets_list:
            if any(str(a).lstrip("@").strip().casefold() == handle for a in (target.get("aliases") or [])):
                candidates.add(target["slug"])

    return {"candidate_targets": sorted(candidates)}


def extract_connections(
    text: str,
    *,
    author_name: str,
    author_handle: str,
    platform: str,
    mentions: list[str],
    candidate_names: list[str],
    api_key: str,
    model: str,
) -> list[dict[str, Any]]:
    """Extract candidate relationships with verbatim quotes using a strict schema."""
    header = f"Platform: {platform}"
    if author_name or author_handle:
        header += f" | Author: {author_name} (@{author_handle})".strip()
    if mentions:
        header += f" | Mentions: {', '.join(mentions[:12])}"
    candidates_str = ", ".join(candidate_names) if candidate_names else "none"
    user_prompt = f"{header}\nKnown entities that may appear: {candidates_str}\n\nPost text:\n{text[:6000]}"
    body = json.dumps(
        {
            "systemInstruction": {"parts": [{"text": EXTRACTION_SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
                "responseSchema": EXTRACTION_SCHEMA,
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()
    telemetry = _active_telemetry.get()
    try:
        parsed, usage, latency_ms = preview_gemini.generate_raw(body, api_key, model=model)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("connections"), list):
            raise preview_gemini.InferenceError("Gemini returned invalid extraction structure.")
        connections = [item for item in parsed["connections"] if isinstance(item, dict)]
        if len(connections) != len(parsed["connections"]):
            raise preview_gemini.InferenceError("Gemini returned non-object extraction item.")
    except preview_gemini.InferenceError as exc:
        if telemetry is not None:
            log = _record_usage_log(
                ingest_post=telemetry["ingest_post"],
                model_name=model,
                tier=AIUsageLog.Tier.PRIMARY,
                routing_reason=telemetry["routing_reason"],
                usage=None,
                latency_ms=0,
                status=AIUsageLog.Status.FAILED,
                error_message=str(exc),
                persist=telemetry["persist_logs"],
            )
            telemetry["logs"].append(log)
        raise
    if telemetry is not None:
        log = _record_usage_log(
            ingest_post=telemetry["ingest_post"],
            model_name=model,
            tier=AIUsageLog.Tier.PRIMARY,
            routing_reason=telemetry["routing_reason"],
            usage=usage,
            latency_ms=latency_ms,
            status=AIUsageLog.Status.SUCCESS,
            connections_found=len(connections),
            persist=telemetry["persist_logs"],
        )
        telemetry["logs"].append(log)
    return connections


def verify_connection(
    *,
    author_name: str,
    target_name: str,
    kind: str,
    quote: str,
    api_key: str,
    model: str,
) -> bool:
    """Verify independently from the quote alone whether the proposed relationship holds."""
    user_prompt = (
        f"Author: {author_name}\n"
        f"Target: {target_name}\n"
        f"Kind: {kind}\n"
        f"Quote: {quote}\n\n"
        "Does this quote, on its own, show that the author has this relationship with the target?"
    )
    body = json.dumps(
        {
            "systemInstruction": {"parts": [{"text": VERIFY_SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "maxOutputTokens": 256,
                "responseMimeType": "application/json",
                "responseSchema": VERIFY_SCHEMA,
                "thinkingConfig": {"thinkingLevel": "low"},
            },
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()
    telemetry = _active_telemetry.get()
    try:
        parsed, usage, latency_ms = preview_gemini.generate_raw(body, api_key, model=model)
        if not isinstance(parsed, dict) or type(parsed.get("supported")) is not bool:
            raise preview_gemini.InferenceError("Gemini returned invalid verification output.")
        supported = bool(parsed["supported"])
    except preview_gemini.InferenceError as exc:
        if telemetry is not None:
            log = _record_usage_log(
                ingest_post=telemetry["ingest_post"],
                model_name=model,
                tier=AIUsageLog.Tier.FALLBACK,
                routing_reason="verify_connection",
                usage=None,
                latency_ms=0,
                status=AIUsageLog.Status.FAILED,
                error_message=str(exc),
                persist=telemetry["persist_logs"],
            )
            telemetry["logs"].append(log)
        raise
    if telemetry is not None:
        log = _record_usage_log(
            ingest_post=telemetry["ingest_post"],
            model_name=model,
            tier=AIUsageLog.Tier.FALLBACK,
            routing_reason="verify_connection",
            usage=usage,
            latency_ms=latency_ms,
            status=AIUsageLog.Status.SUCCESS,
            connections_found=1 if supported else 0,
            persist=telemetry["persist_logs"],
        )
        telemetry["logs"].append(log)
    return supported


@dataclass
class RoutedAnalysisResult:
    """Outcome of extract-validate-verify analysis for one ingested post."""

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


def route_and_analyze(
    text: str,
    *,
    ingest_post: SocialPostIngest | None = None,
    author_name: str = "",
    author_handle: str = "",
    platform: str = "telegram",
    mentions: list[str] | None = None,
    local_cues: list[dict] | None = None,
    known_targets: list[dict[str, Any]] | None = None,
    api_key: str = "",
    use_ai: bool = True,
    force_tier: str | None = None,
    budget_state: dict[str, int] | None = None,
    max_primary: int | None = None,
    max_fallback: int | None = None,
    persist_logs: bool = True,
) -> RoutedAnalysisResult:
    """Run candidate nomination, strict LLM extraction, deterministic validation, and quote verification."""
    del local_cues, force_tier
    if ingest_post is not None and ingest_post.creator_id is None:
        return RoutedAnalysisResult(
            tier_used="none",
            model_used="",
            routing_reason="no_attributed_author",
            used_ai=False,
            structured={"connections": [], "rejected": []},
        )

    budgets = budget_state if budget_state is not None else {"primary": 0, "fallback": 0}
    if not use_ai or not api_key or (max_primary is not None and budgets.get("primary", 0) >= max_primary):
        return RoutedAnalysisResult(
            tier_used="none",
            model_used="",
            routing_reason="no_model_verdict",
            used_ai=False,
            structured={"connections": [], "rejected": []},
        )

    targets_list = (
        known_targets
        if known_targets is not None
        else [
            {"slug": t.slug, "display_name": t.display_name, "aliases": list(t.aliases or [])}
            for t in CreatorPreviewTarget.objects.all()
        ]
    )
    names_by_slug = {t["slug"]: t["display_name"] for t in targets_list}
    for alias_slug, alias_name, _kind in KNOWN_TARGET_ALIASES.values():
        names_by_slug.setdefault(alias_slug, alias_name)

    candidate_slugs = extract_rule_based_structure(
        text,
        author_name=author_name,
        author_handle=author_handle,
        platform=platform,
        mentions=mentions,
        known_targets=targets_list,
    )["candidate_targets"]
    candidate_names = [names_by_slug[s] for s in candidate_slugs if s in names_by_slug]

    primary_model = primary_model_name()
    fallback_model = fallback_model_name()
    logs: list[AIUsageLog] = []
    budgets["primary"] = budgets.get("primary", 0) + 1

    telemetry_token = _active_telemetry.set({
        "ingest_post": ingest_post,
        "routing_reason": "extract_connections",
        "persist_logs": persist_logs,
        "logs": logs,
    })
    try:
        try:
            extracted = extract_connections(
                text,
                author_name=author_name,
                author_handle=author_handle,
                platform=platform,
                mentions=list(mentions or []),
                candidate_names=candidate_names,
                api_key=api_key,
                model=primary_model,
            )
        except preview_gemini.InferenceError as exc:
            return RoutedAnalysisResult(
                tier_used="none",
                model_used=primary_model,
                routing_reason="model_error",
                used_ai=False,
                structured={"connections": [], "rejected": []},
                usage_logs=logs,
                total_cost_usd=sum((entry.estimated_cost_usd for entry in logs), Decimal("0.000000")),
                total_tokens=sum(entry.total_tokens for entry in logs),
                error=str(exc),
            )

        valid_items: list[dict[str, Any]] = []
        rejected_items: list[dict[str, Any]] = []
        mentions_list = list(mentions or [])
        for raw_item in extracted:
            target = resolve_target(str(raw_item.get("target_name") or ""))
            reason = validate_extracted(
                raw_item, post_text=text, mentions=mentions_list, target=target,
            )
            if reason:
                rejected_items.append({**raw_item, "rejected": reason})
            else:
                valid_items.append({
                    **raw_item,
                    "target_slug": target.slug,
                    "target_display_name": target.display_name,
                })

        verify_attempted = False
        for item in valid_items:
            if max_fallback is None or budgets.get("fallback", 0) < max_fallback:
                budgets["fallback"] = budgets.get("fallback", 0) + 1
                verify_attempted = True
                try:
                    verified = verify_connection(
                        author_name=author_name,
                        target_name=item["target_display_name"],
                        kind=item["kind"],
                        quote=item["quote"],
                        api_key=api_key,
                        model=fallback_model,
                    )
                except preview_gemini.InferenceError:
                    verified = False
            else:
                verified = False
            item["verified"] = bool(verified)
    finally:
        _active_telemetry.reset(telemetry_token)

    return RoutedAnalysisResult(
        tier_used="both" if verify_attempted else "primary",
        model_used=primary_model,
        routing_reason="extracted",
        escalated=verify_attempted,
        used_ai=True,
        structured={"connections": valid_items, "rejected": rejected_items},
        usage_logs=logs,
        total_cost_usd=sum((entry.estimated_cost_usd for entry in logs), Decimal("0.000000")),
        total_tokens=sum(entry.total_tokens for entry in logs),
    )
