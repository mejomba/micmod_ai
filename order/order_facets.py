"""Order-list facet adapter; no new business predicates or data writes."""
from copy import copy, deepcopy

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Subquery
from django.http import QueryDict
from django.utils import timezone

from core.filter_facets import count_members, distinct_ids, facet_members, grouped_counts
from core.saved_filters import native_columns, page_spec, policy_user, validate_filters, validate_native
from core.unified_filters import FilterAccessError, FilterValidationError
from .forecast_presentation import STATUSES, annotate_order_forecasts
from .order_list_access import can_view_order_payments, visible_order_filters
from .trade_payment_filters import apply_payment_filter
from .unified_order_filters import MARKER, STAGES, project_order_filter_data

GROUPS = ("q", "expert", "stage", "forecast_status", "forecast_date_presence", "payment")
QUICK_Q = frozenset(("all", "active", "is_force_order", "cancel_request",
                     "has_error", "has_customer_prepaid", "my_orders",
                     "need_sale_admin_confirmation"))
PAYMENT_MODES = ("scheduled", "overdue", "today")
EXPERT_LIMIT = 50
MAX_EXPERT_SEARCH = 100


def available_groups(user, filters):
    groups = ["expert"]
    if visible_order_filters(user):
        groups.append("q")
    if filters.get("filter_type") == "specific_expert":
        groups.append("stage")
    if user.base_group != "bazar":
        groups.extend(("forecast_status", "forecast_date_presence"))
    if can_view_order_payments(user):
        groups.append("payment")
    return [group for group in GROUPS if group in groups]


def validate_payload(user, payload):
    """Accept only a versioned filter snapshot and name-keyed native search."""
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        raise PermissionDenied("forbidden")
    policy = policy_user(user)
    page_spec("order_list", policy)
    if (not isinstance(payload, dict) or set(payload) - {
            "version", "filters", "native", "groups", "expert_search"}
            or type(payload.get("version")) is not int or payload["version"] != 1
            or not {"filters", "native", "groups"}.issubset(payload)):
        raise ValueError("invalid_payload")
    filters = validate_filters("order_list", policy, payload["filters"])
    raw_native = payload["native"]
    if not isinstance(raw_native, dict) or set(raw_native) - {"search", "columns"}:
        raise ValueError("invalid_native")
    native = validate_native(raw_native)
    columns = native_columns(policy)
    if any(name not in columns or not columns[name].get("searchable", True)
           for name in native["columns"]):
        raise PermissionDenied("forbidden_column_search")
    groups = payload["groups"]
    if (not isinstance(groups, list) or not 1 <= len(groups) <= len(GROUPS)
            or any(not isinstance(group, str) or group not in GROUPS for group in groups)
            or len(set(groups)) != len(groups)):
        raise ValueError("invalid_groups")
    available = available_groups(policy, filters)
    if any(group not in available for group in groups):
        raise PermissionDenied("forbidden_facet")
    search = payload.get("expert_search", "")
    if (not isinstance(search, str) or len(search) > MAX_EXPERT_SEARCH
            or "\x00" in search or (search and "expert" not in groups)):
        raise ValueError("invalid_expert_search")
    return filters, native, groups, search.strip(), available


def wire_data(filters, native, columns):
    """Generate DataTables transport server-side; never trust client indices,
    searchable flags, regex, order or arbitrary column paths.
    """
    data = QueryDict("", mutable=True)
    data[MARKER] = "1"
    for key, value in filters.items():
        data.setlist(key, value if isinstance(value, list) else [value])
    data.update({"draw": "1", "start": "0", "length": "10",
                 "search[value]": native["search"], "search[regex]": "false"})
    # The existing library uses the view's searchable definitions for global
    # search. Only requested named column searches need transport entries.
    names = ["order_number"] + [name for name in native["columns"] if name != "order_number"]
    for index, name in enumerate(names):
        column = columns[name]
        prefix = "columns[%s]" % index
        wire_name = column["wire_name"]
        data.update({prefix + "[name]": wire_name,
                     prefix + "[data]": wire_name,
                     prefix + "[searchable]": "true" if column.get("searchable", True) else "false",
                     prefix + "[orderable]": "true" if column.get("orderable", True) else "false",
                     prefix + "[search][value]": native["columns"].get(name, ""),
                     prefix + "[search][regex]": "false"})
    data.update({"order[0][column]": "0", "order[0][dir]": "asc"})
    return data


class OrderFacetEngine:
    def __init__(self, request, payload):
        from .views import OrderDataTableListView

        self.request = request
        self.user = request.user
        if not getattr(self.user, "is_authenticated", False) or not getattr(self.user, "is_active", False):
            raise PermissionDenied("forbidden")
        self.policy = policy_user(self.user)
        self.filters, native, self.groups, self.search, self.available = validate_payload(
            self.policy, payload
        )
        self.data = wire_data(self.filters, native, native_columns(self.policy))
        self.view_class = OrderDataTableListView
        self.today = timezone.localdate()
        self._querysets = {}
        # The native searches and column definitions do not change between
        # projections. Initialize once; clone the prepared view for each query
        # to keep payment/error metadata isolated. The original model user is
        # retained for FK predicates (my orders) and permission group checks.
        self._native_view = None
        self._native_params = None

    def queryset(self, data):
        # Reuse the exact existing view and native filter phase (no sorting,
        # pagination, rendering, payment summary or row prefetch evaluation).
        key = data.urlencode()
        if key not in self._querysets:
            request = copy(self.request)
            request.POST = data
            if self._native_view is None:
                native_request = copy(self.request)
                native_request.POST = self.data
                native_view = self.view_class()
                native_view.setup(native_request)
                native_view.initialize(native_request)
                self._native_params = native_view.read_parameters(self.data)
                native_view._order_filter_policy = self.policy
                self._native_view = native_view
            view = copy(self._native_view)
            view.setup(request)
            params = deepcopy(self._native_params)
            qs = view.get_initial_queryset(request)
            if view.unified_filter_errors:
                raise FilterValidationError(view.unified_filter_errors)
            if getattr(view, "payment_filter_error", ""):
                raise ValueError("invalid_payment_filter")
            self._querysets[key] = view.filter_queryset(params, qs).prefetch_related(None)
        return self._querysets[key]

    def projected(self, group):
        return project_order_filter_data(self.policy, self.data, group)

    def members(self, group):
        return facet_members(self.queryset(self.projected(group)))

    @staticmethod
    def options(keys, counts):
        return [{"value": key, "count": counts.get(key, 0)} for key in keys]

    def quick_counts(self):
        projected = self.projected("q")
        visible = [key for key, _ in visible_order_filters(self.policy)]
        options = []
        for key in visible:
            if key not in QUICK_Q:
                continue
            data = projected.copy()
            data["q"] = key
            options.append({"value": key, "count": count_members(self.queryset(data))})
        return {"options": options, "deferred": [key for key in visible if key not in QUICK_Q]}

    def expert_counts(self):
        members = self.members("expert")
        # Only expose active trade-role experts assigned to at least one order
        # in the existing authorized base scope. Keep zero counts within that
        # catalog. Office takes precedence over trade in User.base_group.
        view = self.view_class()
        view.setup(self.request)
        view._order_filter_policy = self.policy
        scoped = view._order_scope(self.request).order_by().values("trade_user_id").distinct()
        catalog = get_user_model().objects.filter(
            is_active=True, groups__name__in=("trade_user", "trade_admin"),
            pk__in=Subquery(scoped),
        ).exclude(groups__name__in=("office", "office_admin")).order_by("username", "pk").distinct()
        matches = catalog
        if self.search:
            condition = Q(username__icontains=self.search)
            if self.search.isascii() and self.search.isdigit() and len(self.search) <= 19:
                number = int(self.search)
                if 0 < number <= 9223372036854775807:
                    condition |= Q(pk=number)
            matches = matches.filter(condition)
        rows = list(matches.values_list("pk", "username")[:EXPERT_LIMIT + 1])
        more = len(rows) > EXPERT_LIMIT
        rows = rows[:EXPERT_LIMIT]
        selected = self.filters.get("filter_value")
        unavailable = False
        if selected and int(selected) not in {pk for pk, _ in rows}:
            row = catalog.filter(pk=int(selected)).values_list("pk", "username").first()
            if row:
                rows.append(row)
            else:
                unavailable = True
        counts = grouped_counts(members.filter(trade_user_id__in=[pk for pk, _ in rows]),
                                "trade_user_id")
        return {"options": [{"value": str(pk), "label": name, "count": counts.get(pk, 0)}
                            for pk, name in rows],
                "has_more": more, "limit": EXPERT_LIMIT, "selected_unavailable": unavailable,
                "all_count": members.count(),
                "assigned_to_me_count": members.filter(trade_user_id=self.user.pk).count()}

    def stage_counts(self):
        counts = grouped_counts(self.members("stage"), "last_work_flow__current_state_name")
        return {"options": self.options(STAGES, counts)}

    def forecast_status_counts(self):
        qs = annotate_order_forecasts(self.members("forecast_status"))
        counts = grouped_counts(qs, "forecast_status_code")
        # The existing missing filter is specifically SQL NULL.
        counts["missing"] = counts.get(None, 0)
        return {"options": self.options(STATUSES, counts)}

    def forecast_presence_counts(self):
        qs = annotate_order_forecasts(self.members("forecast_date_presence"))
        # Retain active range bounds; no_date is zero when a range is active.
        from django.db.models import Count
        counts = qs.aggregate(
            has_date=Count("pk", filter=Q(estimated_arrive_date__isnull=False)),
            no_date=Count("pk", filter=Q(estimated_arrive_date__isnull=True)),
        )
        return {"options": self.options(("has_date", "no_date"), counts)}

    def payment_counts(self):
        members = self.members("payment")
        return {"options": [
            {"value": mode, "count": apply_payment_filter(
                members, mode, None, None, self.today).count()}
            for mode in PAYMENT_MODES
        ]}

    def run(self):
        handlers = {"q": self.quick_counts, "expert": self.expert_counts,
                    "stage": self.stage_counts, "forecast_status": self.forecast_status_counts,
                    "forecast_date_presence": self.forecast_presence_counts,
                    "payment": self.payment_counts}
        return {"version": 1, "page": "order_list", "as_of": self.today.isoformat(),
                "matched_count": count_members(self.queryset(self.data)),
                "available_groups": self.available,
                "facets": {group: handlers[group]() for group in self.groups}}
