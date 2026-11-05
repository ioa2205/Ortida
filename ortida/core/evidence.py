"""Material field support shared by submission and current public reads."""

from django.db.models import BooleanField, F, Func, Q, Value
from django.db.utils import NotSupportedError

BASE_FIELDS = {"subject", "object", "predicate", "time", "scope"}
DETAIL_DEFAULTS = {
    "disclosure": (None, ""),
    "compensation_kind": (None, "unknown"),
    "financial_stage": (None, "not_established"),
    "financial_documentation": (None, ""),
    "money": (None,),
    "ownership_basis": (None,),
    "share": (None,),
    "share_class": (None, ""),
    "contract_id": (None,),
    "procurement_stage": (None,),
}
PREDICATE_FIELDS = {
    "owns_equity_in": {"details.ownership_basis"},
    "public_ad_contract": {"details.contract_id", "details.procurement_stage"},
}
FINANCIAL_FIELDS = {"details.financial_stage", "details.compensation_kind", "details.financial_documentation"}


def required_fields(predicate, details):
    required = BASE_FIELDS | {f"details.{key}" for key, defaults in DETAIL_DEFAULTS.items()
                              if key in details and details[key] not in defaults}
    required |= PREDICATE_FIELDS.get(predicate, set())
    if details.get("financial_stage") in {"fee_agreed", "payment_recorded"}:
        required |= FINANCIAL_FIELDS
    if predicate in {"promoted", "commercial_engagement"} and details.get("evidence_basis") == "explicit_disclosure":
        required.add("details.disclosure")
    return required


def required_field_conditions():
    conditions = {field: Q() for field in sorted(BASE_FIELDS)}
    for key, defaults in DETAIL_DEFAULTS.items():
        required = Q(details__has_key=key)
        for value in defaults:
            required &= ~Q(**{f"details__{key}": value})
        conditions[f"details.{key}"] = required
    for predicate, fields in PREDICATE_FIELDS.items():
        for field in fields:
            conditions[field] |= Q(predicate=predicate)
    for field in FINANCIAL_FIELDS:
        conditions[field] |= Q(details__has_key="financial_stage", details__financial_stage__in=["fee_agreed", "payment_recorded"])
    conditions["details.disclosure"] |= Q(predicate__in=["promoted", "commercial_engagement"],
                                           details__has_key="evidence_basis", details__evidence_basis="explicit_disclosure")
    return conditions


class CitationContainsField(Func):
    """Check a literal field path inside a JSON list on either supported database."""

    arity = 2
    output_field = BooleanField()

    def __init__(self, field):
        super().__init__(F("fields"), Value(field))

    def as_sql(self, compiler, connection, **extra_context):
        left, left_params = compiler.compile(self.source_expressions[0])
        right, right_params = compiler.compile(self.source_expressions[1])
        if connection.vendor == "postgresql":
            sql = f"(jsonb_typeof({left}) = 'array' AND jsonb_exists({left}, {right}))"
        elif connection.vendor == "sqlite":
            sql = (f"(json_type({left}) = 'array' AND EXISTS (SELECT 1 FROM json_each({left}) evidence_field "
                   f"WHERE evidence_field.type = 'text' AND evidence_field.value = {right}))")
        else:
            raise NotSupportedError("Citation field checks require PostgreSQL or SQLite.")
        return sql, [*left_params, *left_params, *right_params]
