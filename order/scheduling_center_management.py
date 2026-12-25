"""Phase 13B-3: scoped managerial diagnostics, never a forecast calculation."""
from collections import defaultdict

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db.models import Case, DateTimeField, F, IntegerField, OuterRef, Q, Subquery, Value, When
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from workflow.models import WorkFlow
from workflow.scheduling.configuration import condition_fields
from workflow.scheduling.engine import SchedulingError, apply_rules, matches
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from workflow.scheduling.registry import registry
from workflow.scheduling.scheduler import compile_policy
from .forecast_presentation import display_date, display_datetime, label, stage_label
from .milestone_history import choices
from .models import Packing
from .order_schedule_overview import STATUS
from .scheduling_milestones import ORDER_HISTORY_STAGES
from .scheduling_rules import PACKING_STAGES, TARGET, normalize_label, ORDER_DONE

VALID = ('estimated','provisional','declared')
MAX_STAGE_CANDIDATES = 500
STAGE_COLUMNS = ('stage_entered','stage_days','stage_standard','stage_due','stage_excess','stage_review')
MANAGEMENT_COLUMNS = ('declaration_gap','diagnostic_reason', *STAGE_COLUMNS)
VIEWS = {
    'overdue': ('گذشته از موعد نقطه عطف','Milestone overdue'),
    'slipped': ('انحراف نسبت به پیش‌بینی اولیه','Slipped vs initial'),
    'declaration_gap': ('اختلاف اعلامی و محاسباتی','Declared / calculated mismatch'),
    'incomplete': ('اطلاعات پیش‌بینی ناقص','Incomplete forecast'),
    'stalled': ('عبور از استاندارد مرحله','Beyond stage standard'),
    'stage_unknown': ('استاندارد یا تاریخ ورود نامشخص','Unknown stage evidence / standard'),
}
STAGE_VIEWS = ('stalled','stage_unknown')
DIAGNOSTICS = {
    'queued': ('در صف به‌روزرسانی','Refresh pending'),
    'missing': ('پیش‌بینی ذخیره نشده','No stored forecast'),
    'incomplete': ('پیش‌بینی ناقص','Incomplete forecast'),
    'no_date': ('تاریخ معتبر موجود نیست','No valid date'),
    'overdue': ('موعد پیش‌بینی گذشته است','Forecast overdue'),
    'slipped': ('عقب‌تر از پیش‌بینی اولیه','Later than initial forecast'),
    'gap': ('تاریخ اعلامی با محاسباتی متفاوت است','Declared and calculated dates differ'),
    'no_entry': ('شواهد معتبر ورود به مرحله موجود نیست','No reliable stage entry evidence'),
    'no_standard': ('استاندارد قابل مقایسه موجود نیست','No comparable stage standard'),
    'stalled': ('از موعد استاندارد مرحله عبور کرده','Beyond stage standard'),
    'within': ('در محدوده استاندارد مرحله','Within stage standard'),
    'closed': ('مرحله نهایی / بسته','Final / closed'),
}


def milestone_columns(kind, fa):
    return {'ms_'+key: item['title'] for key,item in choices(kind,fa).items()}


def annotate_management(qs,kind,filters,today):
    """SQL filters for selected milestone; extra columns are independently valid."""
    view = filters.get('management_view')
    fresh = Q(sc_status__in=VALID,sc_actual_at__isnull=True,sc_queued=False,sc_day__isnull=False)
    actual = Q(sc_status='actual',sc_actual_at__isnull=False,sc_day__isnull=False)
    gap = fresh & Q(sc_declared_at__isnull=False,sc_calculated_at__isnull=False) & ~Q(
        mg_declared_day=F('mg_calculated_day'))
    from django.db.models.functions import TruncDate
    # Only the declaration-gap view or selected diagnostic columns need
    # these additional correlated date expressions in the SELECT list.
    if (view=='declaration_gap' or 'columns' not in filters or
            set(filters.get('columns') or ()) & {'declaration_gap','diagnostic_reason'}):
        qs = qs.annotate(mg_declared_day=TruncDate('sc_declared_at'),mg_calculated_day=TruncDate('sc_calculated_at'))
    conditions = {
        'overdue': fresh & Q(sc_day__lt=today),
        'slipped': (fresh|actual) & Q(sc_day__gt=F('sc_initial_day')),
        'declaration_gap': gap,
        'incomplete': Q(sc_valid_day__isnull=True) & (Q(sc_status__isnull=True) |
            ~Q(sc_status='cancelled')),
    }
    if view in conditions:
        qs = qs.filter(conditions[view])
    ct = ContentType.objects.get_for_model(qs.model)
    for key in filters.get('columns') or ():
        if not key.startswith('ms_') or key[3:] not in choices(kind,False):
            continue
        target,event = choices(kind,False)[key[3:]]['target']
        records = WorkflowForecast.objects.filter(content_type=ct,object_id=OuterRef('pk'),
            target_stage=target,target_event=event,is_current=True)
        qs = qs.annotate(**{key+'_status':Subquery(records.values('forecast_status')[:1]),
            key+'_date':Subquery(records.filter(
                Q(forecast_status='actual',actual_at__isnull=False) |
                Q(forecast_status__in=VALID,actual_at__isnull=True)
            ).annotate(shown=Case(When(forecast_status='actual',then=F('actual_at')),
                default=F('effective_estimated_at'),output_field=DateTimeField())).values('shown')[:1])})
    return qs


def stage_requested(filters):
    return bool(filters.get('management_view') in STAGE_VIEWS or
        filters.get('sort')=='stage_age' or set(filters.get('columns') or ()) & set(STAGE_COLUMNS))


def comparable_standard(forecast,state,kind,compiled):
    """Pinned policy, same observed pass, known rule inputs only.

    Do not substitute policy defaults for missing inputs or estimate future
    routes. Apply the existing rule engine to this single stage only.
    """
    if not forecast or forecast.forecast_status not in VALID or forecast.source_stage != state.stage:
        return None
    snapshot = forecast.context_snapshot or {}
    entered = snapshot.get('entered_at')
    try:
        if not isinstance(entered,str) or parse_datetime(entered)!=state.entered_at:
            return None
    except (ValueError,TypeError):
        return None
    ctx = snapshot.get('document')
    if not isinstance(ctx,dict):
        return None
    binding = registry.by_key(kind)
    if forecast.policy_id not in compiled:
        try:
            compiled[forecast.policy_id] = compile_policy(forecast.policy,binding)
        except (SchedulingError,ValidationError,ValueError,TypeError,KeyError):
            compiled[forecast.policy_id] = None
    policy = compiled[forecast.policy_id]
    if policy is None or state.stage not in policy.timings:
        return None
    timing = policy.timings[state.stage]
    if timing.strategy!='elapsed':
        return None
    context = {key:ctx.get(key) for key in binding.fields}
    try:
        # A missing non-null-tested input can alter which rule wins.
        for rule in timing.rules:
            if any(context.get(key) is None for key in condition_fields(rule.condition)):
                return None
            if (rule.effect['operation']=='add_field_duration' and
                matches(rule.condition,context,binding.schema) and
                context.get(rule.effect['field']) is None):
                return None
        components,_ = apply_rules(timing.base,timing.rules,context,binding.schema,policy.calendars)
        if not components:
            return None
        due = state.entered_at
        for component in components:
            due = policy.calendars[component.calendar].add(due,component.duration)
        return sum(c.duration for c in components),due
    except (SchedulingError,ValueError,TypeError,KeyError,OverflowError):
        return None


class StageLimit(ValueError):
    pass


def stage_diagnostics(qs,kind,filters,as_of):
    """Bounded batch only when stage diagnostics requested; no silent truncation.

    Candidate limit precedes all history and policy loads. The existing
    stage_state implementation handles returns, reassignments and legacy names.
    """
    if not stage_requested(filters):
        return qs,{}
    from .scheduling_rules import stage_state
    fields = ['pk','last_work_flow__current_state_name']
    if kind=='order':
        fields.append('is_over')
    docs = list(qs.order_by('pk').values(*fields)[:MAX_STAGE_CANDIDATES+1])
    if len(docs)>MAX_STAGE_CANDIDATES:
        raise StageLimit('Stage diagnostics require narrower filters')
    ids = [row['pk'] for row in docs]
    ct = ContentType.objects.get_for_model(qs.model)
    histories = defaultdict(list)
    for event in WorkFlow.objects.filter(content_type=ct,object_id__in=ids,
        created_date__lte=as_of).order_by('object_id','created_date','pk').iterator(chunk_size=500):
        histories[event.object_id].append(event)
    forecasts = {row.object_id:row for row in WorkflowForecast.objects.filter(
        content_type=ct,object_id__in=ids,is_current=True,target_stage=TARGET,target_event='exit'
    ).select_related('policy')}
    queued = set(WorkflowForecastRefresh.objects.filter(workflow_key=kind,
        object_id__in=ids).values_list('object_id',flat=True))
    compiled, data = {}, {}
    stages = ORDER_HISTORY_STAGES if kind=='order' else PACKING_STAGES
    normalize = normalize_label if kind=='order' else lambda value: normalize_label(Packing.normalize_workflow_state_name(value))
    labels = {normalize(row[1]):kind+'.'+row[0] for row in stages}
    today = timezone.localdate(as_of)
    for doc in docs:
        pk = doc['pk']
        state = stage_state(histories[pk],stages,kind,normalize)
        row = dict(entered=None,age=None,standard=None,due=None,excess=None,review='no_entry',stage=None)
        data[pk] = row
        current = labels.get(normalize(doc['last_work_flow__current_state_name']))
        row['stage'] = current
        if doc.get('is_over') or current in (ORDER_DONE,'packing.done'):
            row['review']='closed'
            continue
        if not current or state.stage!=current or not state.entered_at or state.entered_at>as_of:
            continue
        row.update(entered=state.entered_at,age=(today-timezone.localdate(state.entered_at)).days,
                   review='no_standard')
        if pk in queued:
            continue
        standard = comparable_standard(forecasts.get(pk),state,kind,compiled)
        if standard is None:
            continue
        duration,due = standard
        excess = (today-timezone.localdate(due)).days
        row.update(standard=duration,due=due,excess=excess,review='stalled' if excess>0 else 'within')
    view = filters.get('management_view')
    if view=='stalled':
        qs = qs.filter(pk__in=[pk for pk,row in data.items() if row['review']=='stalled'])
    elif view=='stage_unknown':
        qs = qs.filter(pk__in=[pk for pk,row in data.items() if row['review'] in ('no_entry','no_standard')])
    if filters.get('sort')=='stage_age':
        # The bounded diagnostic set is shared with pagination and export.
        cases = [When(pk=pk,then=Value(row['age'])) for pk,row in data.items() if row['age'] is not None]
        qs = qs.annotate(mg_stage_age=Case(*cases,default=Value(None),output_field=IntegerField()))
    return qs,data


STAGE_SUMMARY_HEADERS = (
    ('مرحله','Stage'), ('تعداد اسناد فعال','Active documents'),
    ('تعداد با مدت معتبر','Known age'), ('میانگین روز تقویمی','Mean calendar days'),
    ('بیشترین روز تقویمی','Max calendar days'), ('عبور از استاندارد','Beyond standard'),
    ('استاندارد نامشخص','Unknown standard'),
)


def stage_summary(stage_data, selected_ids, kind, fa):
    """Only filtered documents, no terminal stages in active-stage metrics."""
    groups = defaultdict(list)
    stages = ORDER_HISTORY_STAGES if kind=='order' else PACKING_STAGES
    labels = {kind+'.'+row[0]:row[1] for row in stages}
    for pk in selected_ids:
        row = stage_data.get(pk)
        if row and row['review']!='closed':
            groups[row['stage']].append(row)
    result = []
    for key,rows in groups.items():
        ages = [row['age'] for row in rows if row['age'] is not None]
        name = stage_label(labels[key],fa) if key in labels else ('مرحله نامشخص' if fa else 'Unknown stage')
        result.append((name,len(rows),len(ages),
            round(sum(ages)/len(ages),1) if ages else None,max(ages) if ages else None,
            sum(row['review']=='stalled' for row in rows),
            sum(row['review'] in ('no_entry','no_standard') for row in rows)))
    return sorted(result,key=lambda row:(-row[5],-row[1],row[0]))


def management_values(obj,kind,fa,today,stage_data,columns):
    values = {}
    row = stage_data.get(obj.pk,{})
    values.update(stage_entered=display_datetime(row.get('entered'),fa),
        stage_days=row.get('age'),stage_standard=row.get('standard'),
        stage_due=display_date(row.get('due'),fa),stage_excess=row.get('excess'),
        stage_review=label(DIAGNOSTICS,row.get('review'),fa))
    fresh = obj.sc_status in VALID and not obj.sc_queued and obj.sc_actual_at is None and obj.sc_day is not None
    declared,calculated = getattr(obj,'mg_declared_day',None),getattr(obj,'mg_calculated_day',None)
    gap = (declared-calculated).days if fresh and declared and calculated else None
    values['declaration_gap'] = gap
    reasons = []
    if obj.sc_queued:
        reasons.append('queued')
    if obj.sc_status is None:
        reasons.append('missing')
    elif obj.sc_status=='incomplete':
        reasons.append('incomplete')
    elif obj.sc_valid_day is None and not obj.sc_queued:
        reasons.append('no_date')
    if fresh and obj.sc_day<today:
        reasons.append('overdue')
    if obj.sc_valid_day and obj.sc_initial_day and obj.sc_valid_day>obj.sc_initial_day:
        reasons.append('slipped')
    if gap:
        reasons.append('gap')
    values['diagnostic_reason'] = ' / '.join(label(DIAGNOSTICS,key,fa) for key in reasons) or '—'
    for key in columns:
        if key.startswith('ms_'):
            status = getattr(obj,key+'_status',None)
            date = getattr(obj,key+'_date',None)
            if getattr(obj,'sc_cancelled',False) and status!='actual':
                values[key] = label(STATUS,'cancelled',fa)
            elif date and (status=='actual' or (status in VALID and not obj.sc_queued)):
                values[key] = display_date(date,fa)+' · '+label(STATUS,status,fa)
            elif obj.sc_queued:
                values[key] = label(STATUS,'stale',fa)
            elif status in VALID or status=='actual':
                values[key] = label(DIAGNOSTICS,'no_date',fa)
            else:
                values[key] = label(STATUS,status or 'missing',fa)
    return values
