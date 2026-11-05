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
PROMOTION_SIGNALS = {"recommendation", "sales_invitation", "discount_code", "affiliate_call_to_action", "explicit_advertising"}


def validate_meaning(predicate: str, subject_kind: str, object_kind: str, subject_roles: list[str],
                     object_roles: list[str], details: dict[str, Any]) -> None:
    if not isinstance(details, dict):
        raise ValueError("Relationship details must be an object")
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
    if predicate in {"operated_by", "product_of_brand", "public_ad_contract"} and basis != "primary_documentation":
        raise ValueError("This relationship requires primary documentation")
    if predicate == "commercial_engagement":
        if basis == "direct_observation":
            raise ValueError("A commercial engagement requires disclosure or documentation")
        if compensation in {"cash", "mixed"} and stage == "not_established":
            raise ValueError("Cash consideration requires a documented financial stage")
    if predicate in {"promoted", "commercial_engagement"} and basis == "explicit_disclosure":
        disclosure = details.get("disclosure")
        if not isinstance(disclosure, str) or not disclosure.strip():
            raise ValueError("Record the observed wording of the disclosure")
    if predicate == "public_ad_contract":
        contract_id = details.get("contract_id")
        if not isinstance(contract_id, str) or not 1 <= len(contract_id.strip()) <= 200:
            raise ValueError("A public advertising contract requires a document or lot identifier")
        if details.get("procurement_stage") not in {"awarded", "executed", "amended", "cancelled", "payment_recorded"}:
            raise ValueError("Record the documented procurement stage")
    if stage != "not_established":
        if predicate != "commercial_engagement" or basis != "primary_documentation" or compensation not in {"cash", "mixed"}:
            raise ValueError("Financial documentation belongs to a separately supported engagement")
        documentation = details.get("financial_documentation")
        if not isinstance(documentation, str) or not documentation.strip():
            raise ValueError("Financial stage needs explicit scoped documentation")
    if predicate not in {"promoted", "commercial_engagement"} and (stage != "not_established" or compensation != "unknown"):
        raise ValueError("Compensation is not applicable to this predicate")
    if predicate == "promoted":
        signals = details.get("promotion_signals")
        if not isinstance(signals, list) or not any(isinstance(signal, str) and signal in PROMOTION_SIGNALS for signal in signals):
            raise ValueError("Affirmative promotion signals required; a logo/tag alone is insufficient")
        if compensation in {"cash", "mixed"}:
            raise ValueError("Cash compensation belongs to a separately supported engagement")
        if compensation != "unknown" and basis != "explicit_disclosure":
            raise ValueError("Promotion compensation needs an explicit disclosure")
    if predicate == "owns_equity_in":
        if details.get("ownership_basis") not in {"registered", "beneficial"} or basis != "primary_documentation":
            raise ValueError("Documented ownership basis required")
        share = details.get("share")
        share_class = details.get("share_class")
        if share_class is not None and (not isinstance(share_class, str) or not 1 <= len(share_class.strip()) <= 160):
            raise ValueError("Share class must be documented text or null")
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
