"""Read-only facet projections for the main Quotation list."""
from copy import copy, deepcopy
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import QueryDict
from core.filter_facets import count_members, facet_members
from core.saved_filters import QUOTATION_PAGE, native_columns, policy_user, validate_filters, validate_native
from core.unified_filters import FilterValidationError
from core.saved_filter_dates import portal_today
from .unified_quotation_filters import FACET_GROUPS, MARKER, PAGE, period_bounds


def quotation_facets(request, payload):
    from .views import QuotationListDatatable

    user = request.user
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    if (not isinstance(payload, dict) or set(payload) != {"version", "filters", "native", "groups"}
            or type(payload["version"]) is not int or payload["version"] != 1):
        raise ValueError("invalid_payload")
    policy = policy_user(user)
    filters = validate_filters(QUOTATION_PAGE, policy, payload["filters"])
    mode = filters.pop("legacy_mode", "")
    # Resolve relative dates once for all projections in this request.
    today = portal_today()
    for prefix in ("created", "expiration"):
        period = filters.pop(prefix + "_period", None)
        if period:
            low, high = period_bounds(period, today)
            filters.update({prefix + "_from": low.isoformat(), prefix + "_to": high.isoformat()})
    raw = payload["native"]
    if not isinstance(raw, dict) or set(raw) - {"search", "columns"}:
        raise ValueError("invalid_native")
    native = validate_native(raw, QUOTATION_PAGE)
    columns = native_columns(policy, QUOTATION_PAGE)
    if any(name not in columns or not columns[name]["searchable"] for name in native["columns"]):
        raise PermissionDenied
    groups = payload["groups"]
    if (not isinstance(groups, list) or not groups or len(groups) > len(FACET_GROUPS)
            or any(not isinstance(g, str) or g not in FACET_GROUPS for g in groups)
            or len(set(groups)) != len(groups)):
        raise ValueError("invalid_groups")
    fields = {field.key: field for field in PAGE.visible_fields(policy)}
    if any(group not in fields for group in groups):
        raise PermissionDenied

    # Reuse the exact marked scope and native DataTables search, once.
    # This is intentionally a prospective authorized count when the table
    # itself is in the older unmarked, potentially wider list mode.
    data = QueryDict("", mutable=True)
    data.update({MARKER: "1", "q": mode, "draw": "1", "start": "0", "length": "6",
                 "search[value]": native["search"], "search[regex]": "false"})
    names = ["pk"] + [name for name in native["columns"] if name != "pk"]
    for index, name in enumerate(names):
        column = columns[name]
        prefix = "columns[%s]" % index
        wire = column["wire_name"]
        data.update({prefix + "[name]": wire, prefix + "[data]": wire,
                     prefix + "[searchable]": str(column["searchable"]).lower(),
                     prefix + "[orderable]": str(column["orderable"]).lower(),
                     prefix + "[search][value]": native["columns"].get(name, ""),
                     prefix + "[search][regex]": "false"})
    data.update({"order[0][column]": "0", "order[0][dir]": "asc"})
    req = copy(request)
    req.POST = data
    view = QuotationListDatatable()
    view.setup(req)
    view.initialize(req)
    params = view.read_parameters(data)
    scoped = view.get_initial_queryset(req)
    if view.quotation_filter_errors:
        raise FilterValidationError(view.quotation_filter_errors)
    members = facet_members(view.filter_queryset(deepcopy(params), scoped).prefetch_related(None))

    # All registered conditions here are direct fields, so intersecting the
    # unique searched IDs with these predicates is equivalent to table AND
    # filtering before native search. Remove only the facet's own condition.
    facets = {}
    for group in groups:
        projected = {key: value for key, value in filters.items() if key != group}
        qs = PAGE.apply_predicates(policy, members, projected)
        field = fields[group]
        counts = qs.aggregate(**{
            value: Count("pk", filter=field.predicate(value, policy), distinct=True)
            for value in field.choices
        })
        facets[group] = {"options": [{"value": value, "count": counts[value]}
                                     for value in field.choices]}
    return {"version": 1, "page": QUOTATION_PAGE,
            "matched_count": count_members(PAGE.apply_predicates(policy, members, filters)),
            "facets": facets}
