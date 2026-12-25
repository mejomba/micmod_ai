"""GET-only consolidation scenario; never creates operational documents."""
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .consolidation import GROUPS, candidate_rows, compare
from .forecast_presentation import display_date, is_farsi
from .gio_planning import can_plan
from .models import Packing


class ConsolidationFilters(forms.Form):
    days = forms.IntegerField(required=False,min_value=0,max_value=90)
    group = forms.ChoiceField(required=False,choices=[(x,x) for x in GROUPS])
    supplier = forms.CharField(required=False,max_length=100)
    brand = forms.CharField(required=False,max_length=100)
    transport = forms.ChoiceField(required=False,choices=[(x,x) for x in
        ('air','express','sea','road','rail')])
    search = forms.CharField(required=False,max_length=350)


@login_required
@require_GET
def consolidation(request,mode):
    if not can_plan(request.user) or (mode=='packing' and not Packing.user_can_create_workflow(request.user)):
        raise PermissionDenied
    fa=is_farsi(request)
    form=ConsolidationFilters(request.GET)
    template='order/consolidation/results.html'
    if not form.is_valid():
        return render(request,template,{'invalid':True,'fa':fa},status=400)
    data=form.cleaned_data
    days=data['days'] if data['days'] is not None else 3
    group=data['group'] or 'supplier'
    today=timezone.localdate()
    total,groups,deadline=compare(candidate_rows(request.user,mode,today,data),
        mode,today,days,group,fa)
    page=Paginator(groups,25).get_page(request.GET.get('page'))
    return render(request,template,dict(fa=fa,mode=mode,days=days,total=total,
        deadline=display_date(deadline,fa),today=display_date(today,fa),page=page))
