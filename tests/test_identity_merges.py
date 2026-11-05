from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection

from ortida.core.identity import search_key
from ortida.core.merges import approve_merge, propose_merge, undo_merge
from ortida.core.models import (
    Alias,
    Assertion,
    AssertionRevision,
    AuditEvent,
    Citation,
    Entity,
    OutboxEvent,
    PublicationClock,
    RegistryIdentifier,
    service_write,
)
from ortida.core.services import (
    CHECKLIST,
    approve_revision,
    public_revisions,
    publish_revision,
    submit_revision,
)

REASON = "Synthetic identity comparison for fixture coverage"


def reviewer():
    return get_user_model().objects.get(username="SYNTHETIC_REVIEWER")


def prepare(duplicate, survivor, author):
    return propose_merge(duplicate.pk, survivor.pk, author, reason=REASON, evidence_refs=["fixture:identity-1"])


def approve(proposal):
    return approve_merge(proposal.pk, reviewer(), reason=REASON, conflict_free=True)


def undo(proposal):
    return undo_merge(proposal.pk, reviewer(), reason=REASON, conflict_free=True)


def test_merge_and_undo_preserve_routes_and_provenance(dataset, client):
    earlier = dataset["REL-DEMO-001"]
    record = dataset["REL-DEMO-002"]
    duplicate, survivor = record.subject, earlier.subject
    alias = Alias.objects.create(
        entity=duplicate, value="Demo alternate pen name", search_key=search_key("Demo alternate pen name"),
        language="en", provenance="fixture:alias-1",
    )
    version = PublicationClock.objects.get().version
    profile = f"/en/entities/{duplicate.pk}"
    target = f"/en/entities/{survivor.pk}"
    api = f"/api/v1/assertions/{record.assertion_id}"
    old_record = f"/en/records/{record.assertion_id}/revisions/1"

    proposal = prepare(duplicate, survivor, record.author)
    assert prepare(duplicate, survivor, record.author).pk == proposal.pk
    assert client.get(profile).status_code == 200
    assert PublicationClock.objects.get().version == version

    merged = approve(proposal)
    assert merged.approved_version == version + 1
    assert approve(proposal).approved_version == version + 1
    redirect = client.get(profile, {"view": "timeline"})
    assert redirect.status_code == 302 and redirect.url == f"{target}?view=timeline"
    assert "no-store" in redirect.headers["Cache-Control"]
    assert client.get(profile, {"dataset_version": version}).status_code == 200
    assert client.get(api).json()["subject"]["id"] == str(survivor.pk)
    assert duplicate.name() in client.get(old_record).content.decode()
    assert public_revisions(version).get(pk=record.pk).resolved_subject_id == duplicate.pk

    graph = client.get("/api/v1/graph", {"focus": duplicate.pk}).json()
    assert graph["meta"]["normalized_filters"]["focus"] == str(survivor.pk)
    assert {node["data"]["id"] for node in graph["nodes"]} >= {str(survivor.pk)}
    assert str(duplicate.pk) not in {node["data"]["id"] for node in graph["nodes"]}
    search = client.get("/api/v1/assertions", {"q": alias.value}).json()
    assert {row["reference"] for row in search["results"]} >= {"REL-DEMO-001", "REL-DEMO-002"}
    timeline = client.get("/en/explore", {"focus": duplicate.pk, "view": "timeline"})
    assert timeline.status_code == 200
    assert {row["reference"] for row in timeline.context["rows"]} >= {"REL-DEMO-001", "REL-DEMO-002"}

    reverted = undo(proposal)
    assert undo(proposal).undone_version == version + 2 == reverted.undone_version
    assert approve(proposal).undone_version == version + 2
    assert client.get(profile).status_code == 200
    assert client.get(profile, {"dataset_version": merged.approved_version}).status_code == 302
    assert client.get(api).json()["subject"]["id"] == str(duplicate.pk)
    assert public_revisions(merged.approved_version).get(pk=record.pk).resolved_subject_id == survivor.pk
    record.refresh_from_db()
    alias.refresh_from_db()
    assert record.subject_id == alias.entity_id == duplicate.pk
    assert alias.provenance == "fixture:alias-1"
    assert reverted.evidence_refs == ["fixture:identity-1"]
    assert AuditEvent.objects.filter(action__in=["identity_merge", "identity_unmerge"]).count() == 2
    assert OutboxEvent.objects.filter(event_type__in=["identity_merge", "identity_unmerge"]).count() == 2


def test_current_survivor_restriction_applies_to_old_profile_record_and_source(dataset, client):
    record = dataset["REL-DEMO-002"]
    duplicate, survivor = record.subject, dataset["REL-DEMO-001"].subject
    proposal = approve(prepare(duplicate, survivor, record.author))
    survivor.restricted = True
    survivor.save(update_fields=["restricted"])
    profile = f"/en/entities/{duplicate.pk}"
    old_record = f"/en/records/{record.assertion_id}/revisions/1"
    source = f"/en/sources/{record.citations.first().source_id}"
    assert client.get(profile, {"dataset_version": 8}).status_code == 404
    assert client.get(old_record).status_code == client.get(source).status_code == 404
    assert not public_revisions(8).filter(pk=record.pk).exists()

    undo(proposal)
    assert client.get(profile).status_code == 200
    assert client.get(profile, {"dataset_version": proposal.approved_version}).status_code == 404
    assert not public_revisions(proposal.approved_version).filter(pk=record.pk).exists()


def test_proposals_require_independence_and_a_valid_pair(dataset):
    record = dataset["REL-DEMO-002"]
    duplicate, survivor = record.subject, dataset["REL-DEMO-001"].subject
    with pytest.raises(ValidationError, match="same kind"):
        prepare(duplicate, record.object, record.author)
    proposal = prepare(duplicate, survivor, record.author)
    record.author.editorial.can_review = True
    record.author.editorial.save(update_fields=["can_review"])
    with pytest.raises(PermissionDenied, match="independent"):
        approve_merge(proposal.pk, record.author, reason=REASON, conflict_free=True)
    with pytest.raises(PermissionDenied, match="conflict"):
        approve_merge(proposal.pk, reviewer(), reason=REASON)
    with pytest.raises(ValidationError, match="approved merge"):
        undo(proposal)
    assert PublicationClock.objects.get().version == 8
    duplicate.merged_into = survivor
    with pytest.raises(ValidationError, match="reviewed transition"):
        duplicate.save(update_fields=["merged_into"])
    with pytest.raises(ValidationError, match="reviewed transition"):
        Entity.objects.filter(pk=duplicate.pk).update(merged_into=survivor)


def test_overlapping_promotions_block_merge(dataset):
    original = dataset["REL-DEMO-001"]
    duplicate = dataset["REL-DEMO-002"].subject
    new = AssertionRevision.objects.create(
        assertion=Assertion.objects.create(reference="REL-IDENTITY-TEST"), number=1,
        subject=duplicate, object=original.object, predicate=original.predicate,
        scope=original.scope, temporal=original.temporal, details=original.details, author=original.author,
    )
    citation = original.citations.first()
    Citation.objects.create(
        revision=new, source=citation.source, stance="supports", fields=citation.fields,
        locator=citation.locator, excerpt=citation.excerpt, public_excerpt=True,
    )
    submit_revision(new.pk, original.author)
    editor = reviewer()
    approve_revision(new.pk, editor, checklist=dict.fromkeys(CHECKLIST, True), reason=REASON, conflict_free=True)
    published = publish_revision(new.pk, editor)
    proposal = prepare(duplicate, original.subject, original.author)
    with pytest.raises(ValidationError, match="overlapping promotion"):
        approve(proposal)
    proposal.refresh_from_db()
    assert proposal.approved_version is None
    assert PublicationClock.objects.get().version == published.version


def test_conflicting_scoped_registry_identifiers_block_merge(dataset):
    original = dataset["REL-DEMO-008"]
    survivor = original.object
    with service_write():
        duplicate = Entity.objects.create(
            kind=survivor.kind, roles=survivor.roles, original_name="Demo reviewed candidate", is_public=True,
        )
    for entity, value in ((survivor, "Fixture-A"), (duplicate, "Fixture-B")):
        RegistryIdentifier.objects.create(
            entity=entity, scheme="fixture", jurisdiction="UZ", value=value, provenance="fixture:registry",
        )
    with pytest.raises(ValidationError, match="Conflicting registry"):
        approve(prepare(duplicate, survivor, original.author))


@pytest.mark.django_db(transaction=True)
def test_competing_approvals_allocate_one_version(dataset):
    if connection.vendor != "postgresql":
        pytest.skip("Row-lock concurrency requires PostgreSQL.")
    record = dataset["REL-DEMO-001"]
    duplicate, survivor = record.subject, dataset["REL-DEMO-002"].subject
    with service_write():
        other = Entity.objects.create(kind="person", original_name="Demo third candidate", is_public=True)
    proposals = [prepare(duplicate, entity, record.author).pk for entity in (survivor, other)]
    ready = Barrier(2)

    def try_approve(proposal_id):
        close_old_connections()
        try:
            ready.wait(timeout=10)
            return approve_merge(proposal_id, reviewer(), reason=REASON, conflict_free=True).approved_version
        except ValidationError:
            return None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(try_approve, proposals))
    assert set(results) == {9, None}
    assert PublicationClock.objects.get().version == 9
