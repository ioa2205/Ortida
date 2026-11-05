"""Reviewed identity mappings. Published revisions keep their original endpoints."""

from collections import defaultdict

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F, Q

from .models import (
    AssertionRevision,
    AuditEvent,
    Entity,
    IdentityMerge,
    OutboxEvent,
    PublicationClock,
    RegistryIdentifier,
    service_write,
)
from .services import require_role


def _reason(reason):
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise ValidationError("Provide a review reason of 1–500 characters.")
    return reason


@transaction.atomic
def propose_merge(duplicate_id, survivor_id, actor, *, reason, evidence_refs):
    require_role(actor, "can_prepare")
    reason = _reason(reason)
    if not isinstance(evidence_refs, (list, tuple)) or not 1 <= len(evidence_refs) <= 10 or any(
        not isinstance(ref, str) or not ref.strip() or len(ref.strip()) > 300 for ref in evidence_refs
    ):
        raise ValidationError("Provide 1–10 provenance references for identity review.")
    PublicationClock.objects.select_for_update().get(pk=1)
    pair = Entity.objects.in_bulk([duplicate_id, survivor_id])
    if len(pair) != 2 or len({entity.kind for entity in pair.values()}) != 1:
        raise ValidationError("Select two distinct entities of the same kind.")
    with service_write():
        proposal, _ = IdentityMerge.objects.get_or_create(
            duplicate_id=duplicate_id, survivor_id=survivor_id, proposed_by=actor,
            proposal_reason=reason, evidence_refs=[ref.strip() for ref in evidence_refs],
            approved_version__isnull=True,
        )
    return proposal


def _validate_merge(duplicate, survivor):
    if not all(e.is_synthetic and e.is_public and not e.restricted for e in (duplicate, survivor)):
        raise ValidationError("Both entities must be visible synthetic profiles.")
    if duplicate.kind != survivor.kind or set(duplicate.roles) != set(survivor.roles):
        raise ValidationError("Entity kinds and roles must agree before merging.")
    if duplicate.merged_into_id or survivor.merged_into_id or Entity.objects.filter(merged_into=duplicate).exists():
        raise ValidationError("Resolve the existing merge before merging these identities.")

    survivor_ids = {survivor.pk, *Entity.objects.filter(merged_into=survivor).values_list("pk", flat=True)}
    group_ids = survivor_ids | {duplicate.pk}
    identifiers = defaultdict(lambda: defaultdict(set))
    for entity_id, scheme, jurisdiction, value in RegistryIdentifier.objects.filter(
        entity_id__in=group_ids,
    ).values_list("entity_id", "scheme", "jurisdiction", "value"):
        group = duplicate.pk if entity_id == duplicate.pk else survivor.pk
        identifiers[group][(scheme, jurisdiction)].add(value)
    left, right = identifiers[duplicate.pk], identifiers[survivor.pk]
    if any(left[key] != right[key] for key in left.keys() & right.keys()):
        raise ValidationError("Conflicting registry identifiers require resolution before merging.")

    cross_links = Q(subject=duplicate, object_id__in=survivor_ids) | Q(object=duplicate, subject_id__in=survivor_ids)
    if AssertionRevision.objects.filter(cross_links, submitted_at__isnull=False).exists():
        raise ValidationError("A submitted relationship would become a self-relationship.")

    # Compare current publications even when a source is temporarily unavailable.
    promotions = AssertionRevision.objects.filter(
        Q(subject_id__in=group_ids) | Q(object_id__in=group_ids),
        pk=F("assertion__current_revision_id"), predicate="promoted", citations__stance="supports",
    ).values_list("subject_id", "subject__merged_into_id", "object_id", "object__merged_into_id",
                  "scope", "citations__source_id")
    affected, existing = set(), set()
    for subject, subject_target, object_id, object_target, scope, source in promotions:
        endpoints = (
            survivor.pk if subject == duplicate.pk else subject_target or subject,
            survivor.pk if object_id == duplicate.pk else object_target or object_id,
        )
        keys = affected if duplicate.pk in (subject, object_id) else existing
        keys.add((*endpoints, scope, source))
    if affected & existing:
        raise ValidationError("Review overlapping promotion records before merging these identities.")


def _lock_pair(proposal):
    entities = Entity.objects.filter(pk__in=[proposal.duplicate_id, proposal.survivor_id]).select_for_update()
    pair = {entity.pk: entity for entity in entities.order_by("pk")}
    return pair[proposal.duplicate_id], pair[proposal.survivor_id]


def _record_transition(proposal, actor, action, version):
    payload = {"decision_id": str(proposal.pk), "duplicate_id": str(proposal.duplicate_id),
               "survivor_id": str(proposal.survivor_id), "dataset_version": version}
    AuditEvent.objects.create(actor=actor, action=action, target=str(proposal.duplicate_id), metadata=payload)
    OutboxEvent.objects.create(event_key=f"{action}:{proposal.pk}", event_type=action, payload=payload)


@transaction.atomic
def approve_merge(proposal_id, actor, *, reason, conflict_free=False):
    require_role(actor, "can_review")
    reason = _reason(reason)
    clock = PublicationClock.objects.select_for_update().get(pk=1)
    proposal = IdentityMerge.objects.select_for_update().get(pk=proposal_id)
    if actor.pk == proposal.proposed_by_id or conflict_free is not True:
        raise PermissionDenied("An independent reviewer must declare freedom from conflict.")
    if proposal.approved_version is not None:
        return proposal
    duplicate, survivor = _lock_pair(proposal)
    _validate_merge(duplicate, survivor)
    with service_write():
        clock.version += 1
        proposal.approved_by = actor
        proposal.approval_reason = reason
        proposal.approved_version = clock.version
        proposal.save(update_fields=["approved_by", "approval_reason", "approved_version"])
        duplicate.merged_into = survivor
        duplicate.save(update_fields=["merged_into"])
        clock.save(update_fields=["version"])
        _record_transition(proposal, actor, "identity_merge", clock.version)
    return proposal


@transaction.atomic
def undo_merge(proposal_id, actor, *, reason, conflict_free=False):
    require_role(actor, "can_review")
    reason = _reason(reason)
    clock = PublicationClock.objects.select_for_update().get(pk=1)
    proposal = IdentityMerge.objects.select_for_update().get(pk=proposal_id)
    if actor.pk == proposal.proposed_by_id or conflict_free is not True:
        raise PermissionDenied("An independent reviewer must declare freedom from conflict.")
    if proposal.undone_version is not None:
        return proposal
    if proposal.approved_version is None:
        raise ValidationError("Only an approved merge can be reversed.")
    duplicate, survivor = _lock_pair(proposal)
    if duplicate.merged_into_id != survivor.pk:
        raise ValidationError("The active mapping must match the approved merge.")
    with service_write():
        clock.version += 1
        proposal.undone_by = actor
        proposal.undo_reason = reason
        proposal.undone_version = clock.version
        proposal.save(update_fields=["undone_by", "undo_reason", "undone_version"])
        duplicate.merged_into = None
        duplicate.save(update_fields=["merged_into"])
        clock.save(update_fields=["version"])
        _record_transition(proposal, actor, "identity_unmerge", clock.version)
    return proposal
