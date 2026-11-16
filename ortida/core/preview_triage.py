"""Conservative, explainable commercial signals from supplied public-source material."""

import ipaddress
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

CHANNELS = ("caption", "disclosure", "on_screen", "speech", "publisher", "bio", "coauthor", "profile_link")
MAX_EXCERPT_LENGTH = 160
SIGNALS = {
    "disclosure": r"(?<!\w)(?:#(?:ad|sponsored|reklama|реклама)|paid partnership|"
                  r"оплачиваемое партн[её]рство|pullik hamkorlik|reklama huquqi asosida|"
                  r"реклама ҳуқуқи асосида)(?!\w)",
    "promo_code": r"\b(?:promo[\s-]*kod\w*|promo[\s-]*code\w*|promotional code|промокод\w*)\b",
    "offer": r"\b(?:chegirma\w*|чегирма\w*|discount\w*|скидк\w*|cashback|к[еэ]шб[еэ]к)\b",
    "action": r"\b(?:buyurtma bering|буюртма беринг|ro'yxatdan o't\w*|рўйхатдан ўт\w*|"
              r"havola orqali|yuklab ol(?:ing\w*)?|kanaliga kir(?:ing|ila)|xarid qiling|харид қилинг|"
              r"ishtirok et\w*|иштирок эт\w*|tomosha qiling|томоша қилинг|ko'rishi mum(?:kin|kun)|"
              r"кўриши мумкин|ссылка в профиле|по ссылке|"
              r"закаж\w*|скачайте|shop now|link in bio|use (?:my|the) code)\b",
    "campaign_credit": r"\b(?:ambassador\w*|амбассадор\w*|brend elchisi|бренд элчиси|"
                       r"campaign partner|партн[её]р кампании|integration with|интеграция с)\b",
    "role_credit": r"\b(?:founder|co[ -]?founder|CEO|основатель\w*|сооснователь\w*|asoschi\w*|hamasoschi\w*)\b",
    "account_mention": r"(?<![\w.])@[A-Za-z0-9_][A-Za-z0-9_.]{1,29}(?![\w.])",
}
RULES = {kind: re.compile(pattern, re.IGNORECASE) for kind, pattern in SIGNALS.items()}
AMBIGUOUS_NAMES = {"click", "frame", "honor", "visa", "foydali", "telegram", "humans", "oson"}
UZBEK_CASE_SUFFIXES = ("da", "dan", "ga", "dagi", "ning", "ni", "да", "дан", "га", "даги", "нинг", "ни")
CONTACTS = re.compile(
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|\+?\d(?:[ ()-]*\d){8,}|\bhttps?://\S+",
    re.IGNORECASE,
)
APOSTROPHES = str.maketrans("‘’ʻʼ\u0060´", "''''''")


@dataclass(frozen=True)
class TextInput:
    channel: str
    locator: str
    text: str


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).translate(APOSTROPHES).casefold().split())


def excerpt(text):
    return clean_text(text)[:MAX_EXCERPT_LENGTH].strip()


def clean_text(text):
    return CONTACTS.sub("…", " ".join(text.split()))


def canonical_post_url(url, *, allow_account=False):
    if not isinstance(url, str) or len(url) > 500 or "\\" in url or any(c.isspace() for c in url):
        raise ValueError("Use a public HTTPS source URL.")
    URLValidator(schemes=["https"])(url)
    parts = urlsplit(url)
    host = parts.hostname
    if not host or "." not in host or parts.port not in {None, 443} or parts.username is not None:
        raise ValueError("Use a public HTTPS source URL without credentials or a custom port.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if (address and not address.is_global) or host.endswith((".local", ".internal", ".localhost")):
        raise ValueError("Use a public source hostname.")

    if host in {"instagram.com", "www.instagram.com"}:
        post = re.fullmatch(r"/(?:[A-Za-z0-9_.]{1,30}/)?(p|reel|reels|tv)/([A-Za-z0-9_-]{4,32})/?", parts.path)
        if not post:
            account = re.fullmatch(r"/([A-Za-z0-9_.]{1,30})/?", parts.path)
            if allow_account and account:
                return f"https://www.instagram.com/{account[1].lower()}/"
            raise ValueError("Use an Instagram post or Reel permalink.")
        route = "reel" if post[1] in {"reel", "reels"} else post[1]
        return f"https://www.instagram.com/{route}/{post[2]}/"
    if host == "t.me":
        post = re.fullmatch(r"/(?:s/)?([A-Za-z0-9_]+)/([1-9]\d*)/?", parts.path)
        if not post:
            account = re.fullmatch(r"/(?:s/)?([A-Za-z0-9_]{1,64})/?", parts.path)
            if allow_account and account:
                return f"https://t.me/s/{account[1].lower()}"
            raise ValueError("Use a Telegram post permalink.")
        return f"https://t.me/s/{post[1].lower()}/{post[2]}"
    if host in {"tiktok.com", "www.tiktok.com"}:
        video = re.fullmatch(r"/@([A-Za-z0-9_.]{1,32})/video/(\d+)/?", parts.path)
        if video:
            return f"https://www.tiktok.com/@{video[1].lower()}/video/{video[2]}"
        account = re.fullmatch(r"/@([A-Za-z0-9_.]{1,32})/?", parts.path)
        if allow_account and account:
            return f"https://www.tiktok.com/@{account[1].lower()}"
        raise ValueError("Use a TikTok post or profile URL.")

    pairs = parse_qsl(parts.query, keep_blank_values=True)
    sensitive = r"(token|signature|password|credential|session|^auth$|^authorization$|^key$|^x-amz-)"
    if any(re.search(sensitive, key, re.I) for key, _ in pairs + parse_qsl(parts.fragment)):
        raise ValueError("Use a public permalink without access tokens or signatures.")
    query = [(key, value) for key, value in pairs
             if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "si"}]
    return urlunsplit(("https", host, parts.path or "/", urlencode(query), parts.fragment))


def preview_source_identity(url):
    try:
        return canonical_post_url(url, allow_account=True)
    except (ValueError, ValidationError):
        return url


def target_patterns(names, aliases):
    by_name = {}
    for slug, name in names.items():
        for alias in (name, *aliases.get(slug, ())):
            key = normalize(alias)
            if len(key) >= 3 and key not in AMBIGUOUS_NAMES:
                variants = {key}
                if key[-1].isalpha():
                    variants.update(key + suffix for suffix in UZBEK_CASE_SUFFIXES)
                for variant in variants:
                    by_name.setdefault(variant, set()).add(slug)
    return [
        (re.compile(r"(?<!\w)" + re.escape(key) + r"(?!\w)"), next(iter(slugs)))
        for key, slugs in by_name.items() if len(slugs) == 1
    ]


def target_spans(text, patterns):
    matches = [(match.start(), match.end(), slug) for pattern, slug in patterns for match in pattern.finditer(text)]
    selected = []
    for start, end, slug in sorted(matches, key=lambda item: item[0] - item[1]):
        if all(end <= left or start >= right for left, right, _ in selected):
            selected.append((start, end, slug))
    return sorted(selected)


def matching_targets(text, patterns):
    return sorted({slug for _, _, slug in target_spans(text, patterns)})


def make_cue(kind, channel, locator, text, targets, *, model=False):
    return {"kind": kind, "channel": channel, "locator": locator, "text": excerpt(text),
            "targets": targets, "model": model}


def local_cues(inputs, patterns):
    cues = []
    for unit in inputs:
        text = clean_text(unicodedata.normalize("NFKC", unit.text))
        searchable = text.translate(APOSTROPHES)
        spans = target_spans(searchable.casefold(), patterns)
        hits = []
        for kind, pattern in RULES.items():
            if kind == "account_mention":
                hits.extend((kind, match) for match in pattern.finditer(searchable))
            elif match := pattern.search(searchable):
                hits.append((kind, match))
        if unit.channel == "coauthor" and text:
            cues.append(make_cue("coauthor", unit.channel, unit.locator, text,
                                 matching_targets(normalize(text[:MAX_EXCERPT_LENGTH]), patterns)))
        if unit.channel == "disclosure" and text and not any(kind == "disclosure" for kind, _ in hits):
            cues.append(make_cue("disclosure", unit.channel, unit.locator, text,
                                 matching_targets(normalize(text[:MAX_EXCERPT_LENGTH]), patterns)))
        for kind, match in hits:
            start = max(0, min(match.start() - 65, len(text) - MAX_EXCERPT_LENGTH))
            stop = min(match.end() + 65, start + MAX_EXCERPT_LENGTH)
            cues.append(make_cue(kind, unit.channel, unit.locator, text[start:stop],
                                 matching_targets(normalize(text[start:stop]), patterns)))
        if spans:
            # Case folding can expand characters, so map matches back to the original casing.
            positions = [index for index, char in enumerate(searchable) for _ in char.casefold()]
            seen = set()
            for start, _, slug in spans:
                if slug in seen:
                    continue
                seen.add(slug)
                left = max(0, min(positions[start] - 25, len(text) - MAX_EXCERPT_LENGTH))
                cues.append(make_cue("brand_mention", unit.channel, unit.locator, text[left:], [slug]))
    return cues


def priority_for(cues):
    if any(cue["kind"] in {"disclosure", "campaign_credit", "promo_code", "role_credit"}
           or (cue["kind"] in {"offer", "action"} and cue["targets"]) for cue in cues):
        return "review_first"
    return "possible" if cues else "no_signal"


def resolved_locally(cues):
    targets = {slug for cue in cues for slug in cue["targets"]}
    return len(targets) == 1 and any(
        cue["targets"] and cue["kind"] in {"disclosure", "campaign_credit", "promo_code", "offer"} for cue in cues
    )


def expanded_triage_signals(text, mentions=None, cues=None):
    """Detect expanded educator/course, multi-hop, and high-risk scandal triage cues."""
    from .risk_watchlist import detect_complexity_signals

    return detect_complexity_signals(text, mentions=mentions, local_cues=cues)
