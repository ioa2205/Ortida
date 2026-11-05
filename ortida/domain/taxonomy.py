from decimal import Decimal, InvalidOperation
from typing import Any

PREDICATES: dict[str, tuple[set[str], set[str]]] = {
    "promoted": ({"person", "organization"}, {"product", "brand"}),
    "commercial_engagement": ({"brand", "organization"}, {"person", "organization"}),
    "product_of_brand": ({"product"}, {"brand"}),
    "operated_by": ({"brand"}, {"organization"}),
    "represents": ({"organization"}, {"person", "brand", "organization"}),
    "provides_campaign_services": ({"organization"}, {"brand", "organization"}),
    "owns_equity_in": ({"person", "organization"}, {"organization"}),
    "sponsors_media": ({"brand", "organization"}, {"organization"}),
    "public_ad_contract": ({"organization"}, {"organization"}),
}
SENIOR_PREDICATES = {"commercial_engagement", "owns_equity_in", "public_ad_contract"}


def validate_meaning(predicate: str, subject_kind: str, object_kind: str, subject_roles: list[str],
                     object_roles: list[str], details: dict[str, Any]) -> None:
    endpoints = PREDICATES.get(predicate)
    if not endpoints or subject_kind not in endpoints[0] or object_kind not in endpoints[1]:
        raise ValueError("Predicate is incompatible with endpoint kinds")
    if predicate in {"represents", "provides_campaign_services"} and "agency" not in subject_roles:
        raise ValueError("Subject must have an agency role")
    if predicate == "sponsors_media" and "media" not in object_roles:
        raise ValueError("Target must have a media role")
    if predicate == "public_ad_contract" and "public_body" not in subject_roles:
        raise ValueError("Buyer must have a public-body role")
    stage = details.get("financial_stage", "not_established")
    compensation = details.get("compensation_kind", "unknown")
    basis = details.get("evidence_basis", "direct_observation")
    if stage not in {"not_established", "fee_agreed", "payment_recorded"} or compensation not in {"unknown", "unspecified_commercial", "non_cash", "cash", "mixed"}:
        raise ValueError("Unknown financial state")
    if basis not in {"direct_observation", "explicit_disclosure", "primary_documentation"}:
        raise ValueError("Invalid evidence basis")
    if stage != "not_established":
        if predicate != "commercial_engagement" or basis != "primary_documentation" or compensation not in {"cash", "mixed"}:
            raise ValueError("Financial documentation belongs to a separately supported engagement")
        if not details.get("financial_documentation"):
            raise ValueError("Financial stage needs explicit scoped documentation")
    if predicate not in {"promoted", "commercial_engagement"} and (stage != "not_established" or compensation != "unknown"):
        raise ValueError("Compensation is not applicable to this predicate")
    if predicate == "promoted" and not details.get("promotion_signals"):
        raise ValueError("Affirmative promotion signals required; a logo/tag alone is insufficient")
    if predicate == "owns_equity_in":
        if details.get("ownership_basis") not in {"registered", "beneficial"} or basis != "primary_documentation":
            raise ValueError("Documented ownership basis required")
        share = details.get("share")
        if share is not None:
            if not isinstance(share, str):
                raise ValueError("Share must be decimal text or null")
            try:
                value = Decimal(share)
            except InvalidOperation as exc:
                raise ValueError("Invalid share") from exc
            if not value.is_finite() or not 0 <= value <= 100:
                raise ValueError("Share must be within 0–100")
    money = details.get("money")
    if money is not None:
        if stage == "not_established" or not isinstance(money, dict) or not isinstance(money.get("amount"), str):
            raise ValueError("Money requires documented financial stage and decimal text")
        try:
            amount = Decimal(money["amount"])
        except InvalidOperation as exc:
            raise ValueError("Invalid money amount") from exc
        if not amount.is_finite() or amount < 0 or len(money["amount"]) > 30:
            raise ValueError("Invalid monetary amount")
        currency = money.get("currency")
        if not isinstance(currency, str) or len(currency) != 3 or not currency.isascii() or not currency.isupper() or not currency.isalpha():
            raise ValueError("ISO currency code required")
        if money.get("vat") not in {"included", "excluded", "unknown", "not_applicable"} or money.get("value_type") not in {"fee_agreement", "payment"}:
            raise ValueError("Explicit value/VAT semantics required")
        if money["value_type"] != ("payment" if stage == "payment_recorded" else "fee_agreement"):
            raise ValueError("Money value type must match its financial stage")
