"""Read-only AJAX fragment for the Quick GIO planning section."""
from time import perf_counter
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .gio_planning import can_plan, page_rows, SORTS
from .planning_read import load
from .forecast_presentation import is_farsi


class PlanningFilters(forms.Form):
    facet = forms.ChoiceField(required=False, choices=[(x,x) for x in
        ('all','ready','within3','within7','attention','unknown')])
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
    started=perf_counter()
    today = timezone.localdate()
    fa = is_farsi(request)
    items, stats = load(request.user,'gio',today,filters.cleaned_data)
    page = Paginator(items,25).get_page(request.GET.get('page'))
    response=render(request, 'order/gio/planning_results.html', dict(
        page=page, rows=list(page_rows(page,today,fa)), stats=stats, fa=fa,
        facet=filters.cleaned_data.get('facet') or ''))
    response['Server-Timing']='planning;dur=%.2f' % ((perf_counter()-started)*1000)
    response['Cache-Control']='private, no-store'
    return response
