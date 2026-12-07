"""Read-only aggregation helpers over a caller-provided, authorized queryset.

Only server-owned field names may reach these helpers. Never pass user
input as an ORM lookup. The identity subquery retains existing predicates
(including HAVING) and removes ordering and duplicate join rows.
"""
from django.db.models import Count, Subquery


def distinct_ids(queryset):
    if queryset.query.is_sliced:
        raise ValueError("Facets require an unpaginated queryset")
    return queryset.order_by().values("pk").distinct()


def facet_members(queryset):
    """Re-group unique authorized members, without inheriting join fan-out."""
    return queryset.model._default_manager.filter(
        pk__in=Subquery(distinct_ids(queryset))
    ).order_by()


def grouped_counts(queryset, field):
    return dict(queryset.order_by().values_list(field).annotate(
        count=Count("pk", distinct=True)
    ))


def count_members(queryset):
    return distinct_ids(queryset).count()
