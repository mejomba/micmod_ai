"""Demand-local source evidence. No prediction, FIFO or stock refresh."""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from itertools import chain

from django.conf import settings
from django.db.models import Q

from factor.models import FactorItem, FactorItemSupplyLocation
from factor.services.supply_schedule import ZERO, quantity
from factor.services.supply_schedule_read import FOREIGN_ORIGINS, MARKET_ORIGINS, load_supply_lines
from order.models import OrderOrder


@dataclass(frozen=True)
class Portion:
    # Keys distinguish allocation records. Preserve independent allocations even on the same day.
    key: tuple
    source: str
    amount: Decimal
    record: object
    ready: Decimal = ZERO
    received: Decimal = ZERO
    legacy: bool = False
    restricted: bool = False
    can_project: bool = False


def source_type(order):
    if order.is_wh:
        return "WAREHOUSE"
    return "DOMESTIC" if order.is_bazar else "FOREIGN"


def linked_orders(lines, locations):
    """Resolve wrappers only within the owning invoice row."""
    bases = {fi.supply_locations_id for fi in lines if not fi.factor.is_safe and fi.supply_locations_id}
    links = OrderOrder.objects.filter(order_base_id__in=bases).select_related(
        "order_rel__item", "order_rel__item_trade", "order_rel__last_work_flow").order_by("pk")
    by_base = defaultdict(list)
    for link in links:
        by_base[link.order_base_id].append(link)
    owners = defaultdict(set)
    for base, fi in FactorItem.objects.filter(supply_locations_id__in=bases).values_list(
            "supply_locations_id", "pk"):
        owners[base].add(fi)
    for fi in lines:
        if fi.factor.is_safe or not fi.supply_locations_id:
            continue
        base = fi.supply_locations_id
        if by_base[base]:
            for link in by_base[base]:
                if link.fi_id == fi.pk or (link.fi_id is None and owners[base] == {fi.pk}):
                    locations[fi.pk].append(("link", link.pk, link.order_rel, link.quantity))
        else:
            locations[fi.pk].append(("legacy", fi.pk, fi.supply_locations, fi.quantity))


def competing_orders(ids):
    # Consult competing identities solely to suppress whole-order evidence.
    refs = defaultdict(set)
    for pk, oid, origin, source in FactorItemSupplyLocation.objects.filter(
            Q(order_id__in=ids) |
            Q(original_source_type__in=FOREIGN_ORIGINS, original_source_id__in=ids)
    ).values_list("pk", "order_id", "original_source_type", "original_source_id"):
        if oid:
            refs[oid].add(("location", pk))
        if origin in FOREIGN_ORIGINS and source:
            refs[source].add(("conversion", pk))
    for pk, oid in FactorItem.objects.filter(supply_locations_id__in=ids).values_list(
            "pk", "supply_locations_id"):
        refs[oid].add(("legacy", pk))
    for pk, oid in OrderOrder.objects.filter(order_rel_id__in=ids).values_list("pk", "order_rel_id"):
        refs[oid].add(("link", pk))
    return refs


def reconcile(lines):
    lines = list(lines)
    modern = [fi for fi in lines if fi.factor.is_safe and not fi.factor.cancel]
    evidence = load_supply_lines(modern, None, evidence_only=True)
    locations = defaultdict(list)
    claims = {}
    # Posted invoices keep operational source visibility only. Phase 12A
    # intentionally excludes them from current reservation readiness.
    posted = FactorItemSupplyLocation.objects.filter(
        fi_id__in=[fi.pk for fi in modern if fi.factor.sepidar_id is not None]
    ).select_related("order__last_work_flow", "order__item", "order__item_trade",
                     "order_bazar__item", "wh_reserve__item").order_by("pk")
    active = (c for entry in evidence.values() for c in entry.get("claims", ()))
    for c in chain(active, posted):
        claims[c.pk] = c
        locations[c.fi_id].append(("location", c.pk, c.source, c.quantity))
    linked_orders(lines, locations)
    order_ids = {obj.pk for rows in locations.values() for kind, pk, obj, _ in rows
                 if obj and (kind != "location" or claims[pk].order_id)}
    refs = competing_orders(order_ids)
    portions, problems = {}, {}
    central = settings.SEPIDAR_CONST_DATA.get("central_wh_id")
    for fi in lines:
        parts = portions[fi.pk] = []
        if fi.factor.cancel:
            continue
        entry = evidence.get(fi.pk, {})
        issues = {d["allocation"].allocation_id: d["issue"] for d in entry.get("details", [])}
        details = {d["allocation"].allocation_id: d["allocation"] for d in entry.get("details", [])}
        if entry.get("reason") == "concurrent_change":
            problems[fi.pk] = "unknown"
            continue
        try:
            required = quantity(fi.quantity)
            for kind, pk, obj, raw in locations[fi.pk]:
                qty = quantity(raw)
                claim = claims[pk] if kind == "location" else None
                if not qty or not obj or obj.is_deleted:
                    problems.setdefault(fi.pk, "unknown")
                    continue
                if claim and sum(bool(x) for x in (
                        claim.wh_reserve_id, claim.order_bazar_id, claim.order_id)) != 1:
                    raise ValueError("ambiguous allocation")
                if obj.cancel or getattr(obj, "sales_admin_cancel", False):
                    continue
                key = (kind, pk)
                alloc = details.get(str(pk)) if claim else None
                if alloc and (alloc.quantity != qty or alloc.source != claim.source_type):
                    raise ValueError("inconsistent evidence")
                verified = alloc.confirmed if alloc and not alloc.discrepancy and central == 2 else ZERO
                if alloc and alloc.discrepancy and not (
                        claim.order_id and (obj.is_wh or obj.is_bazar)):
                    problems[fi.pk] = "discrepancy"
                if claim and claim.wh_reserve_id:
                    if not fi.goods_code_id or obj.item_id != fi.goods_code_id:
                        raise ValueError("inconsistent reservation")
                    converted = claim.original_source_type in FOREIGN_ORIGINS + MARKET_ORIGINS
                    if claim.original_source_id and not converted and claim.original_source_type != "warehouse":
                        verified = ZERO
                    if obj.sepidar_wh_code != 2 or (converted and (
                            not claim.original_source_id or claim.wh_receipt_quantity is None)):
                        verified = ZERO
                    parts.append(Portion(key, "WAREHOUSE", qty, claim, ready=verified))
                elif claim and claim.order_bazar_id:
                    if not fi.goods_code_id or obj.item_id != fi.goods_code_id or qty > quantity(obj.quantity):
                        raise ValueError("inconsistent market order")
                    parts.append(Portion(key, "DOMESTIC", qty, claim,
                                         received=verified if claim.wh_code == 2 else ZERO))
                else:
                    if not fi.goods_code_id or (obj.item_trade_id or obj.item_id) != fi.goods_code_id:
                        raise ValueError("inconsistent order item")
                    total = quantity(obj.final_quantity)
                    if qty > total or (obj.is_wh and obj.is_bazar):
                        raise ValueError("inconsistent order")
                    party = fi.factor.customer_party_id_id
                    if party is None and fi.factor.q_id:
                        party = fi.factor.q.customer_party_id_id
                    restricted = (refs[obj.pk] != {key} or qty != total or
                                  obj.customer_party_id_id not in (None, party) or
                                  obj.qi_id not in (None, fi.qi_id) or
                                  obj.customer_request_item_id not in (None, fi.customer_request_item_id))
                    parts.append(Portion(key, source_type(obj), qty, obj,
                                         received=verified, legacy=not claim, restricted=restricted,
                                         can_project=bool(alloc and central == 2 and
                                                          issues[str(pk)] in (None, "attributed_receipt")
                                                          and not alloc.discrepancy)))
            if sum((part.amount for part in parts), ZERO) > required:
                raise ValueError("overallocated demand")
        except ValueError:
            parts.clear()
            problems[fi.pk] = "discrepancy"
    return portions, problems, evidence


def metrics(required, parts, issue=None):
    """Received is operational evidence. Only a central reserve proves readiness."""
    allocated = sum((p.amount for p in parts), ZERO)
    ready = sum((p.ready for p in parts), ZERO)
    received = sum((p.received for p in parts), ZERO)
    if allocated > required:
        # Keep the conflicting evidence visible on individual branches.
        allocated = received = ZERO
        issue = "discrepancy"
    if issue == "discrepancy":
        ready = ZERO
    return dict(allocated=float(allocated), unallocated=float(max(ZERO, required - allocated)),
                ready=float(ready), received=float(received), unknown=float(required - ready),
                discrepancy=issue == "discrepancy")
