import json
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from ortida.core.models import (
    CreatorPreviewConnection,
    CreatorPreviewProfile,
    CreatorPreviewSourceReview,
    CreatorPreviewTarget,
)


@pytest.fixture
def profile(db, settings):
    settings.CREATOR_PREVIEW = True
    return CreatorPreviewProfile.objects.create(
        slug="example", display_name="Example Studio", platform="instagram", handle="example.studio",
        source_title="Fixture", source_url="https://example.org/creator", checked_on="2025-01-01",
    )


def review_file(tmp_path, *entries):
    path = tmp_path / "reviews.json"
    path.write_text(json.dumps({"schema_version": 1, "reviews": entries}), encoding="utf-8")
    return path


def branded_review(**changes):
    return {"creator_id": "example", "surface": "branded_content", "status": "checked",
            "source_url": "https://www.facebook.com/ads/library/branded_content/?q=example.studio",
            "from_on": "2025-01-01", "through_on": "2025-01-30", "checked_on": "2025-01-31",
            "items_checked": 0, **changes}


def test_search_result_does_not_imply_primary_account_coverage(profile, client, tmp_path):
    path = review_file(tmp_path, branded_review(), branded_review(
        surface="instagram", source_url=profile.account_url, status="blocked", items_checked=None,
        note="The public account required a login.",
    ))
    call_command("review_creator_sources", manifest=path, stdout=StringIO())
    call_command("review_creator_sources", manifest=path, stdout=StringIO())
    assert CreatorPreviewSourceReview.objects.count() == 2
    assert CreatorPreviewSourceReview.objects.get(surface="branded_content").items_checked == 0
    assert CreatorPreviewSourceReview.objects.get(surface="instagram").items_checked is None

    response = client.get("/en/coverage/accounts")
    assert response.status_code == 200
    assert response.context["accounts"][0][1].status == "blocked"
    assert b"Meta branded content search" in response.content and b"Access limited" in response.content
    assert b"2025-01-30" in response.content and b"Items reviewed: 0" in response.content
    assert "public, max-age=60" in response.headers["Cache-Control"]
    assert client.get("/en/creators/example").context["primary_review"].status == "blocked"
    # Public transparency: coverage roster is accessible to remote readers as well.
    assert client.get("/en/coverage/accounts", REMOTE_ADDR="192.0.2.1").status_code == 200

    profile.handle = "new.example"
    profile.save(update_fields=["handle"])
    assert client.get("/en/creators/example").context["primary_review"] is None


@pytest.mark.parametrize("changes", [
    {"status": "blocked"}, {"checked_on": "2025-01-29"}, {"checked_on": "2199-01-01"},
    {"from_on": "2025-W01-3"}, {"items_checked": True}, {"status": "partial"},
    {"source_url": "https://www.facebook.com/ads/library/branded_content/?access_token=fixture"},
    {"surface": "instagram", "source_url": "https://www.instagram.com/another.account/"},
    {"surface": "telegram", "source_url": "https://t.me/s/example/21"},
])
def test_bad_entry_cannot_partially_import_reviews(profile, tmp_path, changes):
    with pytest.raises(CommandError, match="Review 2"):
        call_command("review_creator_sources", manifest=review_file(tmp_path, branded_review(), branded_review(**changes)))
    assert not CreatorPreviewSourceReview.objects.exists()


def test_newer_review_survives_repeat_and_worklist_retains_unreviewed_primary(profile, tmp_path):
    call_command("review_creator_sources", manifest=review_file(tmp_path, branded_review(
        checked_on="2025-02-02", items_checked=2,
    )), stdout=StringIO())
    call_command("review_creator_sources", manifest=review_file(tmp_path, branded_review()), stdout=StringIO())
    assert CreatorPreviewSourceReview.objects.get().items_checked == 2
    output = StringIO()
    call_command("review_creator_sources", due=True, stdout=output)
    account = json.loads(output.getvalue())["accounts"][0]
    assert account["source_reviews"] == 1
    assert account["primary_status"] == "unreviewed" and account["next_due_on"] is None


def test_coverage_worklist_and_page_available_without_legacy_flags(profile, client, settings):
    settings.CREATOR_PREVIEW = False
    output = StringIO()
    call_command("review_creator_sources", stdout=output)
    assert json.loads(output.getvalue())["accounts"][0]["creator_id"] == "example"
    assert client.get("/en/coverage/accounts").status_code == 200


def test_verified_advertising_account_stays_separate_and_reappears_in_worklist(profile, client, tmp_path):
    path = review_file(tmp_path, branded_review(
        surface="instagram_ads", source_url="https://www.instagram.com/example.ads/", items_checked=2,
        status="partial", note="Primary and advertising profiles identify each other.",
    ))
    call_command("review_creator_sources", manifest=path, stdout=StringIO())
    assert client.get("/en/creators/example").context["primary_review"] is None
    output = StringIO()
    call_command("review_creator_sources", stdout=output)
    assert json.loads(output.getvalue())["accounts"][0]["advertising_accounts"] == [
        {"url": "https://www.instagram.com/example.ads/", "next_due_on": timezone.localdate().isoformat()},
    ]


def test_partial_check_keeps_missing_history_in_the_due_worklist(profile, tmp_path):
    today = timezone.localdate().isoformat()
    row = branded_review(surface="instagram", source_url=profile.account_url, status="partial",
                         from_on=today, through_on=today, checked_on=today, items_checked=1,
                         note="Only the profile bio was checked.")
    call_command("review_creator_sources", manifest=review_file(tmp_path, row), stdout=StringIO())
    output = StringIO()
    call_command("review_creator_sources", due=True, stdout=output)
    work = json.loads(output.getvalue())["accounts"]
    assert len(work) == 1 and work[0]["backfill_needed"]
    assert work[0]["next_due_on"] == today


def test_due_dates_follow_the_end_of_covered_history(profile, tmp_path):
    today = timezone.localdate()
    start = (today - timedelta(days=89)).isoformat()
    earlier = (today - timedelta(days=7)).isoformat()
    due = (today - timedelta(days=4)).isoformat()
    fresh = branded_review(surface="instagram", source_url=profile.account_url, from_on=start,
                           through_on=today.isoformat(), checked_on=today.isoformat())
    ad = {**fresh, "surface": "instagram_ads", "source_url": "https://www.instagram.com/example.ads/",
          "through_on": earlier, "note": "The primary profile links to this advertising account."}
    call_command("review_creator_sources", manifest=review_file(tmp_path, fresh, ad), stdout=StringIO())
    output = StringIO()
    call_command("review_creator_sources", due=True, stdout=output)
    account, = json.loads(output.getvalue())["accounts"]
    assert account["advertising_accounts"][0]["next_due_on"] == due
    assert account["next_due_on"] == (today + timedelta(days=3)).isoformat()

    ad["through_on"] = today.isoformat()
    call_command("review_creator_sources", manifest=review_file(tmp_path, ad), stdout=StringIO())
    output = StringIO()
    call_command("review_creator_sources", due=True, stdout=output)
    assert json.loads(output.getvalue())["accounts"] == []

    CreatorPreviewSourceReview.objects.filter(surface="instagram").update(through_on=earlier)
    output = StringIO()
    call_command("review_creator_sources", due=True, stdout=output)
    account, = json.loads(output.getvalue())["accounts"]
    assert account["last_checked_on"] == today.isoformat()
    assert account["next_due_on"] == due


def test_worklist_can_prioritize_creators_with_fewest_promotion_and_campaign_records(profile):
    other = CreatorPreviewProfile.objects.create(
        slug="zulu", display_name="Zulu Studio", platform="youtube", handle="zulu.studio",
        source_title="Fixture", source_url="https://example.org/zulu", checked_on="2025-01-01",
    )
    target = CreatorPreviewTarget.objects.create(slug="fixture", display_name="Fixture", kind="brand")
    for creator, kind in [(profile, "campaign"), (profile, "promotion"), (other, "founding")]:
        CreatorPreviewConnection.objects.create(
            slug=kind, creator=creator, target=target, kind=kind, summary="Fixture",
            source_title="Fixture", source_url=f"https://example.org/{kind}",
        )

    output = StringIO()
    call_command("review_creator_sources", due=True, fewest_commercial_records=True, stdout=output)
    accounts = json.loads(output.getvalue())["accounts"]
    assert [(a["creator_id"], a["promotion_campaign_records"]) for a in accounts] == [("zulu", 0), ("example", 2)]

    output = StringIO()
    call_command("review_creator_sources", stdout=output)
    assert [a["creator_id"] for a in json.loads(output.getvalue())["accounts"]] == ["example", "zulu"]
