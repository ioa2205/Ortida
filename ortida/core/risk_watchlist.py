"""High-risk entity watchlist, financial controversy signals, and complex-network detectors."""

from __future__ import annotations

import re
import unicodedata

APOSTROPHES = str.maketrans("‘’ʻʼ\u0060´", "''''''")


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).translate(APOSTROPHES).casefold().split())


WATCHLISTED_ENTITIES: dict[str, dict] = {
    "imarat-development": {
        "display_name": "Imarat Development",
        "kind": "investigated",
        "risk_level": "investigated",
        "risk_category": "real_estate_dispute",
        "risk_summary": (
            "Tracked for widespread influencer installment-housing promotions, buyer complaints, "
            "and Tashkent IIBB criminal fraud investigation against founder Marat Khamdamov (Oct/Nov 2026)."
        ),
        "aliases": (
            "imarat",
            "imarat development",
            "imarat group",
            "imarat building",
            "имарат",
            "sergeli city",
            "tuzel park",
            "marat khamdamov",
            "marat hamdamov",
        ),
        "handles": (
            "imarat_development",
            "imaratdevelopment",
            "sergeli.city",
            "imaratgroup",
            "marat_khayrullayevich",
        ),
    },
    "iman-invest": {
        "display_name": "Iman Invest",
        "kind": "investigated",
        "risk_level": "investigated",
        "risk_category": "investment_controversy",
        "risk_summary": (
            "Tracked for retail investment influencer campaigns, investor withdrawal disputes, "
            "and Oct/Nov 2026 IFCB audit/disclosure controversy."
        ),
        "aliases": (
            "iman invest",
            "iman holding",
            "iman capital",
            "iman halal invest",
            "иман инвест",
            "imanum",
            "imanumapp",
        ),
        "handles": (
            "imaninvest",
            "imanumapp",
            "iman_invest",
            "iman_community",
            "iman.invest",
        ),
    },
    "fin-signal-ring": {
        "display_name": "Unlicensed Trading & Signal Schemes",
        "kind": "investigated",
        "risk_level": "high_risk",
        "risk_category": "unlicensed_scheme",
        "risk_summary": (
            "Tracked for high-yield trading signals, guaranteed-return claims, and cross-channel "
            "influencer promotional rings."
        ),
        "aliases": ("vip signal", "guaranteed profit", "kafolatlangan daromad", "oyiga 30%"),
        "handles": ("vip_signals_uz", "crypto_garant_uz"),
    },
    "konkurs-promo-syndicate": {
        "display_name": "Giveaway & Konkurs Promo Ring",
        "kind": "promo_network",
        "risk_level": "elevated",
        "risk_category": "promotional_syndicate",
        "risk_summary": (
            "Coordinated multi-influencer giveaway and follow-loop ring used to funnel traffic "
            "to commercial and financial sponsors."
        ),
        "aliases": ("mega konkurs", "super giveaway", "bmw yutib", "cobalt yutib", "гив"),
        "handles": ("mega_konkurs_uz", "giveaway_uz_official"),
    },
}

HIGH_RISK_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "investment_controversy",
        "high_risk",
        re.compile(
            r"\b(?:kafolatlangan\s+daromad|halol\s+investitsiya|invest\s+qiling|"
            r"oyiga\s+\d+\s*%|passive\s+income|гарантированный\s+доход|"
            r"инвестиции\s+под\s+\d+|вложить\s+деньги|moliyaviy\s+piramida|"
            r"финансовая\s+пирамида|ponzi|iman\s+invest)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "real_estate_dispute",
        "high_risk",
        re.compile(
            r"\b(?:imarat|boshlang'?ich\s+to'?lovsiz\s+uy|kadastrsiz|"
            r"bo'?lib\s+to'?lashga\s+kvartira|рассрочка\s+на\s+квартиру|"
            r"долевое\s+строительство|ulushdorlik|qurilish\s+mojarosi)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "regulatory_investigation",
        "investigated",
        re.compile(
            r"\b(?:tergov|jinoyat\s+ishi|prokuratura|sud\s+qarori|firibgarlik|"
            r"мошенничество|уголовное\s+дело|следствие|прокуратура|scandal|investigation)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "promotional_syndicate",
        "elevated",
        re.compile(
            r"\b(?:mega\s+konkurs|giveaway|yutib\s+oling|розыгрыш\s+авто|"
            r"podpiska\s+qiling|homiy\s+kanallar)\b",
            re.IGNORECASE,
        ),
    ),
]

EDUCATOR_COURSE_PATTERN = re.compile(
    r"\b(?:it[- ]?kurs\w*|bootcamp|butkemp|o'?quv\s+markaz\w*|akademiya|"
    r"dasturlash|python|backend|frontend|data\s+science|mobilografiya|smm\s+kurs|"
    r"ielts\s+kurs|mentor\w*|o'?qituvchi|ustoz|dars\s+ber\w*|препода[её]т|"
    r"обучение\s+программированию|prodakshn\s+kurs|kursga\s+yozil)\b",
    re.IGNORECASE,
)

MULTI_HOP_PATTERN = re.compile(
    r"\b(?:asoschisi|hamkorligida|tarmog'?i|holding|sho'?ba|filiali|"
    r"bosh\s+hamkor|agentlik\s+orqali|продюсерский\s+центр|"
    r"при\s+поддержке|холдинг|учредитель)\b",
    re.IGNORECASE,
)

AMBIGUOUS_CONTEXT_PATTERN = re.compile(
    r"\b(?:shaxsiy\s+fikr|tavsiya\s+emas|do'?stimning\s+loyihasi|"
    r"не\s+реклама|личный\s+опыт|обзор\s+без\s+оплаты|личное\s+мнение)\b",
    re.IGNORECASE,
)


def detect_risk_signals(text: str, mentions: list[str] | None = None) -> list[dict[str, str]]:
    """Detect watchlisted high-risk entities and financial controversy cues."""
    normalized = _norm(text)
    handle_set = {m.lstrip("@").casefold() for m in (mentions or [])}
    signals: list[dict[str, str]] = []
    seen: set[str] = set()

    for slug, info in WATCHLISTED_ENTITIES.items():
        alias_hit = any(re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", normalized) for alias in info["aliases"])
        handle_hit = bool(handle_set.intersection(info["handles"]))
        if alias_hit or handle_hit:
            seen.add(slug)
            signals.append({
                "slug": slug,
                "display_name": info["display_name"],
                "risk_level": info["risk_level"],
                "risk_category": info["risk_category"],
                "reason": f"Matched watchlist entity: {info['display_name']}",
            })

    for category, level, pattern in HIGH_RISK_PATTERNS:
        match = pattern.search(normalized)
        if match:
            key = f"rule:{category}"
            if key not in seen:
                seen.add(key)
                signals.append({
                    "slug": "",
                    "display_name": category.replace("_", " ").title(),
                    "risk_level": level,
                    "risk_category": category,
                    "reason": f"Matched high-risk pattern: '{match.group(0)}'",
                })

    return signals


def detect_complexity_signals(
    text: str,
    *,
    mentions: list[str] | None = None,
    local_cues: list[dict] | None = None,
) -> dict[str, object]:
    """Assess whether text requires fallback complex reasoning (Gemini Flash 3.8)."""
    normalized = _norm(text)
    risk_signals = detect_risk_signals(text, mentions)
    mention_count = len(set(mentions or []))
    cue_targets = {slug for cue in (local_cues or []) for slug in cue.get("targets", [])}
    has_educator_course = bool(EDUCATOR_COURSE_PATTERN.search(normalized))
    has_multi_hop = bool(MULTI_HOP_PATTERN.search(normalized)) or mention_count >= 5 or len(cue_targets) >= 3
    has_ambiguous = bool(AMBIGUOUS_CONTEXT_PATTERN.search(normalized)) or (
        len(text) > 1200 and not any(c.get("kind") == "disclosure" for c in (local_cues or []))
    )

    reasons: list[str] = []
    if risk_signals:
        reasons.append("high_risk_scandal")
    if has_multi_hop:
        reasons.append("multi_hop_chain")
    if has_educator_course and (mention_count >= 1 or len(cue_targets) >= 1):
        reasons.append("educator_course_mapping")
    if has_ambiguous:
        reasons.append("ambiguous_context")

    return {
        "risk_signals": risk_signals,
        "is_high_risk": bool(risk_signals),
        "is_multi_hop": has_multi_hop,
        "is_educator_course": has_educator_course,
        "is_ambiguous": has_ambiguous,
        "reasons": reasons,
    }
