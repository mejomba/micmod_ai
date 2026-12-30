"""Quantity partitions from authorized evidence. No scheduling or service calls."""
from collections import defaultdict
from datetime import date

from django.utils.crypto import salted_hmac

from factor.services.supply_schedule import ZERO, Allocation, ExpectedPortion, project_line, quantity
from micmod_base.quotation_supply_math import compose_quote
from order.models import Order

from .reconciliation import source_type


def portion(key, amount, source=None, *, order=None, packing=None, warehouse=None,
            market=None, ready=False, received=False, receipt_date=None, issue=None):
    # Hide operational primary keys (especially receipt lines and GIOs).
    identifier = salted_hmac("shop.supply.portion", key, algorithm="sha256").hexdigest()
    return dict(id=identifier, quantity=quantity(amount), source=source, order_id=order,
                packing_id=packing, order_bazar_id=market, warehouse_code=warehouse, received=received,
                receipt_date=receipt_date, ready=ready, declared_date=None,
                estimated_date=None, arrival_date=None, effective_date=None,
                forecast_status=None, date_source=None, scope=None, pending_refresh=False,
                qualifications=[issue] if issue else [])


def split(part, evidence):
    key = "%s:%s" % part.key
    obj = part.record
    if isinstance(obj, Order):
        if not part.restricted and not part.legacy and part.source == "FOREIGN":
            yield from evidence.order_parts(key, obj, part.amount, part.received, part.can_project)
            return
        order, warehouse = obj.pk, None
        issue = "unattributed" if part.restricted else "no_verified_timing"
    elif obj.wh_reserve_id:
        order, warehouse = None, obj.wh_reserve.sepidar_wh_code
        issue = "other_warehouse" if warehouse != 2 else "unverified_reservation"
    else:
        order, warehouse = None, obj.wh_code
        issue = "no_verified_timing"
    market = None if isinstance(obj, Order) else obj.order_bazar_id
    if part.ready:
        yield portion(key + ":ready", part.ready, part.source, warehouse=warehouse,
                      ready=True, issue="readiness_start_unknown")
    if part.received:
        yield portion(key + ":received", part.received, part.source, order=order,
                      warehouse=2, market=market, received=True, issue="receipt_only")
    remaining = part.amount - part.ready - part.received
    if remaining:
        yield portion(key + ":remaining", remaining, part.source, order=order,
                      warehouse=warehouse, market=market, issue=issue)


def summarize(identity, required, rows, today, *, discrepancy=False, informational=False):
    """Keep row identity outside the date/basis grouping of the invoice projector."""
    rows = list(rows)
    discrepancy |= any("discrepancy" in row["qualifications"] for row in rows)
    ids = {row["id"] for row in rows}
    if len(ids) != len(rows) or sum((row["quantity"] for row in rows), ZERO) != required:
        discrepancy = True
        rows = [portion(identity + ":unresolved", required, issue="discrepancy")] if required else []
    allocations, groups, unknown = [], defaultdict(list), []
    for row in rows:
        day = row["effective_date"]
        amount = row["quantity"]
        if discrepancy:
            row["ready"] = False
            day = row["effective_date"] = None
            if "discrepancy" not in row["qualifications"]:
                row["qualifications"].append("discrepancy")
        if not row["forecast_status"]:
            reasons = set(row["qualifications"])
            if row["pending_refresh"]:
                row["forecast_status"] = "pending"
            elif "stale_or_invalid" in reasons:
                row["forecast_status"] = "stale_or_invalid"
            elif reasons.intersection({"overdue", "overdue_forecast"}):
                row["forecast_status"] = "overdue"
            elif reasons.intersection({"missing_weight", "incomplete", "forecast_unavailable"}):
                row["forecast_status"] = "incomplete"
            elif "missing_forecast" in reasons:
                row["forecast_status"] = "missing"
        row["readiness_evidence"] = "backed_central_reservation" if row["ready"] else None
        if day:
            groups[day].append(row)
        elif not row["ready"]:
            unknown.append(row["id"])
        expected = (ExpectedPortion(amount, day, row["scope"]),) if day else ()
        source = {"WAREHOUSE": "warehouse", "DOMESTIC": "market"}.get(row["source"], "foreign")
        if row["source"]:
            allocations.append(Allocation(row["id"], source, amount,
                                          amount if row["ready"] else ZERO, expected))

    result = project_line(required, allocations, today)
    cumulative = result.confirmed
    events = []
    for day, entries in sorted(groups.items()):
        increment = sum((entry["quantity"] for entry in entries), ZERO)
        cumulative += increment
        events.append(dict(date=day, quantity=float(increment), cumulative_quantity=float(cumulative),
                           portion_ids=[entry["id"] for entry in entries],
                           forecast_statuses=sorted({e["forecast_status"] for e in entries}),
                           qualifications=sorted({q for e in entries for q in e["qualifications"]})))
    for row in rows:
        row["quantity"] = float(row["quantity"])
        for field, value in row.items():
            if isinstance(value, date):
                row[field] = value.isoformat()
    for event in events:
        event["date"] = event["date"].isoformat()
    forecasted = cumulative - result.confirmed
    # A reservation proves availability now, never its historical start.
    first = result.next_date if not result.confirmed else None
    complete = result.complete_date if forecasted and not result.unknown else None
    status = ("discrepancy" if discrepancy else "informational" if informational else
              "confirmed" if required and result.confirmed == required else
              "conditional" if forecasted else "partial" if result.confirmed else "unknown")
    summary = dict(required=float(required), ready=float(result.confirmed), forecasted=float(forecasted),
                   unknown_timing=float(result.unknown), first_date=first and first.isoformat(),
                   next_date=result.next_date and result.next_date.isoformat(),
                   next_quantity=float(result.next_quantity), complete_date=complete and complete.isoformat(),
                   status=status, discrepancy=discrepancy,
                   pending_refresh=any(r["pending_refresh"] for r in rows),
                   provisional=any(r["forecast_status"] == "provisional" and r["effective_date"]
                                   for r in rows))
    return dict(portions=rows, dated_events=events, unknown_portions=unknown, summary=summary)


def availability(identity, required, parts, evidence, *, discrepancy=False, alternatives=False,
                 informational=None, quotation_lines=None, line_remainders=(), part_keys=None):
    if informational is not None:
        source = source_type(informational)
        if source == "FOREIGN":
            rows = evidence.order_parts(identity, informational, required, ZERO, False)
        else:
            rows = [portion(identity + ":remaining", required, source, order=informational.pk,
                            issue="informational_only")] if required else []
        return summarize(identity, required, rows, evidence.today, discrepancy=discrepancy, informational=True)
    # Quotation composition uses the same item-level allocation identities and
    # invoice demand check as the Portal. Never run its hypothetical preview.
    reason = None
    if quotation_lines is not None and required and not discrepancy:
        result, reason = compose_quote(required, quotation_lines, evidence.today)
        discrepancy = reason == "allocation_discrepancy" or (result is not None and result.status == "discrepancy")
    rows = []
    seen = set()
    for part in parts:
        if part.key in seen:
            continue
        seen.add(part.key)
        for row in split(part, evidence):
            rows.append(row)
            if part_keys is not None:
                part_keys[row["id"]] = part.key
    for line_id, amount in line_remainders:
        if amount > 0:
            rows.append(portion(f"fi:{line_id}:unallocated", amount, issue="unallocated"))
    remainder = required - sum((row["quantity"] for row in rows), ZERO)
    if remainder > 0:
        issue = "alternative_quotations" if alternatives else "unallocated"
        rows.append(portion(identity + ":" + issue, remainder, issue=issue))
    if reason == "unverified_invoice":
        for row in rows:
            row.update(ready=False, effective_date=None)
            row["qualifications"].append(reason)
    return summarize(identity, required, rows, evidence.today, discrepancy=bool(discrepancy),
                     informational=alternatives or reason == "unverified_invoice")
