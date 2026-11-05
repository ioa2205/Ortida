"""Search normalization suggests candidates; it never authorizes identity merges."""

import unicodedata
from datetime import date

from django.core.exceptions import ValidationError
from django.db.models import F, OuterRef, Q, Subquery, UUIDField
from django.db.models.functions import Coalesce

from .models import AccountAttribution, Entity, IdentityMerge, RegistryIdentifier

APOSTROPHES = str.maketrans({c: "'" for c in "ʻ‘’ʼ`"})
CYRILLIC = dict(zip("абвгдеёзийклмнопрстуфхцэьыъ", ["a", "b", "v", "g", "d", "e", "yo", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "x", "ts", "e", "", "i", ""], strict=True))
CYRILLIC.update({"ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h", "ж": "j", "ч": "ch", "ш": "sh", "щ": "shch", "ю": "yu", "я": "ya"})


def search_key(value):
    value = unicodedata.normalize("NFKC", value).casefold().translate(APOSTROPHES)
    return " ".join("".join(CYRILLIC.get(c, c) for c in value).split())


def name_matches(key, entity, *, observed_on=None):
    names = [entity.original_name, *entity.names.values()]
    names.extend(alias.value for alias in entity.aliases.all() if observed_on is None or (
        (alias.valid_from is None or alias.valid_from <= observed_on)
        and (alias.valid_to is None or alias.valid_to >= observed_on)
    ))
    return any(key in search_key(name) for name in names)


def identity_candidates(query, entities, *, observed_on=None):
    """Return distinct candidates, including ambiguous homonyms. No writes."""
    key = search_key(query)
    if not key:
        return []
    matches = {entity.pk: entity for entity in entities if name_matches(key, entity, observed_on=observed_on)}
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


def visible_entities():
    """Current restrictions also hide a duplicate whose active survivor is restricted."""
    return Entity.objects.filter(is_public=True, restricted=False, is_synthetic=True).filter(
        Q(merged_into__isnull=True)
        | Q(merged_into__is_public=True, merged_into__restricted=False, merged_into__is_synthetic=True),
    )


def mappings_at(version):
    return IdentityMerge.objects.filter(approved_version__lte=version).filter(
        Q(undone_version__isnull=True) | Q(undone_version__gt=version),
    )


def resolved_id_at(version, field):
    survivor = mappings_at(version).filter(duplicate_id=OuterRef(field)).values("survivor_id")[:1]
    return Coalesce(Subquery(survivor), F(field), output_field=UUIDField())


def visible_profiles_at(version):
    visible = visible_entities()
    return visible.annotate(resolved_id=resolved_id_at(version, "pk")).filter(resolved_id__in=visible)


def alias_targets_at(version, key):
    visible = visible_entities()
    mappings = mappings_at(version).filter(duplicate_id__in=visible, survivor_id__in=visible)
    return {
        mapping.survivor_id for mapping in mappings.select_related("duplicate").prefetch_related("duplicate__aliases")
        if name_matches(key, mapping.duplicate)
    }
