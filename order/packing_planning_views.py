"""Independent, read-only planning fragment for Quick Packing."""
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import F
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .forecast_presentation import is_farsi
from .gio_planning import can_plan
from .models import Packing
from .gio_planning_views import PlanningFilters
from .packing_planning import planning_queryset, filter_planning, summary, page_rows, SORTS


class PackingPlanningFilters(PlanningFilters):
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
    today = timezone.localdate()
    qs = filter_planning(planning_queryset(request.user,today),filters.cleaned_data,today)
    stats = summary(qs,today)
    rows = qs.select_related('brand','last_work_flow__to_user')
    sort = filters.cleaned_data.get('sort') or 'date'
    if sort in ('date','date_desc'):
        date_order = F('planning_day').asc(nulls_last=True) if sort=='date' else F('planning_day').desc(nulls_last=True)
        rows = rows.order_by(date_order,'pk')
    else:
        rows = rows.order_by(*SORTS[sort])
    page = Paginator(rows,25).get_page(request.GET.get('page'))
    return render(request,template,dict(page=page,rows=list(page_rows(page,today,fa)),stats=stats,fa=fa))
