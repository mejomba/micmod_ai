"""Explicit, read-only SKU facet endpoint."""
import json
import logging

from django.core.exceptions import FieldError, PermissionDenied, RequestDataTooBig
from django.db import DatabaseError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from core.unified_filters import FilterAccessError, FilterValidationError
from .sku_facets import sku_facets
from .sku_stock_filters import StockUnavailable

MAX_BODY = 32768
logger = logging.getLogger(__name__)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key] = value
    return result


@never_cache
@require_POST
@csrf_protect
def sku_facets_api(request):
    if not request.user.is_authenticated or not request.user.is_active:
        return JsonResponse({"error": "forbidden"}, status=403)
    if request.content_type != "application/json":
        return JsonResponse({"error": "invalid_content_type"}, status=400)
    try:
        body = request.body
        if len(body) > MAX_BODY:
            return JsonResponse({"error": "payload_too_large"}, status=413)
        payload = json.loads(body, object_pairs_hook=unique_object)
        return JsonResponse(sku_facets(request, payload))
    except RequestDataTooBig:
        return JsonResponse({"error": "payload_too_large"}, status=413)
    except (PermissionDenied, FilterAccessError):
        return JsonResponse({"error": "forbidden"}, status=403)
    except StockUnavailable as exc:
        return JsonResponse({"error": "facet_unavailable", "fields": exc.errors}, status=503)
    except FilterValidationError as exc:
        return JsonResponse({"error": "invalid_filters", "fields": exc.errors}, status=400)
    except (ValueError, TypeError, OverflowError, RecursionError):
        return JsonResponse({"error": "invalid_payload"}, status=400)
    except (FieldError, DatabaseError):
        logger.exception("SKU facet query failed")
        return JsonResponse({"error": "facet_unavailable"}, status=503)
