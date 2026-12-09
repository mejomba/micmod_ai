"""Opt-in filter contract for the standalone OrderBazar list only."""
from django.db.models import F, Q
from core.saved_filter_dates import (
    PAST_PERIODS, civil_datetime_predicate, period_datetime_predicate,
    creation_date_check, portal_today,
)
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterAccessError, FilterValidationError, ordered_range,
)

MARKER = "uf_bazar_version"
REMAINING = Q(buy_factor_quantity_in_sepidar__lt=F("quantity")) | Q(
    buy_factor_quantity_in_sepidar__isnull=True)

# Historical creation dates only. Relative periods persist symbolically.
PERIODS = PAST_PERIODS
FACET_GROUPS = ("completion", "cancellation", "purchase_coverage", "warehouse_receipt")


def created_from(value, user):
    return civil_datetime_predicate("created_date", value)


def created_to(value, user):
    return civil_datetime_predicate("created_date", value, upper=True)


def creation_period(value, user):
    return period_datetime_predicate("created_date", value, portal_today())


date_check = creation_date_check

# The original Bazar dropdown changed q, but its DataTable ignored q.
# Preserve the role menu as compatibility metadata, never a new predicate.
LEGACY_MODES = ("all", "not_complete", "sales_admin", "dependent",
                "bazar_user", "is_wh", "is_trade")


def visible_legacy_modes(user):
    if user.is_superuser:
        return LEGACY_MODES
    # Saved-filter validation uses a permission snapshot, not an ORM User.
    # For normal requests use exact Django group membership. If neither source
    # is present, expose only the two universally visible legacy modes.
    if getattr(user, "_saved_policy", False):
        groups = getattr(user, "group_names", frozenset())
    else:
        manager = getattr(user, "groups", None)
        groups = set(manager.values_list("name", flat=True)) if manager is not None else set()
    modes = ["all", "not_complete"]
    if "sales_admin" in groups:
        modes.extend(("sales_admin", "dependent"))
    if groups & {"bazar_user", "sales_user"}:
        modes.append("bazar_user")
    if groups & {"sales_user", "wh_user"}:
        modes.append("is_wh")
    if groups & {"trade_user", "sales_user"}:
        modes.append("is_trade")
    return tuple(modes)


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


def bazar_page(user):
    PAGE.visible_fields(user)
    mode = FieldSpec("legacy_mode", "choice", "Legacy mode (no effect on results)",
                     visible_legacy_modes(user))
    return PageSpec(PAGE.key, (mode,) + PAGE.fields, PAGE.permission, checks=PAGE.checks)


def apply_bazar_filters(user, scoped, data):
    """Legacy q remains a no-op; marked requests fail closed on bad fields."""
    if MARKER not in data:
        return scoped, {}
    versions = data.getlist(MARKER) if hasattr(data, "getlist") else [data[MARKER]]
    if versions != ["1"]:
        return scoped.none(), {"_": "unsupported_version"}
    try:
        # Old q-only requests (marked or not) retain the historical no-op.
        # New metadata is validated against the original role menu, then
        # removed before applying the existing predicates.
        spec = bazar_page(user) if "uf.legacy_mode" in data else PAGE
        raw = ParameterAdapter(spec).extract(data)
        if "legacy_mode" in raw:
            cleaned = spec.validate(user, raw)
            if "q" in data:
                q = data.getlist("q") if hasattr(data, "getlist") else [data["q"]]
                if q != [cleaned.get("legacy_mode", "")]:
                    raise FilterValidationError({"legacy_mode": "conflicting_legacy_mode"})
            raw.pop("legacy_mode")
        return PAGE.apply_predicates(user, scoped, raw), {}
    except FilterAccessError:
        return scoped.none(), {"_": "forbidden"}
    except FilterValidationError as exc:
        return scoped.none(), exc.errors
