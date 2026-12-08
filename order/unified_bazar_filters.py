"""Opt-in filter contract for the standalone OrderBazar list only."""
from django.db.models import F, Q
from zoneinfo import ZoneInfo
from datetime import datetime, time, timedelta
from core.saved_filter_dates import date_range, portal_today
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterAccessError, FilterValidationError, ordered_range,
)

MARKER = "uf_bazar_version"
REMAINING = Q(buy_factor_quantity_in_sepidar__lt=F("quantity")) | Q(
    buy_factor_quantity_in_sepidar__isnull=True)

# Historical creation dates only. Relative periods persist symbolically.
PERIODS = ("today", "yesterday", "last7", "last30", "week_jalali",
           "month_jalali", "previous_month_jalali", "year_jalali",
           "week_gregorian", "month_gregorian", "previous_month_gregorian", "year_gregorian")
FACET_GROUPS = ("completion", "cancellation", "purchase_coverage", "warehouse_receipt")


def created_from(value, user):
    return Q(created_date__gte=datetime.combine(value, time.min, tzinfo=ZoneInfo("Asia/Tehran")))


def created_to(value, user):
    if value.year == 9999 and value.month == 12 and value.day == 31:
        return Q(created_date__isnull=False)
    return Q(created_date__lt=datetime.combine(value + timedelta(days=1), time.min,
                                              tzinfo=ZoneInfo("Asia/Tehran")))


def creation_period(value, user):
    if value.endswith(("_jalali", "_gregorian")):
        preset, calendar = value.rsplit("_", 1)
    else:
        preset, calendar = value, "jalali"
    low, high = date_range(preset, portal_today(), calendar)
    return created_from(low, user) & created_to(high, user)


def date_check(values):
    if values.get("created_period") and (values.get("created_from") or values.get("created_to")):
        return {"created_period": "conflicting_date_range"}
    return {}


PAGE = PageSpec(
    "bazar_order_list",
    (
        FieldSpec("completion", "choice", "Completion", ("open", "closed"),
                  predicate=lambda value, user: Q(is_over=value == "closed")),
        FieldSpec("cancellation", "choice", "Cancellation", ("active", "cancelled"),
                  predicate=lambda value, user: Q(cancel=value == "cancelled")),
        FieldSpec("purchase_coverage", "choice", "Purchase invoice quantity", ("remaining", "covered"),
                  predicate=lambda value, user: REMAINING if value == "remaining" else
                  Q(buy_factor_quantity_in_sepidar__gte=F("quantity"))),
        FieldSpec("warehouse_receipt", "choice", "Warehouse receipt", ("received", "not_received"),
                  predicate=lambda value, user: Q(receipt_in_wh=value == "received")),
        FieldSpec("created_period", "choice", "Creation period", PERIODS, predicate=creation_period),
        FieldSpec("created_from", "date", "Created from", predicate=created_from),
        FieldSpec("created_to", "date", "Created through", predicate=created_to),
    ),
    checks=(ordered_range("created_from", "created_to"), date_check),
    permission=lambda user: bool(getattr(user, "is_active", False)),
)


def apply_bazar_filters(user, scoped, data):
    """Legacy q remains a no-op; marked requests fail closed on bad fields."""
    if MARKER not in data:
        return scoped, {}
    versions = data.getlist(MARKER) if hasattr(data, "getlist") else [data[MARKER]]
    if versions != ["1"]:
        return scoped.none(), {"_": "unsupported_version"}
    try:
        adapter = ParameterAdapter(PAGE)
        raw = adapter.extract(data)
        return PAGE.apply_predicates(user, scoped, raw), {}
    except FilterAccessError:
        return scoped.none(), {"_": "forbidden"}
    except FilterValidationError as exc:
        return scoped.none(), exc.errors
