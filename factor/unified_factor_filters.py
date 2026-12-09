"""Opt-in contract for the main invoice list, not processing or print views."""
from django.db.models import Q
from core.saved_filter_dates import (
    PAST_PERIODS, civil_datetime_predicate, period_datetime_predicate, creation_date_check,
)
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterAccessError, FilterValidationError, ordered_range,
)

MARKER = "uf_factor_version"
# Existing list modes, not new business definitions. Legacy unmarked requests
# are unchanged, including modes outside this allowlist.
LEGACY_MODES = frozenset(("", "active", "all", "today", "include_bazar",
                          "include_trade", "all_wh", "not_delivered_items",
                          "without_accounting_confirm", "not_delivered"))


def role(user, *groups):
    return bool(user.is_superuser or user.base_group in groups)


def flag(key, label, model_field, permission=lambda user: True):
    return FieldSpec(key, "choice", label, ("yes", "no"), permission=permission,
                     predicate=lambda value, user: Q(**{model_field: value == "yes"}))


PAGE = PageSpec(
    "factor_list",
    (
        flag("cancel_requested", "Cancellation requested", "request_cancel"),
        flag("cancelled", "Cancelled", "cancel",
             lambda user: role(user, "sales", "office", "wh", "accounting")),
        flag("financial_confirmed", "Accounting confirmed", "accounting_confirm",
             lambda user: role(user, "sales", "office", "wh", "accounting")),
        flag("official", "Official invoice", "is_official",
             lambda user: getattr(user, "is_superuser", False) or user.base_group != "wh"),
        flag("reserved", "Reservation flag", "is_reserve",
             lambda user: role(user, "sales")),
        FieldSpec("created_period", "choice", "Creation period", PAST_PERIODS,
                  predicate=lambda value, user: period_datetime_predicate("created_date", value)),
        FieldSpec("created_from", "date", "Created from",
                  predicate=lambda value, user: civil_datetime_predicate("created_date", value)),
        FieldSpec("created_to", "date", "Created through",
                  predicate=lambda value, user: civil_datetime_predicate("created_date", value, upper=True)),
    ),
    checks=(ordered_range("created_from", "created_to"), creation_date_check),
    permission=lambda user: bool(getattr(user, "is_active", False)),
)


# Only expose legacy modes that were already offered by the corresponding
# role's list toolbar. Empty (default) mode needs no stored field.
SALES_MODES = ("active", "all", "today", "include_bazar", "include_trade",
               "all_wh", "without_accounting_confirm", "not_delivered")
ACCOUNTING_MODES = ("all", "not_delivered_items")
FACET_GROUPS = ("cancel_requested", "cancelled", "financial_confirmed", "official", "reserved")


def visible_modes(user):
    if user.base_group == "sales":
        return SALES_MODES
    if user.base_group == "accounting":
        return ACCOUNTING_MODES
    return ()


def factor_page(user):
    # q is a legacy scope selector, NOT a new arbitrary ORM predicate.
    modes = visible_modes(user)
    fields = PAGE.fields
    if modes:
        fields = (FieldSpec("legacy_mode", "choice", "List mode", modes),) + fields
    return PageSpec(PAGE.key, fields, PAGE.permission, checks=PAGE.checks)


def validate_request(user, data):
    """Validate before running legacy queryset code; no arbitrary mode/lookup."""
    PAGE.visible_fields(user)
    versions = data.getlist(MARKER)
    if versions != ["1"]:
        raise FilterValidationError({"_": "unsupported_version"})
    modes = data.getlist("q")
    if len(modes) > 1 or (modes and modes[0] not in LEGACY_MODES):
        raise FilterValidationError({"_": "invalid_legacy_mode"})
    spec = factor_page(user)
    raw = ParameterAdapter(spec).extract(data)
    cleaned = spec.validate(user, raw)
    # Older marked links use only q; new state also carries the validated mode.
    if "legacy_mode" in cleaned and cleaned["legacy_mode"] != (modes[0] if modes else ""):
        raise FilterValidationError({"legacy_mode": "conflicting_legacy_mode"})
    raw.pop("legacy_mode", None)
    return raw
