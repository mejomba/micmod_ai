"""6D-2 opt-in SKU filter contract, not the legacy table or mutation API."""
import re
from datetime import date
from django.db.models import Q
from core.saved_filter_dates import (
    PAST_PERIODS, civil_datetime_predicate, period_datetime_predicate,
    creation_date_check,
)
from core.unified_filters import (
    FieldSpec, PageSpec, ParameterAdapter, FilterRegistry,
    FilterValidationError, ordered_range,
)

from .sku_stock_filters import STOCK_KEYS, SIGNS, warehouse_catalog, stock_checks, evaluate_stock

MARKER = "uf_sku_version"
PAGE_KEY = "sku_list"
LEGACY_MODES = ("sales_user", "not_confirm", "weight_percentage", "package_weight_percentage")
PAGE_SIZES = (10, 25, 50, 100, 500)
MAX_OFFSET = 1_000_000


def technical_menu(user):
    # Same visibility as accounts_tag.has_group("technical_admin").
    if user.is_superuser:
        return True
    if getattr(user, "_saved_policy", False):
        return "technical_admin" in user.group_names
    return user.groups.filter(name="technical_admin").exists()


def text_field(key, label, lookup, max_length):
    # All lookups are fixed server-owned strings; this is literal substring
    # matching, not the native CEO + / | search grammar.
    return FieldSpec(key, "text", label, max_length=max_length,
                     predicate=lambda value, user: Q(**{lookup: value}))


def clean_text(values):
    return {key: "invalid_text" for key, value in values.items()
            if isinstance(value, str) and ("\x00" in value or not value.strip())}


PAGE = PageSpec(
    PAGE_KEY,
    (
        text_field("sku", "SKU", "sku__icontains", 10),
        text_field("part_number", "Part number", "part_number__icontains", 350),
        text_field("parent_sku", "Parent SKU", "parent__sku__icontains", 10),
        text_field("brand", "Brand", "brand__title__icontains", 100),
        text_field("sale_group", "Sales group", "sale_group__title__icontains", 100),
        text_field("purchase_group", "Purchase group", "purchase_group__title__icontains", 100),
        text_field("package", "Package", "package__icontains", 100),
        text_field("package2", "Package (catalog)", "package2__title__icontains", 255),
        FieldSpec("sepidar_id", "integer", "Sepidar ID", max_length=19,
                  minimum=1, maximum=9223372036854775807,
                  predicate=lambda value, user: Q(sepidar_id_0=value)),
        FieldSpec("technical_confirmed", "choice", "Technical confirmation", ("yes", "no"),
                  permission=technical_menu,
                  predicate=lambda value, user: Q(technical_confirm=value == "yes")),
        FieldSpec("created_period", "choice", "Creation period", PAST_PERIODS,
                  predicate=lambda value, user: period_datetime_predicate("created_date", value)),
        FieldSpec("created_from", "date", "Created from",
                  predicate=lambda value, user: civil_datetime_predicate("created_date", value)),
        FieldSpec("created_to", "date", "Created through",
                  predicate=lambda value, user: civil_datetime_predicate("created_date", value, upper=True)),
    ),
    permission=lambda user: bool(getattr(user, "is_active", False)),
    checks=(ordered_range("created_from", "created_to"), creation_date_check, clean_text),
)
# Predicate registry stays local; the saved API explicitly registers sku_page.
REGISTRY = FilterRegistry()
REGISTRY.register(PAGE)


def sku_page(user):
    base = REGISTRY.get(PAGE_KEY)
    base.visible_fields(user)
    fields = base.fields
    if technical_menu(user):
        fields = (FieldSpec("legacy_mode", "choice", "List mode", LEGACY_MODES),) + fields
    fields += (
        FieldSpec("stock_warehouse", "choice", "Warehouse", tuple(warehouse_catalog())),
        FieldSpec("stock_sepidar", "choice", "Sepidar quantity", SIGNS),
        FieldSpec("stock_free", "choice", "Free quantity", SIGNS),
        FieldSpec("stock_reserved", "choice", "Portal reservation", ("reserved", "unreserved")),
        FieldSpec("stock_presence", "choice", "Stock data", ("known", "unknown")),
        FieldSpec("stock_any_negative", "choice", "Negative free in any warehouse", ("yes",)),
    )
    return PageSpec(base.key, fields, base.permission, checks=base.checks + (stock_checks,))


def sku_schema(user):
    schema = sku_page(user).schema(user)
    schema["warehouseLabels"] = warehouse_catalog()
    return schema


def validate_request(user, data):
    """Return mode and raw registered predicates. Validate before legacy SQL."""
    spec = sku_page(user)
    if data.getlist(MARKER) != ["1"]:
        raise FilterValidationError({"_": "unsupported_version"})
    if any(key.startswith("uf_") and key.endswith("_version") and key != MARKER for key in data):
        raise FilterValidationError({"_": "foreign_version"})
    modes = data.getlist("q")
    allowed = ("",) + (LEGACY_MODES if technical_menu(user) else ())
    if len(modes) > 1 or (modes and modes[0] not in allowed):
        raise FilterValidationError({"_": "invalid_legacy_mode"})
    mode = modes[0] if modes else ""
    raw = ParameterAdapter(spec).extract(data)
    cleaned = spec.validate(user, raw)
    if "legacy_mode" in raw and cleaned.get("legacy_mode", "") != mode:
        raise FilterValidationError({"legacy_mode": "conflicting_legacy_mode"})
    raw.pop("legacy_mode", None)
    return mode, raw


def preview_window(data):
    """Bounded, deterministic preview pagination. Not native DataTables state."""
    values = {}
    for key, default, limit in (("start", "0", MAX_OFFSET), ("length", "25", max(PAGE_SIZES))):
        raw = data.getlist(key) if key in data else [default]
        if (len(raw) != 1 or len(raw[0]) > 7 or not raw[0].isascii()
                or not raw[0].isdigit() or int(raw[0]) > limit):
            raise FilterValidationError({key: "invalid_pagination"})
        values[key] = int(raw[0])
    if values["length"] not in PAGE_SIZES:
        raise FilterValidationError({"length": "invalid_pagination"})
    return values["start"], values["length"]


def validate_draw_window(data):
    """Marked table draws are bounded; legacy unmarked transport is unchanged."""
    draw = data.getlist("draw")
    if len(draw) != 1 or not draw[0].isascii() or not draw[0].isdigit() or len(draw[0]) > 9:
        raise FilterValidationError({"_": "invalid_draw"})
    if any(len(data.getlist(key)) != 1 for key in ("start", "length")):
        raise FilterValidationError({"_": "invalid_pagination"})
    preview_window(data)


def validate_native_date(value):
    # Same ISO civil-date wire as ajax-datatable's native date controls.
    if value == "":
        return value
    if not isinstance(value, str) or len(value) != 10:
        raise FilterValidationError({"_": "invalid_native"})
    try:
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError()
    except ValueError:
        raise FilterValidationError({"_": "invalid_native"})
    return value


def validate_draw_native(data, specs):
    """Use initialized role-specific column specs, never client flags alone.

    This is not the narrower saved-state allowlist: legitimate visible legacy
    native search/sort remains supported. Only marked draws use this guard.
    """
    def one(key, default=""):
        values = data.getlist(key)
        if len(values) > 1:
            raise FilterValidationError({"_": "invalid_native"})
        return values[0] if values else default

    def valid_search(value):
        if len(value) > 500 or "\x00" in value:
            raise FilterValidationError({"_": "invalid_native"})

    valid_search(one("search[value]"))
    for key in ("date_from", "date_to"):
        validate_native_date(one(key))
    if one("search[regex]") not in ("", "false"):
        raise FilterValidationError({"_": "invalid_native"})
    by_name = {spec["name"]: spec for spec in specs}
    columns, orders = set(), set()
    for key in data:
        if key.startswith(("columns[", "order[")):
            match = re.match(r"^(columns|order)\[(\d{1,3})\]", key)
            if not match or int(match.group(2)) >= 128:
                raise FilterValidationError({"_": "invalid_native"})
            (columns if match.group(1) == "columns" else orders).add(int(match.group(2)))
            one(key)
    if columns != set(range(len(columns))) or orders != set(range(len(orders))) or len(orders) > 8:
        raise FilterValidationError({"_": "invalid_native"})
    names, seen = [], set()
    for i in sorted(columns):
        prefix = f"columns[{i}]"
        name = one(prefix + "[name]") or one(prefix + "[data]")
        spec = by_name.get(name)
        search = one(prefix + "[search][value]")
        valid_search(search)
        if (spec is None or name in seen or one(prefix + "[search][regex]") not in ("", "false")
                or (search and not spec["searchable"])
                or (one(prefix + "[searchable]") == "true" and not spec["searchable"])
                or (one(prefix + "[orderable]") == "true" and not spec["orderable"])):
            raise FilterValidationError({"_": "invalid_native"})
        names.append(name)
        seen.add(name)
    for i in sorted(orders):
        prefix = f"order[{i}]"
        raw_index = one(prefix + "[column]")
        if (not raw_index.isascii() or not raw_index.isdigit() or len(raw_index) > 3
                or int(raw_index) >= len(names) or one(prefix + "[dir]") not in ("asc", "desc")):
            raise FilterValidationError({"_": "invalid_native"})
        name = names[int(raw_index)]
        if name and not by_name[name]["orderable"]:
            raise FilterValidationError({"_": "invalid_native"})


def filtered_queryset(user, scoped, mode, raw, legacy_queryset, on_stock=None):
    """Use the original mode/order callback, then intersect registered Qs.

    Caller must supply the mandatory authorized catalog scope. No stock API,
    HTML rendering, cost aggregate or mutation data is produced here.
    """
    cleaned = sku_page(user).validate(user, raw)
    legacy = legacy_queryset(mode, scoped)
    metadata = {key: value for key, value in raw.items() if key not in STOCK_KEYS}
    queryset = REGISTRY.get(PAGE_KEY).apply_predicates(user, legacy, metadata)
    stock = {key: cleaned[key] for key in STOCK_KEYS if key in cleaned}
    if stock:
        selection = evaluate_stock(queryset, stock)
        if on_stock is not None:
            on_stock(selection)
        queryset = selection.restrict(queryset)
    return queryset
