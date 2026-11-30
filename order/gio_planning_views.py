"""Read-only AJAX fragment for the Quick GIO planning section."""
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import F
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .gio_planning import (can_plan, planning_queryset, filter_planning, summary,
                           page_rows, SORTS)
from .forecast_presentation import is_farsi


class PlanningFilters(forms.Form):
    period = forms.ChoiceField(required=False, choices=[(x,x) for x in
        ('today','tomorrow','3','7','14','custom')])
    date_from = forms.DateField(required=False, input_formats=['%Y-%m-%d'])
    date_to = forms.DateField(required=False, input_formats=['%Y-%m-%d'])
    supplier = forms.CharField(required=False, max_length=100)
    brand = forms.CharField(required=False, max_length=100)
    stage = forms.CharField(required=False, max_length=100)
    trade_user = forms.CharField(required=False, max_length=150)
    assignee = forms.CharField(required=False, max_length=150)
    transport = forms.ChoiceField(required=False, choices=[(x,x) for x in
        ('air','express','sea','road','rail')])
    search = forms.CharField(required=False, max_length=350)
    delayed = forms.BooleanField(required=False)
    incomplete = forms.BooleanField(required=False)
    sort = forms.ChoiceField(required=False, choices=[(x,x) for x in SORTS])

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get('date_from'), cleaned.get('date_to')
        if start and end and start > end:
            raise forms.ValidationError('Invalid date range.')
        return cleaned


@login_required
@require_GET
def gio_planning(request):
    if not can_plan(request.user):
        raise PermissionDenied
    filters = PlanningFilters(request.GET)
    if not filters.is_valid():
        return render(request, 'order/gio/planning_results.html',
                      {'invalid':True, 'fa':is_farsi(request)}, status=400)
    today = timezone.localdate()
    fa = is_farsi(request)
    qs = filter_planning(planning_queryset(request.user), filters.cleaned_data, today)
    stats = summary(qs, today)
    future = qs.filter(ready=False).select_related('last_work_flow__to_user','brand')
    sort = filters.cleaned_data.get('sort') or 'date'
    if sort in ('date','date_desc'):
        expression = F('planning_at').asc(nulls_last=True) if sort=='date' else F('planning_at').desc(nulls_last=True)
        future = future.order_by(expression,'pk')
    else:
        future = future.order_by(*SORTS[sort])
    page = Paginator(future,25).get_page(request.GET.get('page'))
    return render(request, 'order/gio/planning_results.html', dict(
        page=page, rows=list(page_rows(page,today,fa)), stats=stats, fa=fa))
