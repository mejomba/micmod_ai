"""Standalone Bazar facets reuse the exact table search and authorized scope."""
from copy import copy, deepcopy
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import QueryDict
from core.filter_facets import count_members, facet_members
from core.saved_filters import BAZAR_PAGE, native_columns, validate_filters, validate_native
from core.unified_filters import FilterValidationError
from .unified_bazar_filters import FACET_GROUPS, MARKER, PAGE


def bazar_facets(request, payload):
    from .views import BazarOrderDataTableListView
    user = request.user
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    if (not isinstance(payload, dict) or set(payload) != {"version", "filters", "native", "groups"}
            or type(payload["version"]) is not int or payload["version"] != 1):
        raise ValueError("invalid_payload")
    filters = validate_filters(BAZAR_PAGE, user, payload["filters"])
    # The validated legacy choice is compatibility metadata, not a facet.
    filters.pop("legacy_mode", None)
    raw = payload["native"]
    if not isinstance(raw, dict) or set(raw) - {"search", "columns"}:
        raise ValueError("invalid_native")
    native = validate_native(raw, BAZAR_PAGE)
    columns = native_columns(user, BAZAR_PAGE)
    if any(name not in columns or not columns[name]["searchable"] for name in native["columns"]):
        raise PermissionDenied
    groups = payload["groups"]
    if (not isinstance(groups, list) or not groups or len(groups) > len(FACET_GROUPS)
            or any(not isinstance(g, str) or g not in FACET_GROUPS for g in groups)
            or len(set(groups)) != len(groups)):
        raise ValueError("invalid_groups")
    data = QueryDict("", mutable=True)
    data.update({MARKER: "1", "draw": "1", "start": "0", "length": "10",
                 "search[value]": native["search"], "search[regex]": "false"})
    names = ["id"] + [name for name in native["columns"] if name != "id"]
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
    for key, value in filters.items():
        data["uf." + key] = value
    req = copy(request)
    req.POST = data
    view = BazarOrderDataTableListView()
    view.setup(req)
    view.initialize(req)
    params = view.read_parameters(data)
    def queryset(excluded=None):
        projected = data.copy()
        if excluded:
            projected.pop("uf." + excluded, None)
        projected_request = copy(req)
        projected_request.POST = projected
        local_view = copy(view)
        local_view.setup(projected_request)
        qs = local_view.get_initial_queryset(projected_request)
        if local_view.bazar_filter_errors:
            raise FilterValidationError(local_view.bazar_filter_errors)
        return local_view.filter_queryset(deepcopy(params), qs).prefetch_related(None)
    fields = {field.key: field for field in PAGE.visible_fields(user)}
    facets = {}
    for group in groups:
        field = fields[group]
        members = facet_members(queryset(group))
        counts = members.aggregate(**{
            value: Count("pk", filter=field.predicate(value, user), distinct=True)
            for value in field.choices
        })
        facets[group] = {"options": [{"value": value, "count": counts[value]}
                                     for value in field.choices]}
    return {"version": 1, "page": BAZAR_PAGE,
            "matched_count": count_members(queryset()), "facets": facets}
