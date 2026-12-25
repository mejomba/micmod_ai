"""Private saved centre views. Store only a validated versioned filter query."""
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse, HttpResponseRedirect, JsonResponse, QueryDict
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from .forecast_presentation import is_farsi
from .models import SchedulingSavedView

VERSION = 1
MAX_VIEWS = 30
MAX_QUERY = 4096
TRANSIENT = {'kind', 'lang', 'page', 'export', '_fragment', 'lookup', 'term',
             'saved_view'}


class InvalidSavedView(ValueError):
    pass


def allowed_kinds(user):
    # Local imports keep the report, renderer and forms independent of the
    # preference model and avoid circular imports at app initialization.
    from .scheduling_center import permitted_kinds
    from .scheduling_center_invoice import can_view_invoice_centre
    kinds = permitted_kinds(user)
    if can_view_invoice_centre(user):
        kinds += ('invoice',)
    return kinds


def filter_form(kind, data, fa=False):
    from .scheduling_center_invoice import InvoiceFilters
    from .scheduling_center_views import CenterFilters
    if kind == 'invoice':
        return InvoiceFilters(data,fa)
    if kind in ('order','packing'):
        return CenterFilters(data,kind,fa)
    raise InvalidSavedView('Invalid kind')


def canonical_filters(form, kind):
    if not form.is_valid():
        raise InvalidSavedView('Invalid filters')
    result = {}
    for key,value in form.cleaned_data.items():
        if key == 'columns':
            # Document is mandatory even if the user unchecked every column.
            result[key] = list(dict.fromkeys(['document', *value]))
        elif value is not None and value != '':
            result[key] = [value.isoformat() if hasattr(value,'isoformat') else str(value)]
    result.setdefault('facet',['all'])
    if kind != 'invoice':
        result.setdefault('sort',['date'])
        result['columns_selected'] = ['1']
    return result


def validated_payload(kind, payload, *, stored=False):
    """Reject unknown/cross-kind or malformed fields; never silently broaden."""
    if not isinstance(payload,dict) or len(payload)>64:
        raise InvalidSavedView('Invalid filter payload')
    data = QueryDict('',mutable=True)
    allowed = set(filter_form(kind,data).fields)
    if kind != 'invoice':
        allowed.add('columns_selected')
    for key,values in payload.items():
        if key in TRANSIENT and not stored:
            continue
        if key not in allowed or not isinstance(values,list) or len(values)>64 or any(
                not isinstance(value,str) or len(value)>150 for value in values):
            raise InvalidSavedView('Invalid filter field')
        if key!='columns' and len(values)!=1:
            raise InvalidSavedView('Duplicate filter')
        data.setlist(key,values)
    if kind!='invoice' and data.get('columns_selected')!='1':
        raise InvalidSavedView('Explicit column selection required')
    normalized = canonical_filters(filter_form(kind,data),kind)
    if len(report_query(kind,normalized,False).urlencode())>MAX_QUERY:
        raise InvalidSavedView('Invalid query size')
    if stored and normalized != payload:
        # A missing/defaulted/removed field in a persisted schema must not
        # silently change the intended view; owner can replace or delete it.
        raise InvalidSavedView('Saved view requires updating')
    return normalized


def parse_query(kind, raw):
    if not isinstance(raw,str) or len(raw)>MAX_QUERY:
        raise InvalidSavedView('Invalid query size')
    query = QueryDict(raw)
    if 'kind' in query and query.getlist('kind')!=[kind]:
        raise InvalidSavedView('Mismatched report kind')
    return validated_payload(kind,dict(query.lists()))


def report_query(kind, payload, fa):
    data = QueryDict('',mutable=True)
    data['kind'] = kind
    data['lang'] = 'fa' if fa else 'en'
    for key,values in payload.items():
        data.setlist(key,values)
    return data


def apply_saved(request,kinds,fa):
    """Owner lookup and schema/permission recheck on EVERY application."""
    raw = request.GET.get('saved_view','')
    if not raw.isascii() or not raw.isdecimal() or len(raw)>18:
        raise Http404
    view = get_object_or_404(SchedulingSavedView,pk=int(raw),owner=request.user)
    if view.kind not in kinds:
        raise PermissionDenied
    if view.schema_version != VERSION:
        raise InvalidSavedView('Unsupported schema')
    return report_query(view.kind,validated_payload(view.kind,view.filters,stored=True),fa)


def panel_context(request,context):
    kind,fa = context['kind'],context['fa']
    kinds = {tab['key']:tab['title'] for tab in context['tabs']}
    views = list(SchedulingSavedView.objects.filter(owner=request.user,kind__in=kinds)[:MAX_VIEWS])
    entries = []
    for view in views:
        valid = view.schema_version==VERSION
        if valid:
            try:
                validated_payload(view.kind,view.filters,stored=True)
            except InvalidSavedView:
                valid = False
        entries.append(dict(id=view.pk,name=view.name,kind=kinds[view.kind],valid=valid))
    try:
        query = report_query(kind,canonical_filters(context['form'],kind),fa).urlencode()
        if len(query)>MAX_QUERY:
            query = ''
    except InvalidSavedView:
        query = ''
    return dict(saved_views=entries,saved_query=query,saved_limit=MAX_VIEWS)


def error_response(request, message, status):
    if request.headers.get('Accept')=='application/json':
        return JsonResponse({'error':message},status=status)
    return HttpResponse(message,status=status,content_type='text/plain; charset=utf-8')


@login_required
@require_POST
@csrf_protect
@never_cache
def saved_view_action(request):
    kinds = allowed_kinds(request.user)
    if not kinds:
        raise PermissionDenied
    language = request.POST.get('lang')
    fa = language=='fa' if language in ('fa','en') else is_farsi(request)
    kind = request.POST.get('kind')
    if kind not in kinds:
        raise PermissionDenied
    action = request.POST.get('action')
    if action not in ('create','replace','rename','delete'):
        return error_response(request,'عملیات نامعتبر / Invalid action',400)
    raw = request.POST.get('query','')
    try:
        payload = parse_query(kind,raw)
    except InvalidSavedView:
        # Rename and deletion of an old/invalid preference remain possible;
        # never persist the invalid active form or redirect to arbitrary URLs.
        if action in ('create','replace'):
            return error_response(request,'فیلترهای نامعتبر / Invalid filters',400)
        payload = None
    name = (request.POST.get('name') or '').strip()
    if action in ('create','rename') and (not name or len(name)>80 or
            any(ord(c)<32 or ord(c)==127 for c in name)):
        return error_response(request,'نام نامعتبر / Invalid view name',400)
    raw_id = request.POST.get('view_id','')
    if action!='create' and (not raw_id.isascii() or not raw_id.isdecimal() or len(raw_id)>18):
        return error_response(request,'یک نما انتخاب کنید / Select a saved view',400)
    try:
        with transaction.atomic():
            # Serialize quota/name checks for this owner, without writing the
            # account/BI/profile. DB uniqueness is a second line of defense.
            get_user_model()._base_manager.select_for_update().get(pk=request.user.pk)
            own = SchedulingSavedView.objects.filter(owner=request.user)
            view = None
            if action!='create':
                view = own.filter(pk=int(raw_id)).first()
                if view is None:
                    # The portal's global handler404 is a GET-only
                    # TemplateView: raising Http404 from this POST would
                    # produce 405. Return the same generic 404 for absent
                    # and other-owner IDs, in both response formats.
                    return error_response(request,'نما یافت نشد / Saved view not found',404)
                if view.kind not in kinds:
                    raise PermissionDenied
            if action=='create':
                if own.count()>=MAX_VIEWS:
                    return error_response(request,'سقف نماهای شخصی / Saved view limit reached',400)
                if own.filter(name=name).exists():
                    return error_response(request,'نام تکراری / Name already exists',409)
                view = own.create(owner=request.user,name=name,kind=kind,
                                  schema_version=VERSION,filters=payload)
            elif action=='replace':
                view.kind,view.filters,view.schema_version = kind,payload,VERSION
                view.save(update_fields=['kind','filters','schema_version','updated_at'])
            elif action=='rename':
                if own.exclude(pk=view.pk).filter(name=name).exists():
                    return error_response(request,'نام تکراری / Name already exists',409)
                view.name = name
                view.save(update_fields=['name','updated_at'])
            else:
                view.delete()
    except IntegrityError:
        return error_response(request,'تعارض ذخیره‌سازی / Saved view conflict',409)
    if request.headers.get('Accept')=='application/json':
        return JsonResponse({'ok':True})
    query = report_query(kind,payload or {},fa).urlencode()
    return HttpResponseRedirect(reverse('order:scheduling.center')+'?'+query)
