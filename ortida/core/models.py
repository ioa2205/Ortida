import uuid
from contextlib import contextmanager
from contextvars import ContextVar

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, URLValidator
from django.db import models, transaction
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from ortida.domain.taxonomy import PREDICATES
from ortida.domain.temporal import TemporalValue

from .evidence_checks import MAX_EVIDENCE_BYTES

_service_write = ContextVar("ortida_service_write", default=False)


@contextmanager
def service_write():
    """Trusted domain services only. Not exposed through forms, admin or APIs."""
    token = _service_write.set(True)
    try:
        yield
    finally:
        _service_write.reset(token)


class SyntheticModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    is_synthetic = models.BooleanField(default=True, editable=False)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if settings.ORTIDA_MODE == "synthetic" and not self.is_synthetic:
            raise ValidationError("Real records are not accepted in the synthetic environment.")
        super().save(*args, **kwargs)


class EntityQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if {"merged_into", "merged_into_id"}.intersection(kwargs) and not _service_write.get():
            raise ValidationError("Identity mappings require a reviewed transition.")
        return super().update(**kwargs)

    def bulk_create(self, objs, *args, **kwargs):
        objs = list(objs)
        fields = kwargs.get("update_fields") or ()
        if not _service_write.get() and (
            {"merged_into", "merged_into_id"}.intersection(fields) or any(entity.merged_into_id for entity in objs)
        ):
            raise ValidationError("Identity mappings require a reviewed transition.")
        return super().bulk_create(objs, *args, **kwargs)


class Entity(SyntheticModel):
    class Kind(models.TextChoices):
        PERSON = "person", "Person"
        BRAND = "brand", "Brand"
        PRODUCT = "product", "Product"
        ORGANIZATION = "organization", "Organization"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    names = models.JSONField(default=dict)
    original_name = models.CharField(max_length=240)
    roles = models.JSONField(default=list)
    description = models.TextField(blank=True, max_length=2000)
    is_public = models.BooleanField(default=False)
    restricted = models.BooleanField(default=False)
    merged_into = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT)
    objects = EntityQuerySet.as_manager()

    def save(self, *args, **kwargs):
        old = type(self).objects.filter(pk=self.pk).first() if not self._state.adding else None
        if old and self.kind != old.kind:
            raise ValidationError("Entity kind is immutable; use reviewed migration.")
        if (self.is_public and (old is None or not old.is_public)) and not _service_write.get():
            raise ValidationError("Profile publication requires the domain service.")
        fields = kwargs.get("update_fields")
        if ((fields is None or {"merged_into", "merged_into_id"}.intersection(fields))
                and self.merged_into_id != (old.merged_into_id if old else None) and not _service_write.get()):
            raise ValidationError("Identity mappings require a reviewed transition.")
        super().save(*args, **kwargs)

    def name(self, locale="en"):
        return self.names.get(locale) or self.original_name

    def __str__(self):
        return self.original_name


RISK_LEVEL_CHOICES = [
    ("none", "No risk flag"),
    ("watch", "Watchlist"),
    ("elevated", "Elevated scrutiny"),
    ("high_risk", "High-risk / financial controversy"),
    ("investigated", "Investigated entity"),
]

PUBLIC_STATUSES = ("reviewed", "accepted")


class CreatorPreviewProfile(models.Model):
    """A public account reference for the local directory, separate from published assertions."""

    class Platform(models.TextChoices):
        INSTAGRAM = "instagram", "Instagram"
        TELEGRAM = "telegram", "Telegram"
        YOUTUBE = "youtube", "YouTube"
        TIKTOK = "tiktok", "TikTok"
        WEB = "web", "Web / Publisher"

    class Category(models.TextChoices):
        CREATOR = "creator", "Blogger / Influencer"
        PUBLIC_FIGURE = "public_figure", "Public figure"
        EDUCATOR = "educator", "Educator / Instructor"
        COMPANY_REP = "company_rep", "Founder / Executive"

    slug = models.SlugField(max_length=80, primary_key=True)
    display_name = models.CharField(max_length=120)
    platform = models.CharField(max_length=12, choices=Platform.choices)
    handle = models.CharField(max_length=64, validators=[RegexValidator(r"\A[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}\Z")])
    category = models.CharField(max_length=24, choices=Category.choices, default=Category.CREATOR)
    specialty = models.CharField(max_length=120, blank=True)
    risk_level = models.CharField(max_length=16, choices=RISK_LEVEL_CHOICES, default="none")
    source_title = models.CharField(max_length=150)
    source_url = models.URLField(max_length=500, validators=[URLValidator(schemes=["https"])])
    checked_on = models.DateField()

    class Meta:
        ordering = [Lower("display_name"), "slug"]
        constraints = [models.UniqueConstraint(Lower("handle"), "platform", name="preview_platform_handle")]

    @property
    def account_url(self):
        prefixes = {
            self.Platform.INSTAGRAM: "https://www.instagram.com/",
            self.Platform.TELEGRAM: "https://t.me/",
            self.Platform.YOUTUBE: "https://www.youtube.com/@",
            self.Platform.TIKTOK: "https://www.tiktok.com/@",
            self.Platform.WEB: "https://",
        }
        if self.platform == self.Platform.WEB and self.source_url:
            return self.source_url
        return f"{prefixes[self.platform]}{self.handle}"


class CreatorPreviewTarget(models.Model):
    class Kind(models.TextChoices):
        BRAND = "brand", "Brand"
        COMPANY = "company", "Company"
        ORGANIZATION = "organization", "Organization"
        PUBLIC_FIGURE = "public_figure", "Public figure"
        AGENCY = "agency", "Agency"
        EVENT = "event", "Event"
        MEDIA = "media", "Media"
        IT_COURSE = "it_course", "IT course"
        LEARNING_CENTER = "learning_center", "Learning center"
        EDUCATOR = "educator", "Educator"
        PROMO_NETWORK = "promo_network", "Promo network"
        INVESTIGATED = "investigated", "Investigated / High-risk"

    slug = models.SlugField(max_length=80, primary_key=True)
    display_name = models.CharField(max_length=120)
    kind = models.CharField(max_length=24, choices=Kind.choices)
    parent_target = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="sub_targets",
    )
    risk_level = models.CharField(max_length=16, choices=RISK_LEVEL_CHOICES, default="none")
    risk_category = models.CharField(max_length=40, blank=True)
    risk_summary = models.CharField(max_length=500, blank=True)
    aliases = models.JSONField(default=list, blank=True)
    metadata = models.JSONField(default=dict, blank=True)


class CreatorPreviewConnection(models.Model):
    class Kind(models.TextChoices):
        PROMOTION = "promotion", "Promotion"
        CAMPAIGN = "campaign", "Campaign"
        COLLABORATION = "collaboration", "Collaboration listed"
        CREDIT = "credit", "Episode credit"
        AWARD = "award", "Award listing"
        CONTACT = "contact", "Advertising contact"
        FOUNDING = "founding", "Founder credit"
        TEACHES_AT = "teaches_at", "Teaches at"
        INSTRUCTS_COURSE = "instructs_course", "Course instructor"
        OFFERS_COURSE = "offers_course", "Offers course"
        NETWORK_MEMBER = "network_member", "Promo network member"
        HIGH_RISK_PROMO = "high_risk_promo", "High-risk / investigated promotion"
        AFFILIATED_WITH = "affiliated_with", "Corporate affiliation"

    slug = models.SlugField(max_length=80, primary_key=True)
    creator = models.ForeignKey(CreatorPreviewProfile, on_delete=models.CASCADE, related_name="connections")
    target = models.ForeignKey(CreatorPreviewTarget, on_delete=models.CASCADE, related_name="connections")
    kind = models.CharField(max_length=24, choices=Kind.choices)
    summary = models.CharField(max_length=1200)
    source_title = models.CharField(max_length=150)
    source_url = models.URLField(max_length=500, validators=[URLValidator(schemes=["https"])])
    source_date = models.DateField(null=True, blank=True)
    reviewed_on = models.DateField(null=True, blank=True)
    source_locator = models.CharField(max_length=160, blank=True)
    evidence_basis = models.CharField(max_length=20, blank=True, choices=[
        ("post", "Creator post"), ("publisher", "Publisher listing"),
        ("document", "Primary document"), ("report", "Reported listing"),
    ])
    disclosure = models.CharField(max_length=120, blank=True)
    offer = models.CharField(max_length=240, blank=True)
    is_high_risk = models.BooleanField(default=False)
    risk_flag_reason = models.CharField(max_length=280, blank=True)
    discovered_by_model = models.CharField(max_length=48, blank=True)
    confidence_score = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=12, default="candidate", db_index=True, choices=[
        ("candidate", "Candidate"), ("accepted", "Automatically accepted"),
        ("reviewed", "Reviewed"), ("rejected", "Rejected")])
    provenance = models.CharField(max_length=8, default="model", choices=[
        ("human", "Human research"), ("seed", "Seed data"), ("rules", "Rules"), ("model", "Model")])
    evidence_quote = models.CharField(max_length=1000, blank=True)
    reviewed_by = models.CharField(max_length=120, blank=True)
    source_check = models.CharField(max_length=16, default="unchecked", choices=[
        ("unchecked", "Not checked"), ("quote_found", "Quote found in source"),
        ("target_named", "Target named in source"), ("not_found", "Not found in source"),
        ("unsupported", "Source cannot be fetched")])
    source_checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = [models.F("source_date").desc(nulls_last=True), "slug"]
        constraints = [models.UniqueConstraint(
            fields=["creator", "target", "kind", "source_url"], name="preview_connection_source_key",
        )]


class TargetConnection(models.Model):
    """Sourced relationship between two non-creator targets (e.g. educator -> course -> learning center)."""

    slug = models.SlugField(max_length=100, primary_key=True)
    source_target = models.ForeignKey(
        CreatorPreviewTarget, on_delete=models.CASCADE, related_name="outgoing_connections",
    )
    target = models.ForeignKey(
        CreatorPreviewTarget, on_delete=models.CASCADE, related_name="incoming_connections",
    )
    kind = models.CharField(max_length=24, choices=CreatorPreviewConnection.Kind.choices)
    summary = models.CharField(max_length=1200)
    source_title = models.CharField(max_length=150)
    source_url = models.URLField(max_length=500, validators=[URLValidator(schemes=["https"])])
    source_date = models.DateField(null=True, blank=True)
    reviewed_on = models.DateField(null=True, blank=True)
    source_locator = models.CharField(max_length=160, blank=True)
    evidence_basis = models.CharField(max_length=20, blank=True, choices=[
        ("post", "Creator post"), ("publisher", "Publisher listing"),
        ("document", "Primary document"), ("report", "Reported listing"),
    ])
    is_high_risk = models.BooleanField(default=False)
    risk_flag_reason = models.CharField(max_length=280, blank=True)
    discovered_by_model = models.CharField(max_length=48, blank=True)
    confidence_score = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=12, default="candidate", db_index=True, choices=[
        ("candidate", "Candidate"), ("accepted", "Automatically accepted"),
        ("reviewed", "Reviewed"), ("rejected", "Rejected")])
    provenance = models.CharField(max_length=8, default="model", choices=[
        ("human", "Human research"), ("seed", "Seed data"), ("rules", "Rules"), ("model", "Model")])
    evidence_quote = models.CharField(max_length=1000, blank=True)
    reviewed_by = models.CharField(max_length=120, blank=True)
    source_check = models.CharField(max_length=16, default="unchecked", choices=[
        ("unchecked", "Not checked"), ("quote_found", "Quote found in source"),
        ("target_named", "Target named in source"), ("not_found", "Not found in source"),
        ("unsupported", "Source cannot be fetched")])
    source_checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = [models.F("source_date").desc(nulls_last=True), "slug"]
        constraints = [models.UniqueConstraint(
            fields=["source_target", "target", "kind", "source_url"], name="preview_target_connection_key",
        )]


class CreatorPreviewMonitor(models.Model):
    """An explicitly configured URL, with bounded checks and a persistent review baseline."""

    url = models.URLField(max_length=500, unique=True, validators=[URLValidator(schemes=["https"])])
    creator = models.ForeignKey(CreatorPreviewProfile, null=True, blank=True,
                                on_delete=models.CASCADE, related_name="monitors")
    platform = models.CharField(max_length=16, default="telegram")
    is_feed = models.BooleanField(default=False)
    enabled = models.BooleanField(default=True)
    interval_hours = models.PositiveSmallIntegerField(default=72)
    checked_at = models.DateTimeField(null=True, blank=True)
    succeeded_at = models.DateTimeField(null=True, blank=True)
    next_check_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=24, default="unchecked")
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    baseline_hash = models.CharField(max_length=64, blank=True)
    latest_hash = models.CharField(max_length=64, blank=True)
    failures = models.PositiveSmallIntegerField(default=0)
    lease_token = models.UUIDField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["next_check_at", "pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(interval_hours__gte=24, interval_hours__lte=168),
                                   name="preview_monitor_interval"),
            models.CheckConstraint(condition=models.Q(is_feed=False) | models.Q(creator__isnull=False),
                                   name="preview_feed_has_creator"),
        ]


class CreatorPreviewCandidate(models.Model):
    """A commercial post awaiting attribution review. It never creates a graph edge."""

    monitor = models.ForeignKey(CreatorPreviewMonitor, on_delete=models.CASCADE, related_name="candidates")
    url = models.URLField(max_length=500, unique=True)
    source_date = models.DateField()
    matched_terms = models.JSONField(default=list)
    fingerprint = models.CharField(max_length=64)
    first_seen_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)


class CreatorPreviewCheck(models.Model):
    monitor = models.ForeignKey(CreatorPreviewMonitor, on_delete=models.CASCADE, related_name="checks")
    checked_at = models.DateTimeField()
    status = models.CharField(max_length=24)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    fingerprint = models.CharField(max_length=64, blank=True)
    candidates_added = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-checked_at", "-pk"]


class CreatorPreviewInference(models.Model):
    """A single reserved model request for a versioned, byte-identical input."""

    key = models.CharField(max_length=64, primary_key=True)
    model = models.CharField(max_length=64)
    status = models.CharField(max_length=20, default="attempted")
    cues = models.JSONField(default=list)
    attempted_at = models.DateTimeField(default=timezone.now)


class CreatorPreviewLead(models.Model):
    """Private preview research, separate from sourced map observations."""

    class MediaReview(models.TextChoices):
        UNKNOWN = "unknown", _("Media review not recorded")
        PENDING = "pending", _("Media not reviewed")
        PARTIAL = "partial", _("Media partly reviewed")
        COMPLETE = "complete", _("Media review recorded")
        NOT_APPLICABLE = "none", _("Text source")

    creator = models.ForeignKey(CreatorPreviewProfile, on_delete=models.CASCADE, related_name="leads")
    source_url = models.URLField(max_length=500)
    source_date = models.DateField(null=True, blank=True)
    input_hash = models.CharField(max_length=64)
    channels = models.JSONField(default=list)
    cues = models.JSONField(default=list)
    priority = models.CharField(max_length=20)
    inference = models.ForeignKey(CreatorPreviewInference, on_delete=models.SET_NULL, null=True, blank=True)
    media_review = models.CharField(max_length=12, choices=MediaReview.choices, default=MediaReview.UNKNOWN)
    media_review_note = models.CharField(max_length=280, blank=True)
    checked_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-checked_at", "-pk"]
        constraints = [models.UniqueConstraint(fields=["creator", "source_url"], name="preview_lead_source")]


class CreatorPreviewSourceReview(models.Model):
    """A dated, scoped content review, distinct from account attribution and availability."""

    class Surface(models.TextChoices):
        INSTAGRAM = "instagram", _("Instagram profile")
        INSTAGRAM_ADS = "instagram_ads", _("Creator’s advertising account")
        BRANDED_CONTENT = "branded_content", _("Meta branded content search")
        TELEGRAM = "telegram", _("Telegram channel")
        YOUTUBE = "youtube", _("YouTube channel")
        PUBLISHER = "publisher", _("Campaign and publisher sources")
        SUBMITTED = "submitted", _("Supplied public post references")

    class Status(models.TextChoices):
        CHECKED = "checked", _("Window checked")
        PARTIAL = "partial", _("Partially checked")
        BLOCKED = "blocked", _("Access limited")

    creator = models.ForeignKey(CreatorPreviewProfile, on_delete=models.CASCADE, related_name="source_reviews")
    surface = models.CharField(max_length=20, choices=Surface.choices)
    source_url = models.URLField(max_length=500, validators=[URLValidator(schemes=["https"])])
    from_on = models.DateField()
    through_on = models.DateField()
    checked_on = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices)
    items_checked = models.PositiveIntegerField(null=True, blank=True)
    note = models.CharField(max_length=280, blank=True)

    class Meta:
        ordering = ["-checked_on", "-through_on", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["creator", "surface", "source_url", "from_on", "through_on"],
                                    name="preview_source_review_key"),
            models.CheckConstraint(condition=models.Q(from_on__lte=models.F("through_on"),
                                                      through_on__lte=models.F("checked_on")),
                                   name="preview_review_date_order"),
            models.CheckConstraint(condition=(models.Q(status="blocked", items_checked__isnull=True)
                                              | models.Q(status__in=["checked", "partial"], items_checked__isnull=False)),
                                   name="preview_review_result_count"),
        ]


class Alias(SyntheticModel):
    entity = models.ForeignKey(Entity, related_name="aliases", on_delete=models.PROTECT)
    value = models.CharField(max_length=240)
    search_key = models.CharField(max_length=240, db_index=True)
    language = models.CharField(max_length=20)
    provenance = models.CharField(max_length=300)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["entity", "value", "language"], name="alias_entity_value_language"),
            models.CheckConstraint(
                condition=models.Q(valid_from__isnull=True) | models.Q(valid_to__isnull=True)
                | models.Q(valid_to__gte=models.F("valid_from")),
                name="alias_validity_ordered",
            ),
        ]


class RegistryIdentifier(SyntheticModel):
    """A sourced organization identifier, kept separate from public profile IDs."""

    entity = models.ForeignKey(Entity, related_name="registry_identifiers", on_delete=models.PROTECT)
    scheme = models.SlugField(max_length=60)
    jurisdiction = models.CharField(max_length=40)
    value = models.CharField(max_length=200)
    provenance = models.CharField(max_length=300)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["scheme", "jurisdiction", "value", "entity"], name="registry_id_entity_key",
        )]

    @staticmethod
    def lookup_key(scheme, jurisdiction, value):
        return scheme.strip().lower(), jurisdiction.strip().upper(), value.strip()

    def clean(self):
        if self.entity_id and not Entity.objects.filter(pk=self.entity_id, kind=Entity.Kind.ORGANIZATION).exists():
            raise ValidationError({"entity": "Registry identifiers require an organization."})

    def save(self, *args, **kwargs):
        self.scheme, self.jurisdiction, self.value = self.lookup_key(self.scheme, self.jurisdiction, self.value)
        self.provenance = self.provenance.strip()
        self.full_clean()
        super().save(*args, **kwargs)


class SocialAccount(SyntheticModel):
    platform = models.CharField(max_length=40)
    platform_id = models.CharField(max_length=200)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["platform", "platform_id"], name="account_platform_external_id")]


class AccountAttribution(SyntheticModel):
    account = models.ForeignKey(SocialAccount, related_name="attributions", on_delete=models.PROTECT)
    entity = models.ForeignKey(Entity, related_name="account_attributions", on_delete=models.PROTECT)
    handle = models.CharField(max_length=200)
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)
    provenance = models.CharField(max_length=300)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(valid_to__isnull=True) | models.Q(valid_to__gte=models.F("valid_from")), name="attribution_dates_ordered")]


class SourcePolicy(SyntheticModel):
    name = models.CharField(max_length=200)
    domain = models.CharField(max_length=200)
    source_class = models.CharField(max_length=60)
    owner_ref = models.CharField(max_length=200)
    terms_ref = models.CharField(max_length=300)
    legal_basis_ref = models.CharField(max_length=300)
    scope = models.TextField(max_length=2000)
    active = models.BooleanField(default=False)
    review_due = models.DateTimeField()
    can_fetch = models.BooleanField(default=False)
    can_store_original = models.BooleanField(default=False)
    can_publish_excerpt = models.BooleanField(default=False)
    can_export = models.BooleanField(default=False)
    can_derive_analytics = models.BooleanField(default=False)
    can_process_with_ml = models.BooleanField(default=False)
    refresh_rule = models.CharField(max_length=300)
    deletion_rule = models.CharField(max_length=300)

    def permits(self, action, at=None):
        if action not in {"can_fetch", "can_store_original", "can_publish_excerpt", "can_export", "can_derive_analytics", "can_process_with_ml"}:
            return False
        return (self.active and self.review_due > (at or timezone.now()) and bool(getattr(self, action))
                and all(value.strip() for value in (self.owner_ref, self.terms_ref, self.legal_basis_ref,
                                                   self.scope, self.refresh_rule, self.deletion_rule)))


class SourceItem(SyntheticModel):
    policy = models.ForeignKey(SourcePolicy, related_name="items", on_delete=models.PROTECT)
    external_id = models.CharField(max_length=200)
    url = models.URLField(blank=True, max_length=1000)
    title = models.CharField(max_length=300)
    publisher = models.CharField(max_length=200)
    original_language = models.CharField(max_length=20)
    published_date = models.JSONField(default=dict)
    captured_at = models.DateTimeField()
    last_checked_at = models.DateTimeField()
    availability = models.CharField(max_length=30, default="not_rechecked")
    original_inspectable = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["policy", "external_id"], name="source_policy_external_id")]


class EvidenceAsset(SyntheticModel):
    class State(models.TextChoices):
        QUARANTINED = "quarantined"
        CLEARED = "cleared"
        REJECTED = "rejected"

    source = models.ForeignKey(SourceItem, on_delete=models.PROTECT, related_name="assets")
    policy = models.ForeignKey(SourcePolicy, on_delete=models.PROTECT, related_name="assets")
    parent = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="derivatives")
    mime_type = models.CharField(max_length=20)
    byte_size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64, db_index=True)
    locator = models.CharField(max_length=300)
    rights_ref = models.CharField(max_length=300)
    redaction_note = models.CharField(max_length=500, blank=True)
    retain_until = models.DateTimeField(db_index=True)
    state = models.CharField(max_length=12, choices=State.choices, default=State.QUARANTINED)
    checked_at = models.DateTimeField(null=True, blank=True)
    rejection_code = models.CharField(max_length=16, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=models.Q(byte_size__gte=1, byte_size__lte=MAX_EVIDENCE_BYTES), name="evidence_asset_size_bounded",
        )]

    @property
    def quarantine_key(self):
        return f"evidence/quarantine/{self.pk.hex}"

    @property
    def cleared_key(self):
        prefix = "derivatives" if self.parent_id else "originals"
        return f"evidence/{prefix}/{self.pk.hex}"


class SealedQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if not _service_write.get():
            raise ValidationError("Use the domain service for immutable editorial objects.")
        return super().update(**kwargs)

    def delete(self):
        if not _service_write.get():
            raise ValidationError("Deletion requires the authorized domain service.")
        return super().delete()

    def bulk_create(self, *args, **kwargs):
        if not _service_write.get():
            raise ValidationError("Bulk writes cannot bypass editorial validation.")
        return super().bulk_create(*args, **kwargs)


class IdentityMerge(SyntheticModel):
    """Private review record and version interval for one reversible mapping."""

    duplicate = models.ForeignKey(Entity, on_delete=models.PROTECT, related_name="merge_proposals")
    survivor = models.ForeignKey(Entity, on_delete=models.PROTECT, related_name="incoming_merges")
    proposed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    proposal_reason = models.CharField(max_length=500)
    evidence_refs = models.JSONField(default=list)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")
    approval_reason = models.CharField(max_length=500, blank=True)
    approved_version = models.PositiveBigIntegerField(null=True, unique=True)
    undone_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")
    undo_reason = models.CharField(max_length=500, blank=True)
    undone_version = models.PositiveBigIntegerField(null=True, unique=True)
    objects = SealedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(duplicate=models.F("survivor")), name="merge_distinct_entities"),
            models.UniqueConstraint(
                fields=["duplicate"],
                condition=models.Q(approved_version__isnull=False, undone_version__isnull=True),
                name="one_active_merge_per_duplicate",
            ),
            models.CheckConstraint(
                condition=models.Q(undone_version__isnull=True)
                | models.Q(approved_version__isnull=False, undone_version__gt=models.F("approved_version")),
                name="merge_versions_ordered",
            ),
        ]

    def save(self, *args, **kwargs):
        if not _service_write.get():
            raise ValidationError("Identity reviews require the domain service.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Identity review history must be preserved.")


class Assertion(SyntheticModel):
    reference = models.CharField(max_length=40, unique=True)
    restricted = models.BooleanField(default=False)
    restriction_reason = models.CharField(max_length=300, blank=True)
    current_revision = models.ForeignKey("AssertionRevision", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    objects = SealedQuerySet.as_manager()

    def save(self, *args, **kwargs):
        old = type(self).objects.filter(pk=self.pk).first() if not self._state.adding else None
        if not _service_write.get() and (self.current_revision_id or self.restricted or (old and old.restricted)):
            raise ValidationError("Published pointers and restrictions require domain transitions.")
        super().save(*args, **kwargs)


class AssertionRevision(SyntheticModel):
    assertion = models.ForeignKey(Assertion, related_name="revisions", on_delete=models.PROTECT)
    number = models.PositiveIntegerField()
    subject = models.ForeignKey(Entity, on_delete=models.PROTECT, related_name="subject_revisions")
    object = models.ForeignKey(Entity, on_delete=models.PROTECT, related_name="object_revisions")
    predicate = models.CharField(max_length=40, choices=[(p, p) for p in PREDICATES])
    scope = models.CharField(max_length=500)
    narrative = models.TextField(max_length=3000, blank=True)
    temporal = models.JSONField()
    details = models.JSONField(default=dict)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="authored_revisions")
    editorial_state = models.CharField(max_length=30, default="draft")
    submitted_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    methodology_version = models.CharField(max_length=20, default="1.0")
    objects = SealedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["assertion", "number"], name="assertion_revision_number")]
        indexes = [models.Index(fields=["subject", "predicate", "object"]), models.Index(fields=["object", "predicate", "subject"])]

    @transaction.atomic
    def save(self, *args, **kwargs):
        if not _service_write.get():
            old = type(self).objects.select_for_update().filter(pk=self.pk).first() if not self._state.adding else None
            if (old and old.submitted_at) or self.published_at or self.submitted_at or self.editorial_state != "draft":
                raise ValidationError("Submitted revisions are immutable; use the domain service.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if not _service_write.get():
            raise ValidationError("Revision deletion requires authorized erasure.")
        return super().delete(*args, **kwargs)

    @property
    def time_value(self):
        return TemporalValue.parse(self.temporal)


class Citation(SyntheticModel):
    revision = models.ForeignKey(AssertionRevision, related_name="citations", on_delete=models.PROTECT)
    source = models.ForeignKey(SourceItem, related_name="citations", on_delete=models.PROTECT)
    stance = models.CharField(max_length=20, choices=[(s, s) for s in ("supports", "contradicts", "context")])
    fields = models.JSONField(default=list)
    locator = models.CharField(max_length=300)
    excerpt = models.TextField(max_length=4000, blank=True)
    public_excerpt = models.BooleanField(default=False)
    objects = SealedQuerySet.as_manager()

    def _has_submitted_revision(self):
        # Use the database, including the old parent, and serialize with submission.
        revisions = AssertionRevision.objects.select_for_update(of=("self",)).filter(
            models.Q(pk=self.revision_id) | models.Q(citations__pk=self.pk),
        ).only("submitted_at").order_by("pk")
        return any(revision.submitted_at for revision in revisions)

    @transaction.atomic
    def save(self, *args, **kwargs):
        if not _service_write.get() and self._has_submitted_revision():
            raise ValidationError("Citations on submitted revisions are immutable.")
        super().save(*args, **kwargs)

    @transaction.atomic
    def delete(self, *args, **kwargs):
        if not _service_write.get() and self._has_submitted_revision():
            raise ValidationError("Submitted citation deletion requires authorized erasure.")
        return super().delete(*args, **kwargs)


class EditorialMembership(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="editorial")
    can_prepare = models.BooleanField(default=False)
    can_review = models.BooleanField(default=False)
    can_senior_review = models.BooleanField(default=False)
    can_restrict = models.BooleanField(default=False)


class ReviewDecision(SyntheticModel):
    revision = models.ForeignKey(AssertionRevision, related_name="reviews", on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    level = models.CharField(max_length=20, choices=[("independent", "Independent"), ("senior", "Senior")])
    checklist = models.JSONField()
    reason = models.CharField(max_length=1000)
    conflict_free = models.BooleanField(default=False)
    objects = SealedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["revision", "actor", "level"], name="review_revision_actor_level")]

    def save(self, *args, **kwargs):
        if not _service_write.get() or not self._state.adding:
            raise ValidationError("Review decisions are append-only through the domain service.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Review decisions are append-only; use authorized erasure procedures.")


class PublicationClock(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    version = models.PositiveBigIntegerField(default=0)
    restriction_epoch = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name="one_publication_clock")]


class DatasetPublication(SyntheticModel):
    version = models.PositiveBigIntegerField(unique=True)
    revision = models.OneToOneField(AssertionRevision, on_delete=models.PROTECT, related_name="publication")
    public_reason = models.CharField(max_length=500)
    objects = SealedQuerySet.as_manager()

    def save(self, *args, **kwargs):
        if not _service_write.get() or not self._state.adding:
            raise ValidationError("Publication records are immutable service outputs.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Publication history cannot be deleted through ordinary model operations.")


class AuditEvent(SyntheticModel):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=60)
    target = models.CharField(max_length=80)
    metadata = models.JSONField(default=dict)


class OutboxEvent(SyntheticModel):
    event_key = models.CharField(max_length=200, unique=True)
    event_type = models.CharField(max_length=60)
    payload = models.JSONField(default=dict)
    dispatched_at = models.DateTimeField(null=True, blank=True)


class CoverageWindow(SyntheticModel):
    entity = models.ForeignKey(Entity, on_delete=models.PROTECT, related_name="coverage_windows")
    start = models.DateField()
    end = models.DateField()
    state = models.CharField(max_length=40, default="not_monitored")
    expected_checks = models.PositiveIntegerField(default=0)
    completed_checks = models.PositiveIntegerField(default=0)
    failed_checks = models.PositiveIntegerField(default=0)
    backlog = models.PositiveIntegerField(default=0)
    note = models.CharField(max_length=500)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(end__gte=models.F("start")), name="coverage_dates_ordered"),
            models.CheckConstraint(condition=models.Q(completed_checks__lte=models.F("expected_checks")), name="coverage_checks_bounded"),
        ]


class CorrectionCase(SyntheticModel):
    assertion = models.ForeignKey(Assertion, on_delete=models.PROTECT, related_name="cases")
    session_hash = models.CharField(max_length=64, db_index=True)
    disputed_field = models.CharField(max_length=100)
    explanation = models.TextField(max_length=2000)
    status = models.CharField(max_length=30, default="submitted")


class SocialPostIngest(models.Model):
    """An ingested post from Telegram, Instagram, YouTube or web sources queued for tiered analysis."""

    class PipelineStatus(models.TextChoices):
        QUEUED = "queued", "Queued"
        TRIAGED = "triaged", "Triaged"
        ROUTED_PRIMARY = "routed_primary", "Analyzed (Flash Lite)"
        ROUTED_FALLBACK = "routed_fallback", "Escalated (Flash 3.8)"
        MAPPED = "mapped", "Mapped to graph"
        FAILED = "failed", "Failed"

    class RoutingTier(models.TextChoices):
        NONE = "none", "Rules only"
        PRIMARY = "primary", "Gemini Flash Lite"
        FALLBACK = "fallback", "Gemini Flash 3.8"
        BOTH = "both", "Flash Lite -> Flash 3.8"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    platform = models.CharField(max_length=16, db_index=True)
    creator = models.ForeignKey(
        CreatorPreviewProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name="ingested_posts",
    )
    author_handle = models.CharField(max_length=80, blank=True)
    source_url = models.URLField(max_length=500, unique=True)
    source_date = models.DateField(null=True, blank=True)
    raw_text = models.TextField(max_length=12000, blank=True)
    media_urls = models.JSONField(default=list, blank=True)
    mentioned_handles = models.JSONField(default=list, blank=True)
    external_links = models.JSONField(default=list, blank=True)
    content_hash = models.CharField(max_length=64, db_index=True)
    pipeline_status = models.CharField(
        max_length=24, choices=PipelineStatus.choices, default=PipelineStatus.QUEUED, db_index=True,
    )
    routing_tier = models.CharField(
        max_length=16, choices=RoutingTier.choices, default=RoutingTier.NONE, db_index=True,
    )
    routing_reason = models.CharField(max_length=64, blank=True)
    confidence_score = models.FloatField(null=True, blank=True)
    extracted_entities = models.JSONField(default=list, blank=True)
    extracted_connections = models.JSONField(default=list, blank=True)
    risk_signals = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class AIUsageLog(models.Model):
    """Per-request token, latency, routing tier and cost observability record."""

    class Tier(models.TextChoices):
        PRIMARY = "primary", "Primary (Flash Lite)"
        FALLBACK = "fallback", "Fallback (Flash 3.8)"

    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        CACHED = "cached", "Cached"
        ESCALATED = "escalated", "Escalated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    inference = models.ForeignKey(
        CreatorPreviewInference, null=True, blank=True, on_delete=models.SET_NULL, related_name="usage_logs",
    )
    ingest_post = models.ForeignKey(
        SocialPostIngest, null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_logs",
    )
    model_name = models.CharField(max_length=64, db_index=True)
    tier = models.CharField(max_length=16, choices=Tier.choices, db_index=True)
    routing_reason = models.CharField(max_length=64, default="routine_scrape")
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)
    thought_tokens = models.PositiveIntegerField(default=0)
    cached_tokens = models.PositiveIntegerField(default=0)
    total_tokens = models.PositiveIntegerField(default=0)
    estimated_cost_usd = models.DecimalField(max_digits=12, decimal_places=6, default=0)
    latency_ms = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUCCESS)
    confidence = models.FloatField(null=True, blank=True)
    entities_found = models.PositiveSmallIntegerField(default=0)
    connections_found = models.PositiveSmallIntegerField(default=0)
    error_message = models.CharField(max_length=280, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class PipelineRunLog(models.Model):
    """Execution telemetry for scheduled, CLI or admin-triggered scraping and mapping runs."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        PARTIAL = "partial", "Partial"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trigger = models.CharField(max_length=24, default="manual_cli")
    platforms = models.JSONField(default=list)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RUNNING)
    posts_ingested = models.PositiveIntegerField(default=0)
    entities_discovered = models.PositiveIntegerField(default=0)
    connections_mapped = models.PositiveIntegerField(default=0)
    high_risk_flagged = models.PositiveIntegerField(default=0)
    primary_calls = models.PositiveIntegerField(default=0)
    fallback_calls = models.PositiveIntegerField(default=0)
    total_cost_usd = models.DecimalField(max_digits=12, decimal_places=6, default=0)
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-started_at"]


class AnalyticsEvent(models.Model):
    """Privacy-preserving public interaction and page-view telemetry."""

    class EventType(models.TextChoices):
        PAGE_VIEW = "page_view", "Page view"
        NODE_CLICK = "node_click", "Map node click"
        CONNECTION_CLICK = "connection_click", "Connection click"
        SOURCE_CLICK = "source_click", "Evidence source click"
        SEARCH_QUERY = "search_query", "Search query"
        FILTER_APPLY = "filter_apply", "Filter applied"

    session_hash = models.CharField(max_length=64, db_index=True)
    event_type = models.CharField(max_length=24, choices=EventType.choices, db_index=True)
    path = models.CharField(max_length=240, db_index=True)
    locale = models.CharField(max_length=8, default="en")
    entity_slug = models.CharField(max_length=120, blank=True, db_index=True)
    connection_slug = models.CharField(max_length=120, blank=True, db_index=True)
    search_term = models.CharField(max_length=120, blank=True, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event_type", "created_at"]),
            models.Index(fields=["connection_slug", "created_at"]),
            models.Index(fields=["entity_slug", "created_at"]),
        ]
