"""Bounded draft editor forms. All identifiers are scoped to a policy version."""
from datetime import date, timedelta
from zoneinfo import ZoneInfo, available_timezones
import math
from django.utils import timezone
from django import forms
from django.core.exceptions import ValidationError
from .configuration import normalize_condition
from .engine import SchedulingError
from .models import (WorkflowSchedulePolicy, WorkflowCalendar, WorkflowCalendarException,
    WorkflowStageTiming, WorkflowTimingRule, WorkflowScheduleTransition)

LABELS = {
    'name': ('عنوان', 'Name'), 'description': ('توضیحات', 'Description'),
    'code': ('شناسه تقویم', 'Calendar code'), 'timezone': ('منطقه زمانی', 'Timezone'),
    'working_weekdays': ('روزهای کاری هفته', 'Working weekdays'),
    'date': ('تاریخ میلادی', 'Gregorian date'), 'is_working_day': ('روز کاری است (بدون تیک = تعطیل)', 'Working day (unchecked = holiday)'),
    'is_active': ('فعال', 'Active'), 'default_duration': ('مدت استاندارد (روز)', 'Standard duration (days)'),
    'calendar': ('تقویم', 'Calendar'), 'remaining_time_strategy': ('روش محاسبه باقی‌مانده', 'Remaining time'),
    'overdue_duration': ('مدت اضافه در تأخیر (روز)', 'Overdue extension (days)'),
    'stage': ('مرحله', 'Stage'), 'stage_timing': ('مرحله', 'Stage'),
    'condition_json': ('شرط', 'Condition'), 'priority': ('اولویت', 'Priority'),
    'operation': ('اثر قانون', 'Effect'), 'duration': ('مدت (روز)', 'Duration (days)'),
    'duration_field': ('متغیر مدت', 'Duration field'), 'effect_calendar': ('تقویم اثر', 'Effect calendar'),
    'source': ('مبدأ مسیر', 'Source'), 'target': ('مقصد مسیر', 'Target'),
    'route_mode': ('نوع مسیر', 'Route mode'), 'effective_from': ('زمان اعتبار نسخه', 'Effective from'),
    'document_id': ('شناسه سند واقعی', 'Real document ID'),
}
FIELD_NAMES = {'has_price_inquiry': 'استعلام قیمت دارد', 'production_lead_time': 'زمان تولید',
               'shipment_type': 'روش حمل مؤثر', 'gio_weight_kg': 'وزن مؤثر GIO (kg)'}
OPS = [('set_duration','تعیین مدت','Set duration'), ('add_duration','افزایش مدت','Add duration'),
       ('add_field_duration','افزودن مقدار متغیر','Add field duration'),
       ('set_calendar','تغییر تقویم','Set calendar'), ('skip_stage','صرف‌نظر از مرحله در پیش‌بینی','Skip forecast stage')]
MODES = [('MARK_INCOMPLETE','ناقص','Mark incomplete'), ('BLOCK_FORECAST','مسدود','Block forecast'),
         ('USE_DEFAULT','مقدار پیش‌فرض','Use default'), ('USE_SCENARIOS','سناریوها','Use scenarios')]



# Persistent field guidance, not a hover-only tooltip; used on both add/edit.
HELP_TEXTS = {
    'name': ('نام قابل‌فهم برای کاربران؛ مانند «تقویم ایران».', 'Human-readable name, e.g. Iran calendar.'),
    'description': ('توضیح اختیاری برای شناخت کاربرد این تنظیم.', 'Optional description of this setting.'),
    'code': ('شناسه یکتا در همین نسخه سیاست؛ فعلاً باید دستی وارد شود (مثلاً iran_workdays). مراحل و قوانین از این شناسه استفاده می‌کنند؛ تغییرش را با احتیاط انجام دهید.',
             'Unique code within this policy version; currently entered manually (e.g. iran_workdays). Stages and rules reference this code.'),
    'timezone': ('از فهرست استاندارد IANA انتخاب کنید؛ اختلاف UTC نمایش‌داده‌شده مربوط به امروز است و برای برخی مناطق در تابستان/زمستان تغییر می‌کند.',
                 'Choose an IANA zone; the shown UTC offset is current and may change seasonally.'),
    'working_weekdays': ('روزهای کاری عادی را انتخاب کنید. روزهای انتخاب‌نشده تعطیل هفتگی‌اند؛ استثناها می‌توانند این الگو را برای یک تاریخ تغییر دهند.',
                         'Select normal working days. Unchecked weekdays are weekends; dated exceptions can override them.'),
    'is_active': ('در صورت غیرفعال بودن، این تنظیم در محاسبات فعال به کار نمی‌رود.', 'Disabled entries are excluded from active scheduling.'),
    'calendar': ('تقویم همین نسخه سیاست که روزهای کاری این مرحله یا استثنا را تعیین می‌کند.',
                 'Calendar from this policy version, used to determine working days for the stage/exception.'),
    'date': ('تاریخ ذخیره‌شده میلادی است؛ می‌توانید با دکمه انتخاب تاریخ شمسی همان روز را انتخاب کنید. هر دو نمایش یک تاریخ واحد هستند.',
             'Stored as a Gregorian date; use the Jalali picker to choose the same day in the Persian calendar.'),
    'is_working_day': ('تیک روشن: این تاریخ روز کاری است، حتی اگر در الگوی هفتگی تعطیل باشد. بدون تیک: این تاریخ تعطیل است، حتی اگر روز کاری هفتگی باشد.',
                       'Checked = working day even on a weekend; unchecked = holiday even on a normal working day.'),
    'default_duration': ('تعداد روز کاریِ پایه این مرحله، پیش از اثر قوانین شرطی؛ مثلاً ۳ روز.',
                         'Base working-day duration before conditional rules, e.g. 3 days.'),
    'stage': ('مرحله گردش کار که این زمان‌بندی برای آن تعریف می‌شود.', 'Workflow stage to configure.'),
    'remaining_time_strategy': ('elapsed: زمان سپری‌شده از ورود واقعی به مرحله از مدت قابل محاسبه کم می‌شود؛ restart: از همین لحظه با مدت کامل محاسبه می‌شود.',
                                'elapsed subtracts working time since actual stage entry; restart starts a full duration from now.'),
    'overdue_duration': ('اگر مرحله جاری در حالت elapsed از موعد محاسبه‌شده عبور کند، این تعداد روز کاری به زمان باقی‌مانده افزوده می‌شود؛ صفر یعنی بدون افزایش.',
                         'If the current elapsed stage is overdue, add this many working days to the remaining forecast; 0 means no extension.'),
    'stage_timing': ('مرحله‌ای که قانون شرطی بر زمان آن اثر دارد.', 'Stage timing affected by this rule.'),
    'condition_json': ('شرایطی که فعال شدن قانون را تعیین می‌کنند.', 'Conditions that activate the rule.'),
    'priority': ('اولویت اجرای قانون؛ در تداخل قوانین از این مقدار استفاده می‌شود.', 'Rule precedence when multiple rules apply.'),
    'operation': ('نوع اثری که قانون پس از برقرار شدن شرط روی محاسبه می‌گذارد.', 'Effect applied to the calculation when its condition matches.'),
    'duration': ('مدت زمان برحسب روز برای عملیات انتخاب‌شده.', 'Number of days used by the selected operation.'),
    'duration_field': ('فیلد عددی منبع که مقدارش در مدت زمان محاسبه می‌شود.', 'Numeric context field used in the duration.'),
    'effect_calendar': ('تقویمی که قانون می‌تواند به‌جای تقویم پیش‌فرض به کار ببرد.', 'Calendar optionally applied by the rule.'),
    'source': ('مرحله مبدأ در مسیر گردش کار.', 'Source stage of the workflow transition.'),
    'target': ('مرحله مقصد در مسیر گردش کار.', 'Destination stage of the workflow transition.'),
    'route_mode': ('مسیرهای جایگزین یا مسیرهای موازی موردنیاز را مشخص می‌کند.', 'Choose alternate or parallel required routes.'),
    'effective_from': ('زمان شروع اعتبار نسخه منتشرشده.', 'Time when the published version becomes effective.'),
    'document_id': ('شناسه سند مجاز برای پیش‌نمایش بدون ذخیره.', 'Authorized document ID for read-only preview.'),
}

COMMON_TIMEZONES = (
    'Asia/Tehran', 'Asia/Shanghai', 'Asia/Dubai', 'Asia/Kolkata',
    'Asia/Tokyo', 'Europe/Berlin', 'Europe/London', 'America/New_York', 'UTC',
)


def timezone_choices(current=None):
    """IANA keys are stored unchanged; offsets are labels at the present instant."""
    zones = available_timezones()
    if current and current not in zones:
        try:
            ZoneInfo(current)
        except (KeyError, ValueError):
            pass
        else:
            zones.add(current)
    ordered = [name for name in COMMON_TIMEZONES if name in zones]
    ordered += sorted(zones.difference(ordered))
    now = timezone.now()
    choices = []
    for name in ordered:
        offset = now.astimezone(ZoneInfo(name)).utcoffset() or timedelta(0)
        minutes = int(offset.total_seconds() / 60)
        sign = '+' if minutes >= 0 else '-'
        minutes = abs(minutes)
        choices.append((name, f'{name} (UTC{sign}{minutes // 60:02d}:{minutes % 60:02d})'))
    return choices

def label_field(key, field, fa):
    return FIELD_NAMES.get(key, field.label) if fa else field.label


def stage_choices(binding, fa):
    # Labels are supplied by the operational registry when available; keys remain stable.
    from order.forecast_presentation import stage_label
    return [(key, stage_label(key,fa)+' ('+key+')') for key in sorted(binding.stages)]


def style(form, fa):
    for name, field in form.fields.items():
        if name in LABELS:
            field.label = LABELS[name][0 if fa else 1]
        if name in HELP_TEXTS and not field.help_text:
            field.help_text = HELP_TEXTS[name][0 if fa else 1]
        if field.help_text:
            field.widget.attrs['aria-describedby'] = 'help_id_' + name
        widget = field.widget
        if isinstance(widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
            continue
        if not widget.is_hidden:
            widget.attrs['class'] = 'form-select form-select-sm' if isinstance(widget, forms.Select) else 'form-control form-control-sm'
    return form


class CalendarForm(forms.ModelForm):
    timezone = forms.ChoiceField(choices=())
    working_weekdays = forms.TypedMultipleChoiceField(coerce=int, widget=forms.CheckboxSelectMultiple)
    class Meta:
        model = WorkflowCalendar
        fields = ('name', 'code', 'timezone', 'working_weekdays', 'is_active')

    def __init__(self, *args, fa=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['timezone'].choices = timezone_choices(self.instance.timezone if self.instance.pk else None)
        self.fields['working_weekdays'].choices = list(enumerate(
            ('دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه','شنبه','یکشنبه') if fa else
            ('Mon','Tue','Wed','Thu','Fri','Sat','Sun')))


class ExceptionForm(forms.ModelForm):
    date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    class Meta:
        model = WorkflowCalendarException
        fields = ('calendar', 'date', 'is_working_day', 'description')


class StageForm(forms.ModelForm):
    stage = forms.ChoiceField()
    class Meta:
        model = WorkflowStageTiming
        fields = ('stage', 'default_duration', 'calendar', 'remaining_time_strategy',
                  'overdue_duration', 'is_active')

    def __init__(self, *args, policy, binding, fa=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['stage'].choices = stage_choices(binding, fa)
        self.fields['calendar'].queryset = policy.calendars.order_by('code')
        if self.instance.pk:
            self.initial['stage'] = self.instance.workflow_key + '.' + self.instance.stage_key
        self.policy = policy

    def clean(self):
        data = super().clean()
        if data.get('stage'):
            self.instance.workflow_key, self.instance.stage_key = data['stage'].split('.', 1)
            if self.policy.stage_timings.filter(workflow_key=self.instance.workflow_key,
                stage_key=self.instance.stage_key).exclude(pk=self.instance.pk).exists():
                self.add_error('stage', 'Stage already exists.')
        return data


class ConditionForm(forms.ModelForm):
    def _update_errors(self, errors):
        # Model.clean() can report errors on computed model fields that are
        # deliberately absent from this editor (e.g. effect_json, target_stage).
        # Django would otherwise raise ValueError from add_error().
        if hasattr(errors, 'error_dict'):
            mapped = {}
            for key, items in errors.error_dict.items():
                mapped.setdefault(key if key in self.fields else '__all__', []).extend(items)
            errors = ValidationError(mapped)
        return super()._update_errors(errors)

    condition_json = forms.JSONField(required=False, widget=forms.HiddenInput)

    def clean_condition_json(self):
        raw = self.cleaned_data['condition_json']
        raw = {} if raw is None else raw
        try:
            normalize_condition(raw, self.binding)
        except (SchedulingError, ValueError, TypeError, KeyError) as exc:
            raise ValidationError(str(exc)) from exc
        return raw


class RuleForm(ConditionForm):
    operation = forms.ChoiceField()
    duration = forms.IntegerField(min_value=0, max_value=36600, required=False)
    duration_field = forms.ChoiceField(required=False)
    effect_calendar = forms.ChoiceField(required=False)

    class Meta:
        model = WorkflowTimingRule
        fields = ('stage_timing', 'name', 'description', 'condition_json', 'priority', 'is_active')

    def __init__(self, *args, policy, binding, fa=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.binding = binding
        self.fields['stage_timing'].queryset = policy.stage_timings.order_by('workflow_key','stage_key')
        from order.forecast_presentation import stage_label
        self.fields['stage_timing'].label_from_instance = lambda obj: stage_label(obj.workflow_key+'.'+obj.stage_key,fa)
        self.fields['operation'].choices = [(op, f if fa else e) for op, f, e in OPS]
        self.fields['duration_field'].choices = [('', '—')] + [(key,label_field(key,field,fa)) for key,field in binding.fields.items() if field.kind == 'number']
        self.fields['effect_calendar'].choices = [('', '—')] + list(policy.calendars.values_list('code','name'))
        effect = self.instance.effect_json or {}
        self.initial.update(operation=effect.get('operation','set_duration'),
                            duration=effect.get('value'), duration_field=effect.get('field'),
                            effect_calendar=effect.get('calendar'))

    def clean(self):
        data = super().clean()
        op = data.get('operation')
        effect = {'operation': op}
        if op in ('set_duration', 'add_duration'):
            if data.get('duration') is None:
                self.add_error('duration','Required for this operation.')
            else:
                effect['value'] = data['duration']
        if op == 'add_field_duration':
            if not data.get('duration_field'):
                self.add_error('duration_field','Required for this operation.')
            else:
                effect['field'] = data['duration_field']
        if op == 'set_calendar' and not data.get('effect_calendar'):
            self.add_error('effect_calendar','Required for this operation.')
        if op != 'skip_stage' and data.get('effect_calendar'):
            effect['calendar'] = data['effect_calendar']
        self.instance.effect_json = effect
        return data


class TransitionForm(ConditionForm):
    source = forms.ChoiceField()
    target = forms.ChoiceField()
    class Meta:
        model = WorkflowScheduleTransition
        fields = ('source','target','condition_json','priority','is_active')

    def __init__(self, *args, policy, binding, fa=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.binding = binding
        choices = stage_choices(binding, fa)
        self.fields['source'].choices = choices
        self.fields['target'].choices = choices
        if self.instance.pk:
            self.initial.update(source=self.instance.source_workflow + '.' + self.instance.source_stage,
                                target=self.instance.target_workflow + '.' + self.instance.target_stage)

    def clean(self):
        data = super().clean()
        if data.get('source') and data.get('target'):
            self.instance.source_workflow, self.instance.source_stage = data['source'].split('.',1)
            self.instance.target_workflow, self.instance.target_stage = data['target'].split('.',1)
        return data


class PolicyForm(forms.ModelForm):
    class Meta:
        model = WorkflowSchedulePolicy
        fields = ('name','description','route_mode')


def parse_value(raw, spec):
    if spec.kind == 'number':
        value = float(raw)
        if not math.isfinite(value):
            raise ValueError('Invalid number')
        if value.is_integer():
            value = int(value)
    elif spec.kind == 'boolean':
        if raw not in ('true','false'):
            raise ValueError('Use true or false')
        value = raw == 'true'
    elif spec.kind == 'date':
        value = date.fromisoformat(raw)
    else:
        value = raw
    if not spec.accepts(value):
        raise ValueError('Invalid choice')
    return value.isoformat() if isinstance(value,date) else value


class UnknownForm(forms.Form):
    def __init__(self, *args, policy, binding, fa=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.binding = binding
        for key, spec in binding.fields.items():
            old = policy.unknown_policies.get(key, {})
            title = label_field(key,spec,fa)
            values = old.get('values', [old['value']] if 'value' in old else [])
            self.fields['mode_' + key] = forms.ChoiceField(label=title, choices=[(m,f if fa else e) for m,f,e in MODES],
                initial=old.get('mode','MARK_INCOMPLETE'),
                help_text='برای مقادیر نامشخص یکی از روش‌ها را انتخاب کنید.' if fa else 'Choose how missing values are handled.')
            self.fields['value_' + key] = forms.CharField(label=title + (' — مقدار / مقادیر' if fa else ' — value(s)'),
                required=False, max_length=1000, initial=', '.join(str(v).lower() if isinstance(v,bool) else str(v) for v in values),
                help_text='سناریوها با کاما جدا شوند؛ true/false برای بولین' if fa else 'Comma-separated scenarios; true/false for boolean.')

    def clean(self):
        data = super().clean()
        config = {}
        for key,spec in self.binding.fields.items():
            mode = data.get('mode_' + key)
            if not mode:
                continue
            entry = {'mode':mode}
            if mode in ('USE_DEFAULT','USE_SCENARIOS'):
                try:
                    raw = data.get('value_' + key,'')
                    values = [parse_value(v.strip(),spec) for v in raw.split(',') if v.strip()]
                    if mode == 'USE_DEFAULT' and len(values) != 1 or mode == 'USE_SCENARIOS' and not 1 <= len(values) <= 16:
                        raise ValueError('Invalid number of values')
                    entry['value' if mode == 'USE_DEFAULT' else 'values'] = values[0] if mode == 'USE_DEFAULT' else values
                except (ValueError,OverflowError):
                    self.add_error('value_' + key,'Invalid value or count.')
            config[key] = entry
        self.config = config
        return data

def condition_summary(node, binding, fa):
    if not node:
        return 'همیشه' if fa else 'Always'
    if not isinstance(node, dict):
        return 'شرط نامعتبر' if fa else 'Invalid condition'
    if 'and' in node or 'or' in node:
        key = 'and' if 'and' in node else 'or'
        join = (' و ' if key == 'and' else ' یا ') if fa else (' AND ' if key == 'and' else ' OR ')
        return '(' + join.join(condition_summary(c,binding,fa) for c in node[key]) + ')'
    if 'not' in node:
        return ('نه ' if fa else 'NOT ') + '(' + condition_summary(node['not'],binding,fa) + ')'
    key = node.get('field','?')
    field = binding.fields.get(key)
    title = label_field(key,field,fa) if field else key
    operators = {'eq':'=', 'ne':'≠', 'gt':'>', 'gte':'≥', 'lt':'<', 'lte':'≤',
                 'in':'در مجموعه' if fa else 'in', 'not_in':'خارج مجموعه' if fa else 'not in',
                 'is_null':'نامشخص' if fa else 'is unknown', 'is_not_null':'مشخص' if fa else 'is known'}
    op = node.get('operator','?')
    if op in ('is_null','is_not_null'):
        return title + ' ' + operators[op]
    value = node.get('value')
    def value_label(v):
        if v is None:
            return 'نامشخص' if fa else 'Unknown'
        if isinstance(v,bool):
            return ('بله' if v else 'خیر') if fa else ('Yes' if v else 'No')
        if fa and key == 'shipment_type':
            return {'air':'هوایی','sea':'دریایی','road':'زمینی','rail':'ریلی'}.get(v,str(v))
        return str(v)
    value = ', '.join(value_label(v) for v in value) if isinstance(value,list) else value_label(value)
    return title + ' ' + operators.get(op,op) + ' ' + value


def effect_summary(effect, binding, fa):
    op = effect.get('operation','?')
    title = next((f if fa else e for key,f,e in OPS if key==op),op)
    parts = [title]
    if 'value' in effect:
        parts.append(str(effect['value']) + (' روز' if fa else ' days'))
    if 'field' in effect:
        key=effect['field']
        field=binding.fields.get(key)
        parts.append(label_field(key,field,fa) if field else key)
    if effect.get('calendar'):
        parts.append(str(effect['calendar']))
    return ' · '.join(parts)
