"""Opt-in contract for the main invoice list, not processing or print views."""
from django.db.models import Q
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterAccessError, FilterValidationError,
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
    ),
    permission=lambda user: bool(getattr(user, "is_active", False)),
)


def validate_request(user, data):
    """Validate before running legacy queryset code; no arbitrary mode/lookup."""
    PAGE.visible_fields(user)
    versions = data.getlist(MARKER)
    if versions != ["1"]:
        raise FilterValidationError({"_": "unsupported_version"})
    modes = data.getlist("q")
    if len(modes) > 1 or (modes and modes[0] not in LEGACY_MODES):
        raise FilterValidationError({"_": "invalid_legacy_mode"})
    raw = ParameterAdapter(PAGE).extract(data)
    PAGE.validate(user, raw)
    return raw
