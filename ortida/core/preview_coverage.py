"""Scoped source checks for the local creator directory."""

import json
import re
from datetime import date
from urllib.parse import urlsplit

from django.db import transaction
from django.utils import timezone

from .models import CreatorPreviewProfile, CreatorPreviewSourceReview
from .preview_triage import canonical_post_url, clean_text

MAX_MANIFEST_BYTES = 500_000
FIELDS = {"creator_id", "surface", "source_url", "from_on", "through_on", "checked_on", "status", "items_checked"}
ACCOUNT_HOSTS = {"instagram": "www.instagram.com", "telegram": "t.me", "youtube": "www.youtube.com"}
ACCOUNT_PATHS = {
    "instagram": r"/[A-Za-z0-9_.]{1,30}/?",
    "telegram": r"/s/[A-Za-z0-9_]{1,64}",
    "youtube": r"/(?:@[A-Za-z0-9_.-]+|channel/[A-Za-z0-9_-]+)/?",
}


def primary_review(profile):
    path = urlsplit(profile.account_url).path.rstrip("/").casefold()
    if profile.platform == "telegram":
        path = "/s" + path
    return next((review for review in profile.source_reviews.all() if review.surface == profile.platform
                 and urlsplit(review.source_url).path.rstrip("/").casefold() == path), None)


def review_url(surface, value, profile):
    url = canonical_post_url(value, allow_account=True)
    parts = urlsplit(url)
    platform = "instagram" if surface == CreatorPreviewSourceReview.Surface.INSTAGRAM_ADS else surface
    if platform in ACCOUNT_HOSTS:
        if parts.hostname != ACCOUNT_HOSTS[platform] or not re.fullmatch(ACCOUNT_PATHS[platform], parts.path):
            raise ValueError("Use a public account URL on the review platform.")
        if platform == profile.platform:
            account = canonical_post_url(profile.account_url, allow_account=True)
            same_account = parts.path.rstrip("/").casefold() == urlsplit(account).path.rstrip("/").casefold()
            if surface == CreatorPreviewSourceReview.Surface.INSTAGRAM_ADS and same_account:
                raise ValueError("An advertising account check needs a distinct account.")
            if surface == profile.platform and (not same_account or parts.query):
                raise ValueError("A primary account check must reference the profile's account URL.")
    if surface == CreatorPreviewSourceReview.Surface.BRANDED_CONTENT and (
        parts.hostname not in {"facebook.com", "www.facebook.com", "business.facebook.com"}
        or parts.path.rstrip("/") != "/ads/library/branded_content"
    ):
        raise ValueError("A labeled partnership check needs a Meta Branded Content Library URL.")
    return url


def calendar_date(value):
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError("Use YYYY-MM-DD dates.")
    result = date.fromisoformat(value)
    if result.isoformat() != value:
        raise ValueError("Use YYYY-MM-DD dates.")
    return result


def load_reviews(path):
    with path.open("rb") as handle:
        raw = handle.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError("Keep the review manifest under 500 KB.")
    manifest = json.loads(raw.decode("utf-8-sig"))
    if (not isinstance(manifest, dict) or manifest.keys() != {"schema_version", "reviews"}
            or type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
            or not isinstance(manifest["reviews"], list) or not 1 <= len(manifest["reviews"]) <= 250):
        raise ValueError("Supply schema_version 1 and 1–250 reviews.")
    profiles = CreatorPreviewProfile.objects.in_bulk()
    today = timezone.localdate()
    records = {}
    for number, item in enumerate(manifest["reviews"], 1):
        try:
            key, defaults = load_review(item, profiles, today)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Review {number}: {exc}") from exc
        if key in records:
            raise ValueError(f"Review {number} duplicates a creator, surface, source and window.")
        records[key] = defaults
    return records


def load_review(item, profiles, today):
    if not isinstance(item, dict) or not FIELDS <= item.keys() <= FIELDS | {"note"}:
        raise ValueError("Supply the review fields from the manifest specification.")
    creator = profiles.get(item["creator_id"])
    surface = item["surface"]
    status = item["status"]
    if creator is None or surface not in CreatorPreviewSourceReview.Surface.values:
        raise ValueError("Choose an existing creator and a supported surface.")
    if status not in CreatorPreviewSourceReview.Status.values:
        raise ValueError("Choose checked, partial or blocked.")
    from_on, through_on, checked_on = (calendar_date(item[key]) for key in ("from_on", "through_on", "checked_on"))
    if not from_on <= through_on <= checked_on <= today:
        raise ValueError("The query dates must precede or equal the actual review date, which cannot be in the future.")
    count = item["items_checked"]
    if status == "blocked":
        if count is not None:
            raise ValueError("Use null for items_checked when access was blocked.")
    elif type(count) is not int or not 0 <= count <= 10_000:
        raise ValueError("Supply the observed item count, including zero when the surface returned an empty result.")
    note = item.get("note", "")
    if not isinstance(note, str) or len(note) > 280:
        raise ValueError("Keep the scope note under 280 characters.")
    note = clean_text(note)
    if (status != "checked" or surface == CreatorPreviewSourceReview.Surface.INSTAGRAM_ADS) and not note:
        raise ValueError("Describe the access gap or the advertising account's link to the creator.")
    url = review_url(surface, item["source_url"], creator)
    return (creator.pk, surface, url, from_on, through_on), {
        "checked_on": checked_on, "status": status, "items_checked": count, "note": note,
    }


@transaction.atomic
def save_reviews(records):
    saved = 0
    for (creator_id, surface, url, from_on, through_on), fields in sorted(records.items()):
        row, created = CreatorPreviewSourceReview.objects.get_or_create(
            creator_id=creator_id, surface=surface, source_url=url, from_on=from_on, through_on=through_on,
            defaults=fields,
        )
        if created:
            saved += 1
        else:
            saved += CreatorPreviewSourceReview.objects.filter(pk=row.pk, checked_on__lte=fields["checked_on"]).update(
                **fields,
            )
    return saved
