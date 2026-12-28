"""Coordinate market invoices. Only the process that committed a new attempt may transmit."""
from contextlib import contextmanager
import hashlib
import json
import math
import re
from types import SimpleNamespace
from uuid import UUID

from django.core import signing
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from sepidar.api_call import SepidarApiCall
from .models import MarketPurchaseAttempt as Attempt, MarketPurchaseAttemptLine as Line, OrderBazar

State = Attempt.State
BLOCKING = (State.SENDING, State.UNKNOWN)


class PurchaseError(Exception):
    pass


@contextmanager
def _sender_guard(key):
    # A reviewer must never clear a live sender. The durable DB rows survive loss
    # of this session. Recovery still requires operator verification of quiescence.
    if connection.vendor != 'postgresql' or not transaction.get_autocommit() or connection.in_atomic_block:
        raise PurchaseError('Market submission requires an independent PostgreSQL session.')
    lock_id = int.from_bytes(key.bytes[:8], 'big', signed=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_lock(%s)', [lock_id])
        if not cursor.fetchone()[0]:
            raise PurchaseError('Submission is already being processed.')
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_unlock(%s)', [lock_id])


def positive(value):
    if isinstance(value, bool) or not re.fullmatch(r'[1-9][0-9]{0,15}(?:\.0+)?', str(value)):
        raise PurchaseError('Expected a positive whole number.')
    number = int(str(value).split('.')[0])
    if number > 2**53 - 1:
        raise PurchaseError('Value exceeds portal precision.')
    return number


def snapshot(order):
    return dict(order=order.pk, item=order.item_id, item_ref=order.item.sepidar_id_0,
                quantity=order.quantity, purchased=order.buy_factor_quantity_in_sepidar or 0,
                invoices=order.buy_factors, updated=order.last_update_date.isoformat())


def stamp(order):
    return signing.Signer(salt='market-purchase').signature(json.dumps(snapshot(order), sort_keys=True))


def unresolved(order_ids):
    return Line.objects.filter(order_id__in=order_ids, attempt__state__in=BLOCKING).exists()


def _lock_orders(ids):
    orders = {o.pk: o for o in OrderBazar.objects.select_related('item').filter(
        pk__in=ids, item__isnull=False, item__is_deleted=False
    ).order_by('pk').select_for_update(of=('self',))}
    if set(orders) != set(ids):
        raise PurchaseError('Unavailable market order.')
    for order in orders.values():
        if (order.cancel or order.is_deleted or order.is_over or order.receipt_in_wh
                or order.sepidar_wh_code is not None):
            raise PurchaseError('Protected market order.')
    return orders


def _requested(data):
    # The existing Sepidar adapter groups keys by suffix, skipping template row zero.
    rows = {}
    for key, value in data.items():
        if not key.endswith(('portal_order_id', '-quantity', '-itemref', '-price', '-discount', '-addition')):
            continue
        match = re.fullmatch(r'form-(0|[1-9][0-9]*)-(portal_order_id|quantity|itemref|price|discount|addition)', key)
        if not match:
            raise PurchaseError('Invalid purchase row.')
        index, name = match.groups()
        if index != '0':
            rows.setdefault(index, {})[name] = value
    requested = {}
    pairs = set()
    for index, row in rows.items():
        pk = positive(row.get('portal_order_id'))
        pair = positive(row.get('itemref')), positive(row.get('quantity'))
        if pk in requested or pair in pairs:
            raise PurchaseError('Duplicate order or ambiguous invoice lines. Submit separately.')
        pairs.add(pair)
        requested[pk] = (*pair, data.get('market_snapshot_' + index))
    if not requested:
        raise PurchaseError('Empty purchase.')
    return requested


def _replay(attempt, actor, digest):
    if attempt.actor_id != actor.pk or attempt.fingerprint != digest:
        raise PurchaseError('Submission identity already used for a different request.')
    return attempt


def _recorded_quantity(order):
    # Warehouse consumers expect one tuple-keyed invoice link per saved line.
    if not isinstance(order.buy_factors, list):
        raise PurchaseError('Unverified invoice history.')
    total = 0
    identifiers = set()
    for entry in order.buy_factors:
        if not isinstance(entry, dict) or len(entry) != 1:
            raise PurchaseError('Invalid invoice history.')
        key, value = next(iter(entry.items()))
        if (not re.fullmatch(r'\([1-9][0-9]*, *[1-9][0-9]*\)', key)
                or not isinstance(value, list) or len(value) != 2):
            raise PurchaseError('Unrecognized historical invoice link.')
        identifiers.add(positive(value[0]))
        total += positive(value[1])
    if len(identifiers) != len(order.buy_factors) or total != (order.buy_factor_quantity_in_sepidar or 0):
        raise PurchaseError('Verify the recorded purchase quantities.')
    return total


def _reserve(actor, data, key, digest, requested):
    with transaction.atomic(durable=True):
        orders = _lock_orders(requested)
        old = Attempt.objects.filter(pk=key).first()
        if old:
            return _replay(old, actor, digest), False
        if unresolved(orders):
            raise PurchaseError('A purchase is unresolved. Do not resubmit.')
        lines = []
        for pk, order in orders.items():
            ref, qty, expected = requested[pk]
            bought = _recorded_quantity(order)
            if (ref != order.item.sepidar_id_0 or expected != stamp(order)
                    or not math.isfinite(order.quantity) or qty > order.quantity - bought):
                raise PurchaseError('Stale or inconsistent market order. Reload and verify capacity.')
            lines.append(Line(order=order, item_ref=ref, quantity=qty, snapshot=snapshot(order)))
        attempt = Attempt.objects.create(submission_id=key, actor=actor, fingerprint=digest,
                                         supplier_ref=positive(data.get('supplier')), state=State.SENDING)
        for line in lines:
            line.attempt = attempt
        Line.objects.bulk_create(lines)
        return attempt, True


def _record(attempt, orders, lines, result, request):
    invoice = positive(result['inventorypurchaseinvoiceid'])
    number = positive(result['number'])
    items = result['inventorypurchaseinvoice_item']
    if not isinstance(items, list) or len(items) != len(lines) or result.get('errors'):
        raise PurchaseError('Incomplete invoice.')
    if 'vendordlref' in result and positive(result['vendordlref']) != attempt.supplier_ref:
        raise PurchaseError('Supplier mismatch.')
    matches = {}
    for item in items:
        pair = positive(item['itemref']), positive(item['quantity'])
        identifier = positive(item['inventorypurchaseinvoiceitemid'])
        if pair in matches or identifier in matches.values():
            raise PurchaseError('Ambiguous invoice.')
        if 'inventorypurchaseinvoiceref' in item and positive(item['inventorypurchaseinvoiceref']) != invoice:
            raise PurchaseError('Invoice mismatch.')
        matches[pair] = identifier
    for line in lines:
        order = orders[line.order_id]
        if snapshot(order) != line.snapshot or (line.item_ref, line.quantity) not in matches:
            raise PurchaseError('Order or invoice differs from the reserved purchase.')
    for line in lines:
        order = orders[line.order_id]
        line.invoice_line_id = matches.pop((line.item_ref, line.quantity))
        line.save(update_fields=['invoice_line_id'])
        order.buy_factors.append({str((invoice, number)): (line.invoice_line_id, line.quantity)})
        order.buy_factor_quantity_in_sepidar = (order.buy_factor_quantity_in_sepidar or 0) + line.quantity
        order.editor_user = request.user
        order.extra_data.request = request
        order.save()
    attempt.invoice_id = invoice
    attempt.invoice_number = str(number)


def _finish(key, state, outcome, result=None, request=None, review=None):
    with transaction.atomic(durable=True):
        lines = list(Line.objects.filter(attempt_id=key).order_by('order_id'))
        if not lines:
            raise PurchaseError('Missing attempt lines.')
        if review:
            previous = Attempt.objects.get(pk=key)
            if previous.state == state and previous.evidence == review[1]:
                return previous
        orders = _lock_orders([line.order_id for line in lines]) if result is not None else None
        attempt = Attempt.objects.select_for_update().get(pk=key)
        if review:
            reviewer, evidence, reason = review
            if attempt.state not in BLOCKING:
                raise PurchaseError('Attempt already resolved.')
            if state == State.ABSENT and any(
                    attempt.outcome.get(k) for k in ('inventorypurchaseinvoiceid', 'number')):
                raise PurchaseError('Recorded invoice evidence conflicts with absence.')
            if result is not None:
                if positive(result.get('vendordlref')) != attempt.supplier_ref:
                    raise PurchaseError('Review requires matching supplier evidence.')
                for field in ('inventorypurchaseinvoiceid', 'number'):
                    if attempt.outcome.get(field) and positive(attempt.outcome[field]) != positive(result[field]):
                        raise PurchaseError('Recorded invoice identifiers differ.')
            attempt.reviewer = reviewer
            attempt.reviewed_at = timezone.now()
            attempt.evidence = evidence
            attempt.justification = reason
            request = SimpleNamespace(user=reviewer)
        else:
            if attempt.state != State.SENDING:
                raise PurchaseError('Attempt already resolved.')
            attempt.outcome = outcome
        if result is not None:
            _record(attempt, orders, lines, result, request)
        attempt.state = state
        attempt.save()
        return attempt


def reconcile(key, reviewer, evidence, reason):
    if not (reviewer.is_active and reviewer.is_superuser):
        raise PermissionDenied
    if (not reason.strip() or not isinstance(evidence, dict) or evidence.get('submission_id') != str(key)
            or not isinstance(evidence.get('reference'), str) or not evidence['reference'].strip()):
        raise PurchaseError('A matching evidence record and justification are required.')
    with _sender_guard(key):
        return _apply_review(key, (reviewer, evidence, reason))


def _apply_review(key, review):
    evidence = review[1]
    if evidence.get('decision') == 'absent' and 'invoice' not in evidence:
        return _finish(key, State.ABSENT, None, review=review)
    if evidence.get('decision') == 'success' and isinstance(evidence.get('invoice'), dict):
        return _finish(key, State.RECONCILED, None, result=evidence['invoice'], review=review)
    raise PurchaseError('Invalid evidence decision.')


def submit(request, data):
    actor = request.user
    if not (actor.is_authenticated and actor.is_active and actor.sepidar_code and
            (actor.is_superuser or actor.groups.filter(name__in=('bazar_user', 'bazar_admin')).exists())):
        raise PermissionDenied
    key = UUID(str(data.get('submission_id')))
    with _sender_guard(key):
        return _send_once(request, data, key)


def _send_once(request, data, key):
    actor = request.user
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()
    old = Attempt.objects.filter(pk=key).first()
    if old:
        return _replay(old, actor, digest)
    requested = _requested(data)
    # Prepare the existing wire format locally. Invalid financial data must not
    # create a sending record or start authentication against Sepidar.
    try:
        payload = SepidarApiCall.data.get_inventory_purchase_invoice_data(data, request=request)
        json.dumps(payload, allow_nan=False)
    except Exception as exc:
        raise PurchaseError('Invalid purchase data.') from exc
    wire = payload['inventorypurchaseinvoice_item']
    if (sorted((positive(row['itemref']), positive(row['quantity'])) for row in wire)
            != sorted((ref, qty) for ref, qty, _ in requested.values())):
        raise PurchaseError('Invoice lines do not match the selected orders.')
    try:
        attempt, created = _reserve(actor, data, key, digest, requested)
    except IntegrityError:
        old = Attempt.objects.filter(pk=key).first()
        if not old:
            raise
        return _replay(old, actor, digest)
    if not created:
        return attempt

    outcome = {}
    try:
        response = SepidarApiCall.send_market_purchase(payload)
        outcome['http'] = response.status_code
        # An explicit authentication/authorization denial refused the operation.
        # Other errors (including generic 400/409) do not establish non-creation.
        if response.status_code in (401, 403):
            return _finish(key, State.REJECTED, outcome)
        if response.status_code not in (200, 201):
            return _finish(key, State.UNKNOWN, outcome)
        result = response.json()
        for field in ('inventorypurchaseinvoiceid', 'number'):
            if isinstance(result.get(field), (int, str)):
                outcome[field] = str(result[field])[:64]
        return _finish(key, State.SUCCESS, outcome, result, request)
    except Exception as exc:
        # If even this write fails, the previously committed sending row still blocks.
        outcome['failure'] = type(exc).__name__
        return _finish(key, State.UNKNOWN, outcome)
