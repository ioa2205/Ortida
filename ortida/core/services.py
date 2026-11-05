"""Atomic editorial transitions. All public reads apply current source/restriction rules."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Exists, F, Max, OuterRef, Q, Subquery
from django.utils import timezone

from ortida.domain.taxonomy import SENIOR_PREDICATES, validate_meaning
from ortida.domain.temporal import DateValue

from .evidence import BASE_FIELDS, CitationContainsField, required_field_conditions, required_fields
from .identity import resolved_id_at, visible_entities
from .models import (
    Assertion,
    AssertionRevision,
    AuditEvent,
    Citation,
    DatasetPublication,
    EditorialMembership,
    OutboxEvent,
    PublicationClock,
    ReviewDecision,
    service_write,
)

CHECKLIST = {"identity", "meaning", "scope", "dates", "field_support", "contradictions", "rights", "redaction", "conflicts", "response", "translation"}


def require_role(actor, flag):
    if not actor.is_authenticated or not EditorialMembership.objects.filter(
        user_id=actor.pk, user__is_active=True, **{flag: True},
    ).exists():
        raise PermissionDenied("An explicit editorial role is required.")


def validate_revision(revision):
    validate_meaning(revision.predicate, revision.subject.kind, revision.object.kind,
                     revision.subject.roles, revision.object.roles, revision.details)
    revision.time_value.validate()
    if revision.predicate == "owns_equity_in" and revision.time_value.kind != "snapshot":
        raise ValidationError("Ownership requires a dated snapshot.")
    subject_id = revision.subject.merged_into_id or revision.subject_id
    object_id = revision.object.merged_into_id or revision.object_id
    if subject_id == object_id or not revision.scope.strip():
        raise ValidationError("Distinct endpoints and explicit scope required.")
    entity_ids = {revision.subject_id, revision.object_id, subject_id, object_id}
    if visible_entities().filter(pk__in=entity_ids).count() != len(entity_ids):
        raise ValidationError("Endpoints must be published, unambiguous and unrestricted.")
    citations = list(revision.citations.select_related("source__policy"))
    required = required_fields(revision.predicate, revision.details)
    supported = set()
    for citation in citations:
        if not citation.locator.strip() or citation.stance not in {"supports", "contradicts", "context"}:
            raise ValidationError("Every citation requires a stance and exact locator.")
        if (not isinstance(citation.fields, list) or not citation.fields
                or any(not isinstance(field, str) or not field.strip() for field in citation.fields)):
            raise ValidationError("A citation needs a list of supported field paths.")
        source, policy = citation.source, citation.source.policy
        DateValue.parse(source.published_date)
        if not policy.permits("can_publish_excerpt"):
            raise ValidationError("Current source policy does not permit display.")
        original_visible = source.original_inspectable and source.url.startswith("https://") and source.availability == "available"
        excerpt_visible = citation.public_excerpt and bool(citation.excerpt.strip())
        if citation.stance == "supports" and (original_visible or excerpt_visible):
            supported.update(citation.fields)
    if not required.issubset(supported):
        raise ValidationError(f"Qualifying public support required for fields: {', '.join(sorted(required - supported))}")
    if revision.predicate == "promoted":
        duplicate = AssertionRevision.objects.filter(
            Q(subject__merged_into_id=subject_id) | Q(subject_id=subject_id, subject__merged_into__isnull=True),
            Q(object__merged_into_id=object_id) | Q(object_id=object_id, object__merged_into__isnull=True),
            pk=F("assertion__current_revision_id"), predicate="promoted", scope=revision.scope,
            citations__stance="supports", citations__source_id__in=[c.source_id for c in citations if c.stance == "supports"],
        )
        if duplicate.exclude(assertion_id=revision.assertion_id).exists():
            raise ValidationError("A current promotion already covers this actor/source/target/scope.")


@transaction.atomic
def submit_revision(revision_id, actor):
    require_role(actor, "can_prepare")
    revision = AssertionRevision.objects.select_for_update().select_related("subject", "object").get(pk=revision_id)
    if revision.author_id != actor.pk or revision.submitted_at:
        raise PermissionDenied("Only the draft author can submit this revision once.")
    validate_revision(revision)
    with service_write():
        revision.submitted_at = timezone.now()
        revision.editorial_state = "in_review"
        revision.save(update_fields=["submitted_at", "editorial_state"])
    return revision


@transaction.atomic
def approve_revision(revision_id, actor, *, level="independent", checklist=None, reason="", conflict_free=False):
    require_role(actor, "can_senior_review" if level == "senior" else "can_review")
    revision = AssertionRevision.objects.select_for_update().get(pk=revision_id)
    if level not in {"independent", "senior"} or not revision.submitted_at or revision.published_at:
        raise ValidationError("Only a submitted unpublished revision can be reviewed.")
    if actor.pk == revision.author_id:
        raise PermissionDenied("Authors cannot approve their own revision.")
    if not conflict_free or not reason.strip() or not isinstance(checklist, dict) or set(checklist) != CHECKLIST or any(v is not True for v in checklist.values()):
        raise ValidationError("Complete affirmative checklist, reason and conflict declaration required.")
    if revision.reviews.filter(actor=actor).exclude(level=level).exists():
        raise PermissionDenied("The additional senior reviewer must be a different person.")
    validate_revision(revision)
    with service_write():
        return ReviewDecision.objects.create(revision=revision, actor=actor, level=level,
            checklist=checklist, reason=reason, conflict_free=True)


@transaction.atomic
def publish_revision(revision_id, actor, *, reason="Initial publication"):
    require_role(actor, "can_review")
    # Serialize publication and restriction commits before checking their dependent rows.
    clock = PublicationClock.objects.select_for_update().get(pk=1)
    revision = AssertionRevision.objects.select_for_update().select_related("subject", "object", "assertion").get(pk=revision_id)
    assertion = Assertion.objects.select_for_update().get(pk=revision.assertion_id)
    if revision.published_at:
        return revision.publication  # Retry after commit is idempotent.
    if not revision.submitted_at or assertion.restricted:
        raise ValidationError("Submitted unrestricted revision required.")
    if actor.pk == revision.author_id:
        raise PermissionDenied("Author cannot publish their own revision.")
    validate_revision(revision)
    reviews = revision.reviews.filter(conflict_free=True, actor__is_active=True).filter(
        Q(level="independent", actor__editorial__can_review=True)
        | Q(level="senior", actor__editorial__can_senior_review=True)
    ).exclude(actor_id=revision.author_id)
    if not reviews.filter(level="independent").exists():
        raise ValidationError("Independent approval required.")
    if revision.predicate in SENIOR_PREDICATES and not reviews.filter(level="senior").exists():
        raise ValidationError("Additional senior approval required.")
    latest_number = assertion.revisions.filter(published_at__isnull=False).aggregate(n=Max("number"))["n"]
    if latest_number is not None and revision.number <= latest_number:
        raise ValidationError("An older revision cannot replace a newer publication.")
    with service_write():
        revision.published_at = timezone.now()
        revision.editorial_state = "approved"
        revision.save(update_fields=["published_at", "editorial_state"])
        clock.version += 1
        clock.save(update_fields=["version"])
        publication = DatasetPublication.objects.create(version=clock.version, revision=revision, public_reason=reason)
        assertion.current_revision = revision
        assertion.save(update_fields=["current_revision"])
        OutboxEvent.objects.create(event_key=f"publish:{revision.pk}", event_type="publication", payload={"revision_id": str(revision.pk), "dataset_version": clock.version})
        AuditEvent.objects.create(actor=actor, action="publish", target=str(assertion.pk), metadata={"revision_id": str(revision.pk), "version": clock.version})
    return publication


@transaction.atomic
def restrict_assertion(assertion_id, actor, *, public_reason):
    require_role(actor, "can_restrict")
    clock = PublicationClock.objects.select_for_update().get(pk=1)
    assertion = Assertion.objects.select_for_update().get(pk=assertion_id)
    if not public_reason.strip() or len(public_reason) > 300:
        raise ValidationError("A concise public-safe restriction reason is required.")
    with service_write():
        assertion.restricted = True
        assertion.restriction_reason = public_reason
        assertion.save(update_fields=["restricted", "restriction_reason"])
        clock.restriction_epoch += 1
        clock.save(update_fields=["restriction_epoch"])
        OutboxEvent.objects.get_or_create(event_key=f"restrict:{assertion.pk}:{clock.restriction_epoch}",
            defaults={"event_type": "restriction", "payload": {"assertion_id": str(assertion.pk), "epoch": clock.restriction_epoch}})
        AuditEvent.objects.create(actor=actor, action="restrict", target=str(assertion.pk), metadata={"epoch": clock.restriction_epoch})
    return assertion


def public_revisions(version=None):
    """Latest published revision at version, always with current visibility overlay."""
    version = version if version is not None else PublicationClock.objects.get(pk=1).version
    latest = DatasetPublication.objects.filter(revision__assertion_id=OuterRef("assertion_id"), version__lte=version).order_by("-version").values("revision_id")[:1]
    valid_policy = Q(source__policy__active=True, source__policy__can_publish_excerpt=True, source__policy__review_due__gt=timezone.now())
    for field in ("owner_ref", "terms_ref", "legal_basis_ref", "scope", "refresh_rule", "deletion_rule"):
        valid_policy &= Q(**{f"source__policy__{field}__regex": r"\S"})
    denied = Citation.objects.filter(revision_id=OuterRef("pk")).filter(~valid_policy)
    inspectable = Citation.objects.filter(revision_id=OuterRef("pk"), stance="supports", locator__regex=r"\S").filter(
        Q(public_excerpt=True, excerpt__regex=r"\S")
        | Q(source__original_inspectable=True, source__availability="available", source__url__startswith="https://"))
    visible = visible_entities()
    revisions = AssertionRevision.objects.annotate(
        resolved_subject_id=resolved_id_at(version, "subject_id"),
        resolved_object_id=resolved_id_at(version, "object_id"),
    ).alias(denied_source=Exists(denied), inspectable_support=Exists(inspectable)).filter(
        denied_source=False, inspectable_support=True, pk=Subquery(latest), editorial_state="approved", assertion__restricted=False,
        subject_id__in=visible, object_id__in=visible, resolved_subject_id__in=visible, resolved_object_id__in=visible,
        is_synthetic=True).select_related("assertion", "subject", "object", "publication").prefetch_related(
            "subject__aliases", "object__aliases", "citations__source__policy")
    for number, (field, required) in enumerate(required_field_conditions().items()):
        supported = inspectable.filter(CitationContainsField(field))
        alias = f"field_support_{number}"
        revisions = revisions.alias(**{alias: Exists(supported)})
        if field in BASE_FIELDS:
            revisions = revisions.filter(**{alias: True})
        else:
            revisions = revisions.filter(~required | Q(**{alias: True}))
    return revisions


def project_public_revisions(revisions):
    """Attach resolved display entities without changing recorded endpoints."""
    records = list(revisions)
    targets = {resolved for r in records for resolved, original in (
        (r.resolved_subject_id, r.subject_id), (r.resolved_object_id, r.object_id),
    ) if resolved != original}
    entities = visible_entities().prefetch_related("aliases").in_bulk(targets)
    projected = []
    for revision in records:
        subject = revision.subject if revision.resolved_subject_id == revision.subject_id else entities.get(revision.resolved_subject_id)
        target = revision.object if revision.resolved_object_id == revision.object_id else entities.get(revision.resolved_object_id)
        if subject is None or target is None:
            continue
        revision.public_subject, revision.public_object = subject, target
        projected.append(revision)
    return projected


def public_record(assertion_id, version=None):
    records = project_public_revisions(public_revisions(version).filter(assertion_id=assertion_id)[:1])
    return next(iter(records), None)
