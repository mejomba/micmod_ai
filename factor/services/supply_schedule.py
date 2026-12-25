"""Pure, read-only invoice line supply projection (Phase 12A).
All quantities and dates are line-specific evidence supplied by the adapter.
"""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional, Tuple

ZERO = Decimal('0')
SOURCES = ('warehouse', 'foreign', 'market', 'unverified')


def quantity(value):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError('Invalid quantity') from exc
    if not result.is_finite() or result < ZERO:
        raise ValueError('Quantity must be finite and nonnegative')
    return result


def calendar_date(value):
    if not isinstance(value, date) or isinstance(value, datetime):
        raise ValueError('Expected a local calendar date')
    return value


@dataclass(frozen=True)
class ExpectedPortion:
    quantity: Decimal
    day: date
    basis: str


@dataclass(frozen=True)
class Allocation:
    allocation_id: str
    source: str
    quantity: Decimal
    confirmed: Decimal = ZERO
    expected: Tuple[ExpectedPortion, ...] = ()
    source_ref: Optional[str] = None
    discrepancy: bool = False


@dataclass(frozen=True)
class SupplyResult:
    required: Decimal
    allocated: Decimal
    confirmed: Decimal
    remaining: Decimal
    unallocated: Decimal
    unknown: Decimal
    sources: dict
    timeline: Tuple[ExpectedPortion, ...]
    first_available: Optional[date]
    next_date: Optional[date]
    next_quantity: Decimal
    complete_date: Optional[date]
    status: str
    notes: Tuple[str, ...]


def project_line(required, allocations, today):
    required = quantity(required)
    today = calendar_date(today)
    totals = {source: {'allocated': ZERO, 'confirmed': ZERO} for source in SOURCES}
    allocated = confirmed = ZERO
    schedule = {}
    notes = set()
    ids = set()
    conflict = False
    for allocation in allocations:
        if allocation.source not in SOURCES:
            raise ValueError('Unknown supply source')
        if not allocation.allocation_id or allocation.allocation_id in ids:
            raise ValueError('Allocation identity must be unique per line')
        ids.add(allocation.allocation_id)
        qty = quantity(allocation.quantity)
        actual = quantity(allocation.confirmed)
        allocated += qty
        totals[allocation.source]['allocated'] += qty
        if actual > qty or allocation.discrepancy or allocation.source == 'unverified':
            conflict = True
            notes.add('allocation_discrepancy')
        else:
            confirmed += actual
            totals[allocation.source]['confirmed'] += actual
        pending = max(ZERO, qty - actual)
        portions = tuple(allocation.expected)
        if sum((quantity(p.quantity) for p in portions), ZERO) > pending:
            conflict = True
            notes.add('forecast_exceeds_allocation')
            continue
        for portion in portions:
            amount = quantity(portion.quantity)
            when = calendar_date(portion.day)
            if not amount:
                continue
            if not portion.basis.strip():
                raise ValueError('Forecast evidence is required')
            if when < today:
                notes.add('overdue_forecast')
                continue
            key = (when, portion.basis)
            schedule[key] = schedule.get(key, ZERO) + amount
    if allocated > required:
        conflict = True
        notes.add('overallocated_line')
    unallocated = max(ZERO, required - allocated)
    if unallocated:
        notes.add('unallocated_quantity')
    if conflict:
        confirmed = ZERO
        for values in totals.values():
            values['confirmed'] = ZERO
        schedule.clear()
    remaining = max(ZERO, required - confirmed)
    timeline = tuple(ExpectedPortion(amount, when, basis)
                     for (when, basis), amount in sorted(schedule.items()))
    dated = sum((p.quantity for p in timeline), ZERO)
    unknown = max(ZERO, remaining - dated)
    if unknown:
        notes.add('unknown_supply_date')
    if timeline:
        notes.add('conditional_forecast')
    next_day = timeline[0].day if timeline else None
    next_qty = sum((p.quantity for p in timeline if p.day == next_day), ZERO)
    first = None if conflict else today if confirmed else next_day
    complete = None if conflict or unknown else today if not remaining else timeline[-1].day
    status = ('discrepancy' if conflict else 'ready' if not remaining else
              'partial' if confirmed else 'conditional' if timeline else 'unknown')
    return SupplyResult(required, allocated, confirmed, remaining, unallocated,
                        unknown, totals, timeline, first, next_day, next_qty,
                        complete, status, tuple(sorted(notes)))


def order_completion_portion(line_remaining, order_allocations, order_required,
                             complete_day, *, coverage_verified, basis='order_complete_receipt'):
    remaining = quantity(line_remaining)
    allocated = quantity(order_allocations)
    required = quantity(order_required)
    if (not coverage_verified or complete_day is None or not remaining or
            remaining > allocated or allocated > required):
        return ()
    return (ExpectedPortion(remaining, calendar_date(complete_day), basis),)
