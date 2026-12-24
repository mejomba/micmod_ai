"""Read-only Packing picker forecasts. The caller supplies scoped live balances."""
from dataclasses import dataclass
from datetime import date

from django import forms
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db.models import (
    Case, CharField, DateField, Exists, F, FloatField, OuterRef, Q, Subquery,
    Value, When,
)
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, JSONObject, TruncDate
from django.utils.html import format_html, format_html_join

from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .allocation_milestones import READINESS_TARGETS
from .forecast_presentation import display_date
from .forms import PackingSafeForm
from .models import Order, OrderAllocationEvent
from .scheduling_milestones import GIO_ENTRY
from .scheduling_rules import ORDER_KEYS, ORDER_STAGES


@dataclass(frozen=True)
class ReadinessFilter:
    cutoff: date
    full: bool
    include_gio: bool

    fields = ('packing_ready_by', 'packing_ready_mode', 'packing_include_gio')

    @classmethod
    def from_params(cls, params, today):
        if not any(key in params for key in cls.fields):
            return None
        raw = params.get('packing_ready_by', '')
        mode = params.get('packing_ready_mode', 'partial')
        include = params.get('packing_include_gio', '0')
        cutoff = forms.DateField(
            input_formats=['%Y-%m-%d'], validators=[PackingSafeForm._validate_gregorian_year],
        ).clean(raw)
        if (raw != cutoff.isoformat() or cutoff < today or mode not in ('partial', 'full')
                or include not in ('0', '1')):
            raise ValidationError('Invalid Packing readiness filter.')
        return cls(cutoff, mode == 'full', include == '1')


def _quantity(field):
    # History serializes Decimal quantities as strings. Invalid legacy values
    # must fail the comparison without raising a database cast error.
    path = 'context_snapshot__result__' + field
    return Case(
        When(**{path + '__regex': r'^[0-9]{1,40}(\.[0-9]{1,40})?$'},
             then=Cast(KeyTextTransform.from_lookup(path), FloatField())),
        output_field=FloatField(),
    )


def readiness_rows(today, *, full, include_gio=True):
    """Correlate one current milestone with its order, including the route basis.

    The milestone's source_stage identifies the milestone itself. The actual
    route source and entry/exit target are in the stored shipment details.
    """
    key = 'full_packing_readiness' if full else 'first_packing_readiness'
    target, event = READINESS_TARGETS[key]
    ct = ContentType.objects.get_for_model(Order)
    queued = WorkflowForecastRefresh.objects.filter(workflow_key='order', object_id=OuterRef('object_id'))
    later_allocation = OrderAllocationEvent.objects.filter(
        Q(old_order_id=OuterRef('object_id')) | Q(new_order_id=OuterRef('object_id')),
        recorded_at__gt=OuterRef('as_of'),
    )
    other = WorkflowForecast.objects.filter(
        content_type=ct, object_id=OuterRef('object_id'), is_current=True, target_event=event,
        target_stage=READINESS_TARGETS['first_packing_readiness' if full else 'full_packing_readiness'][0],
        forecast_status__in=('estimated', 'provisional'), context_snapshot__result__ready_now=False,
    )
    conflict = other.filter(**{
        'effective_estimated_at__gt' if full else 'effective_estimated_at__lt': OuterRef('effective_estimated_at'),
    })
    route = 'context_snapshot__result__shipments__0__details__'
    rows = WorkflowForecast.objects.filter(
        content_type=ct, object_id=OuterRef('pk'), target_stage=target, target_event=event,
        is_current=True, forecast_status__in=('estimated', 'provisional'),
        forecast_source='calculated', actual_at__isnull=True, declared_at__isnull=True,
        effective_estimated_at=F('calculated_estimated_at'),
        as_of__gte=OuterRef('last_update_date'),
        context_snapshot__result__milestone_key=key,
        context_snapshot__result__ready_now=False,
        **{route + 'target_stage': GIO_ENTRY},
    ).filter(
        as_of__gte=OuterRef('last_work_flow__last_update_date'),
    ).filter(~Exists(queued), ~Exists(later_allocation), ~Exists(conflict)).alias(
        route_source=KeyTextTransform.from_lookup(route + 'source_stage'),
        route_event=KeyTextTransform.from_lookup(route + 'target_event'),
        required=_quantity('required_quantity'),
        remaining=_quantity('remaining_packing_quantity'),
        pending_gio=_quantity('pending_gio_quantity'),
        ready=_quantity('ready_now_quantity'),
    ).filter(
        route_source=OuterRef('picker_source'),
        route_event=OuterRef('picker_full_event' if full else 'picker_first_event'),
        required=OuterRef('effective_quantity'), remaining=OuterRef('remaining_packing'),
        pending_gio=OuterRef('remaining_gio'), ready=OuterRef('packing_ready_quantity'),
    ).annotate(day=TruncDate('effective_estimated_at')).filter(day__gte=today)
    # A provisional stage-entry estimate can qualify. Only a stage-exit proxy
    # depends on further GIO registration and requires explicit opt-in.
    if not include_gio:
        rows = rows.filter(route_event='entry')
    return rows.order_by()


def with_readiness_basis(qs):
    # Use the same current workflow FK as the picker. The generic workflow
    # object_id has no dedicated index and replaying history would scan it.
    current = Q(last_work_flow__content_type=ContentType.objects.get_for_model(Order),
                last_work_flow__object_id=F('pk'), last_work_flow__is_deleted=False,
                last_work_flow__wf_status__in=(1, 2, 3, 4, 5))
    return qs.alias(
        picker_source=Case(*(
            When(current & Q(packing_stage=label), then=Value(key))
            for key, (_, label, _) in zip(ORDER_KEYS, ORDER_STAGES)
        ), output_field=CharField()),
        picker_first_event=Case(
            When(active_gio__gt=F('active_packing'), then=Value('entry')),
            default=Value('exit'), output_field=CharField(),
        ),
        picker_full_event=Case(
            When(remaining_gio=0, then=Value('entry')),
            default=Value('exit'), output_field=CharField(),
        ),
    )


def with_readiness_day(qs, today, selection=None):
    """Use one date expression for both the inclusive cutoff and the sort key."""
    qs = with_readiness_basis(qs)
    if selection:
        live = Q(packing_ready_quantity__gt=0)
        if selection.full:
            live &= Q(packing_ready_quantity__gte=F('remaining_packing'))
        forecasts = readiness_rows(today, full=selection.full, include_gio=selection.include_gio)
        return qs.alias(packing_readiness=Case(
            When(packing_problem=True, then=Value(None)),
            When(live, then=Value(today)),
            default=Subquery(forecasts.values('day')[:1]), output_field=DateField(),
        )).filter(packing_readiness__lte=selection.cutoff)

    # Without a cutoff, show the next useful date for a partial balance.
    return qs.alias(packing_readiness=Case(
        When(packing_problem=True, then=Value(None)),
        When(packing_ready_quantity__gt=0, future_quantity__lte=0, then=Value(today)),
        When(packing_ready_quantity__gt=0, then=Subquery(readiness_rows(today, full=True).values('day')[:1])),
        default=Subquery(readiness_rows(today, full=False).values('day')[:1]),
        output_field=DateField(),
    ))


def readiness_page(qs, today):
    """Only the visible slice needs both dates and their confidence labels."""
    def prediction(full):
        rows = readiness_rows(today, full=full).annotate(
            prediction=JSONObject(day=F('day'), status=F('forecast_status')),
        )
        return Subquery(rows.values('prediction')[:1])

    current = WorkflowForecast.objects.filter(
        content_type=ContentType.objects.get_for_model(Order), object_id=OuterRef('pk'),
        is_current=True, target_event='entry',
    )
    return with_readiness_basis(qs).annotate(
        picker_first=prediction(False), picker_full=prediction(True),
        picker_has_first=Exists(current.filter(target_stage=READINESS_TARGETS['first_packing_readiness'][0])),
        picker_has_full=Exists(current.filter(target_stage=READINESS_TARGETS['full_packing_readiness'][0])),
        picker_queued=Exists(WorkflowForecastRefresh.objects.filter(
            workflow_key='order', object_id=OuterRef('pk'))),
    )


def readiness_cell(order, fa):
    """Render only trusted local labels and dates, in both portal languages."""
    lines = []
    live = order.packing_ready_quantity
    if live > 0:
        lines.append(('اکنون قابل استفاده', 'Available now'))
    if order.packing_problem:
        lines.append(('مغایرت تخصیص', 'Allocation discrepancy'))
    elif order.future_quantity > 0:
        for full, prediction, stored in (
            (False, order.picker_first, order.picker_has_first),
            (True, order.picker_full, order.picker_has_full),
        ):
            if not full and live > 0:
                continue
            title = ('کل مانده', 'Full remainder') if full else ('اولین بخش', 'First part')
            if not prediction:
                if order.picker_queued:
                    reason = ('در انتظار به‌روزرسانی', 'Refresh pending')
                elif stored:
                    reason = ('نامشخص؛ نیازمند بررسی یا به‌روزرسانی', 'Unknown · review or refresh')
                else:
                    reason = ('نامشخص؛ بدون پیش‌بینی', 'Unknown · no forecast')
                lines.append(tuple(f'{label} · {message}' for label, message in zip(title, reason)))
                continue
            needs_gio = order.remaining_gio > 0 if full else order.active_gio <= order.active_packing
            if needs_gio:
                note = ('مشروط به ثبت GIO (پایان مرحله)', 'Conditional · GIO required (stage exit)')
            elif prediction['status'] == 'provisional':
                note = ('برآورد موقت ورود به مرحله', 'Provisional · stage entry')
            else:
                note = ('برآورد ورود به مرحله', 'Estimated stage entry')
            lines.append(tuple(
                f'{title[i]} · {display_date(prediction["day"], i == 0)} · {note[i]}'
                for i in range(2)
            ))
    return format_html_join('', '<small class="d-block" data-pk-fa="{}" data-pk-en="{}">{}</small>',
                            ((persian, english, persian if fa else english) for persian, english in lines))
