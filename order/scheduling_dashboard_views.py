"""Operational dashboard. Every drill-down uses the existing centre scope."""
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import QueryDict
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from _keenthemes import KTLayout
from .forecast_presentation import METHODS, display_date, is_farsi, label
from .milestone_history import choices
from .scheduling_center import permitted_kinds
from .scheduling_center_trade import TRADE_VIEWS
from .scheduling_dashboard import MAX_DOCUMENTS, WorkloadLimit, workload
from .scheduling_profile import phase
from .scheduling_jit import dashboard_jit_scope
from .scheduling_profile_detail import record_jit_scope


class DashboardFilters(forms.Form):
    horizon = forms.TypedChoiceField(choices=[(7,'7'),(14,'14'),(30,'30')],coerce=int)
    grouping = forms.ChoiceField()
    search = forms.CharField(required=False,max_length=150)
    transport = forms.ChoiceField(required=False)

    def __init__(self,data,kind,fa):
        super().__init__(data)
        self.fields['horizon'].label = 'بازه (روز)' if fa else 'Horizon (days)'
        self.fields['grouping'].choices = [('day','روزانه' if fa else 'Daily'),('week','هفتگی' if fa else 'Weekly')]
        self.fields['grouping'].label = 'نمایش' if fa else 'Grouping'
        self.fields['search'].label = 'شماره سند / کالا' if fa else 'Document / item'
        self.fields['transport'].choices = [('', '—')]+[(key,label(METHODS,key,fa)) for key in METHODS]
        self.fields['transport'].label = 'روش حمل' if fa else 'Transport'
        self.fields['milestone'] = forms.ChoiceField(label='نقطه عطف' if fa else 'Milestone',
            choices=[(key,row['title']) for key,row in choices(kind,fa).items()])
        if kind=='order':
            self.fields['supplier'] = forms.CharField(required=False,max_length=100,
                label='تأمین‌کننده' if fa else 'Supplier')
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-select form-select-sm' if isinstance(field.widget,forms.Select) else 'form-control form-control-sm'


def centre_link(kind,milestone,fa,filters,**extra):
    params = QueryDict('',mutable=True)
    params.update({key:str(value) for key,value in filters.items() if value})
    params.update(dict(kind=kind,milestone=milestone,lang='fa' if fa else 'en',facet='all'))
    for key,value in extra.items():
        params[key] = str(value)
    return reverse('order:scheduling.center')+'?'+params.urlencode()


@login_required
@require_GET
@never_cache
def scheduling_dashboard(request):
    with phase('permission'):
        kinds = permitted_kinds(request.user)
        if not kinds:
            raise PermissionDenied
        kind = request.GET.get('kind') or kinds[0]
        if kind not in kinds:
            raise PermissionDenied
    fa = is_farsi(request)
    data = request.GET.copy()
    data.setdefault('horizon','7')
    data.setdefault('grouping','day')
    data.setdefault('milestone','complete_receipt')
    form = DashboardFilters(data,kind,fa)
    tabs = []
    for key in kinds:
        query = QueryDict('',mutable=True)
        query.update(dict(kind=key,lang='fa' if fa else 'en',horizon=data.get('horizon','7'),
                          grouping=data.get('grouping','day')))
        tabs.append(dict(kind=key,title=('سفارش‌ها' if fa else 'Orders') if key=='order' else ('پکینگ‌ها' if fa else 'Packings'),
                         query=query.urlencode(),active=key==kind))
    language = data.copy()
    language['lang'] = 'en' if fa else 'fa'
    language['kind'] = kind
    ctx = dict(fa=fa,kind=kind,tabs=tabs,form=form,limit=MAX_DOCUMENTS,language_query=language.urlencode(),
               centre_url=centre_link(kind,'complete_receipt',fa,{}))
    def response(status=200):
        with phase('layout'):
            context = KTLayout.init(ctx)
        with phase('template'):
            return render(request,'order/scheduling/dashboard.html',context,status=status)
    if not form.is_valid():
        return response(400)
    today = timezone.localdate()
    clean = form.cleaned_data
    filters = {k:clean[k] for k in ('search','transport','supplier') if clean.get(k)}
    milestone = clean['milestone']
    try:
        with dashboard_jit_scope() as jit_state:
            record_jit_scope(jit_state)
            result = workload(request.user,kind,milestone,filters,today,clean['horizon'],
                              7 if clean['grouping']=='week' else 1)
    except WorkloadLimit:
        ctx['limit_error'] = True
        return response(400)
    with phase('presentation'):
        def link(**extra):
            return centre_link(kind,milestone,fa,filters,**extra)
        panels = []
        for key,start,end,scope in (('planned',today,result['future_end'],{'workload_scope':'forecast'}),
                                    ('actual',result['past_start'],today,{'facet':'actual'})):
            rows = result[key+'_rows']
            peak = max((row['totals'].count for row in rows),default=0)
            for row in rows:
                row.update(title=display_date(row['start'],fa) if row['start']==row['end'] else
                    display_date(row['start'],fa)+' – '+display_date(row['end'],fa),
                    url=link(date_from=row['start'],date_to=row['end'],**scope),
                    bar=round(100*row['totals'].count/peak) if peak else 0)
            panels.append(dict(key=key,title=('پیش‌بینی معتبر' if fa else 'Valid planned dates') if key=='planned'
                else ('رخداد واقعی ثبت‌شده' if fa else 'Recorded actual events'),
                totals=result[key+'_total'],rows=rows,url=link(date_from=start,date_to=end,**scope)))
        for row in result['live']:
            titles = TRADE_VIEWS[kind][row['key']]
            row.update(title=titles[0 if fa else 1],
                url=centre_link(kind,titles[2],fa,filters,trade_view=row['key'],workload_scope='active'))
        reviews = []
        for key,titles in (('overdue',('گذشته از موعد','Overdue')),('unknown',('تاریخ نامشخص','Unknown date')),
                           ('queued',('در صف به‌روزرسانی','Refresh pending'))):
            reviews.append(dict(key=key,title=titles[0 if fa else 1],count=result['reviews'][key],
                                url=link(facet=key,workload_scope='forecast' if key=='overdue' else 'active')))
        ctx.update(panels=panels,live=result['live'],reviews=reviews,has_results=True,
                   today_label=display_date(today,fa),centre_url=link())
    return response()
