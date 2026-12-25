"""Independent, read-only planning fragment for Quick Packing."""
from time import perf_counter
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .forecast_presentation import is_farsi
from .gio_planning import can_plan
from .models import Packing
from .gio_planning_views import PlanningFilters
from .packing_planning import page_rows
from .planning_read import load, add_page_weights


class PackingPlanningFilters(PlanningFilters):
    facet = forms.ChoiceField(required=False,choices=[(x,x) for x in
        ('all','ready','partial','wait','within3','within7','attention')])
    status = forms.ChoiceField(required=False, choices=[(x,x) for x in
        ('ready','partial','wait','future','delayed','incomplete')])


@login_required
@require_GET
def packing_planning(request):
    if not can_plan(request.user) or not Packing.user_can_create_workflow(request.user):
        raise PermissionDenied
    fa = is_farsi(request)
    filters = PackingPlanningFilters(request.GET)
    template = 'order/packing/planning_results.html'
    if not filters.is_valid():
        return render(request,template,{'invalid':True,'fa':fa},status=400)
    started=perf_counter()
    today = timezone.localdate()
    items,stats=load(request.user,'packing',today,filters.cleaned_data)
    page=Paginator(items,25).get_page(request.GET.get('page'))
    add_page_weights(page)
    response=render(request,template,dict(page=page,rows=list(page_rows(page,today,fa)),stats=stats,fa=fa,
        facet=filters.cleaned_data.get('facet') or ''))
    response['Server-Timing']='planning;dur=%.2f' % ((perf_counter()-started)*1000)
    response['Cache-Control']='private, no-store'
    return response
