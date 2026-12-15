"""Read-only SKU option counts; at most one stock evaluation per request."""
from copy import copy, deepcopy
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import QueryDict
from core.filter_facets import facet_members, count_members
from core.saved_filters import SKU_PAGE, native_columns, policy_user, validate_filters, validate_native
from .unified_sku_filters import PAGE, MARKER, sku_page
from .sku_stock_filters import STOCK_KEYS, evaluate_stock, matches, stock_checks

STOCK_GROUPS = ("stock_sepidar", "stock_free", "stock_reserved", "stock_presence", "stock_any_negative")
FACET_GROUPS = ("technical_confirmed",) + STOCK_GROUPS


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
    if (stock and any(g not in STOCK_GROUPS for g in groups)) or (
            not stock and any(g in STOCK_GROUPS for g in groups)):
        raise ValueError("facet_scope_deferred")
    raw_native = payload["native"]
    if not isinstance(raw_native, dict) or set(raw_native) - {"search", "columns"}:
        raise ValueError("invalid_native")
    native = validate_native(raw_native, SKU_PAGE)
    allowed = native_columns(policy, SKU_PAGE)
    if any(name not in allowed or not allowed[name]["searchable"] for name in native["columns"]):
        raise PermissionDenied

    data = QueryDict("", mutable=True)
    data.update({MARKER: "1", "q": mode, "draw": "1", "start": "0", "length": "25",
                 "status_array": "[]", "search[value]": native["search"], "search[regex]": "false"})
    req = copy(request)
    req.POST = data
    view = SkuListDataTableView()
    view.setup(req)
    # Use real role/mode definitions, including CEO native lookup behavior.
    definitions = view.get_column_defs(req)
    names = [(d["name"], d) for d in definitions if d.get("name") and d["name"] != "id"
             and d.get("searchable", d.get("visible", True))]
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
    view.initialize(req)
    params = view.read_parameters(data)
    scoped = view._legacy_initial_queryset(mode, Item.objects.get_access_object(user))
    metadata = {k: v for k, v in filters.items() if k not in STOCK_KEYS}
    projected = metadata if stock else {k: v for k, v in metadata.items() if k not in groups}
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
        selection = evaluate_stock(searched, {}, include_unrepresented=True)
        rows = selection.rows_by_pk.values()
        matched = sum(matches(row, stock) for row in rows)
        for group in groups:
            options = []
            for value in fields[group].choices:
                candidate = {**stock, group: value}
                if stock_checks(candidate):
                    continue
                options.append({"value": value, "count": sum(matches(row, candidate) for row in rows)})
            facets[group] = {"options": options}
    return {"version": 1, "page": SKU_PAGE, "matched_count": matched, "facets": facets}
