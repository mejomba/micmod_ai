"""Soft deletes follow the same parent and Order locks as allocation writers."""
from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.http import JsonResponse

from .gio_planning import validate_gio_release
from .gio_sepidar import gio_is_locked
from .models import GIO, GIOItem, Packing, PackingItem
from .packing_allocations import lock_orders
from .packing_proposals import ProposalError, guard_packing_delete, proposal_error_payload


def _error(message, status):
    return JsonResponse({'success': False, 'error': message}, status=status)


def _delete(obj, request):
    obj.extra_data.request = request
    obj.is_deleted = True
    obj.save()
    return JsonResponse({'success': True})


def _delete_packing(request, obj, whole_document):
    pk = obj.pk if whole_document else obj.packing_id
    packing = Packing.objects.select_for_update().filter(pk=pk).first()
    if not packing or not request.user.is_active or not packing.user_has_workflow_access(request.user):
        return _error('Packing workflow access denied.', 403)
    if whole_document:
        try:
            guard_packing_delete(packing)
        except ProposalError as exc:
            return JsonResponse({'success': False, 'error': exc.fa, **proposal_error_payload(exc)}, status=exc.status)
        orders = packing.packing_item_rel.filter(order_id__isnull=False).values_list('order_id', flat=True)
        lock_orders(orders)
        return _delete(packing, request)

    row = PackingItem.objects.select_for_update().filter(pk=obj.pk, packing=packing).first()
    if not row:
        return _error('Packing row changed. Reload the document.', 409)
    if row.sepidar_transfer_lines.filter(transfer__status__in=('success', 'sending', 'unknown')).exists():
        return _error('A Sepidar transfer exists. The row is locked.', 409)
    if row.order_id:
        lock_orders([row.order_id])
    return _delete(row, request)


def _delete_gio(request, obj, whole_document):
    pk = obj.pk if whole_document else obj.gio_id
    gio = GIO.objects.select_for_update().filter(pk=pk).first()
    if not gio:
        return _error('GIO is unavailable.', 404)
    if gio_is_locked(gio):
        return _error('GIO is locked after Sepidar sending.', 409)
    user = request.user
    permission = 'order.delete_gio' if whole_document else 'order.delete_gioitem'
    if (not user.is_active or not user.has_perm(permission)
            or not GIO.objects.get_access_object(user, lst=False).filter(pk=pk).exists()):
        return _error('GIO access denied.', 403)

    rows = GIOItem.objects.filter(gio=gio)
    if not whole_document:
        obj = rows.select_for_update().filter(pk=obj.pk).first()
        if not obj:
            return _error('GIO row changed. Reload the document.', 409)
        rows = rows.filter(pk=obj.pk)
    releases = defaultdict(Decimal)
    try:
        # Lock Orders while the parent prevents changes to this set of rows.
        for order_id, amount in rows.exclude(order_id=None).values_list('order_id', 'quantity'):
            releases[order_id] += Decimal(str(amount or 0))
        lock_orders(releases)
        for order_id, amount in releases.items():
            validate_gio_release(order_id, amount)
    except (ValueError, ArithmeticError) as exc:
        return _error(str(exc), 409)
    return _delete(gio if whole_document else obj, request)


@transaction.atomic
def delete_allocation_object(request, kind, obj):
    if request.method != 'POST':
        return _error('POST required.', 405)
    if not obj or not request.user.is_authenticated:
        return _error('Document access denied.', 403)
    if kind in ('gio', 'gioitem'):
        return _delete_gio(request, obj, kind == 'gio')
    return _delete_packing(request, obj, kind == 'packing')
