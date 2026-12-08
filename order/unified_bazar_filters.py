"""Opt-in filter contract for the standalone OrderBazar list only."""
from django.db.models import F, Q
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterAccessError, FilterValidationError,
)

MARKER = "uf_bazar_version"
REMAINING = Q(buy_factor_quantity_in_sepidar__lt=F("quantity")) | Q(
    buy_factor_quantity_in_sepidar__isnull=True)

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
    ),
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
