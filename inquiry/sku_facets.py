"""Read-only SKU option counts; at most one stock evaluation per request."""
from copy import copy, deepcopy
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import QueryDict
from core.filter_facets import facet_members, count_members
from core.saved_filters import SKU_PAGE, native_columns, policy_user, validate_filters, validate_native
from .unified_sku_filters import PAGE, MARKER, sku_page, validate_native_date
from .sku_stock_filters import (
    STOCK_KEYS, MAX_CANDIDATES, evaluate_stock, stock_facts, matches_facts, stock_checks,
)

STOCK_GROUPS = STOCK_KEYS
FACET_GROUPS = ("technical_confirmed",) + STOCK_GROUPS
# Bound candidate x option work, before running reservation SQL. No false
# zeros or partial counts when this limit is exceeded.
MAX_FACET_MATCH_CHECKS = 5_000_000


def count_stock_facets(searched, stock, technical, fields, groups):
    include_technical = "technical_confirmed" in groups
    variants = []
    facets = {group: {"options": []} for group in groups}
    for group in groups:
        for value in fields[group].choices:
            candidate = stock if group == "technical_confirmed" else {**stock, group: value}
            if stock_checks(candidate):
                continue
            option = {"value": value, "count": 0}
            facets[group]["options"].append(option)
            variants.append((group, value, candidate, option))
    limit = min(MAX_CANDIDATES, MAX_FACET_MATCH_CHECKS // (len(variants) + 1))
    selection = evaluate_stock(searched, {}, include_unrepresented=True,
                               include_technical=include_technical, candidate_limit=limit)
    # Only represented warehouses can satisfy a positive presence/sign/
    # reserve condition. Unknown is the complement of representation.
    # Avoid candidate × all warehouses loops for the sparse stock snapshot.
    warehouse_options = {value: option for group, value, _, option in variants
                         if group == "stock_warehouse"}
    warehouse_values = dict(stock)
    warehouse_unknown = stock.get("stock_presence") == "unknown"
    unknown_eligible = 0
    non_warehouse_variants = [(g, v, candidate, option) for g, v, candidate, option in variants
                              if g != "stock_warehouse"]
    matched = 0
    for pk, rows in selection.rows_by_pk.items():
        rows = rows or ()
        all_facts = stock_facts(rows)
        by_warehouse = {f"wh_{row.code}": row for row in rows}
        facts_cache = {None: all_facts}

        def accepts(values):
            warehouse = values.get("stock_warehouse")
            if warehouse not in facts_cache:
                row = by_warehouse.get(warehouse)
                facts_cache[warehouse] = stock_facts((row,) if row is not None else (),
                                                     any_negative=all_facts.any_negative)
            return matches_facts(facts_cache[warehouse], values)

        flag = selection.technical_by_pk.get(pk)
        # When technical is not a requested group, it was already applied
        # in SQL. Otherwise omit it only for its own two options.
        technical_ok = not include_technical or not technical or flag == (technical == "yes")
        stock_ok = accepts(stock)
        if stock_ok and technical_ok:
            matched += 1
        if technical_ok and warehouse_options:
            if warehouse_unknown:
                # stock_checks rejects numeric/reserve/any-negative with
                # unknown, so every absent warehouse satisfies this variant.
                unknown_eligible += 1
                for warehouse in by_warehouse:
                    if warehouse in warehouse_options:
                        warehouse_options[warehouse]["count"] -= 1
            else:
                for warehouse in by_warehouse:
                    if warehouse in warehouse_options:
                        warehouse_values["stock_warehouse"] = warehouse
                        if accepts(warehouse_values):
                            warehouse_options[warehouse]["count"] += 1
        for group, value, candidate, option in non_warehouse_variants:
            if group == "technical_confirmed":
                ok = stock_ok and flag == (value == "yes")
            else:
                ok = technical_ok and accepts(candidate)
            if ok:
                option["count"] += 1
    if warehouse_unknown:
        for option in warehouse_options.values():
            option["count"] += unknown_eligible
    return matched, facets


def sku_facets(request, payload):
    from .views import SkuListDataTableView
    from extra_data.models import Item

    user = request.user
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    if (not isinstance(payload, dict) or set(payload) != {"version", "filters", "native", "groups"}
            or type(payload["version"]) is not int or payload["version"] != 1):
        raise ValueError("invalid_payload")
    policy = policy_user(user)
    filters = validate_filters(SKU_PAGE, policy, payload["filters"])
    mode = filters.pop("legacy_mode", "")
    if mode == "weight_percentage":
        raise ValueError("facet_mode_deferred")
    groups = payload["groups"]
    if (not isinstance(groups, list) or not groups or len(groups) > len(FACET_GROUPS)
            or any(not isinstance(g, str) or g not in FACET_GROUPS for g in groups)
            or len(set(groups)) != len(groups)):
        raise ValueError("invalid_groups")
    fields = {f.key: f for f in sku_page(policy).visible_fields(policy)}
    if any(group not in fields for group in groups):
        raise PermissionDenied
    stock = {k: v for k, v in filters.items() if k in STOCK_KEYS}
    if not stock and any(g in STOCK_GROUPS for g in groups):
        raise ValueError("facet_scope_deferred")
    raw_native = payload["native"]
    if not isinstance(raw_native, dict) or set(raw_native) - {"search", "columns", "date_from", "date_to"}:
        raise ValueError("invalid_native")
    dates = {key: validate_native_date(raw_native[key]) for key in ("date_from", "date_to")
             if key in raw_native}
    native = validate_native({key: value for key, value in raw_native.items() if key not in dates}, SKU_PAGE)
    allowed = native_columns(policy, SKU_PAGE)
    if any(name not in allowed or not allowed[name]["searchable"] for name in native["columns"]):
        raise PermissionDenied

    data = QueryDict("", mutable=True)
    data.update({MARKER: "1", "q": mode, "draw": "1", "start": "0", "length": "25",
                 "status_array": "[]", "search[value]": native["search"], "search[regex]": "false"})
    data.update(dates)
    req = copy(request)
    req.POST = data
    view = SkuListDataTableView()
    view.setup(req)
    # Use real role/mode definitions, including CEO native lookup behavior.
    view.initialize(req)
    names = [(d["name"], d) for d in view.column_specs if d.get("name") not in ("", "id", "pk", None)
             and d["searchable"]]
    data.update({"columns[0][name]": "pk", "columns[0][data]": "pk",
                 "columns[0][searchable]": "false", "columns[0][orderable]": "true",
                 "columns[0][search][value]": "", "columns[0][search][regex]": "false",
                 "order[0][column]": "0", "order[0][dir]": "asc"})
    for index, (name, definition) in enumerate(names, 1):
        prefix = "columns[%s]" % index
        data.update({prefix + "[name]": name, prefix + "[data]": name,
                     prefix + "[searchable]": "true",
                     prefix + "[orderable]": str(definition.get("orderable", definition.get("visible", True))).lower(),
                     prefix + "[search][value]": native["columns"].get(name, ""),
                     prefix + "[search][regex]": "false"})
    params = view.read_parameters(data)
    scoped = view._legacy_initial_queryset(mode, Item.objects.get_access_object(user))
    metadata = {k: v for k, v in filters.items() if k not in STOCK_KEYS}
    projected = {k: v for k, v in metadata.items() if k not in groups}
    scoped = PAGE.apply_predicates(policy, scoped, projected)
    searched = view.filter_queryset(deepcopy(params), scoped).prefetch_related(None)
    facets = {}
    if not stock:
        members = facet_members(searched)
        field = fields["technical_confirmed"]
        counts = members.aggregate(**{v: Count("pk", filter=field.predicate(v, policy), distinct=True)
                                       for v in field.choices})
        facets["technical_confirmed"] = {"options": [{"value": v, "count": counts[v]} for v in field.choices]}
        matched = count_members(PAGE.apply_predicates(policy, members,
            {k: v for k, v in metadata.items() if k in groups}))
    else:
        matched, facets = count_stock_facets(searched, stock, metadata.get("technical_confirmed"),
                                              fields, groups)
    return {"version": 1, "page": SKU_PAGE, "matched_count": matched, "facets": facets}
