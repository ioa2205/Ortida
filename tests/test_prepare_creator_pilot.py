import pytest

from tools.prepare_creator_pilot import prepare


def listing(*accounts, url="https://example.invalid/public-roster"):
    return {
        "platform": "instagram",
        "url": url,
        "published_on": "2026-01-01",
        "observed_on": "2026-11-05",
        "accounts": list(accounts),
    }


def test_case_variants_and_duplicate_rows_keep_dated_evidence_without_approval():
    first = {"handle": "@FixtureCreator", "category": "food"}
    second = {"handle": "fixturecreator", "category": "lifestyle"}
    queue = prepare({"schema_version": 1, "sources": [
        listing(first, first),
        listing(second, url="https://example.invalid/another-roster"),
    ]})
    assert queue["lead_count"] == 1
    lead = queue["leads"][0]
    assert len(lead["observations"]) == 2
    assert lead["identity_review"] == lead["source_rights_review"] == "pending"
    assert lead["adult_eligibility"] == "unverified"


def test_account_manifest_rejects_claim_and_contact_fields():
    account = {"handle": "fixture_creator", "category": "food", "claim": "paid"}
    with pytest.raises(ValueError, match="invalid account entry"):
        prepare({"schema_version": 1, "sources": [listing(account)]})


@pytest.mark.parametrize("url", ["file:///tmp/roster", "https://user@example.invalid/roster"])
def test_only_public_https_source_references_are_accepted(url):
    account = {"handle": "fixture_creator", "category": "food"}
    with pytest.raises(ValueError, match="public HTTPS"):
        prepare({"schema_version": 1, "sources": [listing(account, url=url)]})
