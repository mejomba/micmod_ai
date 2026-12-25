"""Read stored complete-receipt quantities, independently of selected milestone."""
from decimal import Decimal, InvalidOperation

from django.contrib.contenttypes.models import ContentType
from django.db.models import Case, F, FloatField, JSONField, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce
from workflow.scheduling.models import WorkflowForecast
from .forecast_presentation import display_datetime
from .scheduling_rules import TARGET

RECEIPT_COLUMNS = ('receipt_snapshot_received','receipt_snapshot_remaining','receipt_snapshot_at')


def annotate_receipt_snapshot(qs,kind,filters):
    if kind!='order' or not set(filters.get('columns') or ())&set(RECEIPT_COLUMNS):
        return qs
    records = WorkflowForecast.objects.filter(content_type=ContentType.objects.get_for_model(qs.model),
        object_id=OuterRef('pk'),target_stage=TARGET,target_event='exit',is_current=True)
    # Fetch only summary scalars, not shipment JSON; actual receipt quantity
    # is not inferred from warehouse stage or current Packing quantity.
    return qs.annotate(
        sc_receipt_required=Case(
            When(Q(quantity_mac__isnull=False)&~Q(quantity_mac=0),then=F('quantity_mac')),
            When(Q(quantity_trade__isnull=False)&~Q(quantity_trade=0),then=F('quantity_trade')),
            default=Coalesce('quantity',Value(0.0)),output_field=FloatField()),
        sc_receipt_received=Subquery(records.values('context_snapshot__result__received_quantity')[:1],output_field=JSONField()),
        sc_receipt_remaining=Subquery(records.values('context_snapshot__result__remaining_quantity')[:1],output_field=JSONField()),
        sc_receipt_discrepancy=Subquery(records.values('context_snapshot__result__allocation_discrepancy')[:1],output_field=JSONField()),
        sc_receipt_status=Subquery(records.values('forecast_status')[:1]),
        sc_receipt_at=Subquery(records.values('calculated_at')[:1]))


def receipt_values(obj,fa):
    result = dict.fromkeys(RECEIPT_COLUMNS)
    if (getattr(obj,'sc_cancelled',False) or obj.sc_queued or
            obj.sc_receipt_status not in ('actual','estimated','declared','provisional','incomplete') or
            obj.sc_receipt_discrepancy is not False or not obj.sc_receipt_at):
        return result
    try:
        required,received,remaining = (Decimal(str(value)) for value in
            (obj.sc_receipt_required,obj.sc_receipt_received,obj.sc_receipt_remaining))
        if (not all(value.is_finite() and value>=0 for value in (required,received,remaining))
                or required<=0 or received+remaining!=required):
            return result
    except (InvalidOperation,TypeError,ValueError):
        return result
    result.update(receipt_snapshot_received=received,receipt_snapshot_remaining=remaining,
                  receipt_snapshot_at=display_datetime(obj.sc_receipt_at,fa))
    return result
