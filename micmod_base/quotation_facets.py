"""Read-only facet projections for the main Quotation list."""
from copy import copy, deepcopy
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import QueryDict
from core.filter_facets import facet_members
from core.saved_filters import QUOTATION_PAGE, native_columns, policy_user, validate_filters, validate_native
from core.unified_filters import FilterValidationError
from core.saved_filter_dates import portal_today
from .unified_quotation_filters import FACET_GROUPS, MODE_FACET_CHOICES, MARKER, PAGE, period_bounds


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
    if any(group != "legacy_mode" and group not in fields for group in groups):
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
    def members_for_mode(value):
        # q is a scope selector, not a direct field. Re-evaluate the exact
        # marked authorization for each requested alternative (including
        # trade intersection); never count outside that scope.
        req = copy(request)
        req.POST = data.copy()
        req.POST["q"] = value
        view = QuotationListDatatable()
        view.setup(req)
        view.initialize(req)
        params = view.read_parameters(req.POST)
        scoped = view._quotation_filter_scope(req)
        if view.quotation_filter_errors:
            raise FilterValidationError(view.quotation_filter_errors)
        return facet_members(view.filter_queryset(deepcopy(params), scoped).prefetch_related(None))

    members = members_for_mode(mode)

    # All registered conditions here are direct fields, so intersecting the
    # unique searched IDs with these predicates is equivalent to table AND
    # filtering before native search. Remove only the facet's own condition.
    # Resolve each projection to a trusted Q; all these predicates are
    # direct fields. Count all options in a single aggregate over unique
    # authorized members, rather than evaluating the scope for each group.
    cleaned = PAGE.validate(policy, filters)
    predicates = {key: fields[key].predicate(value, policy)
                  for key, value in cleaned.items()}
    def condition(exclude=None):
        result = Q()
        for key, predicate in predicates.items():
            if key != exclude:
                result &= predicate
        return result

    aggregates = {"matched": Count("pk", filter=condition())}
    direct_groups = [group for group in groups if group != "legacy_mode"]
    for group in direct_groups:
        base = condition(group)
        for value in fields[group].choices:
            aggregates[group + "__" + value] = Count(
                "pk", filter=base & fields[group].predicate(value, policy))
    counts = members.aggregate(**aggregates)
    facets = {group: {"options": [
        {"value": value, "count": counts[group + "__" + value]}
        for value in fields[group].choices]} for group in direct_groups}
    if "legacy_mode" in groups:
        # Keep all additive conditions and native search; replace only q.
        # Reuse the current matched count when its mode is requested.
        facets["legacy_mode"] = {"options": [
            {"value": value, "count": counts["matched"] if value == mode else
                members_for_mode(value).filter(condition()).count()}
            for value in MODE_FACET_CHOICES]}
    return {"version": 1, "page": QUOTATION_PAGE,
            "matched_count": counts["matched"], "facets": facets}
