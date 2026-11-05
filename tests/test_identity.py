from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from ortida.core.identity import account_candidates, identity_candidates, registry_candidates, search_key
from ortida.core.models import AccountAttribution, Alias, Entity, RegistryIdentifier, SocialAccount

pytestmark = pytest.mark.django_db
PROVENANCE = "Authored synthetic identity fixture"

NAME_VARIANTS = [
    ("Demo Oʻrda", "DEMO O’RDA"),
    ("Demo G‘uncha", "demo G`uncha"),
    ("Demo Qaldirgʻoch", "Демо Қалдирғоч"),
    ("Демо Ўрин", "demo o'rin"),
    ("Демо Ҳумо", "Demo Humo"),
    ("Демо Жилва", "Demo Jilva"),
    ("Демо Шам", "Demo Sham"),
    ("Демо Чироқ", "Demo Chiroq"),
    ("Демо Ёруғ", "Demo Yorugʻ"),
    ("Демо Наврўз", "demo   navro'z"),
    ("Демо Ясна", "ДЕМО ясна"),
    ("Демо Юлдуз", "demo yulduz"),
]


@pytest.mark.parametrize("alias_value,query", NAME_VARIANTS)
@pytest.mark.parametrize("fixture_number", range(1, 6))
def test_multilingual_homonyms_remain_separate(alias_value, query, fixture_number):
    alias_value = f"{alias_value} {fixture_number}"
    entities = []
    for label in ("A", "B"):
        person = Entity.objects.create(kind=Entity.Kind.PERSON, original_name=f"Demo entity {label}")
        Alias.objects.create(
            entity=person, value=alias_value, language="uz", provenance=PROVENANCE,
            search_key=search_key(alias_value),
        )
        entities.append(person)
    Entity.objects.create(kind=Entity.Kind.PERSON, original_name="Demo unrelated person")

    result = identity_candidates(f"{query} {fixture_number}", Entity.objects.prefetch_related("aliases"))
    assert {item.pk for item in result} == {person.pk for person in entities}
    assert {item.aliases.all()[0].value for item in result} == {alias_value}
    assert not Entity.objects.filter(merged_into__isnull=False).exists()


@pytest.mark.parametrize("difference", ("none", "jurisdiction", "scheme", "value"))
@pytest.mark.parametrize("fixture_number", range(1, 6))
def test_registry_matches_require_same_scoped_identifier(difference, fixture_number):
    identifier = f"Demo-Ab-{fixture_number}"
    key = {"scheme": "demo-register", "jurisdiction": "UZ", "value": identifier}
    first = Entity.objects.create(kind=Entity.Kind.ORGANIZATION, original_name="Demo org A", roles=["company"])
    second = Entity.objects.create(kind=Entity.Kind.ORGANIZATION, original_name="Demo org B", roles=["agency"])
    first_fact = RegistryIdentifier.objects.create(entity=first, provenance=PROVENANCE, **key)
    other_key = key.copy()
    if difference != "none":
        other_key[difference] = {"jurisdiction": "KG", "scheme": "demo-tax", "value": identifier.lower()}[difference]
    second_fact = RegistryIdentifier.objects.create(entity=second, provenance=PROVENANCE, **other_key)

    candidates = registry_candidates(scheme=" Demo-Register ", jurisdiction="uz", value=identifier)
    assert set(candidates) == ({first_fact, second_fact} if difference == "none" else {first_fact})
    assert all(item.provenance == PROVENANCE for item in candidates)
    assert not Entity.objects.filter(merged_into__isnull=False).exists()


@pytest.mark.parametrize("scenario", ("last-day", "reassigned", "overlap", "expired-platform-id"))
@pytest.mark.parametrize("fixture_number", range(1, 6))
def test_reused_handles_are_attributed_by_platform_and_date(scenario, fixture_number):
    first = Entity.objects.create(kind=Entity.Kind.PERSON, original_name="Demo old account holder")
    second = Entity.objects.create(kind=Entity.Kind.PERSON, original_name="Demo new account holder")
    reviewer = get_user_model().objects.create_user(username="synthetic-fixture-reviewer")
    old_account = SocialAccount.objects.create(platform="demo", platform_id="old-account")
    new_account = SocialAccount.objects.create(platform="demo", platform_id="new-account")
    last_day = date(2026, 9, fixture_number)
    reuse_day = last_day + timedelta(days=1)
    old_attribution = AccountAttribution.objects.create(
        account=old_account, entity=first, handle="reused", valid_from=date(2026, 8, 1),
        valid_to=None if scenario == "overlap" else last_day, provenance=PROVENANCE, approved_by=reviewer,
    )
    new_attribution = AccountAttribution.objects.create(
        account=new_account, entity=second, handle="@reused", valid_from=reuse_day,
        provenance=PROVENANCE, approved_by=reviewer,
    )
    AccountAttribution.objects.create(
        account=SocialAccount.objects.create(platform="other-demo", platform_id="old-account"),
        entity=second, handle="reused", valid_from=date(2026, 8, 1), provenance=PROVENANCE, approved_by=reviewer,
    )

    lookup = {"platform_id": "old-account"} if scenario == "expired-platform-id" else {"handle": "@reused"}
    observed_on = last_day if scenario == "last-day" else reuse_day
    matches = account_candidates(platform="demo", observed_on=observed_on, **lookup)
    expected = {
        "last-day": {old_attribution},
        "reassigned": {new_attribution},
        "overlap": {old_attribution, new_attribution},
        "expired-platform-id": set(),
    }
    assert set(matches) == expected[scenario]
    assert not Entity.objects.filter(merged_into__isnull=False).exists()


def test_unscoped_and_person_identifiers_are_rejected():
    person = Entity.objects.create(kind=Entity.Kind.PERSON, original_name="Demo person")
    with pytest.raises(ValidationError, match="require an organization"):
        RegistryIdentifier.objects.create(
            entity=person, scheme="demo-register", jurisdiction="UZ", value="Demo-ID", provenance=PROVENANCE,
        )
    with pytest.raises(ValidationError, match="scheme, jurisdiction and value"):
        registry_candidates(scheme="demo-register", jurisdiction=" ", value="Demo-ID")


def test_dated_alias_candidate_preserves_the_original_value():
    entity = Entity.objects.create(kind=Entity.Kind.PERSON, original_name="Demo current name")
    Alias.objects.create(
        entity=entity, value="Демо Қадим", search_key="demo qadim", language="uz-Cyrl", provenance=PROVENANCE,
        valid_from=date(2026, 8, 1), valid_to=date(2026, 8, 31),
    )
    assert identity_candidates("Demo Qadim", [entity], observed_on=date(2026, 8, 31)) == [entity]
    assert identity_candidates("Demo Qadim", [entity], observed_on=date(2026, 9, 1)) == []
    assert entity.aliases.get().value == "Демо Қадим"


def test_account_lookup_requires_one_identifier_and_calendar_date():
    with pytest.raises(ValidationError, match="exactly one"):
        account_candidates(platform="demo", observed_on=date(2026, 9, 1), platform_id="demo", handle="@demo")
    with pytest.raises(ValidationError, match="calendar date"):
        account_candidates(platform="demo", observed_on=None, handle="@demo")


def test_localized_explorer_search_uses_alias_normalization(dataset, client):
    record = dataset["REL-DEMO-001"]
    Alias.objects.create(
        entity=record.subject, value="Демо Қуш", language="uz-Cyrl", provenance=PROVENANCE,
        search_key=search_key("Демо Қуш"),
    )

    response = client.get("/api/v1/assertions", {"q": "demo qush"})
    assert response.status_code == 200
    assert record.assertion.reference in {item["reference"] for item in response.json()["results"]}
