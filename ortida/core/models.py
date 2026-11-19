"""Core Ortida data models for public creator/brand records, review, and ingestion."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.core.validators import RegexValidator, URLValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from ortida.domain.sectors import SECTOR_CHOICES

RISK_LEVEL_CHOICES = [
    ("none", "No risk flag"),
    ("watch", "Watchlist"),
    ("elevated", "Elevated scrutiny"),
    ("high_risk", "High-risk / financial controversy"),
    ("investigated", "Investigated entity"),
]

PUBLIC_STATUSES = ("reviewed", "accepted")

CONNECTION_STATUS_CHOICES = [
    ("candidate", "Candidate"),
    ("accepted", "Automatically accepted"),
    ("reviewed", "Reviewed"),
    ("rejected", "Rejected"),
]

PROVENANCE_CHOICES = [
    ("human", "Human research"),
    ("seed", "Seed data"),
    ("rules", "Rules"),
    ("model", "Model"),
    ("tip", "Public submission"),
]

SOURCE_CHECK_CHOICES = [
    ("unchecked", "Not checked"),
    ("quote_found", "Quote found in source"),
    ("target_named", "Target named in source"),
    ("not_found", "Not found in source"),
    ("unsupported", "Source cannot be fetched"),
]

EVIDENCE_BASIS_CHOICES = [
    ("post", "Creator post"),
    ("publisher", "Publisher listing"),
    ("document", "Primary document"),
    ("report", "Reported listing"),
]


class EditorialMembership(models.Model):
    """Explicit staff/editorial permissions for reviewing records and moderation."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="editorial")
    can_prepare = models.BooleanField(default=False)
    can_review = models.BooleanField(default=False)
    can_senior_review = models.BooleanField(default=False)
    can_restrict = models.BooleanField(default=False)


class CreatorPreviewProfile(models.Model):
    """A documented creator, educator, or public figure profile."""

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
    def account_url(self) -> str:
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

    def __str__(self) -> str:
        return self.display_name


class CreatorPreviewTarget(models.Model):
    """A brand, company, learning center, course, agency, event, or media target."""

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
    sector = models.CharField(max_length=24, choices=SECTOR_CHOICES, default="other", db_index=True)
    parent_target = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="sub_targets",
    )
    merged_into = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="merged_aliases",
    )
    risk_level = models.CharField(max_length=16, choices=RISK_LEVEL_CHOICES, default="none")
    risk_category = models.CharField(max_length=40, blank=True)
    risk_summary = models.CharField(max_length=500, blank=True)
    aliases = models.JSONField(default=list, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self) -> str:
        return self.display_name


class LocalizedSummaryMixin:
    summary: str
    summary_uz: str
    summary_ru: str
    summary_en: str

    @staticmethod
    def _is_generic_bot_summary(text: str) -> bool:
        low = (text or "").strip().lower()
        return (
            ("published " in low and " content connecting to " in low)
            or ("published " in low and " evidence linking to " in low)
            or (" mentioned @" in low and " on telegram" in low)
        )

    def _synthesized_summary(self, locale: str) -> str:
        """Build a clean, factual localized summary when a pipeline row only has a raw English stub."""
        src = getattr(self, "creator", None) or getattr(self, "source_target", None)
        dst = getattr(self, "target", None)
        src_name = getattr(src, "display_name", "") or ""
        dst_name = getattr(dst, "display_name", "") or ""
        platform = getattr(src, "platform", "") or ""
        plat_map = {
            "telegram": ("Telegram kanalda", "в Telegram-канале", "on Telegram"),
            "instagram": ("Instagram sahifada", "в Instagram", "on Instagram"),
            "youtube": ("YouTube kanalda", "на YouTube", "on YouTube"),
            "tiktok": ("TikTok sahifada", "в TikTok", "on TikTok"),
        }
        p_uz, p_ru, p_en = plat_map.get(platform, ("Ochiq manbada", "в открытом источнике", "in a public post"))
        kind = getattr(self, "kind", "promotion")
        disclosure = bool((getattr(self, "disclosure", "") or "").strip())
        promo = (getattr(self, "promo_code", "") or "").strip()

        if locale == "uz":
            if kind == "founding":
                return f"{src_name} ochiq manbada {dst_name} asoschisi yoki rahbari sifatida ko‘rsatilgan."
            if kind == "collaboration":
                return f"{src_name} va {dst_name} o‘rtasida {p_uz.lower()} hamkorlik posti qayd etilgan."
            if kind == "award":
                return f"{src_name} {dst_name} mukofoti yoki ro‘yxatida qayd etilgan."
            if kind == "credit":
                return f"{src_name} {dst_name} loyihasida ishtirokchi sifatida ko‘rsatilgan."
            if kind == "teaches_at":
                return f"{src_name} ochiq manbada {dst_name} o‘qituvchisi sifatida ko‘rsatilgan."
            if kind == "contact":
                return f"{src_name} reklama aloqasi sifatida {dst_name}ni ko‘rsatgan."
            extra = f" Promokod: {promo}." if promo else (" Reklama belgisi qayd etilgan." if disclosure else "")
            return f"{src_name} {p_uz.lower()} {dst_name} haqida targ‘ibot materialini joylagan.{extra}"

        if locale == "ru":
            if kind == "founding":
                return f"{src_name} указан(а) в открытом источнике как основатель или руководитель {dst_name}."
            if kind == "collaboration":
                return f"Зафиксирована совместная публикация {src_name} и {dst_name} {p_ru}."
            if kind == "award":
                return f"{src_name} упоминается в списке или номинации {dst_name}."
            if kind == "credit":
                return f"{src_name} указан(а) как участник проекта {dst_name}."
            if kind == "teaches_at":
                return f"{src_name} указан(а) в открытом источнике как преподаватель {dst_name}."
            if kind == "contact":
                return f"{src_name} указал(а) {dst_name} в качестве рекламного контакта."
            extra = f" Промокод: {promo}." if promo else (" Есть пометка рекламы." if disclosure else "")
            return f"{src_name} опубликовал(а) рекламный материал о {dst_name} {p_ru}.{extra}"

        if kind == "founding":
            return f"{src_name} is credited in a public source as founder or operator of {dst_name}."
        if kind == "collaboration":
            return f"Joint publication between {src_name} and {dst_name} recorded {p_en}."
        if kind == "teaches_at":
            return f"{src_name} is credited as an instructor at {dst_name}."
        extra = f" Promo code: {promo}." if promo else (" Ad disclosure recorded." if disclosure else "")
        return f"{src_name} published promotional content referencing {dst_name} {p_en}.{extra}"

    def localized_summary(self, locale: str = "uz") -> tuple[str, str]:
        """Return (text, lang_code) preferring the active locale and avoiding raw English scraper stubs."""
        if locale == "uz" and self.summary_uz and not self._is_generic_bot_summary(self.summary_uz):
            return self.summary_uz, "uz-Latn"
        if locale == "ru" and self.summary_ru and not self._is_generic_bot_summary(self.summary_ru):
            return self.summary_ru, "ru"
        if locale == "en" and self.summary_en and not self._is_generic_bot_summary(self.summary_en):
            return self.summary_en, "en"
        fallback = self.summary_en or self.summary
        if self._is_generic_bot_summary(fallback) or not fallback:
            lang_code = "uz-Latn" if locale == "uz" else ("ru" if locale == "ru" else "en")
            return self._synthesized_summary(locale), lang_code
        return fallback, "en"


class CreatorPreviewConnection(LocalizedSummaryMixin, models.Model):
    """A dated, sourced commercial or public relationship between a creator and an organization."""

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
    summary_uz = models.TextField(max_length=1200, blank=True)
    summary_ru = models.TextField(max_length=1200, blank=True)
    summary_en = models.TextField(max_length=1200, blank=True)
    source_title = models.CharField(max_length=150)
    source_url = models.URLField(max_length=500, validators=[URLValidator(schemes=["https"])])
    source_date = models.DateField(null=True, blank=True)
    reviewed_on = models.DateField(null=True, blank=True)
    source_locator = models.CharField(max_length=160, blank=True)
    evidence_basis = models.CharField(max_length=20, blank=True, choices=EVIDENCE_BASIS_CHOICES)
    disclosure = models.CharField(max_length=120, blank=True)
    offer = models.CharField(max_length=240, blank=True)
    promo_code = models.CharField(max_length=64, blank=True, db_index=True)
    is_high_risk = models.BooleanField(default=False)
    risk_flag_reason = models.CharField(max_length=280, blank=True)
    discovered_by_model = models.CharField(max_length=48, blank=True)
    confidence_score = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=12, default="candidate", db_index=True, choices=CONNECTION_STATUS_CHOICES)
    provenance = models.CharField(max_length=8, default="model", choices=PROVENANCE_CHOICES)
    evidence_quote = models.CharField(max_length=1000, blank=True)
    reviewed_by = models.CharField(max_length=120, blank=True)
    source_check = models.CharField(max_length=16, default="unchecked", choices=SOURCE_CHECK_CHOICES)
    source_checked_at = models.DateTimeField(null=True, blank=True)
    source_status_changed_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = [models.F("source_date").desc(nulls_last=True), "slug"]
        constraints = [
            models.UniqueConstraint(
                fields=["creator", "target", "kind", "source_url"],
                name="preview_connection_source_key",
            )
        ]


class TargetConnection(LocalizedSummaryMixin, models.Model):
    """Sourced relationship between two non-creator organizations (e.g. parent -> subsidiary, school -> course)."""

    slug = models.SlugField(max_length=100, primary_key=True)
    source_target = models.ForeignKey(
        CreatorPreviewTarget, on_delete=models.CASCADE, related_name="outgoing_connections",
    )
    target = models.ForeignKey(
        CreatorPreviewTarget, on_delete=models.CASCADE, related_name="incoming_connections",
    )
    kind = models.CharField(max_length=24, choices=CreatorPreviewConnection.Kind.choices)
    summary = models.CharField(max_length=1200)
    summary_uz = models.TextField(max_length=1200, blank=True)
    summary_ru = models.TextField(max_length=1200, blank=True)
    summary_en = models.TextField(max_length=1200, blank=True)
    source_title = models.CharField(max_length=150)
    source_url = models.URLField(max_length=500, validators=[URLValidator(schemes=["https"])])
    source_date = models.DateField(null=True, blank=True)
    reviewed_on = models.DateField(null=True, blank=True)
    source_locator = models.CharField(max_length=160, blank=True)
    evidence_basis = models.CharField(max_length=20, blank=True, choices=EVIDENCE_BASIS_CHOICES)
    promo_code = models.CharField(max_length=64, blank=True, db_index=True)
    is_high_risk = models.BooleanField(default=False)
    risk_flag_reason = models.CharField(max_length=280, blank=True)
    discovered_by_model = models.CharField(max_length=48, blank=True)
    confidence_score = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=12, default="candidate", db_index=True, choices=CONNECTION_STATUS_CHOICES)
    provenance = models.CharField(max_length=8, default="model", choices=PROVENANCE_CHOICES)
    evidence_quote = models.CharField(max_length=1000, blank=True)
    reviewed_by = models.CharField(max_length=120, blank=True)
    source_check = models.CharField(max_length=16, default="unchecked", choices=SOURCE_CHECK_CHOICES)
    source_checked_at = models.DateTimeField(null=True, blank=True)
    source_status_changed_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = [models.F("source_date").desc(nulls_last=True), "slug"]
        constraints = [
            models.UniqueConstraint(
                fields=["source_target", "target", "kind", "source_url"],
                name="preview_target_connection_key",
            )
        ]


class CreatorPreviewMonitor(models.Model):
    """An explicitly configured source URL checked on a bounded schedule."""

    url = models.URLField(max_length=500, unique=True, validators=[URLValidator(schemes=["https"])])
    creator = models.ForeignKey(
        CreatorPreviewProfile, null=True, blank=True, on_delete=models.CASCADE, related_name="monitors",
    )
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
            models.CheckConstraint(
                condition=models.Q(interval_hours__gte=24, interval_hours__lte=168),
                name="preview_monitor_interval",
            ),
            models.CheckConstraint(
                condition=models.Q(is_feed=False) | models.Q(creator__isnull=False),
                name="preview_feed_has_creator",
            ),
        ]


class CreatorPreviewSourceReview(models.Model):
    """A dated, scoped content review recording what was actually checked for an account."""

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
            models.UniqueConstraint(
                fields=["creator", "surface", "source_url", "from_on", "through_on"],
                name="preview_source_review_key",
            ),
            models.CheckConstraint(
                condition=models.Q(from_on__lte=models.F("through_on"), through_on__lte=models.F("checked_on")),
                name="preview_review_date_order",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status="blocked", items_checked__isnull=True)
                    | models.Q(status__in=["checked", "partial"], items_checked__isnull=False)
                ),
                name="preview_review_result_count",
            ),
        ]


class PublicSubmission(models.Model):
    """A public post URL submitted by a reader for staff verification."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        CONVERTED = "converted", "Added to archive"
        DISMISSED = "dismissed", "Dismissed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_url = models.URLField(max_length=500, validators=[URLValidator(schemes=["https"])])
    creator_hint = models.CharField(max_length=120, blank=True)
    brand_hint = models.CharField(max_length=120, blank=True)
    note = models.TextField(max_length=1000, blank=True)
    session_hash = models.CharField(max_length=64, db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class RecordResponse(models.Model):
    """A reader correction report or official creator/brand response attached to a public record."""

    class Kind(models.TextChoices):
        CORRECTION = "correction", "Correction report"
        OFFICIAL_REPLY = "official_reply", "Official response"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        PUBLISHED = "published", "Published"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    creator_connection = models.ForeignKey(
        CreatorPreviewConnection, null=True, blank=True, on_delete=models.CASCADE, related_name="responses",
    )
    target_connection = models.ForeignKey(
        TargetConnection, null=True, blank=True, on_delete=models.CASCADE, related_name="responses",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.CORRECTION)
    author_name = models.CharField(max_length=120, blank=True)
    author_role = models.CharField(max_length=120, blank=True)
    body = models.TextField(max_length=2000)
    evidence_url = models.URLField(max_length=500, blank=True, validators=[URLValidator(schemes=["https"])])
    session_hash = models.CharField(max_length=64, db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class SocialPostIngest(models.Model):
    """An ingested post from Telegram, YouTube, or press sources queued for tiered analysis."""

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
    locale = models.CharField(max_length=8, default="uz")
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
