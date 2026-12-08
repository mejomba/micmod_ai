"""Query-shape optimizations for the order-list paginator and bounded page.

The original authorized/filter/sort queryset remains the source of truth.
Do not use these helpers for changing membership or business calculations.
"""
from django.db.models import Prefetch, QuerySet

from core.filter_facets import count_members


# Each of these annotations is a deterministic scalar of one Order row.
# Unknown annotations or grouped/HAVING queries retain the library count.
DISPLAY_ANNOTATIONS = frozenset({
    "estimated_arrive_date", "forecast_initial_at", "forecast_source_code",
    "forecast_status_code", "forecast_delay", "list_order_currency_title",
})
SPLIT_ROOTS = frozenset({"item", "item_trade", "qi", "creator_user", "trade_user"})


def narrow_list_count(queryset):
    """Return exact distinct identity count, or None for the legacy path."""
    if not isinstance(queryset, QuerySet):
        return None
    query = queryset.query
    if (query.is_sliced or not query.distinct or query.distinct_fields
            or query.group_by is not None or query.combinator
            or query.values_select or query.extra or query.extra_tables
            or query.select_for_update
            or not set(query.annotations).issubset(DISPLAY_ANNOTATIONS)):
        return None
    # values('pk') removes display-only SELECT expressions, not predicates.
    # In particular forecast subqueries still survive in WHERE when needed.
    return count_members(queryset)


def related_paths(tree, prefix=""):
    for name, children in tree.items():
        path = prefix + name
        if children:
            yield from related_paths(children, path + "__")
        else:
            yield path


def split_list_joins(queryset):
    """Replace selected forward FK join branches with page-local prefetches.

    Called after slicing and full-field hydration, so no change to filters,
    annotations, pagination, ordering or distinct semantics for valid FK data.
    Preserve every nested library-selected relation and existing prefetch.
    Use base managers, as forward relations/select_related do, rather than
    filtering out related soft-deleted objects.
    """
    tree = queryset.query.select_related
    if not isinstance(tree, dict):
        return queryset
    retained = {}
    prefetches = []
    existing = [p if isinstance(p, str) else p.prefetch_through
                for p in queryset._prefetch_related_lookups]
    for root, children in tree.items():
        if root not in SPLIT_ROOTS or any(
                p == root or p.startswith(root + "__") for p in existing):
            retained[root] = children
            continue
        field = queryset.model._meta.get_field(root)
        if not field.concrete or not field.many_to_one:
            retained[root] = children
            continue
        related = field.remote_field.model._base_manager.db_manager(queryset.db).all().order_by()
        paths = list(related_paths(children))
        if paths:
            related = related.select_related(*paths)
        prefetches.append(Prefetch(root, queryset=related))
    if not prefetches:
        return queryset
    result = queryset.select_related(None)
    paths = list(related_paths(retained))
    if paths:
        result = result.select_related(*paths)
    return result.prefetch_related(*prefetches)
