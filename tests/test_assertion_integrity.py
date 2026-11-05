"""Regression cases for evidence loss, sealed citations and publication authority."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection

from ortida.core.demo import day, seed_demo
from ortida.core.models import (
    Assertion,
    AssertionRevision,
    AuditEvent,
    Citation,
    DatasetPublication,
    EditorialMembership,
    Entity,
    OutboxEvent,
    PublicationClock,
    SourceItem,
    SourcePolicy,
    service_write,
)
from ortida.core.services import public_revisions, publish_revision, submit_revision
from ortida.domain.taxonomy import PREDICATES, SENIOR_PREDICATES
from tests.test_editorial import actors, approve, draft

BASE_FIELDS = ["subject", "object", "predicate", "time", "scope"]
PREDICATE_CASES = {
    "promoted": ("person", "brand", [], [], {"promotion_signals": ["recommendation"]}),
    "commercial_engagement": ("brand", "person", [], [], {
        "evidence_basis": "explicit_disclosure", "compensation_kind": "unspecified_commercial",
        "disclosure": "Fictional commissioned campaign",
    }),
    "product_of_brand": ("product", "brand", [], [], {"evidence_basis": "primary_documentation"}),
    "operated_by": ("brand", "organization", [], [], {"evidence_basis": "primary_documentation"}),
    "represents": ("organization", "person", ["agency"], [], {"evidence_basis": "primary_documentation"}),
    "provides_campaign_services": ("organization", "brand", ["agency"], [], {"evidence_basis": "primary_documentation"}),
    "owns_equity_in": ("person", "organization", [], [], {
        "evidence_basis": "primary_documentation", "ownership_basis": "registered", "share": "12.5",
        "share_class": "Fictional ordinary shares",
    }),
    "sponsors_media": ("brand", "organization", [], ["media"], {"evidence_basis": "explicit_disclosure"}),
    "public_ad_contract": ("organization", "organization", ["public_body"], [], {
        "evidence_basis": "primary_documentation", "contract_id": "SYNTHETIC-LOT-1", "procurement_stage": "awarded",
    }),
}


def predicate_draft(dataset, predicate, *, details=None):
    subject_kind, target_kind, subject_roles, target_roles, default_details = PREDICATE_CASES[predicate]
    with service_write():
        subject = Entity.objects.create(kind=subject_kind, original_name="Synthetic test subject",
                                        roles=subject_roles, is_public=True)
        target = Entity.objects.create(kind=target_kind, original_name="Synthetic test target",
                                       roles=target_roles, is_public=True)
    assertion = Assertion.objects.create(reference=f"TEST-{uuid4().hex}")
    revision = AssertionRevision.objects.create(
        assertion=assertion, number=1, subject=subject, object=target, predicate=predicate,
        scope="Fictional single-record test scope", author=actors()[0],
        temporal={"kind": "snapshot", "as_of_date": day("2026-09-01")},
        details=dict(default_details if details is None else details),
    )
    Citation.objects.create(
        revision=revision, source=dataset["REL-DEMO-001"].citations.get().source, stance="supports",
        fields=[*BASE_FIELDS, *(f"details.{key}" for key in revision.details)],
        locator="Synthetic documentation, section 1", excerpt="Fictional relationship evidence only", public_excerpt=True,
    )
    return revision


def publish(revision):
    author, reviewer, senior = actors()
    submit_revision(revision.pk, author)
    approve(revision, reviewer)
    if revision.predicate in SENIOR_PREDICATES:
        approve(revision, senior, "senior")
    return publish_revision(revision.pk, reviewer)


def split_support(revision, field, *, excerpt=False):
    citation = revision.citations.get()
    citation.fields = [path for path in citation.fields if path != field]
    citation.save(update_fields=["fields"])
    source = SourceItem.objects.create(
        policy=citation.source.policy, external_id=f"SYNTHETIC-{uuid4().hex}",
        url="https://example.invalid/fictional-document", title="Synthetic separately supported field",
        published_date=day("2026-09-01"), captured_at=citation.source.captured_at,
        last_checked_at=citation.source.last_checked_at, original_inspectable=True, availability="available",
    )
    return Citation.objects.create(
        revision=revision, source=source, fields=[field], stance="supports", locator="Section 2",
        excerpt="Synthetic retained field evidence" if excerpt else "", public_excerpt=excerpt,
    )


def test_every_designed_predicate_has_a_published_case(dataset):
    assert set(PREDICATE_CASES) == set(PREDICATES)
    for predicate in PREDICATES:
        revision = predicate_draft(dataset, predicate)
        publication = publish(revision)
        assert public_revisions().filter(pk=revision.pk).exists()
        assert public_revisions(publication.version).filter(pk=revision.pk).exists()


@pytest.mark.parametrize("kind,field", [
    ("promotion", "scope"), ("financial", "details.money"),
    ("owns_equity_in", "details.share"), ("public_ad_contract", "details.contract_id"),
])
def test_lost_sole_field_support_hides_all_public_surfaces(dataset, client, kind, field):
    if kind in {"promotion", "financial"}:
        revision = draft(dataset, financial=kind == "financial")
        if kind == "financial":
            revision.details = {**revision.details, "money": {
                "amount": "1200.00", "currency": "UZS", "vat": "unknown", "value_type": "fee_agreement",
            }}
            revision.save(update_fields=["details"])
    else:
        revision = predicate_draft(dataset, kind)
    citation = split_support(revision, field)
    publication = publish(revision)
    assert client.get(f"/api/v1/assertions/{revision.assertion_id}").status_code == 200
    source = citation.source
    source.availability = "unavailable"
    source.save(update_fields=["availability"])
    assert not public_revisions().filter(pk=revision.pk).exists()
    assert public_revisions(publication.version).filter(pk=revision.pk).count() == 0
    for path in (
        f"/api/v1/assertions/{revision.assertion_id}", f"/en/records/{revision.assertion_id}",
        f"/en/records/{revision.assertion_id}/revisions/1", f"/en/sources/{source.pk}",
    ):
        assert client.get(path).status_code == 404
    for view in ("list", "map", "timeline"):
        rows = client.get(f"/en/explore?view={view}&focus={revision.subject_id}").context["rows"]
        assert str(revision.assertion_id) not in {row["id"] for row in rows}
    for path in ("/api/v1/assertions", f"/api/v1/graph?focus={revision.subject_id}"):
        assert str(revision.assertion_id) not in client.get(path).content.decode()
    assert AssertionRevision.objects.filter(pk=revision.pk, published_at__isnull=False).exists()


def test_retained_public_excerpt_preserves_material_support(dataset):
    revision = draft(dataset)
    citation = split_support(revision, "scope", excerpt=True)
    publication = publish(revision)
    citation.source.availability = "access_restricted"
    citation.source.save(update_fields=["availability"])
    assert public_revisions().filter(pk=revision.pk).exists()
    assert public_revisions(publication.version).filter(pk=revision.pk).exists()


@pytest.mark.parametrize("locale", ["en", "uz", "ru"])
def test_record_exposes_all_citations_with_stances_and_locators(dataset, client, locale):
    revision = draft(dataset)
    citation = split_support(revision, "scope", excerpt=True)
    Citation.objects.create(
        revision=revision, source=citation.source, stance="contradicts", fields=["scope"],
        locator="Synthetic contrary scope, paragraph 3", excerpt="Fictional contrary context", public_excerpt=True,
    )
    publish(revision)
    response = client.get(f"/{locale}/records/{revision.assertion_id}")
    assert response.status_code == 200
    assert response.content.count(b'class="evidence-document"') == 3
    for evidence in revision.citations.all():
        assert evidence.locator in response.content.decode()
        assert evidence.excerpt in response.content.decode()
    assert {item["stance"] for item in response.context["row"]["citations"]} == {"supports", "contradicts"}


@pytest.mark.parametrize("kind", ["financial", "owns_equity_in", "public_ad_contract"])
def test_typed_public_attributes_survive_serialization_without_private_extras(dataset, client, kind):
    if kind == "financial":
        revision = draft(dataset, financial=True)
        revision.details = {**revision.details, "money": {
            "amount": "0.00", "currency": "UZS", "vat": "unknown", "value_type": "fee_agreement",
            "internal_note": "PRIVATE_NESTED_NOTE",
        }}
        expected = {"money": {key: value for key, value in revision.details["money"].items() if key != "internal_note"}}
        citation = revision.citations.get()
        citation.fields = [*citation.fields, "details.money"]
        citation.save(update_fields=["fields"])
    else:
        revision = predicate_draft(dataset, kind)
        expected = {key: value for key, value in revision.details.items() if key != "evidence_basis"}
    revision.details = {**revision.details, "internal_note": "PRIVATE_REVIEW_NOTE"}
    revision.save(update_fields=["details"])
    publish(revision)
    response = client.get(f"/api/v1/assertions/{revision.assertion_id}")
    assert response.status_code == 200
    for key, value in expected.items():
        assert response.json()["details"][key] == value
    page = client.get(f"/en/records/{revision.assertion_id}")
    assert page.context["row"]["detail_facts"]
    if kind == "financial":
        assert "0.00 UZS" in page.content.decode()
    for result in (response, page):
        assert b"PRIVATE_REVIEW_NOTE" not in result.content
        assert b"PRIVATE_NESTED_NOTE" not in result.content


def test_unknown_share_stays_null_in_public_attributes(dataset, client):
    revision = predicate_draft(dataset, "owns_equity_in", details={
        "evidence_basis": "primary_documentation", "ownership_basis": "beneficial", "share": None,
    })
    publish(revision)
    response = client.get(f"/api/v1/assertions/{revision.assertion_id}")
    assert response.json()["details"]["share"] is None
    assert b"Share not established" in client.get(f"/en/records/{revision.assertion_id}").content


def test_default_optional_details_do_not_hide_an_otherwise_supported_record(dataset):
    revision = draft(dataset)
    revision.details = {**revision.details, "compensation_kind": "unknown", "financial_stage": "not_established",
                        "money": None, "share": None, "share_class": None, "contract_id": None,
                        "procurement_stage": None, "ownership_basis": None, "disclosure": ""}
    revision.save(update_fields=["details"])
    publish(revision)
    assert public_revisions().filter(pk=revision.pk).exists()


@pytest.mark.parametrize("change", ["context", "contradicts", "blank_excerpt", "blank_locator", "object_fields"])
def test_invalid_support_cannot_keep_an_existing_record_public(dataset, change):
    revision = draft(dataset)
    citation = split_support(revision, "scope", excerpt=True)
    publish(revision)
    with service_write():
        if change in {"context", "contradicts"}:
            citation.stance = change
        elif change == "blank_excerpt":
            citation.source.availability = "unavailable"
            citation.source.save(update_fields=["availability"])
            citation.excerpt = " \t\n "
        elif change == "blank_locator":
            citation.locator = " \t\n "
        else:
            citation.fields = {"scope": True}
        citation.save()
    assert not public_revisions().filter(pk=revision.pk).exists()


@pytest.mark.parametrize("action", ["save", "delete"])
def test_a_sealed_citation_cannot_be_moved_to_a_draft_to_change_it(dataset, action):
    citation = dataset["REL-DEMO-001"].citations.get()
    original_revision = citation.revision_id
    citation.revision = draft(dataset)
    citation.excerpt = "Unauthorized edit"
    with pytest.raises(ValidationError, match="Submitted|submitted"):
        getattr(citation, action)()
    citation.refresh_from_db()
    assert citation.revision_id == original_revision
    assert citation.excerpt != "Unauthorized edit"


def test_a_stale_draft_object_cannot_add_a_citation_after_submission(dataset):
    revision = draft(dataset)
    assert revision.submitted_at is None
    source = revision.citations.get().source
    submit_revision(revision.pk, actors()[0])
    with pytest.raises(ValidationError, match="immutable"):
        Citation.objects.create(revision=revision, source=source, fields=["scope"], stance="supports",
                                locator="Late addition", excerpt="Changed after submission", public_excerpt=True)
    assert revision.citations.count() == 1


@pytest.mark.parametrize("fields", [{"scope": True}, "scope", [], ["scope", None], [" "]])
def test_malformed_citation_field_paths_are_rejected(dataset, fields):
    revision = draft(dataset)
    citation = revision.citations.get()
    citation.fields = fields
    citation.save(update_fields=["fields"])
    with pytest.raises(ValidationError, match="list of supported field paths"):
        submit_revision(revision.pk, actors()[0])


@pytest.mark.parametrize("revoked", ["membership", "active_user"])
def test_cached_authority_cannot_submit_after_revocation(dataset, revoked):
    revision = draft(dataset)
    author = actors()[0]
    assert author.editorial.can_prepare and author.is_active
    if revoked == "membership":
        EditorialMembership.objects.filter(user=author).update(can_prepare=False)
    else:
        get_user_model().objects.filter(pk=author.pk).update(is_active=False)
    with pytest.raises(PermissionDenied):
        submit_revision(revision.pk, author)
    revision.refresh_from_db()
    assert revision.submitted_at is None


@pytest.mark.parametrize("level,revoked", [
    ("independent", "membership"), ("independent", "active_user"),
    ("senior", "membership"), ("senior", "active_user"),
])
def test_revoked_approval_cannot_authorize_new_publication(dataset, level, revoked):
    revision = draft(dataset, financial=True)
    author, reviewer, senior = actors()
    submit_revision(revision.pk, author)
    approve(revision, reviewer)
    approve(revision, senior, "senior")
    old_reviewer = reviewer if level == "independent" else senior
    if revoked == "membership":
        EditorialMembership.objects.filter(user=old_reviewer).update(**{
            "can_review" if level == "independent" else "can_senior_review": False,
        })
    else:
        get_user_model().objects.filter(pk=old_reviewer.pk).update(is_active=False)
    publisher = get_user_model().objects.create_user(username="SYNTHETIC_OTHER_PUBLISHER", password=None)
    EditorialMembership.objects.create(user=publisher, can_review=True)
    before = (PublicationClock.objects.get(pk=1).version, OutboxEvent.objects.count())
    with pytest.raises(ValidationError, match="approval required"):
        publish_revision(revision.pk, publisher)
    assert before == (PublicationClock.objects.get(pk=1).version, OutboxEvent.objects.count())


@pytest.mark.parametrize("field", ["owner_ref", "terms_ref", "legal_basis_ref", "scope", "refresh_rule", "deletion_rule"])
def test_blank_policy_references_fail_submission_and_current_historical_reads(dataset, field):
    revision = draft(dataset)
    policy = SourcePolicy.objects.get()
    setattr(policy, field, " \t\n ")
    policy.save(update_fields=[field])
    assert not policy.permits("can_publish_excerpt")
    assert not public_revisions().exists()
    assert not public_revisions(1).exists()
    with pytest.raises(ValidationError, match="source policy"):
        submit_revision(revision.pk, actors()[0])


@pytest.mark.parametrize("predicate,patch,message", [
    ("commercial_engagement", {"evidence_basis": "direct_observation"}, "requires disclosure"),
    ("commercial_engagement", {"compensation_kind": "cash"}, "financial stage"),
    ("commercial_engagement", {"disclosure": " "}, "wording"),
    ("public_ad_contract", {"contract_id": " "}, "identifier"),
    ("public_ad_contract", {"procurement_stage": "tender_only"}, "procurement stage"),
    ("public_ad_contract", {"evidence_basis": "direct_observation"}, "primary documentation"),
    ("owns_equity_in", {"ownership_basis": "inferred"}, "ownership basis"),
    ("owns_equity_in", {"share": "100.1"}, "0–100"),
    ("owns_equity_in", {"share_class": " "}, "Share class"),
    ("product_of_brand", {"evidence_basis": "direct_observation"}, "primary documentation"),
    ("operated_by", {"evidence_basis": "direct_observation"}, "primary documentation"),
])
def test_unsupported_strong_meanings_are_rejected(dataset, predicate, patch, message):
    details = {**PREDICATE_CASES[predicate][-1], **patch}
    revision = predicate_draft(dataset, predicate, details=details)
    with pytest.raises(ValueError, match=message):
        submit_revision(revision.pk, actors()[0])


def test_ownership_requires_snapshot_and_each_stated_detail_supported(dataset):
    revision = predicate_draft(dataset, "owns_equity_in")
    revision.temporal = {"kind": "event", "event_date": day("2026-09-01")}
    revision.save(update_fields=["temporal"])
    with pytest.raises(ValidationError, match="dated snapshot"):
        submit_revision(revision.pk, actors()[0])
    revision.temporal = {"kind": "snapshot", "as_of_date": day("2026-09-01")}
    revision.save(update_fields=["temporal"])
    citation = revision.citations.get()
    citation.fields.remove("details.share_class")
    citation.save(update_fields=["fields"])
    with pytest.raises(ValidationError, match="details.share_class"):
        submit_revision(revision.pk, actors()[0])


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("competing", [False, True], ids=["same-revision-retry", "duplicate-promotion"])
def test_concurrent_publication_allocates_one_version(competing):
    if connection.vendor != "postgresql":
        pytest.skip("Row-lock concurrency requires PostgreSQL.")
    PublicationClock.objects.get_or_create(pk=1)
    seed_demo()
    dataset = {r.assertion.reference: r for r in AssertionRevision.objects.select_related("assertion", "subject", "object", "author")}
    revision = draft(dataset)
    author, reviewer, _ = actors()
    submit_revision(revision.pk, author)
    approve(revision, reviewer)
    other = revision
    if competing:
        other = AssertionRevision.objects.create(
            assertion=Assertion.objects.create(reference="TEST-CONCURRENT"), number=1, subject=revision.subject,
            object=revision.object, predicate=revision.predicate, scope=revision.scope, temporal=revision.temporal,
            details=revision.details, author=author,
        )
        citation = revision.citations.get()
        Citation.objects.create(revision=other, source=citation.source, stance="supports", fields=citation.fields,
                                locator=citation.locator, excerpt=citation.excerpt, public_excerpt=True)
        submit_revision(other.pk, author)
        approve(other, reviewer)
    ready = Barrier(2)

    def attempt(revision_id):
        close_old_connections()
        try:
            ready.wait(timeout=10)
            return publish_revision(revision_id, get_user_model().objects.get(pk=reviewer.pk)).version
        except ValidationError:
            return None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        versions = list(executor.map(attempt, [revision.pk, other.pk]))
    assert sorted(versions, key=lambda value: value or 0) == ([None, 9] if competing else [9, 9])
    assert PublicationClock.objects.get(pk=1).version == 9
    assert DatasetPublication.objects.filter(version=9).count() == 1
    assert OutboxEvent.objects.filter(event_type="publication").count() == 9
    assert AuditEvent.objects.filter(action="publish").count() == 9
