"""Phase 6C: additive filters for the main quotation list only."""
from django.db.models import Q
from core.saved_filter_dates import (PAST_PERIODS, civil_datetime_predicate, date_range,
                                     portal_today, creation_date_check)
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterValidationError, ordered_range,
)

MARKER = "uf_quotation_version"
# Only the four original visible toolbar choices. Historical deep-link modes
# remain q-only; do not promote commented or exceptional modes into the UI.
VISIBLE_MODES = ("active", "sales_user", "is_inquiry", "not_over")
LEGACY_MODES = frozenset(("", "active", "sales_user", "is_inquiry", "not_over",
                          "sales_admin_confirm", "all", "pay", "delivery"))


EXPIRATION_PERIODS = PAST_PERIODS + ("next3", "next7")
MODE_FACET_CHOICES = ("sales_user", "active")
FACET_GROUPS = ("legacy_mode", "cancellation", "sales_confirmation", "sepidar_number_presence", "expiration_presence")


def period_bounds(value, today=None):
    preset, calendar = value.rsplit("_", 1) if value.endswith(("_jalali", "_gregorian")) else (value, "jalali")
    return date_range(preset, today if today is not None else portal_today(), calendar)


def created_period(value, user):
    low, high = period_bounds(value)
    return (civil_datetime_predicate("created_date", low)
            & civil_datetime_predicate("created_date", high, upper=True))


def expiration_period(value, user):
    low, high = period_bounds(value)
    return Q(expiration_date__range=(low, high))


def expiration_check(values):
    has_range = any(key in values for key in ("expiration_period", "expiration_from", "expiration_to"))
    if values.get("expiration_period") and (values.get("expiration_from") or values.get("expiration_to")):
        return {"expiration_period": "conflicting_date_range"}
    if values.get("expiration_presence") == "no_expiration" and has_range:
        return {"expiration_presence": "conflicting_date_range"}
    return {}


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
        FieldSpec("created_period", "choice", "Creation period", PAST_PERIODS, predicate=created_period),
        FieldSpec("created_from", "date", "Created from",
                  predicate=lambda value, user: civil_datetime_predicate("created_date", value)),
        FieldSpec("created_to", "date", "Created through",
                  predicate=lambda value, user: civil_datetime_predicate("created_date", value, upper=True)),
        FieldSpec("expiration_period", "choice", "Expiration period", EXPIRATION_PERIODS, predicate=expiration_period),
        FieldSpec("expiration_from", "date", "Expiration from",
                  predicate=lambda value, user: Q(expiration_date__gte=value)),
        FieldSpec("expiration_to", "date", "Expiration through",
                  predicate=lambda value, user: Q(expiration_date__lte=value)),
    ),
    checks=(ordered_range("created_from", "created_to"), creation_date_check,
            ordered_range("expiration_from", "expiration_to"), expiration_check),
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
