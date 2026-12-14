"""Read-only staging endpoints for 6D-2; no connection to legacy bulk actions."""
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from core.unified_filters import FilterAccessError, FilterValidationError
from extra_data.models import Item
from .unified_sku_filters import (
    MARKER, PAGE_SIZES, sku_page, validate_request, preview_window, filtered_queryset,
)

# Explicit projection of existing visible catalog columns only. No PK payload,
# cost aggregates, stock/reserve HTML, row details or model serialization.
ROW_FIELDS = ("sku", "part_number", "parent__sku", "brand__title",
              "sale_group__title", "purchase_group__title", "package",
              "package2__title", "sepidar_id_0")


def forbidden():
    return JsonResponse({"filter_errors": {"_": "forbidden"}}, status=403)


@never_cache
@require_GET
def sku_filter_schema(request):
    try:
        schema = sku_page(request.user).schema(request.user)
    except FilterAccessError:
        return forbidden()
    return JsonResponse({"schema": schema, "marker": MARKER,
                         "page_sizes": list(PAGE_SIZES), "default_mode": ""})


@never_cache
@require_POST
@csrf_protect
def sku_filter_preview(request):
    # Import locally to avoid a views/urls import cycle.
    from .views import SkuListDataTableView
    try:
        mode, raw = validate_request(request.user, request.POST)
        start, length = preview_window(request.POST)
        scope = Item.objects.get_access_object(request.user)
        queryset = filtered_queryset(request.user, scope, mode, raw,
                                     SkuListDataTableView()._legacy_initial_queryset)
    except FilterAccessError:
        return forbidden()
    except FilterValidationError as exc:
        return JsonResponse({"filter_errors": exc.errors}, status=400)

    # Same stock_summary ordering as the legacy list, deterministic PK tie
    # break for this preview only. Does not refresh or render stock quantities.
    total = queryset.count()
    rows = list(queryset.order_by("-total_quantity", "pk").values(*ROW_FIELDS)[start:start + length])
    return JsonResponse({"count": total, "start": start, "length": length,
                         "mode": mode, "rows": rows})
