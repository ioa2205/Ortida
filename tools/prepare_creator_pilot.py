"""Build a local creator research queue from dated public account references."""

import argparse
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

SOURCE_FIELDS = {"platform", "url", "published_on", "observed_on", "accounts"}
ACCOUNT_FIELDS = {"handle", "category"}
PLATFORMS = {"instagram", "tiktok", "youtube", "telegram"}
HANDLE = re.compile(r"^[\w.-]{1,64}$")


def prepare(document):
    if (
        not isinstance(document, dict)
        or set(document) != {"schema_version", "sources"}
        or type(document["schema_version"]) is not int
        or document["schema_version"] != 1
        or not isinstance(document["sources"], list)
    ):
        raise ValueError("Expected schema_version 1 and an array of public source references.")

    accounts = defaultdict(set)
    for index, source in enumerate(document["sources"], 1):
        if not isinstance(source, dict) or set(source) != SOURCE_FIELDS:
            raise ValueError(f"Source {index} has missing or unexpected fields.")
        platform = source["platform"]
        url = source["url"]
        if not isinstance(platform, str) or platform not in PLATFORMS:
            raise ValueError(f"Source {index} has an unsupported platform.")
        if not isinstance(url, str) or len(url) > 1000 or any(c.isspace() for c in url):
            raise ValueError(f"Source {index} requires a public HTTPS evidence URL.")
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError(f"Source {index} requires a public HTTPS evidence URL.")
        try:
            published, observed = (date.fromisoformat(source[key]) for key in ("published_on", "observed_on"))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Source {index} requires ISO calendar dates.") from exc
        if published > observed or not isinstance(source["accounts"], list) or not source["accounts"]:
            raise ValueError(f"Source {index} requires dated observations and an account list.")
        for account in source["accounts"]:
            if not isinstance(account, dict) or set(account) != ACCOUNT_FIELDS:
                raise ValueError(f"Source {index} has an invalid account entry.")
            handle, category = account["handle"], account["category"]
            if not isinstance(handle, str) or not HANDLE.fullmatch(handle.removeprefix("@")):
                raise ValueError(f"Source {index} has an invalid account handle.")
            if not isinstance(category, str) or not category.strip() or len(category) > 80:
                raise ValueError(f"Source {index} requires a bounded source category.")
            handle = handle.removeprefix("@")
            accounts[platform, handle.casefold()].add((url, published.isoformat(), observed.isoformat(), category.strip(), handle))

    leads = []
    for (platform, handle), observations in sorted(accounts.items()):
        leads.append({
            "platform": platform,
            "lookup_handle": handle,
            "observations": [
                {"url": url, "published_on": published, "observed_on": observed,
                 "category": category, "handle_as_listed": display_handle}
                for url, published, observed, category, display_handle in sorted(observations)
            ],
            "identity_review": "pending",
            "adult_eligibility": "unverified",
            "source_rights_review": "pending",
        })
    return {"schema_version": 1, "purpose": "private_creator_research", "lead_count": len(leads), "leads": leads}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_references", type=Path)
    parser.add_argument("review_queue", type=Path)
    parser.add_argument("--minimum", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.source_references.resolve() == args.review_queue.resolve():
            raise ValueError("Choose a separate output file for the review queue.")
        if args.minimum < 1:
            raise ValueError("The minimum must be at least one lead.")
        if args.source_references.stat().st_size > 1_000_000:
            raise ValueError("Limit source reference manifests to 1 MB.")
        review = prepare(json.loads(args.source_references.read_text(encoding="utf-8-sig")))
        if review["lead_count"] < args.minimum:
            raise ValueError(f"Found {review['lead_count']} distinct account leads, below the minimum of {args.minimum}.")
        args.review_queue.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            dir=args.review_queue.parent, prefix=".creator-review-", delete=False, mode="w", encoding="utf-8",
        ) as temporary:
            temporary_path = Path(temporary.name)
            try:
                json.dump(review, temporary, ensure_ascii=False, indent=2)
                temporary.write("\n")
                temporary.close()
                temporary_path.replace(args.review_queue)
            finally:
                temporary_path.unlink(missing_ok=True)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Creator queue error: {exc}\n")
    print(f"Prepared {review['lead_count']} distinct account leads for local identity, adult eligibility and rights review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
