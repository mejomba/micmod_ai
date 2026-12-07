"""Order-list pilot: validate the new UI's legacy-shaped payload.

Keep existing queryset rules and existing non-pilot callers intact. The UI
shows only the old role toolbar choices; historical q deep links are still
accepted within the same existing row scope. No generic ORM lookup from users.
"""
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterRegistry, ordered_range,
    FilterValidationError, FilterAccessError,
)
from .order_list_access import ORDER_FILTER_LABELS, visible_order_filters, can_view_order_payments
from .trade_payment_filters import PAYMENT_FILTERS
from .forecast_presentation import STATUSES

LEGACY_Q = tuple(ORDER_FILTER_LABELS) + (
    "dependent", "bazar_user", "not_complete", "is_wh", "is_trade", "has_delay",
)
STAGES = (
    "پیش نویس", "تایید مدیر فروش", "تایید بازرگانی", "تایید مهندس",
    "ارسال به تامین کننده", "تایید تامین کننده", "تایید نهایی بازرگانی",
    "تایید نهایی بازرگانیelled", "پرداخت / PACKING / GIO", "مرحله نهایی",
)
MARKER = "uf_order_version"


def _dependencies(values):
    errors = {}
    kind = values.get("filter_type")
    if kind == "specific_expert":
        if "filter_value" not in values:
            errors["filter_value"] = "required"
    elif "filter_value" in values or "filter_stage" in values:
        errors["filter_type"] = "dependency"
    if values.get("forecast_status") and values.get("forecast_statuses"):
        errors["forecast_statuses"] = "conflicting_status"
    if values.get("forecast_date_presence") == "no_date" and (
        values.get("forecast_from") or values.get("forecast_to")
    ):
        errors["forecast_date_presence"] = "conflicting_dates"
    mode = values.get("payment_filter")
    if mode == "date_range" and "payment_start" not in values:
        errors["payment_start"] = "required"
    if mode in ("date_range", "due_until") and "payment_end" not in values:
        errors["payment_end"] = "required"
    if mode != "date_range" and "payment_start" in values:
        errors["payment_start"] = "dependency"
    if mode not in ("date_range", "due_until") and "payment_end" in values:
        errors["payment_end"] = "dependency"
    return errors


def order_page(user):
    fields = [
        FieldSpec("q", "choice", "وضعیت سفارش", LEGACY_Q),
        FieldSpec("filter_type", "choice", "کارشناس بازرگانی", ("my_orders", "specific_expert")),
        FieldSpec("filter_value", "integer", "کارشناس", minimum=1, maximum=9223372036854775807),
        FieldSpec("filter_stage", "choice", "مرحله", STAGES),
    ]
    if user.base_group != "bazar":
        fields.extend((
            FieldSpec("forecast_status", "choice", "وضعیت پیش‌بینی", tuple(STATUSES)),
            FieldSpec("forecast_statuses", "multichoice", "وضعیت‌های پیش‌بینی", tuple(STATUSES), max_values=len(STATUSES)),
            FieldSpec("forecast_date_presence", "choice", "وجود تاریخ پیش‌بینی", ("has_date", "no_date")),
            FieldSpec("forecast_from", "date", "از تاریخ پیش‌بینی"),
            FieldSpec("forecast_to", "date", "تا تاریخ پیش‌بینی"),
        ))
    if can_view_order_payments(user):
        fields.extend((
            FieldSpec("payment_filter", "choice", "وضعیت پرداخت", tuple(PAYMENT_FILTERS)),
            FieldSpec("payment_start", "date", "از تاریخ پرداخت"),
            FieldSpec("payment_end", "date", "تا تاریخ پرداخت"),
        ))
    registry = FilterRegistry()
    return registry.register(PageSpec(
        "order_list", tuple(fields), lambda current: current.is_authenticated,
        preset="q", checks=(_dependencies, ordered_range("forecast_from", "forecast_to"),
                            ordered_range("payment_start", "payment_end")),
    ))


def schema_for_order(user):
    schema = order_page(user).schema(user)
    schema["quickChoices"] = [key for key, _ in visible_order_filters(user)]
    return schema


def validate_order_request(user, data):
    """Return field errors, or {}. Legacy callers without marker are unchanged.

    Validate all *known* filter fields, including fields absent from a role's
    schema; ignoring those fields in the adapter could hide an authorization
    error. Native DataTables fields and export fields are not filter fields.
    """
    if MARKER not in data:
        return {}
    if not getattr(user, "is_authenticated", False):
        return {"_": "forbidden"}
    versions = data.getlist(MARKER) if hasattr(data, "getlist") else [data[MARKER]]
    if versions != ["1"]:
        return {"_": "unsupported_version"}
    page = order_page(user)
    keys = ("q", "filter_type", "filter_value", "filter_stage", "forecast_status",
            "forecast_from", "forecast_to", "forecast_statuses", "forecast_date_presence",
            "payment_filter", "payment_start", "payment_end")
    allowed = {f.key for f in page.fields}
    errors = {}
    for key in keys:
        if key not in allowed and (key in data or key + "[]" in data):
            errors[key] = "unknown_or_forbidden"
    if any(isinstance(key, str) and key.startswith("uf.") for key in data):
        errors["_"] = "unknown_filter"
    if errors:
        return errors
    try:
        ParameterAdapter(page, {key: key for key in allowed}).validate(user, data)
    except FilterValidationError as exc:
        return exc.errors
    except FilterAccessError:
        return {"_": "forbidden"}
    return {}

# Server-owned exclusion groups for future facets. Never accept arbitrary
# field names or remove a predicate before validating the complete payload.
_FACET_EXCLUSIONS = {
    "q": ("q",),
    "expert": ("filter_type", "filter_value", "filter_stage"),
    "stage": ("filter_stage",),
    "forecast_status": ("forecast_status", "forecast_statuses"),
    "forecast_date_presence": ("forecast_date_presence",),
    "payment": ("payment_filter", "payment_start", "payment_end"),
}


def project_order_filter_data(user, data, group):
    """Build a validated, independent QueryDict for a self-excluding facet.

    Internal only: the caller must authorize the requested facet/values and
    use the existing order view's scope and native search preparation.
    Preserve every native DataTables key and repeated value. No ORM access,
    mutation of the input, or legacy/unmarked request bypass.
    """
    if not getattr(user, "is_authenticated", False):
        raise FilterAccessError("Authentication required")
    if group not in _FACET_EXCLUSIONS:
        raise FilterValidationError({"_": "unknown_facet"})
    if MARKER not in data:
        raise FilterValidationError({"_": "unsupported_version"})
    errors = validate_order_request(user, data)
    if errors:
        raise FilterValidationError(errors)
    keys = _FACET_EXCLUSIONS[group]
    allowed = {f.key for f in order_page(user).fields}
    if not set(keys).issubset(allowed):
        raise FilterAccessError("Facet unavailable")
    projected = data.copy()
    for key in keys:
        projected.pop(key, None)
        projected.pop(key + "[]", None)
    errors = validate_order_request(user, projected)
    if errors:
        raise FilterValidationError(errors)
    return projected
