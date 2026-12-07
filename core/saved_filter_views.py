"""Owner-scoped JSON API for explicitly registered saved-filter pages."""
import json
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from .saved_filter_models import SavedFilter, SavedFilterPageState
from .saved_filters import SCHEMA_VERSION, page_spec, policy_user, resolve_saved, validate_state
from .unified_filters import FilterAccessError, FilterValidationError

MAX_VIEWS = 50
MAX_RECIPIENTS = 20
MAX_BODY = 65536


def response(payload, status=200):
    return JsonResponse(payload, status=status)


def valid_name(value):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 120 or "\x00" in value:
        raise ValueError("invalid_name")
    return value.strip()


def get_row(user, page, value, owned=False):
    if not isinstance(value, str) or not value.isascii() or not value.isdigit() or len(value) > 19 or not 0 < int(value) <= 9223372036854775807:
        raise SavedFilter.DoesNotExist
    scope = Q(owner=user) if owned else Q(owner=user) | Q(recipients=user)
    return SavedFilter.objects.filter(scope, page=page, pk=int(value)).distinct().get()


def metadata(row, user, page):
    owned = row.owner_id == user.pk
    try:
        resolve_saved(page, user, row)
        valid = True
    except (ValueError, TypeError, OverflowError, PermissionError, PermissionDenied, FilterValidationError):
        if not owned:
            return None
        valid = False
    return {"id": str(row.pk), "name": row.name, "owned": owned, "valid": valid,
            "favorite": owned and row.is_favorite, "pinned": owned and row.is_pinned,
            "default": owned and row.is_default,
            "recipients": [u.username for u in row.recipients.all()] if owned else []}


def page_state(user, page):
    return SavedFilterPageState.objects.get_or_create(owner=user, page=page)[0]


def catalog(user, page, policy=None):
    rows = SavedFilter.objects.filter(Q(owner=user) | Q(recipients=user), page=page).distinct().prefetch_related("recipients").order_by("-is_pinned", "-is_favorite", "name", "pk")
    own, shared = [], []
    policy = policy or policy_user(user)
    for row in rows:
        item = metadata(row, policy, page)
        if item:
            (own if item["owned"] else shared).append(item)
    pref = SavedFilterPageState.objects.filter(owner=user, page=page).first()
    recent = pref.recent_ids if pref and isinstance(pref.recent_ids, list) else []
    recent = [item for key in recent[:10] for item in own + shared if item["id"] == key and item["valid"]]
    return {"views": own + shared, "recent": [x["id"] for x in recent]}


def initial_state(user, page, policy=None):
    policy = policy or policy_user(user)
    warning = False
    last = None
    pref = SavedFilterPageState.objects.filter(owner=user, page=page).first()
    if pref and pref.state:
        try:
            if pref.schema_version != SCHEMA_VERSION:
                raise ValueError("unsupported_version")
            last = validate_state(page, policy, pref.state)
        except (ValueError, TypeError, OverflowError, PermissionError, PermissionDenied, FilterValidationError):
            warning = True
    default = SavedFilter.objects.filter(owner=user, page=page, is_default=True).first()
    if default:
        try:
            return {"state": resolve_saved(page, policy, default), "id": str(default.pk), "source": "default",
                    "last": last, "warning": warning}
        except (ValueError, TypeError, OverflowError, PermissionError, PermissionDenied, FilterValidationError):
            warning = True
    return {"state": last, "source": "last" if last is not None else None, "last": last, "warning": warning}


def validate_recipients(row_state, user, page, usernames):
    if not isinstance(usernames, list) or len(usernames) > MAX_RECIPIENTS or any(not isinstance(x, str) or not x or len(x) > 150 or "\x00" in x for x in usernames):
        raise ValueError("invalid_recipients")
    if len(set(usernames)) != len(usernames):
        raise ValueError("invalid_recipients")
    users = list(get_user_model().objects.filter(username__in=usernames, is_active=True).exclude(pk=user.pk))
    if len(users) != len(usernames):
        raise ValueError("invalid_recipients")
    for recipient in users:
        validate_state(page, recipient, row_state, resolve=True)
    return users


def new_row(user, page, name, state):
    if SavedFilter.objects.filter(owner=user, page=page).count() >= MAX_VIEWS:
        raise ValueError("view_limit")
    return SavedFilter.objects.create(owner=user, page=page, name=valid_name(name), state=state, schema_version=SCHEMA_VERSION)


@never_cache
@require_http_methods(["GET", "POST"])
@csrf_protect
def saved_filter_api(request, page):
    user = request.user
    try:
        policy = policy_user(user) if user.is_authenticated and user.is_active else user
        page_spec(page, policy)
    except (PermissionDenied, PermissionError):
        return response({"error": "forbidden"}, 403)
    if request.method == "GET":
        return response({**catalog(user, page, policy), "initial": initial_state(user, page, policy), "version": SCHEMA_VERSION})
    try:
        if len(request.body) > MAX_BODY:
            raise ValueError("payload_too_large")
        data = json.loads(request.body)
        if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != SCHEMA_VERSION:
            raise ValueError("unsupported_version")
        action = data.get("action")
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=user.pk)
            if action == "remember":
                state = validate_state(page, policy, data.get("state"))
                state["relative"] = {}
                pref = page_state(user, page)
                if pref.state != state or pref.schema_version != SCHEMA_VERSION:
                    pref.state, pref.schema_version = state, SCHEMA_VERSION
                    pref.save(update_fields=["state", "schema_version", "updated_at"])
                return response({"ok": True})
            if action == "create":
                state = validate_state(page, policy, data.get("state"))
                row = new_row(user, page, data.get("name"), state)
            elif action in ("load", "duplicate"):
                source = get_row(user, page, data.get("id"))
                state = resolve_saved(page, policy, source)
                if action == "load":
                    pref = page_state(user, page)
                    old = pref.recent_ids if isinstance(pref.recent_ids, list) else []
                    pref.recent_ids = [str(source.pk)] + [x for x in old if x != str(source.pk)][:9]
                    pref.save(update_fields=["recent_ids", "updated_at"])
                    return response({"state": state, "id": str(source.pk), **catalog(user, page, policy)})
                row = new_row(user, page, data.get("name"), state)
            elif action in ("update", "rename", "delete", "default", "favorite", "pin", "share"):
                row = get_row(user, page, data.get("id"), owned=True)
                if action == "delete":
                    row.delete()
                    return response(catalog(user, page, policy))
                if action == "update":
                    state = validate_state(page, policy, data.get("state"))
                    for recipient in row.recipients.all():
                        validate_state(page, recipient, state, resolve=True)
                    row.state, row.schema_version = state, SCHEMA_VERSION
                    row.name = valid_name(data.get("name", row.name))
                    row.save()
                elif action == "rename":
                    row.name = valid_name(data.get("name"))
                    row.save(update_fields=["name", "updated_at"])
                elif action == "share":
                    recipients = validate_recipients(row.state, user, page, data.get("recipients"))
                    if recipients:
                        resolve_saved(page, policy, row)
                    row.recipients.set(recipients)
                else:
                    flag = {"default": "is_default", "favorite": "is_favorite", "pin": "is_pinned"}[action]
                    enabled = data.get("enabled")
                    if type(enabled) is not bool:
                        raise ValueError("invalid_flag")
                    if enabled:
                        resolve_saved(page, policy, row)
                    if action == "default" and enabled:
                        SavedFilter.objects.filter(owner=user, page=page, is_default=True).exclude(pk=row.pk).update(is_default=False)
                    setattr(row, flag, enabled)
                    row.save(update_fields=[flag, "updated_at"])
            else:
                raise ValueError("unknown_action")
            return response({"id": str(row.pk), **catalog(user, page, policy)})
    except SavedFilter.DoesNotExist:
        return response({"error": "not_found"}, 404)
    except (PermissionDenied, FilterAccessError):
        return response({"error": "forbidden"}, 403)
    except FilterValidationError as exc:
        return response({"error": "invalid_filters", "fields": exc.errors}, 400)
    except IntegrityError:
        return response({"error": "conflict"}, 409)
    except (ValueError, TypeError, OverflowError, RecursionError):
        return response({"error": "invalid_request"}, 400)
