"""Validate persisted definitions; no arbitrary ORM expressions."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from django.core.exceptions import PermissionDenied
from .saved_filter_dates import date_range, portal_today, PRESETS

SCHEMA_VERSION = 1
ORDER_COLUMNS = frozenset(["buy_operator_date","co_conf","comments","commitment_date_difference","commitment_date_to_customer","created_date","creator_user","customer_party_id","delay_reason__description","description_sale","estimated_arrive_date","forecast_delay","forecast_source_code","forecast_status_code","future_payments","gio","gio_quantity","id","is_force_order","is_kasri","item","item__part_number","item__purchase_group","item_brand","item_trade","item_trade__part_number","jalali_created_date","last_work_flow","mac","order_method","order_number","order_status_icon","order_title","order_type","packing","packing_quantity","past_payments","pay_operator_date","payment","po_number_mac","po_number_trade","qi__quotation__customer_party_id","qi__quotation__id","quantity","quantity_trade","sales_user","title","total_price","trade_commitment_date","trade_item_brand","trade_state_time","trade_user","transportation_method","weight","work_day","xxx"])
PAGE_SIZES = (10, 20, 50, -1)
BAZAR_PAGE = "bazar_order_list"
BAZAR_COLUMNS = frozenset(("id", "item", "item__sepidar_id_0", "item__part_number",
    "quantity", "buy_factor_quantity_in_sepidar", "order_bazar_fis__fi__factor__id",
    "creator_user", "created_date", "description", "is_over"))
BAZAR_PAGE_SIZES = (10, 25, 50, -1)
FACTOR_PAGE = "factor_list"
FACTOR_PAGE_SIZES = (15, 25, 50, -1)
# Explicit visible-data columns; exclude hidden pk, row tools and bulk_select.
FACTOR_COLUMNS = frozenset(("id", "created_date", "q__customer_party_id", "last_work_flow__to_user",
    "request_cancel", "q", "q__payment_method", "sale_type", "self_discount", "delivery_time",
    "is_official", "official_value", "wh_user", "checker", "creator_user", "last_work_flow",
    "cancel", "description", "accounting_confirm", "comments", "sepidar_number",
    "sepidar_inventory_delivery_number", "is_reserve", "q__currency_ref", "total_price",
    "official_factor_for_this_factor", "official_factor_send_with_this_factor"))
QUOTATION_PAGE = "quotation_list"
QUOTATION_PAGE_SIZES = (6, 10, 15, 50, -1)
# The visible identifier is pk; the separate hidden id and row actions are
# never persisted or accepted as native facet inputs.
QUOTATION_COLUMNS = frozenset(("pk", "title", "customer_party_id", "created_date",
    "expiration_date", "creator_user", "last_work_flow__to_user", "description",
    "last_work_flow", "sepidar_number", "cancel", "description_sales",
    "quotation__goods_code_fk", "sales_admin_confirm"))
SKU_PAGE = "sku_list"
SKU_PAGE_SIZES = (10, 25, 50, 100, 500)
# Common to both schemas; hidden identifier for sorting only. Exclude costs,
# computed values and row actions.
SKU_COLUMNS = frozenset(("id", "sku_int", "part_number", "parent", "brand",
    "sale_group", "purchase_group", "package", "package2", "created_date", "sepidar_id_0"))
RELATIVE_FIELDS = {"forecast": ("forecast_from", "forecast_to"), "payment": ("payment_start", "payment_end")}


def page_spec(page, user):
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    if page == BAZAR_PAGE:
        from order.unified_bazar_filters import bazar_page
        return bazar_page(user)
    if page == FACTOR_PAGE:
        from factor.unified_factor_filters import factor_page
        return factor_page(user)
    if page == QUOTATION_PAGE:
        from micmod_base.unified_quotation_filters import quotation_page
        return quotation_page(user)
    if page == SKU_PAGE:
        from inquiry.unified_sku_filters import sku_page
        return sku_page(user)
    if page == "order_list":
        from order.unified_order_filters import order_page
        return order_page(user)
    raise PermissionDenied


def policy_user(user):
    """Snapshot permission metadata once for the current request/catalog."""
    if getattr(user, "_saved_policy", False):
        return user
    # The Bazar legacy menu depends on exact group names, not base_group.
    # Snapshot membership once; subsequent catalog validations must not query
    # per saved view. Other policy attributes retain their original semantics.
    groups = getattr(user, "groups", None)
    group_names = frozenset(groups.values_list("name", flat=True)) if groups is not None else frozenset()
    return SimpleNamespace(
        pk=user.pk, is_authenticated=user.is_authenticated, is_active=user.is_active,
        base_group=user.base_group, is_superuser=user.is_superuser,
        group_names=group_names, _saved_policy=True,
    )


def native_columns(user, page="order_list"):
    if page == BAZAR_PAGE:
        from order.views import BazarOrderDataTableListView
        definitions = BazarOrderDataTableListView.column_defs
        return {c["name"]: dict(c,
            wire_name="pk" if c["name"] == "id" else c["name"],
            searchable=c.get("searchable", c.get("visible", True)),
            orderable=c.get("orderable", c.get("visible", True)))
            for c in definitions if c.get("name") in BAZAR_COLUMNS}
    if page == FACTOR_PAGE:
        if not hasattr(user, "_saved_factor_columns"):
            from factor.views import FactorListDatatable
            view = FactorListDatatable()
            request = SimpleNamespace(user=user)
            view.request = request
            definitions = view.get_column_defs(request)
            # Factor already defines BOTH hidden pk and visible id.
            user._saved_factor_columns = {
                c["name"]: dict(c, wire_name=c["name"],
                    searchable=c.get("searchable", c.get("visible", True)),
                    orderable=c.get("orderable", c.get("visible", True)))
                for c in definitions if c.get("name") in FACTOR_COLUMNS
            }
        return user._saved_factor_columns
    if page == QUOTATION_PAGE:
        from micmod_base.views import QuotationListDatatable
        return {c["name"]: dict(c, wire_name=c["name"],
            searchable=c.get("searchable", c.get("visible", True)),
            orderable=c.get("orderable", c.get("visible", True)))
            for c in QuotationListDatatable.column_defs if c.get("name") in QUOTATION_COLUMNS}
    if page == SKU_PAGE:
        from inquiry.views import SkuListDataTableView
        return {c["name"]: dict(c, wire_name="pk" if c["name"] == "id" else c["name"],
            searchable=c["name"] != "id" and c.get("searchable", c.get("visible", True)),
            orderable=c.get("orderable", c.get("visible", True)))
            for c in SkuListDataTableView.column_defs if c.get("name") in SKU_COLUMNS}
    if page != "order_list":
        raise PermissionDenied
    if not hasattr(user, "_saved_columns"):
        from order.views import OrderDataTableListView
        view = OrderDataTableListView()
        request = SimpleNamespace(user=user)
        view.request = request
        definitions = view.get_column_defs(request)
        # Match django-ajax-datatable 4.4.5 normalization without running
        # initialize() again for every facet/saved-state validation.
        has_pk = any(c.get("name") == "pk" for c in definitions)
        user._saved_columns = {
            c["name"]: dict(c,
                wire_name="pk" if c["name"] == "id" and not has_pk else c["name"],
                searchable=c.get("searchable", c.get("visible", True)),
                orderable=c.get("orderable", c.get("visible", True)))
            for c in definitions if c.get("name") in ORDER_COLUMNS
        }
    return user._saved_columns


def invalid(code):
    raise ValueError(code)


def validate_filters(page, user, raw):
    if not isinstance(raw, dict):
        invalid("invalid_filters")
    spec = page_spec(page, user)
    fields = {field.key: field for field in spec.visible_fields(user)}
    for key, value in raw.items():
        if key not in fields:
            invalid("forbidden_filter")
        if fields[key].kind == "multichoice":
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                invalid("invalid_filters")
        elif not isinstance(value, str):
            invalid("invalid_filters")
    cleaned = spec.validate(user, raw)
    if page == "order_list":
        from order.order_list_access import visible_order_filters
        if cleaned.get("q") not in (None, "all") and cleaned["q"] not in dict(visible_order_filters(user)):
            invalid("forbidden_preset")
    def wire(value):
        if isinstance(value, tuple):
            return list(value)
        if isinstance(value, date):
            return value.isoformat()
        if isinstance(value, bool):
            return "true" if value else "false"
        return str(value) if isinstance(value, (int, Decimal)) else value
    return {key: wire(value) for key, value in cleaned.items()}


def validate_native(raw, page="order_list"):
    if page not in ("order_list", BAZAR_PAGE, FACTOR_PAGE, QUOTATION_PAGE, SKU_PAGE):
        raise PermissionDenied
    allowed_columns, allowed_sizes = {
        "order_list": (ORDER_COLUMNS, PAGE_SIZES),
        BAZAR_PAGE: (BAZAR_COLUMNS, BAZAR_PAGE_SIZES),
        FACTOR_PAGE: (FACTOR_COLUMNS, FACTOR_PAGE_SIZES),
        QUOTATION_PAGE: (QUOTATION_COLUMNS, QUOTATION_PAGE_SIZES),
        SKU_PAGE: (SKU_COLUMNS, SKU_PAGE_SIZES),
    }[page]
    if not isinstance(raw, dict) or set(raw) - {"search", "order", "length", "start", "columns"}:
        invalid("invalid_table_state")
    search, order, length, start, columns = (raw.get("search", ""), raw.get("order", []),
        raw.get("length", allowed_sizes[0]), raw.get("start", 0), raw.get("columns", {}))
    if not isinstance(search, str) or len(search) > 500 or "\x00" in search:
        invalid("invalid_search")
    if type(length) is not int or length not in allowed_sizes or type(start) is not int or not 0 <= start <= 100000:
        invalid("invalid_pagination")
    if length == -1:
        start = 0
    elif start % length:
        invalid("invalid_pagination")
    if not isinstance(order, list) or len(order) > 8:
        invalid("invalid_sort")
    # Keep the existing saved v1 name "id"; the browser may send "pk".
    # Reject aliases supplied twice rather than silently dropping a condition.
    seen = set()
    normalized_order = []
    for item in order:
        if not isinstance(item, list) or len(item) != 2 or not isinstance(item[0], str):
            invalid("invalid_sort")
        name = "id" if page not in (FACTOR_PAGE, QUOTATION_PAGE) and item[0] == "pk" else item[0]
        if name not in allowed_columns or item[1] not in ("asc", "desc") or name in seen:
            invalid("invalid_sort")
        seen.add(name)
        normalized_order.append([name, item[1]])
    if not isinstance(columns, dict) or len(columns) > 60:
        invalid("invalid_column_search")
    normalized_columns = {}
    for key, value in columns.items():
        name = "id" if page not in (FACTOR_PAGE, QUOTATION_PAGE) and key == "pk" else key
        if name not in allowed_columns or name in normalized_columns or not isinstance(value, str) or len(value) > 500 or "\x00" in value:
            invalid("invalid_column_search")
        normalized_columns[name] = value
    return {"search": search, "order": normalized_order, "length": length, "start": start, "columns": {k:v for k,v in normalized_columns.items() if v}}


def validate_state(page, user, raw, *, resolve=False, today=None):
    if not isinstance(raw, dict) or set(raw) != {"filters", "native", "relative"}:
        invalid("invalid_state")
    user = policy_user(user)
    filters = validate_filters(page, user, raw["filters"])
    native = validate_native(raw["native"], page)
    columns = native_columns(user, page) if native["order"] or native["columns"] else {}
    if any(name not in columns or not columns[name].get("orderable", True) for name, _ in native["order"]):
        invalid("forbidden_sort")
    if any(name not in columns or not columns[name].get("searchable", True) for name in native["columns"]):
        invalid("forbidden_column_search")
    relative = raw["relative"]
    if not isinstance(relative, dict) or set(relative) - (set(RELATIVE_FIELDS) if page == "order_list" else set()):
        invalid("invalid_date_policy")
    for group, policy in relative.items():
        if not isinstance(policy, dict) or set(policy) != {"preset", "calendar"} or policy["preset"] not in PRESETS or policy["calendar"] not in ("jalali", "gregorian"):
            invalid("invalid_date_policy")
        start, end = RELATIVE_FIELDS[group]
        if start not in filters or end not in filters or (group == "payment" and filters.get("payment_filter") != "date_range"):
            invalid("invalid_date_policy")
        low, high = date_range(policy["preset"], today or portal_today(), policy["calendar"])
        if resolve:
            filters.update({start: low.isoformat(), end: high.isoformat()})
    if resolve:
        filters = validate_filters(page, user, filters)
    return {"filters": filters, "native": native, "relative": relative}


def resolve_saved(page, user, row):
    if row.schema_version != SCHEMA_VERSION:
        invalid("unsupported_version")
    return validate_state(page, user, row.state, resolve=True)
