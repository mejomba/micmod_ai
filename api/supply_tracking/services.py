from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

from django.contrib.contenttypes.models import ContentType
from django.db.models import Q

from django.urls import reverse

from extra_data.models import CustomerExpert
from order.models import GIOItem, Order, PackingItem
from workflow.models import WorkFlow

from . import scope, selection
from .projection import Projection, needs_availability, wants
from .reconciliation import ZERO, source_type
from .constants import (
    DOCUMENT_TITLES,
    FACTOR_PACKING_STATES,
    ORDER_SUPPLIER_CONFIRMED_STATES,
    PACKING_CUSTOMS_STATES,
    PACKING_SHIPPED_STATES,
    STATUS_TITLES,
)


def normalize_phone(value: Optional[str]) -> Optional[str]:
    if not value:
        return None

    translation = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    value = str(value).translate(translation).strip()
    for token in (" ", "-", "(", ")"):
        value = value.replace(token, "")

    if value.startswith("0098"):
        value = "0" + value[4:]
    elif value.startswith("+98"):
        value = "0" + value[3:]
    elif value.startswith("98") and len(value) >= 12:
        value = "0" + value[2:]
    elif value.startswith("9") and len(value) == 10:
        value = "0" + value

    return value


def status(code: str, *, raw=None) -> dict:
    out = {"code": code, "title": STATUS_TITLES.get(code, code)}
    if raw is not None:
        out["raw"] = raw
    return out


def iso(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


class ShopCustomerScopeResolver:
    @classmethod
    def resolve(cls, mobile: str):
        mobile = normalize_phone(mobile)
        if not mobile:
            return []

        tail = mobile[-10:]
        qs = (
            CustomerExpert.objects
            .filter(access_to_shop_info=True, customer__is_deleted=False,
                    customer__active=True, phone__endswith=tail)
            .select_related("customer")
        )
        customers = []
        seen = set()
        for expert in qs:
            if normalize_phone(expert.phone) != mobile:
                continue
            if expert.customer_id in seen:
                continue
            seen.add(expert.customer_id)
            customers.append(expert.customer)
        return customers


@dataclass(frozen=True)
class TrackingCandidate:
    tracking_id: str
    source_type: str
    source_id: int
    created_at: Optional[datetime]


class DeliveryEstimator:
    """Stable API boundary for the future delivery prediction formula."""

    def estimate(self, commitment_date=None, delivery_time=None) -> dict:
        return {
            "delivery_time": delivery_time,
            "commitment_date": iso(commitment_date),
            "estimated_delivery_date": None,
            "confirmed_delivery_date": None,
            "delay_days": None,
            "health": "unknown",
            "source": "not_implemented",
        }


class TrackingStatusResolver:
    def quotation(self, quotation) -> dict:
        if quotation.cancel:
            return status("CANCELED")
        wf = getattr(quotation, "last_work_flow", None)
        state_name = getattr(wf, "current_state_name", None)
        if state_name == "استعلام قیمت":
            return status("PRICE_INQUIRY", raw={"source": "quotation_workflow", "state": state_name})
        if state_name == "تایید مشتری":
            return status("WAITING_CUSTOMER_APPROVAL", raw={"source": "quotation_workflow", "state": state_name})
        return status("UNDER_REVIEW", raw={"source": "quotation_workflow", "state": state_name})

    def factor_document(self, factor) -> dict:
        code = "FACTOR" if factor.sepidar_id else "SUPPLY_ORDER"
        return {"code": code, "title": DOCUMENT_TITLES[code]}

    def factor(self, factor) -> dict:
        if factor.cancel:
            return status("CANCELED")
        wf = getattr(factor, "last_work_flow", None)
        state_name = getattr(wf, "current_state_name", None)

        if state_name in {"تایید تحویل", "مرحله نهایی"}:
            return status("DELIVERY_CONFIRMED", raw={"source": "factor_workflow", "state": state_name})
        if state_name == "ارسال یا تحویل":
            code = "DELIVERED" if factor.deliver_to_customer else "SENT"
            return status(code, raw={"source": "factor_workflow", "state": state_name})
        if state_name in FACTOR_PACKING_STATES:
            return status("PACKING", raw={"source": "factor_workflow", "state": state_name})
        if (
            state_name == "چک نهایی"
            and factor.need_financial_approval
            and not factor.accounting_confirm
        ):
            return status("WAITING_FINANCIAL_APPROVAL", raw={"source": "factor", "state": state_name})

        code = "FACTOR" if factor.sepidar_id else "SUPPLY_ORDER"
        return status(code, raw={"source": "factor", "state": state_name})

    def packing(self, packing):
        wf = getattr(packing, "last_work_flow", None)
        state_name = getattr(wf, "current_state_name", None)
        if state_name == "انبار":
            return status("AVAILABLE", raw={"source": "packing_workflow", "state": state_name})
        if state_name in PACKING_CUSTOMS_STATES:
            return status("CUSTOMS", raw={"source": "packing_workflow", "state": state_name})
        if state_name in PACKING_SHIPPED_STATES or packing.departure_date:
            return status("SHIPPED", raw={"source": "packing_workflow", "state": state_name})
        return None

    def order(self, order, packing_nodes=None, has_gio=False) -> dict:
        if order.cancel or order.sales_admin_cancel:
            return status("CANCELED")
        if order.receipt_in_wh:
            return status("AVAILABLE", raw={"source": "order", "state": "receipt_in_wh"})

        packing_nodes = packing_nodes or []
        packing_codes = {
            x["status"]["code"]
            for x in packing_nodes
            if x.get("status")
        }
        if "AVAILABLE" in packing_codes:
            return status("AVAILABLE")
        if "CUSTOMS" in packing_codes:
            return status("CUSTOMS")
        if "SHIPPED" in packing_codes:
            return status("SHIPPED")
        if has_gio:
            return status("CHINA_WAREHOUSE")

        if order.is_wh:
            return status("WAREHOUSE_STOCK")
        if order.is_bazar:
            return status("DOMESTIC_SUPPLY")

        wf = getattr(order, "last_work_flow", None)
        state_name = getattr(wf, "current_state_name", None)
        if state_name in ORDER_SUPPLIER_CONFIRMED_STATES:
            return status("FOREIGN_PURCHASE_CONFIRMED", raw={"source": "order_workflow", "state": state_name})
        return status("FOREIGN_SUPPLY", raw={"source": "order_workflow", "state": state_name})

    def breakdown(self, order, quantity, gios, packings):
        """Inputs are disjoint portions, never overlapping raw document totals."""
        total = float(quantity or 0)
        if total <= 0:
            return []

        if order.cancel or order.sales_admin_cancel:
            return [{**status("CANCELED"), "quantity": total}]
        if order.receipt_in_wh:
            return [{**status("AVAILABLE"), "quantity": total}]
        if order.is_wh:
            return [{**status("WAREHOUSE_STOCK"), "quantity": total}]
        if order.is_bazar:
            code = "DOMESTIC_SUPPLY"
            return [{**status(code), "quantity": total}]

        packed_by_status = defaultdict(float)
        packed_total = 0.0
        remaining_for_packings = total
        for packing in packings:
            if not packing.get("status"):
                continue
            qty = min(float(packing.get("quantity") or 0), remaining_for_packings)
            if qty <= 0:
                continue
            code = packing["status"]["code"]
            packed_by_status[code] += qty
            packed_total += qty
            remaining_for_packings -= qty

        remaining_after_packing = max(total - packed_total, 0.0)

        gio_total = min(
            sum(float(gio.get("quantity") or 0) for gio in gios),
            remaining_after_packing,
        )
        remaining = max(total - packed_total - gio_total, 0.0)

        rows = []
        for code, qty in packed_by_status.items():
            if qty:
                rows.append({**status(code), "quantity": qty})

        if gio_total:
            rows.append({**status("CHINA_WAREHOUSE"), "quantity": gio_total})

        if remaining:
            base = self.order(order, packing_nodes=[], has_gio=False)
            rows.append({
                "code": base["code"],
                "title": base["title"],
                "quantity": remaining,
            })

        return rows or [{**self.order(order, packings, bool(gios)), "quantity": total}]


class TrackingDiscoveryService:
    def __init__(self, customers):
        self.customer_ids = [c.pk for c in customers]

    def candidates(self, query=None) -> list[TrackingCandidate]:
        if not self.customer_ids:
            return []

        out = []

        roots = (
            ("cri", scope.requests(self.customer_ids)),
            ("qi", scope.quotations(self.customer_ids).filter(customer_request_item=None)),
            ("fi", scope.invoices(self.customer_ids).filter(qi=None, customer_request_item=None)),
            ("order", scope.independent_orders(self.customer_ids).filter(qi=None, customer_request_item=None)),
        )
        for kind, qs in roots:
            if query and query.filters:
                qs = selection.narrow(qs, kind, query)
            # Fixed root kind order and integer PK are the final unique tie-breaker.
            values = qs.order_by("pk").values_list("pk", "created_date")
            if query and query.scan:
                values = values.iterator(chunk_size=selection.MAX_SCAN + 1)
            for pk, created_at in values:
                candidate = TrackingCandidate(f"{kind}:{pk}", kind, pk, created_at)
                if not query or not query.filters or selection.candidate_matches(candidate, query):
                    out.append(candidate)
                    if query and query.scan:
                        selection.check_budget(query, len(out))
        if query and query.scan:
            return out
        if not query or query.sort_field.name == "created_at":
            pairs = [(c.created_at, c) for c in out]
        else:
            pairs = [(selection.discovery_values(c)[query.sort_field.name], c) for c in out]
        return selection.ordered(pairs, not query or query.ordering.startswith("-"))


class TrackingDirectResolver:
    """
    Resolve an explicit tracking_id independently from root discovery.

    Discovery intentionally suppresses rows that already have a parent so the
    list endpoint returns one canonical tree root. Direct detail lookup has a
    different contract: if the caller explicitly asks for qi:/fi:/order:, that
    exact node must be resolvable as long as it belongs to the customer's
    authorized scope.
    """

    VALID_TYPES = {"cri", "qi", "fi", "order"}

    def __init__(self, customer_ids):
        self.customer_ids = list(customer_ids or [])

    @staticmethod
    def _parse(tracking_id):
        if not tracking_id or ":" not in tracking_id:
            return None, None

        source_type, raw_id = tracking_id.split(":", 1)
        source_type = source_type.strip().lower()
        if source_type not in TrackingDirectResolver.VALID_TYPES:
            return None, None

        try:
            source_id = int(raw_id)
        except (TypeError, ValueError):
            return None, None

        if not 0 < source_id <= 2**63 - 1:
            return None, None
        return source_type, source_id

    def resolve(self, tracking_id):
        if not self.customer_ids:
            return None

        source_type, source_id = self._parse(tracking_id)
        if not source_type:
            return None

        if source_type == "order":
            # Hydration rechecks both direct ownership and scoped allocation
            # identity. A linked order is never fetched as an independent root.
            if (not scope.independent_orders(self.customer_ids).filter(pk=source_id).exists()
                    and not scope.linked_invoices(self.customer_ids, [source_id]).exists()):
                return None
            return TrackingCandidate(f"order:{source_id}", source_type, source_id, None)
        lookup = {"cri": scope.requests, "qi": scope.quotations, "fi": scope.invoices}
        obj = lookup[source_type](self.customer_ids).filter(pk=source_id).values("created_date").first()
        if not obj:
            return None

        return TrackingCandidate(
            tracking_id=f"{source_type}:{source_id}",
            source_type=source_type,
            source_id=source_id,
            created_at=obj["created_date"],
        )


class SupplyTrackingService:
    def __init__(self, mobile: str):
        self.mobile = normalize_phone(mobile)
        self.customers = ShopCustomerScopeResolver.resolve(self.mobile)
        self.customer_ids = [c.pk for c in self.customers]
        self.discovery = TrackingDiscoveryService(self.customers)
        self.direct = TrackingDirectResolver(self.customer_ids)
        self.status = TrackingStatusResolver()
        self.delivery = DeliveryEstimator()

    def list_summaries(self, offset=0, limit=50, *, query=None):
        """Keep ordinary reads page-only. Exact derived queries use the bounded scan."""
        from .summary import TrackingSummaryQueryService

        candidates = self.discovery.candidates(query)
        fields = query.fields if query else {}
        project = Projection(fields).summary if fields else lambda row: row
        with_timing = needs_availability(fields)
        self.batch = TrackingSummaryQueryService(self.customer_ids, self.status, self.delivery)
        if query and query.scan:
            return selection.scan(self, query, candidates, offset, limit, project, with_timing)
        selected = candidates[offset:] if limit is None else candidates[offset:offset + limit]
        if fields.get("summary") == {"tracking_id"}:
            rows = [{"tracking_id": c.tracking_id} for c in selected]
        else:
            rows = self.batch.build(selected, with_timing=with_timing)
        return {"count": len(candidates), "results": [project(r) for r in rows if r is not None]}

    def get_detail(self, tracking_id: str, *, fields=None):
        fields = fields or {}
        candidate = self.direct.resolve(tracking_id)
        if not candidate:
            return None
        from .summary import TrackingSummaryQueryService

        self.batch = TrackingSummaryQueryService(self.customer_ids, self.status, self.delivery)
        summary = self.batch.build([candidate], detail=True,
                                   with_timing=needs_availability(fields, detail=True))[0]
        if summary is None:
            return None
        self.ctx = self.batch.context
        timeline = wants(fields, "detail", "timeline")
        include_tree = wants(fields, "detail", "tree")
        events = timeline or (include_tree and any(wants(fields, layer, "events")
                                                  for layer in ("quotation", "invoice", "order")))
        if events:
            self._load_events()
        self._load_shipments(gios=timeline or (include_tree and wants(fields, "order", "gios")),
                             packings=timeline or (include_tree and wants(fields, "order", "packings")))
        tree = self._build_candidate(candidate, include_events=events)
        # Detail retains its singular document and row-based origin contract.
        display = self._summary(tree)
        for key in ("statuses", "is_partial", "supply", "transportation"):
            display[key] = summary[key]
        result = {
            "tracking_id": tracking_id,
            "summary": display,
            "tree": tree,
            "timeline": self._timeline(tree) if timeline else [],
        }
        return Projection(fields).detail(result) if fields else result

    def _build_candidate(self, candidate: TrackingCandidate, include_events: bool):
        pk = candidate.source_id
        if candidate.source_type == "cri":
            return self._request_node(self.ctx["cris"][pk], include_events)
        if candidate.source_type == "qi":
            return self._quotation_node(self.ctx["qis"][pk], include_events)
        if candidate.source_type == "fi":
            return self._factor_node(self.ctx["fis"][pk], include_events)
        parts = self.ctx["order_parts"][pk]
        return self._order_node(self.ctx["orders"][pk], include_events=include_events, parts=parts)

    def _request_node(self, cri, include_events):
        customer = cri.cr.customer
        node = {
            "id": f"request_item:{cri.pk}",
            "type": "REQUEST",
            "source_id": cri.pk,
            "customer": self._customer(customer),
            "item": {
                "id": None,
                "sku": cri.customer_sku,
                "part_number": cri.customer_part_number,
            },
            "quantity": cri.quantity,
            "status": status("UNDER_REVIEW"),
            "created_at": iso(cri.created_date),
            "pricing": self._empty_pricing(),
            "delivery": self.delivery.estimate(),
            "children": [],
        }

        for qi in self.ctx["qis_by_cri"][cri.pk]:
            node["children"].append(self._quotation_node(qi, include_events))
        for fi in self.ctx["fis_by_cri"][cri.pk]:
            node["children"].append(self._factor_node(fi, include_events))
        for order in self.ctx["direct_orders_by_cri"][cri.pk]:
            node["children"].append(self._order_node(order, include_events=include_events))

        return node

    def _quotation_node(self, qi, include_events):
        q = qi.quotation
        customer = q.customer_party_id
        unit = qi.final_price if qi.final_price is not None else None
        discount = qi.discount_per_item or 0
        after_discount = (unit - discount) if unit is not None else None
        amount = qi.final_amount
        if amount is None and after_discount is not None and qi.quantity is not None:
            amount = after_discount * qi.quantity

        node = {
            "id": f"quotation_item:{qi.pk}",
            "type": "QUOTATION",
            "source_id": qi.pk,
            "document": {
                "id": q.pk,
                "number": q.sepidar_number or q.pk,
                "portal_url": reverse("micmod_base:quotations.view", kwargs={"pk": q.pk}),
            },
            "customer": self._customer(customer),
            "item": self._item(qi.goods_code_fk, fallback_sku=qi.goods_code, fallback_part=qi.customer_goods_code),
            "quantity": qi.quantity,
            "status": self.status.quotation(q),
            "created_at": iso(qi.created_date),
            "pricing": {
                "agreed_amount": amount,
                "unit_price": unit,
                "discount_per_item": discount,
                "unit_price_after_discount": after_discount,
                "prepayment": {
                    "has_pre_payment": bool(qi.pre_paid_amount or q.prepayment),
                    "amount": qi.pre_paid_amount if qi.pre_paid_amount is not None else q.prepayment,
                },
            },
            "delivery": self.delivery.estimate(
                qi.supply_date,
                qi.delivery_time or q.delivery_time,
            ),
            "children": [],
        }
        if include_events:
            node["events"] = self._workflow_events(q, node["id"])

        for fi in self.ctx["fis_by_qi"][qi.pk]:
            node["children"].append(self._factor_node(fi, include_events))
        for order in self.ctx["direct_orders_by_qi"][qi.pk]:
            node["children"].append(self._order_node(order, include_events=include_events))

        return node

    def _factor_node(self, fi, include_events):
        factor = fi.factor
        customer = factor.customer_party_id or (factor.q.customer_party_id if factor.q_id else None)
        node = {
            "id": f"factor_item:{fi.pk}",
            "type": "FACTOR",
            "source_id": fi.pk,
            "document": {
                "id": factor.pk,
                "number": factor.sepidar_number or factor.pk,
                "document_type": self.status.factor_document(factor),
                "portal_url": reverse("factor:factor.view", kwargs={"pk": factor.pk}),
            },
            "customer": self._customer(customer),
            "item": self._item(fi.goods_code, fallback_part=fi.part_number_show),
            "quantity": fi.quantity,
            "status": self.status.factor(factor),
            "created_at": iso(fi.created_date),
            "pricing": {
                "agreed_amount": fi.total_price_after_discount,
                "unit_price": fi.price,
                "discount_per_item": fi.total_discount_per_item,
                "unit_price_after_discount": fi.fee_after_discount,
                "prepayment": {
                    "has_pre_payment": bool(getattr(fi.qi, "pre_paid_amount", None)) if fi.qi_id else False,
                    "amount": getattr(fi.qi, "pre_paid_amount", None) if fi.qi_id else None,
                },
            },
            "delivery": self.delivery.estimate(
                getattr(fi.qi, "supply_date", None) if fi.qi_id else None,
                fi.delivery_time or factor.delivery_time,
            ),
            "children": [],
        }
        if include_events:
            node["events"] = self._workflow_events(factor, node["id"])

        for part in self.ctx["portions"][fi.pk]:
            if isinstance(part.record, Order):
                child = self._order_node(part.record, include_events=include_events, parts=[part])
            else:
                child = self._location_node(part)
            node["children"].append(child)
        return node

    def _location_node(self, part):
        location = part.record
        if location.wh_reserve_id:
            wh = location.wh_reserve
            return {
                "id": f"supply:{location.pk}",
                "type": "WAREHOUSE",
                "source_id": location.pk,
                "quantity": location.quantity,
                "status": status("WAREHOUSE_STOCK"),
                "item": self._item(wh.item),
                "warehouse_code": wh.sepidar_wh_code,
                "delivery": self.delivery.estimate(),
                "children": [],
            }

        if location.order_bazar_id:
            order = location.order_bazar
            code = "AVAILABLE" if part.received == part.amount else "DOMESTIC_SUPPLY"
            return {
                "id": f"market_order:{order.pk}",
                "type": "ORDER",
                "source_id": order.pk,
                "supply_type": "DOMESTIC",
                "number": order.order_number or order.pk,
                "quantity": location.quantity,
                "status": status(code),
                "status_breakdown": self.batch.part_statuses(part, self.ctx),
                "item": self._item(order.item),
                "transportation": {"method": None},
                "delivery": self.delivery.estimate(),
                "gios": [],
                "packings": [],
                "children": [],
            }

        raise ValueError("Unresolved supply location")

    def _load_shipments(self, *, gios=True, packings=True):
        self.gios = defaultdict(list)
        self.packings = defaultdict(dict)
        if not gios and not packings:
            return
        ids = [pk for pk in self.ctx["orders"]
               if not any(p.restricted for p in self.ctx["order_parts"][pk])]
        for row in GIOItem.objects.filter(order_id__in=ids if gios else [], gio__is_deleted=False).select_related(
                "gio").order_by("gio__gio_date", "pk"):
            self.gios[row.order_id].append({
                "id": row.gio_id, "quantity": row.quantity, "date": iso(row.gio.gio_date)})
        for row in PackingItem.objects.filter(order_id__in=ids if packings else [], packing__is_deleted=False).select_related(
                "packing__last_work_flow").order_by("packing_id", "pk"):
            p = row.packing
            order = self.ctx["orders"][row.order_id]
            entry = self.packings[row.order_id].setdefault(p.pk, {
                "id": p.pk, "number": p.packing_number, "quantity": 0,
                "shipment_type": p.shipment_type, "status": self.status.packing(p),
                "raw_state": getattr(p.last_work_flow, "current_state_name", None),
                "departure_date": iso(p.departure_date), "arrival_date": iso(p.arrival_date),
                "delivery": self.delivery.estimate(order.commitment_date_to_customer),
            })
            entry["quantity"] += row.quantity or 0

    def _order_node(self, order, include_events=False, parts=()):
        restricted = any(p.restricted for p in parts)
        legacy = any(p.legacy for p in parts)
        effective_quantity = float(sum(p.amount for p in parts)) if parts else order.final_quantity
        gios = self.gios[order.pk] if not restricted else []
        packings = list(self.packings[order.pk].values()) if not restricted else []
        supply_type = source_type(order)
        status_breakdown = self.batch._order_breakdown(
            order, effective_quantity, self.ctx, restricted=restricted,
            received=sum((p.received for p in parts), ZERO))
        headline = status("UNDER_REVIEW")
        if status_breakdown:
            headline = status(status_breakdown[0]["code"])
        node = {
            "id": f"order:{order.pk}",
            "type": "ORDER",
            "source_id": order.pk,
            "number": order.order_number or order.pk,
            "supply_type": supply_type,
            "legacy_supply_link": bool(legacy),
            "quantity": effective_quantity,
            "item": self._item(order.final_item),
            "status": headline,
            "status_breakdown": status_breakdown,
            "created_at": None if restricted else iso(order.created_date),
            "transportation": {"method": None if restricted else order.transportation_method},
            "prepayment": {"has_pre_payment": None if restricted else bool(order.has_customer_prepaid)},
            "delivery": self.delivery.estimate(None if restricted else order.commitment_date_to_customer),
            "gios": gios,
            "packings": packings,
            "children": [],
        }
        if include_events:
            node["events"] = [] if restricted else self._workflow_events(order, node["id"])
        return node

    def _order_status_breakdown(self, order, quantity, gios, packings):
        return self.status.breakdown(order, quantity, gios, packings)

    def _summary(self, tree):
        nodes = list(self._walk(tree))
        factor_node = next((n for n in nodes if n.get("type") == "FACTOR"), None)
        quotation_node = next((n for n in nodes if n.get("type") == "QUOTATION"), None)
        pricing_node = factor_node or quotation_node or tree

        documents = {"request": None, "quotation": None, "factor": None}
        request_node = next((n for n in nodes if n.get("type") == "REQUEST"), None)
        if request_node:
            documents["request"] = {"id": request_node.get("source_id")}
        if quotation_node:
            documents["quotation"] = quotation_node.get("document")
        if factor_node:
            documents["factor"] = factor_node.get("document")

        return {
            "tracking_id": self._tracking_id_from_tree(tree),
            "customer": tree.get("customer"),
            "origin": {
                "type": tree.get("type"),
                "id": tree.get("source_id"),
                "number": tree.get("document", {}).get("number") if tree.get("document") else tree.get("source_id"),
            },
            "item": tree.get("item"),
            "quantity": tree.get("quantity"),
            "pricing": pricing_node.get("pricing", self._empty_pricing()),
            "delivery": (factor_node or quotation_node or tree).get(
                "delivery",
                self.delivery.estimate(),
            ),
            "documents": documents,
        }

    def _timeline(self, tree):
        events = []
        for node in self._walk(tree):
            events.extend(node.get("events") or [])
            if node.get("type") == "ORDER":
                for gio in node.get("gios") or []:
                    events.append({
                        "type": "GIO",
                        "title": STATUS_TITLES["CHINA_WAREHOUSE"],
                        "at": gio.get("date"),
                        "node_id": node["id"],
                    })
                for packing in node.get("packings") or []:
                    if not packing.get("status"):
                        continue
                    events.append({
                        "type": packing["status"]["code"],
                        "title": packing["status"]["title"],
                        "at": packing.get("departure_date") or packing.get("arrival_date"),
                        "node_id": node["id"],
                    })

        events = [x for x in events if x.get("at")]
        return sorted(events, key=lambda x: x["at"])

    def _load_events(self):
        self.events = defaultdict(list)
        groups = defaultdict(set)
        for qi in self.ctx["qis"].values():
            groups[qi.quotation._meta.label_lower].add(qi.quotation_id)
        for fi in self.ctx["fis"].values():
            groups[fi.factor._meta.label_lower].add(fi.factor_id)
        for pk in self.ctx["orders"]:
            if not any(p.restricted for p in self.ctx["order_parts"][pk]):
                groups[Order._meta.label_lower].add(pk)
        # A missing ContentType must never cause a write on GET.
        query = Q(pk__in=[])
        labels = {}
        for label, ids in groups.items():
            app, model = label.split(".")
            ct = ContentType.objects.filter(app_label=app, model=model).first()
            if ct:
                labels[ct.pk] = label
                query |= Q(content_type_id=ct.pk, object_id__in=ids)
        for wf in WorkFlow.objects.filter(query).order_by("created_date", "pk"):
            self.events[labels[wf.content_type_id], str(wf.object_id)].append(wf)

    def _workflow_events(self, obj, node_id):
        return [
            {
                "type": "WORKFLOW",
                "title": wf.current_state_name or wf.state,
                "at": iso(wf.created_date),
                "node_id": node_id,
                "raw": {
                    "state": wf.state,
                    "current_state_name": wf.current_state_name,
                },
            }
            for wf in self.events[obj._meta.label_lower, str(obj.pk)]
        ]

    def _tracking_id_from_tree(self, tree):
        prefix = {
            "REQUEST": "cri",
            "QUOTATION": "qi",
            "FACTOR": "fi",
            "ORDER": "order",
        }.get(tree["type"], tree["type"].lower())
        return f"{prefix}:{tree['source_id']}"

    @staticmethod
    def _walk(node):
        yield node
        for child in node.get("children") or []:
            yield from SupplyTrackingService._walk(child)

    @staticmethod
    def _customer(customer):
        if not customer:
            return None
        return {
            "id": customer.pk,
            "title": customer.title,
            "shop_id": customer.shop_id,
        }

    @staticmethod
    def _item(item, fallback_sku=None, fallback_part=None):
        if not item:
            return {
                "id": None,
                "sku": fallback_sku,
                "part_number": fallback_part,
            }
        return {
            "id": item.pk,
            "sku": getattr(item, "sku", fallback_sku),
            "part_number": getattr(item, "part_number", fallback_part),
        }

    @staticmethod
    def _empty_pricing():
        return {
            "agreed_amount": None,
            "unit_price": None,
            "discount_per_item": None,
            "unit_price_after_discount": None,
            "prepayment": {
                "has_pre_payment": False,
                "amount": None,
            },
        }
