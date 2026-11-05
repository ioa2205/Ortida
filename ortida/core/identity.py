"""Search normalization suggests candidates; it never authorizes identity merges."""

import unicodedata
from datetime import date

from django.core.exceptions import ValidationError
from django.db.models import Q

from .models import AccountAttribution, RegistryIdentifier

APOSTROPHES = str.maketrans({c: "'" for c in "ʻ‘’ʼ`"})
CYRILLIC = dict(zip("абвгдеёзийклмнопрстуфхцэьыъ", ["a", "b", "v", "g", "d", "e", "yo", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "x", "ts", "e", "", "i", ""], strict=True))
CYRILLIC.update({"ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h", "ж": "j", "ч": "ch", "ш": "sh", "щ": "shch", "ю": "yu", "я": "ya"})


def search_key(value):
    value = unicodedata.normalize("NFKC", value).casefold().translate(APOSTROPHES)
    return " ".join("".join(CYRILLIC.get(c, c) for c in value).split())


def name_matches(key, entity):
    names = [entity.original_name, *entity.names.values(), *(alias.value for alias in entity.aliases.all())]
    return any(key in search_key(name) for name in names)


def identity_candidates(query, entities):
    """Return distinct candidates, including ambiguous homonyms. No writes."""
    key = search_key(query)
    if not key:
        return []
    matches = {entity.pk: entity for entity in entities if name_matches(key, entity)}
    return list(matches.values())


def registry_candidates(*, scheme, jurisdiction, value):
    """Return internal evidence for every exact match, including conflicting claims."""
    scheme, jurisdiction, value = RegistryIdentifier.lookup_key(scheme, jurisdiction, value)
    if not all((scheme, jurisdiction, value)):
        raise ValidationError("Specify the identifier scheme, jurisdiction and value.")
    return RegistryIdentifier.objects.filter(
        scheme=scheme, jurisdiction=jurisdiction, value=value, is_synthetic=True,
        entity__kind="organization", entity__is_synthetic=True,
    ).select_related("entity")


def account_candidates(*, platform, observed_on, platform_id="", handle=""):
    """A handle or platform ID narrows dated attributions; ambiguity remains explicit."""
    platform = platform.strip()
    platform_id = platform_id.strip()
    handle = handle.strip().removeprefix("@")
    if not platform or type(observed_on) is not date or bool(platform_id) == bool(handle):
        raise ValidationError("Specify a platform, a calendar date and exactly one account identifier.")
    identity = Q(account__platform_id=platform_id) if platform_id else Q(handle__in=(handle, f"@{handle}"))
    return AccountAttribution.objects.filter(
        identity, Q(valid_to__isnull=True) | Q(valid_to__gte=observed_on),
        account__platform=platform, valid_from__lte=observed_on,
        is_synthetic=True, account__is_synthetic=True, entity__is_synthetic=True, provenance__regex=r"\S",
    ).select_related("account", "entity")
