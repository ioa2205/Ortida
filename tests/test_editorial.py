from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from ortida.core.demo import seed_demo
from ortida.core.models import (
    Assertion,
    AssertionRevision,
    Citation,
    DatasetPublication,
    Entity,
    OutboxEvent,
    PublicationClock,
    SourcePolicy,
)
from ortida.core.services import (
    CHECKLIST,
    approve_revision,
    public_revisions,
    publish_revision,
    restrict_assertion,
    submit_revision,
)


def actors():
    users = get_user_model().objects
    return users.get(username="SYNTHETIC_AUTHOR"), users.get(username="SYNTHETIC_REVIEWER"), users.get(username="SYNTHETIC_SENIOR")


def draft(dataset, financial=False):
    original = dataset["REL-DEMO-005" if financial else "REL-DEMO-001"]
    assertion = Assertion.objects.create(reference="REL-TEST-NEW")
    revision = AssertionRevision.objects.create(assertion=assertion, number=1, subject=original.subject, object=original.object,
        predicate=original.predicate, scope="Separate explicitly scoped synthetic test", temporal=original.temporal, details=original.details, author=original.author)
    citation = original.citations.first()
    Citation.objects.create(revision=revision, source=citation.source, stance=citation.stance, fields=citation.fields,
        locator=citation.locator, excerpt=citation.excerpt, public_excerpt=True)
    return revision


def approve(revision, actor, level="independent"):
    return approve_revision(revision.pk, actor, level=level, checklist=dict.fromkeys(CHECKLIST, True), reason="SYNTHETIC test review only", conflict_free=True)


def test_demo_seed_is_idempotent_and_has_no_interactive_staff_passwords(dataset):
    assert seed_demo() == {"created": False, "records": 8}
    assert public_revisions().count() == 8
    assert all(not user.has_usable_password() for user in get_user_model().objects.all())


def test_creator_cohort_extends_existing_demo_idempotently(dataset):
    baseline_ids = {revision.pk for revision in dataset.values()}
    assert seed_demo(creator_cohort=True) == {"created": True, "records": 26}
    assert seed_demo(creator_cohort=True) == {"created": False, "records": 26}
    assert Entity.objects.filter(kind=Entity.Kind.PERSON, is_public=True, is_synthetic=True).count() == 20
    revisions = public_revisions().filter(predicate="promoted")
    assert revisions.values("subject_id").distinct().count() == 20
    assert baseline_ids <= set(public_revisions().values_list("pk", flat=True))


def test_author_cannot_self_approve(dataset):
    revision = draft(dataset)
    author, _, _ = actors()
    author.editorial.can_review = True
    author.editorial.save()
    submit_revision(revision.pk, author)
    with pytest.raises(PermissionDenied):
        approve(revision, author)


def test_technical_admin_has_no_implicit_editorial_authority(dataset):
    admin = get_user_model().objects.create_superuser(username="SYNTHETIC_ADMIN", password=None)
    with pytest.raises(PermissionDenied):
        publish_revision(dataset["REL-DEMO-001"].pk, admin)


def test_missing_field_support_blocks_submission(dataset):
    revision = draft(dataset)
    citation = revision.citations.first()
    citation.fields = ["predicate"]
    citation.save()
    with pytest.raises(ValidationError):
        submit_revision(revision.pk, actors()[0])


@pytest.mark.parametrize("signals", [[], ["logo"], ["tag"], "recommendation"])
def test_incidental_logo_cannot_be_published_as_promotion(dataset, signals):
    revision = draft(dataset)
    revision.details = {"promotion_signals": signals}
    revision.save()
    with pytest.raises(ValueError, match="Affirmative"):
        submit_revision(revision.pk, actors()[0])


def test_promotion_cannot_claim_cash_with_unknown_financial_stage(dataset):
    revision = draft(dataset)
    revision.details = {**revision.details, "compensation_kind": "cash"}
    revision.save()
    with pytest.raises(ValueError, match="separately supported engagement"):
        submit_revision(revision.pk, actors()[0])


def test_promotion_disclosure_requires_a_material_field_citation(dataset):
    revision = draft(dataset)
    revision.details = {**revision.details, "compensation_kind": "non_cash", "evidence_basis": "explicit_disclosure",
                        "disclosure": "Synthetic gifted disclosure"}
    revision.save()
    with pytest.raises(ValidationError, match="details.disclosure"):
        submit_revision(revision.pk, actors()[0])


def test_private_only_citation_cannot_supply_a_material_public_field(dataset):
    revision = draft(dataset)
    public = revision.citations.get()
    public.fields.remove("scope")
    public.save(update_fields=["fields"])
    Citation.objects.create(revision=revision, source=public.source, stance="supports", fields=["scope"],
                            locator="Private synthetic field", excerpt="Private evidence", public_excerpt=False)
    with pytest.raises(ValidationError, match="scope"):
        submit_revision(revision.pk, actors()[0])


def test_financial_stage_cannot_upgrade_a_promotion(dataset):
    revision = draft(dataset)
    revision.details = {**revision.details, "financial_stage": "payment_recorded", "compensation_kind": "cash", "evidence_basis": "primary_documentation", "financial_documentation": "synthetic test"}
    revision.save()
    with pytest.raises(ValueError, match="separately supported engagement"):
        submit_revision(revision.pk, actors()[0])


def test_additional_senior_review_is_required_and_separate(dataset):
    revision = draft(dataset, financial=True)
    author, reviewer, senior = actors()
    submit_revision(revision.pk, author)
    approve(revision, reviewer)
    with pytest.raises(ValidationError, match="senior approval"):
        publish_revision(revision.pk, reviewer)
    reviewer.editorial.can_senior_review = True
    reviewer.editorial.save()
    with pytest.raises(PermissionDenied, match="different person"):
        approve(revision, reviewer, "senior")
    approve(revision, senior, "senior")
    assert publish_revision(revision.pk, reviewer).version == 9


def test_incomplete_checklist_is_not_an_approval(dataset):
    revision = draft(dataset)
    submit_revision(revision.pk, actors()[0])
    with pytest.raises(ValidationError):
        approve_revision(revision.pk, actors()[1], checklist={"rights": True}, reason="test", conflict_free=True)


def test_submitted_revision_and_citations_are_immutable(dataset):
    revision = dataset["REL-DEMO-001"]
    revision.narrative = "Changed without re-review"
    with pytest.raises(ValidationError):
        revision.save()
    with pytest.raises(ValidationError):
        AssertionRevision.objects.filter(pk=revision.pk).update(narrative="bypass")
    citation = revision.citations.first()
    citation.excerpt = "bypass"
    with pytest.raises(ValidationError):
        citation.save()
    with pytest.raises(ValidationError):
        revision.reviews.first().delete()


def test_publication_retry_does_not_advance_version_or_duplicate_outbox(dataset):
    revision = dataset["REL-DEMO-001"]
    before = (DatasetPublication.objects.count(), OutboxEvent.objects.count(), PublicationClock.objects.get(pk=1).version)
    publish_revision(revision.pk, actors()[1])
    assert before == (DatasetPublication.objects.count(), OutboxEvent.objects.count(), PublicationClock.objects.get(pk=1).version)


def test_current_restriction_applies_to_historical_version(dataset):
    revision = dataset["REL-DEMO-001"]
    assert public_revisions(1).filter(pk=revision.pk).exists()
    restrict_assertion(revision.assertion_id, actors()[2], public_reason="Synthetic restriction drill")
    assert not public_revisions(1).filter(pk=revision.pk).exists()
    assert not public_revisions().filter(pk=revision.pk).exists()
    assert PublicationClock.objects.get(pk=1).restriction_epoch == 1


def test_restricted_current_promotion_still_blocks_a_duplicate(dataset):
    original = dataset["REL-DEMO-001"]
    duplicate = draft(dataset)
    duplicate.scope = original.scope
    duplicate.save(update_fields=["scope"])
    restrict_assertion(original.assertion_id, actors()[2], public_reason="Synthetic restriction drill")
    assert not public_revisions().filter(pk=original.pk).exists()
    with pytest.raises(ValidationError, match="already covers"):
        submit_revision(duplicate.pk, actors()[0])


def test_expired_or_revoked_display_rights_remove_all_public_reads(dataset):
    policy = SourcePolicy.objects.get()
    policy.review_due = timezone.now() - timedelta(seconds=1)
    policy.save()
    assert not public_revisions().exists()
    assert not public_revisions(1).exists()
    assert not policy.permits("can_export")


def test_fetch_permission_cannot_enable_ml_or_export(dataset):
    policy = SourcePolicy.objects.get()
    policy.can_fetch, policy.can_process_with_ml, policy.can_export = True, False, False
    policy.save()
    assert policy.permits("can_fetch")
    assert not policy.permits("can_process_with_ml")
    assert not policy.permits("can_export")


def test_drafts_do_not_enter_public_results(dataset):
    revision = draft(dataset)
    assert not public_revisions().filter(pk=revision.pk).exists()


def test_direct_save_cannot_publish_a_draft(dataset):
    revision = draft(dataset)
    revision.published_at, revision.editorial_state = timezone.now(), "approved"
    with pytest.raises(ValidationError):
        revision.save()
