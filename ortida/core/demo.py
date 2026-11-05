"""Fictional acceptance fixtures only. Never a substitute for real PH0 evidence."""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .identity import search_key
from .models import (
    Alias,
    Assertion,
    AssertionRevision,
    Citation,
    CoverageWindow,
    EditorialMembership,
    Entity,
    PublicationClock,
    SourceItem,
    SourcePolicy,
    service_write,
)
from .services import CHECKLIST, approve_revision, publish_revision, submit_revision


def day(value):
    return {"earliest": value, "latest": value, "precision": "day", "original_text": value}


@transaction.atomic
def seed_demo(*, creator_cohort=False):
    PublicationClock.objects.select_for_update().get(pk=1)
    records = Assertion.objects.filter(reference__startswith="REL-DEMO-")
    before = records.count()
    if not records.filter(reference="REL-DEMO-001").exists():
        _seed_baseline()
    if creator_cohort:
        _seed_creators()
    count = records.count()
    return {"created": count > before, "records": count}


def _demo_profile(kind, en, uz, ru, roles, description):
    with service_write():
        entity = Entity.objects.create(
            kind=kind, original_name=en, names={"en": en, "uz": uz, "ru": ru},
            roles=roles, description=description, is_public=True,
        )
    for language, value in entity.names.items():
        Alias.objects.create(entity=entity, value=value, search_key=search_key(value), language=language,
                             provenance="SYNTHETIC fixture name; no real account attribution")
    CoverageWindow.objects.create(entity=entity, start=date(2026, 8, 1), end=date(2026, 10, 29),
                                  state="synthetic_example", note="Illustrative window for fictional records.")
    return entity


def _seed_baseline():
    actors = []
    for role in ("AUTHOR", "REVIEWER", "SENIOR"):
        user, created = get_user_model().objects.get_or_create(username=f"SYNTHETIC_{role}")
        if not created and user.has_usable_password():
            raise ValueError("Refusing to repurpose an existing interactive account for a demo actor.")
        user.set_unusable_password()
        user.save()
        EditorialMembership.objects.update_or_create(user=user, defaults={"can_prepare": role == "AUTHOR", "can_review": role != "AUTHOR", "can_senior_review": role == "SENIOR", "can_restrict": role == "SENIOR"})
        actors.append(user)
    author, reviewer, senior = actors
    specs = [
        ("person", "Demo · Dilnoza", "Demo · Dilnoza", "Демо · Дильноза", [], "A fictional creator used to test evidence interpretation."),
        ("person", "Demo · Behruz", "Demo · Behruz", "Демо · Бехруз", [], "A second fictional creator, with a different illustrative collection window."),
        ("brand", "Demo · Navro‘z", "Demo · Navro‘z", "Демо · Навруз", [], "A fictional brand, distinct from its legal operator."),
        ("brand", "Demo · Sokin", "Demo · Sokin", "Демо · Сокин", [], "A fictional brand for comparing evidence types."),
        ("product", "Demo · Everyday cup", "Demo · Kundalik piyola", "Демо · Чашка на каждый день", [], "A fictional product, linked to its brand by a separate assertion."),
        ("product", "Demo · Field notebook", "Demo · Qayd daftari", "Демо · Блокнот", [], "A fictional product with an uncertain event date example."),
        ("organization", "Demo · Navro‘z Studio", "Demo · Navro‘z Studio", "Демо · Навруз Студия", ["company"], "A fictional legal operator. No actual company is represented."),
        ("organization", "Demo · Yaqin Agency", "Demo · Yaqin Agentligi", "Демо · Агентство Якин", ["agency"], "A fictional agency; no implied client or payment links."),
    ]
    entities = [_demo_profile(*spec) for spec in specs]
    a, b, brand, other_brand, cup, book, company, agency = entities
    policy = SourcePolicy.objects.create(name="Authored synthetic illustrations", domain="example.invalid", source_class="synthetic_document",
        owner_ref="Synthetic fixture author", terms_ref="Original fictional examples authored for Ortida tests",
        legal_basis_ref="SYNTHETIC_FIXTURE_ONLY_NOT_A_PROFESSIONAL_LEGAL_OPINION", scope="Fictional text shown only as clearly labeled demonstration material",
        active=True, review_due=timezone.now() + timedelta(days=365), can_publish_excerpt=True, can_export=True, can_derive_analytics=True,
        refresh_rule="Regenerate with fixture changes; never fetch example.invalid", deletion_rule="Remove disposable synthetic fixtures only")
    month = {"earliest": "2026-09-01", "latest": "2026-09-30", "precision": "month", "original_text": "September 2026"}
    examples = [
        (a, cup, "promoted", {"kind": "event", "event_date": day("2026-09-14")}, {"promotion_signals": ["sales_invitation"], "evidence_basis": "direct_observation"},
         "Illustration: I recommend this cup for everyday use. See the product details.", "An affirmative recommendation supports an observed promotion. Payment is not established."),
        (b, cup, "promoted", {"kind": "event", "event_date": day("2026-09-22")}, {"promotion_signals": ["recommendation"], "evidence_basis": "explicit_disclosure", "compensation_kind": "non_cash", "disclosure": "Gifted product"},
         "Illustration: Gifted product. I enjoyed trying this cup.", "A gifted-product disclosure establishes no cash fee or completed payment."),
        (a, book, "promoted", {"kind": "event", "event_date": month}, {"promotion_signals": ["recommendation"], "evidence_basis": "direct_observation"},
         "Illustration dated only to September: This notebook has become my daily choice.", "The source supports a month, not an exact day. Capture time is a separate clock."),
        (b, other_brand, "promoted", {"kind": "unknown", "explanation": "The fictional source has no supported event date."}, {"promotion_signals": ["sales_invitation"], "evidence_basis": "direct_observation"},
         "Undated illustration: Explore the new Sokin collection.", "No event date is established. The record stays in the undated group."),
        (company, a, "commercial_engagement", {"kind": "interval", "start_date": day("2026-09-01"), "end_date": day("2026-09-30"), "end_state": "known"},
         {"evidence_basis": "primary_documentation", "compensation_kind": "cash", "financial_stage": "fee_agreed", "financial_documentation": "Synthetic fee agreement for one specified deliverable; no payment evidence"},
         "Fictional agreement: Navro‘z Studio and Demo Dilnoza agree to one September deliverable for a cash fee; amount omitted. Payment completion is not recorded.", "Fee agreement documented. Payment completion and amount remain unknown; no other post is upgraded."),
        (cup, brand, "product_of_brand", {"kind": "snapshot", "as_of_date": day("2026-09-01")}, {"evidence_basis": "primary_documentation"},
         "Illustrative catalog: Everyday cup — Navro‘z collection, as of 1 September 2026.", "Product and brand are distinct entities joined by a dated catalog assertion."),
        (book, other_brand, "product_of_brand", {"kind": "snapshot", "as_of_date": day("2026-09-01")}, {"evidence_basis": "primary_documentation"},
         "Illustrative catalog: Field notebook — Sokin collection, as of 1 September 2026.", "The snapshot is not a promise of timeless brand ownership."),
        (brand, company, "operated_by", {"kind": "snapshot", "as_of_date": day("2026-09-01")}, {"evidence_basis": "primary_documentation"},
         "Illustrative business notice: Navro‘z is operated by Navro‘z Studio for this example scope as of 1 September 2026.", "A brand and its operator are separate. This assertion does not establish equity ownership."),
    ]
    for index, example in enumerate(examples, 1):
        _publish_example(index, example, policy, author, reviewer, senior=senior)


def _publish_example(index, example, policy, author, reviewer, *, senior=None):
    subject, target, predicate, temporal, details, excerpt, narrative = example
    assertion = Assertion.objects.create(reference=f"REL-DEMO-{index:03d}")
    source = SourceItem.objects.create(policy=policy, external_id=f"SYNTHETIC-{index:03d}", title=f"Authored illustration {index:02d} — fictional source",
        publisher="Ortida synthetic fixture", original_language="en", published_date=day("2026-10-01"), captured_at=timezone.now(), last_checked_at=timezone.now(), availability="available", original_inspectable=False)
    revision = AssertionRevision.objects.create(assertion=assertion, number=1, subject=subject, object=target, predicate=predicate,
        scope=f"Synthetic illustration {index:02d}", narrative=narrative, temporal=temporal, details=details, author=author)
    fields = ["subject", "object", "predicate", "time", "scope"]
    fields.extend(f"details.{key}" for key in ("financial_stage", "compensation_kind", "financial_documentation", "disclosure") if key in details)
    Citation.objects.create(revision=revision, source=source, stance="supports", fields=fields, locator="Authored illustration, paragraph 1", excerpt=excerpt, public_excerpt=True)
    submit_revision(revision.pk, author)
    approve_revision(revision.pk, reviewer, checklist=dict.fromkeys(CHECKLIST, True), reason="Synthetic automated fixture review; no human approval claimed", conflict_free=True)
    if predicate == "commercial_engagement":
        approve_revision(revision.pk, senior, level="senior", checklist=dict.fromkeys(CHECKLIST, True), reason="Synthetic additional review for fixture coverage only", conflict_free=True)
    publish_revision(revision.pk, reviewer, reason="Synthetic fixture publication; not a real-world assertion")


def _seed_creators():
    baseline = AssertionRevision.objects.filter(assertion__reference__in=("REL-DEMO-001", "REL-DEMO-003"), number=1)
    cup_example, notebook_example = baseline.select_related("object", "author").order_by("assertion__reference")
    policy = cup_example.citations.get(stance="supports").source.policy
    reviewer = get_user_model().objects.get(username="SYNTHETIC_REVIEWER", is_active=True)
    if reviewer.has_usable_password() or cup_example.author.has_usable_password():
        raise ValueError("The synthetic cohort requires non-interactive fixture actors.")
    existing = set(Assertion.objects.filter(reference__startswith="REL-DEMO-1").values_list("reference", flat=True))
    for number in range(3, 21):
        index = 100 + number
        if f"REL-DEMO-{index}" in existing:
            continue
        creator = _demo_profile("person", f"Demo · Creator {number:02d}", f"Demo · Muallif {number:02d}",
                                f"Демо · Автор {number:02d}", [], "Fictional creator for a synthetic cohort rehearsal.")
        target = (cup_example, notebook_example)[number % 2].object
        example = (
            creator, target, "promoted", {"kind": "event", "event_date": day(f"2026-09-{number:02d}")},
            {"promotion_signals": ["recommendation"], "evidence_basis": "direct_observation"},
            f"Fictional example {number:02d}: I recommend this product for everyday use.",
            "The authored recommendation illustrates an observed promotion with unknown compensation.",
        )
        _publish_example(index, example, policy, cup_example.author, reviewer)
