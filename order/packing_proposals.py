"""Draft proposals and the transaction that turns one into an actual allocation."""
from dataclasses import dataclass
from decimal import Decimal
import json

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .gio_planning import STAGE_FIELD, order_access_scope, scoped_orders
from .models import Order, Packing, PackingItem, PackingProposal
from .packing_allocations import active_packing_rows, create_packing_item, lock_orders, validate_new_row
from .packing_planning import packing_capacity_queryset
from .scheduling_rules import PACKING_ALLOCATION_STAGE


PROPOSAL_STAGES = (
    'تایید بازرگانی', 'تایید مهندس', 'ارسال به تامین کننده',
    'تایید تامین کننده', 'تایید نهایی بازرگانی', 'پرداخت / PACKING / GIO',
)
DRAFT = 'پیش‌نویس'
MAX_NEW_PROPOSALS = 100
Status = PackingProposal.Status

# Each error is also used by the create page and the portal's workflow feedback.
ERRORS = {
    'forbidden': ('مجوز ویرایش پیشنهاد این سند یا سفارش را ندارید.', 'You cannot edit proposals for this document or order.', 403),
    'unavailable': ('سند یا پیشنهاد در دسترس نیست.', 'The document or proposal is unavailable.', 404),
    'locked': ('پیشنهاد فقط در پیش‌نویس معتبر و باز قابل تغییر است.', 'Proposals can only be changed in a valid, unlocked draft.', 409),
    'stage': ('مرحلهٔ فعلی سفارش برای این عملیات مجاز نیست.', 'The current order stage is not eligible for this action.', 409),
    'no_gio': ('برای تأیید، سفارش به GIO فعال نیاز دارد.', 'An active GIO is required to confirm this proposal.', 409),
    'capacity': ('مقدار از ظرفیت واقعی فعلی بیشتر است. مقدار را اصلاح کنید.', 'The quantity exceeds current capacity. Edit the proposal quantity.', 409),
    'duplicate': ('برای این سفارش در همین سند ردیف پیشنهادی باز یا تخصیص متعارض وجود دارد.', 'This document already has a pending proposal or a conflicting allocation for this order.', 409),
    'stale': ('نسخهٔ پیشنهاد تغییر کرده است. صفحه را تازه‌سازی کنید.', 'The proposal changed. Reload the page and review the current revision.', 409),
    'closed': ('این پیشنهاد قبلاً بسته شده است.', 'This proposal is already closed.', 409),
    'quantity': ('مقدار مثبت، حداکثر ۹۹۹۹۹۹۹۹۹٫۹۹۹۹ و حداکثر چهار رقم اعشار وارد کنید.', 'Enter a positive quantity up to 999999999.9999 with at most four decimal places.', 400),
    'representation': ('ثبت دقیق این مقدار در ردیف واقعی ممکن نیست.', 'This amount cannot be stored accurately in an actual Packing row.', 409),
    'note': ('یادداشت باید حداکثر ۲۵۵ نویسه باشد.', 'The note can contain at most 255 characters.', 400),
    'pending': ('ابتدا همهٔ پیشنهادهای باز را تأیید یا لغو کنید.', 'Confirm or cancel every pending proposal first.', 409),
    'actual_required': ('برای خروج از پیش‌نویس حداقل یک ردیف واقعی فعال لازم است.', 'At least one active actual row is required to leave the draft.', 409),
    'unsaved': ('ابتدا تغییرات ردیف‌ها را با ثبت پکینگ ذخیره کنید.', 'Save Packing row changes before changing the workflow.', 409),
    'invalid': ('اطلاعات پیشنهاد معتبر نیست.', 'The proposal request is invalid.', 400),
}


class ProposalError(ValueError):
    def __init__(self, code, *, row=None):
        self.code = code
        self.row = row
        self.fa, self.en, self.status = ERRORS[code]
        super().__init__(self.fa)


def proposal_error_payload(error):
    return {'error_code': f'packing_proposal_{error.code}', 'message_fa': error.fa,
            'message_en': error.en, 'row': error.row, 'res': {'ERROR': error.fa}}


def proposal_stage_filter():
    return Q(is_over=False, last_work_flow__is_deleted=False, **{f'{STAGE_FIELD}__in': PROPOSAL_STAGES})


def _proposal_stage_scope(user):
    return scoped_orders(user).filter(proposal_stage_filter())


def proposal_eligibility_filter():
    return proposal_stage_filter() & Q(remaining_packing__gt=0)


def actual_unavailable_reason(stage, gio, capacity):
    if stage != PACKING_ALLOCATION_STAGE:
        return 'stage'
    if gio <= 0:
        return 'no_gio'
    if capacity <= 0:
        return 'capacity'
    return ''


def proposal_orders(user):
    """Proposal eligibility has its own stage and remaining-order tests."""
    return packing_capacity_queryset(scoped_orders(user)).filter(proposal_eligibility_filter())


def proposal_order_scope(user):
    # History and cancellation still serve orders whose commercial eligibility changed.
    if user.is_active and user.is_superuser:
        return Order._base_manager.all()
    return order_access_scope(user)


def packing_destination(packing):
    last_flow = packing.get_flow().last()
    if last_flow and last_flow.wf_status in (1, 2, 3, 4, 5):
        return Packing.normalize_workflow_state_name(last_flow.current_state_name)
    return None


def require_proposal_editor(user, packing=None):
    if not user.is_authenticated or not user.is_active:
        raise ProposalError('forbidden')
    if packing is None:
        if not Packing.user_can_create_workflow(user):
            raise ProposalError('forbidden')
        return
    if packing.is_deleted:
        raise ProposalError('unavailable')
    if not packing.user_has_workflow_access(user):
        raise ProposalError('forbidden')
    if (packing_destination(packing) != DRAFT or packing.sepidar_wh_to_wh
            or packing.sepidar_transfers.exists()):
        raise ProposalError('locked')


def can_edit_proposals(user, packing):
    try:
        require_proposal_editor(user, packing)
    except ProposalError:
        return False
    return True


def guard_packing_exit(packing, *, forward):
    """Call under the Packing lock before any workflow side effects."""
    if not forward:
        # A legacy Back from index zero would wrap to the last stage.
        if packing.workflow_state_index() == 0 and packing.proposals.exists():
            raise ProposalError('locked')
        return
    if packing.proposals.filter(status=Status.PENDING).exists():
        raise ProposalError('pending')
    if packing.workflow_state_index() == 0 and packing.proposals.exists():
        if packing_destination(packing) != DRAFT:
            raise ProposalError('locked')
        if not packing.packing_item_rel.filter(is_deleted=False).exists():
            raise ProposalError('actual_required')


def guard_packing_delete(packing):
    if packing.proposals.filter(status=Status.PENDING).exists():
        raise ProposalError('pending')


def guard_actual_row_add(packing, order_id):
    """Protect the reverse order of the race (confirmation commits first)."""
    if (packing.proposals.filter(order_id=order_id, status=Status.CONFIRMED).exists()
            and active_packing_rows(packing, order_id).exists()):
        raise ProposalError('duplicate')


def positive_id(raw):
    try:
        if isinstance(raw, bool) or not str(raw).isascii() or not str(raw).isdecimal():
            raise ValueError
        value = int(raw)
        if 0 < value <= 9223372036854775807:
            return value
    except (TypeError, ValueError):
        pass
    raise ProposalError('invalid')


def proposal_fields(raw_quantity, note):
    try:
        if not isinstance(raw_quantity, (str, Decimal, int)) or isinstance(raw_quantity, bool):
            raise ValidationError('Invalid quantity.')
        if len(str(raw_quantity)) > 64:
            raise ValidationError('Invalid quantity.')
        quantity = PackingProposal._meta.get_field('quantity').clean(raw_quantity, None)
    except ValidationError as exc:
        raise ProposalError('quantity') from exc
    if not isinstance(note, str) or len(note.strip()) > 255 or '\x00' in note:
        raise ProposalError('note')
    return quantity, note.strip()


@dataclass(frozen=True)
class ProposalCommand:
    action: str
    target: int
    revision: int | None = None
    fields: tuple[Decimal, str] | None = None

    @property
    def row(self):
        return f'proposal-{"new-" if self.action == "add" else ""}{self.target}'


def parse_proposal_command(action, data):
    if action not in ('add', 'edit', 'cancel', 'confirm'):
        raise ProposalError('invalid')
    target = positive_id(data.get('order' if action == 'add' else 'proposal'))
    row = f'proposal-{"new-" if action == "add" else ""}{target}'
    try:
        revision = None if action == 'add' else positive_id(data.get('revision'))
        fields = None
        if action in ('add', 'edit') or (
            action == 'confirm' and ('quantity' in data or 'note' in data)
        ):
            fields = proposal_fields(data.get('quantity'), data.get('note', ''))
    except ProposalError as exc:
        exc.row = row
        raise
    return ProposalCommand(action, target, revision, fields)


def parse_proposal_commands(raw, *, initial=False):
    """Parse independently of Quick Packing's actual-row parser."""
    if not raw:
        return []
    try:
        rows = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ProposalError('invalid') from exc
    if not isinstance(rows, list) or len(rows) > MAX_NEW_PROPOSALS:
        raise ProposalError('invalid')
    commands = []
    seen = set()
    for data in rows:
        if not isinstance(data, dict):
            raise ProposalError('invalid')
        command = parse_proposal_command('add' if initial else data.get('action'), data)
        if command.row in seen:
            raise ProposalError('duplicate', row=command.row)
        seen.add(command.row)
        commands.append(command)
    return commands


def lock_proposal_commands(packing, commands):
    """The Packing parent is already locked or was just inserted."""
    ids = {command.target for command in commands if command.action != 'add'}
    if not ids:
        return {}
    proposals = {
        row.pk: row for row in packing.proposals.select_for_update().filter(pk__in=ids).order_by('pk')
    }
    for command in commands:
        if command.action != 'add' and command.target not in proposals:
            raise ProposalError('unavailable', row=command.row)
    return proposals


def _check_order_scope(order, user):
    if not order or not proposal_order_scope(user).filter(pk=order.pk).exists():
        raise ProposalError('forbidden')


def _check_proposal_amount(order, user, quantity):
    _check_order_scope(order, user)
    if not _proposal_stage_scope(user).filter(pk=order.pk).exists():
        raise ProposalError('stage')
    # Read actual allocations only. Use decimal representations of the
    # stored operational floats to avoid subtraction artefacts such as 0.3-0.1.
    total = Decimal(str(order.final_quantity))
    actual = PackingItem.objects.filter(order=order, packing__is_deleted=False)
    amounts = [Decimal(str(amount or 0)) for amount in actual.values_list('quantity', flat=True)]
    if any(not amount.is_finite() for amount in amounts):
        raise ProposalError('capacity')
    used = sum(amounts, Decimal(0))
    if not total.is_finite() or not used.is_finite() or quantity > total - used:
        raise ProposalError('capacity')


def create_pending(packing, order, user, quantity, note):
    """Packing and Order are already locked (a just-inserted Packing is owned)."""
    require_proposal_editor(user, packing)
    _check_proposal_amount(order, user, quantity)
    if packing.proposals.filter(order=order, status=Status.PENDING).exists():
        raise ProposalError('duplicate')
    return PackingProposal.objects.create(packing=packing, order=order, quantity=quantity, note=note,
                                          created_by=user, updated_by=user)


def _confirm(packing, proposal, order, request):
    if active_packing_rows(packing, order.pk).exists():
        raise ProposalError('duplicate')
    current = packing_capacity_queryset(_proposal_stage_scope(request.user)).filter(pk=order.pk).first()
    if current is None or not current.last_work_flow_id or (
        current.last_work_flow.current_state_name != PACKING_ALLOCATION_STAGE
    ):
        raise ProposalError('stage')
    if current.active_gio <= 0:
        raise ProposalError('no_gio')
    amount = float(proposal.quantity)
    if Decimal(str(amount)) != proposal.quantity:
        raise ProposalError('representation')
    try:
        quantity = validate_new_row(packing, order, request.user, amount)
    except ValueError as exc:
        raise ProposalError('capacity') from exc
    return create_packing_item(packing, order, quantity, request)


def apply_proposal_command(request, packing, command, proposals, orders):
    """Apply one command with the Packing, Proposal and Order locks held."""
    user = request.user
    try:
        if command.action == 'add':
            return create_pending(packing, orders.get(command.target), user, *command.fields)
        proposal = proposals[command.target]
        order = orders.get(proposal.order_id)
        _check_order_scope(order, user)
        closed_status = {'cancel': Status.CANCELLED, 'confirm': Status.CONFIRMED}.get(command.action)
        if closed_status == proposal.status and command.revision == proposal.revision - 1:
            if command.fields is not None and command.fields != (proposal.quantity, proposal.note):
                raise ProposalError('stale')
            return proposal
        if command.revision != proposal.revision:
            raise ProposalError('stale')
        if proposal.status != Status.PENDING:
            raise ProposalError('closed')
        if command.action == 'edit' and command.fields == (proposal.quantity, proposal.note):
            return proposal
        if command.fields is not None:
            proposal.quantity, proposal.note = command.fields
            _check_proposal_amount(order, user, proposal.quantity)
        if closed_status is not None:
            if command.action == 'confirm':
                proposal.confirmed_item_id = _confirm(packing, proposal, order, request).pk
            proposal.status = closed_status
            proposal.closed_by = user
            proposal.closed_at = timezone.now()
        proposal.revision += 1
        proposal.updated_by = user
        proposal.save()
        return proposal
    except ProposalError as exc:
        exc.row = command.row
        raise


@transaction.atomic
def mutate_proposal(request, packing_id, action, data):
    """Lock Packing -> Proposal (existing only) -> Order. Return the durable result."""
    packing = Packing._base_manager.select_for_update().filter(pk=packing_id).first()
    if not packing:
        raise ProposalError('unavailable')
    require_proposal_editor(request.user, packing)
    # The legacy single-row confirmation has always confirmed stored fields.
    command = parse_proposal_command(action, data if action != 'confirm' else {
        'proposal': data.get('proposal'), 'revision': data.get('revision'),
    })
    proposals = lock_proposal_commands(packing, [command])
    order_id = command.target if command.action == 'add' else proposals[command.target].order_id
    return apply_proposal_command(request, packing, command, proposals, lock_orders([order_id]))
