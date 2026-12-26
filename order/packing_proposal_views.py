"""Quick Packing proposal reads and CSRF-protected commands."""
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Case, Q, Value, When
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .forecast_presentation import stage_label
from .models import Packing, PackingProposal
from .order_list_access import is_mac_price_viewer, order_price_values
from .packing_planning import packing_capacity_queryset
from .packing_proposals import (
    ERRORS, ProposalError, actual_unavailable_reason, mutate_proposal, proposal_eligibility_filter,
    proposal_error_payload, proposal_order_scope, proposal_orders,
    require_proposal_editor,
)
from .scheduling_rules import PACKING_ALLOCATION_STAGE


def other_pending_proposals(user, order_ids, packing=None):
    """Only caller-visible, pending quantities, grouped by the exact Order."""
    ids = set(order_ids)
    if not ids:
        return {}
    candidates = PackingProposal.objects.filter(
        order_id__in=ids, order__in=proposal_order_scope(user),
        status=PackingProposal.Status.PENDING, packing__is_deleted=False,
    )
    if packing is not None:
        candidates = candidates.exclude(packing_id=packing.pk)
    rows = list(candidates.order_by('packing_id').values_list(
        'order_id', 'packing_id', 'packing__packing_number', 'quantity',
    ))
    visible = Packing.visible_workflow_ids(user, {row[1] for row in rows})
    summaries = {pk: {'total': Decimal('0'), 'packings': []} for pk in ids}
    for order_id, packing_id, number, quantity in rows:
        if packing_id in visible:
            summary = summaries[order_id]
            summary['total'] += quantity
            summary['packings'].append({'number': number or str(packing_id), 'quantity': str(quantity)})
    for summary in summaries.values():
        summary['total'] = str(summary['total'])
    return summaries


def _order_display(order, show_prices):
    item = order.final_item
    stage = order.last_work_flow.current_state_name if order.last_work_flow_id else ''
    display = {
        'id': str(order.pk), 'number': order.order_number or str(order.pk),
        'sku': item.sku if item else '', 'part': item.part_number if item else '',
        'stage_fa': stage_label(stage, True), 'stage_en': stage_label(stage, False),
        'capacity': format(order.packing_ready_quantity, '.15g'),
        'total_quantity': format(order.effective_quantity, '.15g'),
        'remaining_quantity_in_order': format(order.remaining_packing, '.15g'),
        'awaiting_gio': order.active_gio <= 0,
        'awaiting_stage': stage != PACKING_ALLOCATION_STAGE,
    }
    if show_prices and not order.is_deleted:
        display['order_prices'] = order_price_values(order)
    return display


def selected_proposal_rows(request, packing, items):
    """Return proposal rows and annotate the active item that represents each confirmation."""
    if not packing or not packing.user_can_view_workflow(request.user):
        return []
    scope = proposal_order_scope(request.user)
    proposals = list(packing.proposals.filter(order__in=scope).select_related(
        'created_by__profile', 'closed_by__profile',
    ).order_by('pk'))
    items_by_id = {item.pk: item for item in items}
    rows = []
    for proposal in proposals:
        item = items_by_id.get(proposal.confirmed_item_id)
        if item:
            item.quick_confirmed_proposal = proposal
        else:
            rows.append(proposal)
    if not rows:
        return []
    pending = other_pending_proposals(
        request.user, (row.order_id for row in rows if row.status == PackingProposal.Status.PENDING), packing,
    )
    orders = packing_capacity_queryset(scope.filter(pk__in={row.order_id for row in rows})).annotate(
        eligible=Case(
            When(Q(is_deleted=False, is_wh=False, is_bazar=False, cancel=False, sales_admin_cancel=False)
                 & proposal_eligibility_filter(), then=Value(True)),
            default=Value(False),
        ),
    ).select_related('item', 'item_trade', 'last_work_flow')
    item_order_ids = {item.order_id for item in items}
    by_id = {}
    show_prices = is_mac_price_viewer(request.user)
    if show_prices:
        orders = orders.select_related('currency')
    for order in orders:
        display = _order_display(order, show_prices)
        if order.pk in pending:
            display['other_pending'] = pending[order.pk]
        stage = order.last_work_flow.current_state_name if order.last_work_flow_id else ''
        reason = actual_unavailable_reason(stage, order.active_gio, order.packing_ready_quantity)
        if order.pk in item_order_ids:
            reason = 'duplicate'
        if reason:
            display['reason_fa'], display['reason_en'], _ = ERRORS[reason]
        display['eligible'] = order.eligible
        by_id[order.pk] = display
    rows.sort(key=lambda row: row.status != 'pending')
    return [(row, by_id[row.order_id]) for row in rows if row.order_id in by_id]


def _error_response(error):
    return JsonResponse(proposal_error_payload(error), status=error.status)


@login_required
@require_GET
def packing_proposal_search(request, pk=None):
    try:
        packing = None
        if pk is not None:
            packing = Packing.objects.filter(pk=pk).first()
            if packing is None:
                raise ProposalError('unavailable')
        require_proposal_editor(request.user, packing)
    except ProposalError as exc:
        return _error_response(exc)
    orders = proposal_orders(request.user)
    if packing:
        orders = orders.exclude(pk__in=packing.proposals.filter(status='pending').values('order_id'))
    query = request.GET.get('q', '').strip()[:100]
    if query:
        orders = orders.filter(
            Q(order_number__icontains=query)
            | Q(item_trade__sku__icontains=query) | Q(item_trade__part_number__icontains=query)
            | (Q(item_trade__isnull=True)
               & (Q(item__sku__icontains=query) | Q(item__part_number__icontains=query)))
        )
    show_prices = is_mac_price_viewer(request.user)
    if show_prices:
        orders = orders.select_related('currency')
    page = Paginator(orders.select_related('item', 'item_trade', 'last_work_flow').order_by('pk'), 20).get_page(
        request.GET.get('page', 1),
    )
    pending = other_pending_proposals(request.user, (order.pk for order in page), packing)
    return JsonResponse({
        'results': [dict(_order_display(order, show_prices), other_pending=pending[order.pk]) for order in page],
        'page': page.number, 'has_next': page.has_next(),
    })


@login_required
@require_POST
def packing_proposal_action(request, pk):
    try:
        proposal = mutate_proposal(request, pk, request.POST.get('action'), request.POST)
    except ProposalError as exc:
        return _error_response(exc)
    return JsonResponse({'proposal': proposal.pk, 'revision': proposal.revision, 'status': proposal.status,
                         'confirmed_item_id': proposal.confirmed_item_id})
