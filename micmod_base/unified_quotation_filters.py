"""Phase 6C-1: additive filters for the main quotation list only."""
from django.db.models import Q
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterValidationError,
)

MARKER = "uf_quotation_version"
# Only the four original visible toolbar choices. Historical deep-link modes
# remain q-only; do not promote commented or exceptional modes into the UI.
VISIBLE_MODES = ("active", "sales_user", "is_inquiry", "not_over")
LEGACY_MODES = frozenset(("", "active", "sales_user", "is_inquiry", "not_over",
                          "sales_admin_confirm", "all", "pay", "delivery"))

PAGE = PageSpec(
    "quotation_list",
    (
        FieldSpec("cancellation", "choice", "Cancellation", ("active_record", "cancelled"),
                  predicate=lambda value, user: Q(cancel=value == "cancelled")),
        FieldSpec("sales_confirmation", "choice", "Sales manager approval flag",
                  ("approved", "unapproved"),
                  predicate=lambda value, user: Q(sales_admin_confirm=value == "approved")),
        FieldSpec("sepidar_number_presence", "choice", "Sepidar number",
                  ("has_number", "no_number"),
                  predicate=lambda value, user: Q(sepidar_number__isnull=value == "no_number")),
        FieldSpec("expiration_presence", "choice", "Expiration date",
                  ("has_expiration", "no_expiration"),
                  predicate=lambda value, user: Q(expiration_date__isnull=value == "no_expiration")),
    ),
    permission=lambda user: bool(getattr(user, "is_active", False)),
)


def quotation_page(user):
    PAGE.visible_fields(user)
    mode = FieldSpec("legacy_mode", "choice", "List mode", VISIBLE_MODES)
    return PageSpec(PAGE.key, (mode,) + PAGE.fields, PAGE.permission, checks=PAGE.checks)


def validate_request(user, data):
    PAGE.visible_fields(user)
    if data.getlist(MARKER) != ["1"]:
        raise FilterValidationError({"_": "unsupported_version"})
    modes = data.getlist("q")
    if len(modes) > 1 or (modes and modes[0] not in LEGACY_MODES):
        raise FilterValidationError({"_": "invalid_legacy_mode"})
    spec = quotation_page(user)
    raw = ParameterAdapter(spec).extract(data)
    cleaned = spec.validate(user, raw)
    if "legacy_mode" in cleaned and cleaned["legacy_mode"] != (modes[0] if modes else ""):
        raise FilterValidationError({"legacy_mode": "conflicting_legacy_mode"})
    # q remains the only legacy scope selector; never invent an ORM predicate.
    raw.pop("legacy_mode", None)
    return raw
