from collections import defaultdict

from django.db.models import Min, Q, Sum
from django.urls import reverse

from order.models import GIOItem, Order, PackingItem

from . import scope
from .availability import availability
from .forecast_evidence import Evidence
from .reconciliation import ZERO, metrics, quantity as quantity_of, reconcile, source_type
from .constants import PACKING_CUSTOMS_STATES, PACKING_SHIPPED_STATES, STATUS_TITLES
from .services import DeliveryEstimator, TrackingStatusResolver, iso, status


class TrackingSummaryQueryService:
    """
    Bulk-only summary builder.

    This service intentionally does not construct the detail tree. Query count
    is bounded by the number of relation types, not by the number of tracking
    rows in the requested page.
    """

    def __init__(self, customer_ids, status_resolver=None, delivery_estimator=None):
        self.ids = customer_ids
        self.status = status_resolver or TrackingStatusResolver()
        self.delivery = delivery_estimator or DeliveryEstimator()

    def build(self, candidates, *, detail=False, retain_context=False, with_timing=True, trace=False):
        candidates = list(candidates)
        if not candidates:
            return []

        root_ids = defaultdict(list)
        for candidate in candidates:
            root_ids[candidate.source_type].append(candidate.source_id)

        cris = {
            obj.pk: obj
            for obj in scope.requests(self.ids).filter(pk__in=root_ids["cri"])
            .select_related("cr__customer")
        }

        root_qis = {
            obj.pk: obj
            for obj in self._qi_queryset().filter(pk__in=root_ids["qi"])
        }

        root_fis = {
            obj.pk: obj
            for obj in self._fi_queryset().filter(pk__in=root_ids["fi"])
        }

        root_orders = {
            obj.pk: obj
            for obj in self._order_queryset().filter(pk__in=root_ids["order"])
        }

        cri_ids = set(cris)
        qi_rows = list(
            self._qi_queryset().filter(customer_request_item_id__in=cri_ids)
        )
        qis = {**root_qis, **{obj.pk: obj for obj in qi_rows}}
        qis_by_cri = defaultdict(list)
        for qi in qi_rows:
            qis_by_cri[qi.customer_request_item_id].append(qi)

        qi_ids = set(qis)
        fi_rows = list(
            self._fi_queryset().filter(
                Q(qi_id__in=qi_ids)
                | Q(
                    customer_request_item_id__in=cri_ids,
                    qi__isnull=True,
                )
            ).distinct()
        )
        fis = {**root_fis, **{obj.pk: obj for obj in fi_rows}}
        fis_by_qi = defaultdict(list)
        fis_by_cri = defaultdict(list)
        for fi in fi_rows:
            if fi.qi_id:
                fis_by_qi[fi.qi_id].append(fi)
            elif fi.customer_request_item_id:
                fis_by_cri[fi.customer_request_item_id].append(fi)

        # Detail may start at an allocated Order. Resolve the demand first.
        if detail and root_ids["order"]:
            linked = scope.linked_invoices(self.ids, root_ids["order"])
            fis.update((fi.pk, fi) for fi in self._fi_queryset().filter(pk__in=linked))
        portions, problems, invoice_evidence = reconcile(fis.values())
        direct_order_rows = list(self._order_queryset().filter(
            Q(qi_id__in=qi_ids) | Q(customer_request_item_id__in=cri_ids, qi=None)))
        direct_orders_by_qi = defaultdict(list)
        direct_orders_by_cri = defaultdict(list)
        for order in direct_order_rows:
            if order.qi_id:
                direct_orders_by_qi[order.qi_id].append(order)
            elif order.customer_request_item_id:
                direct_orders_by_cri[order.customer_request_item_id].append(order)

        all_orders = {**root_orders, **{o.pk: o for o in direct_order_rows}}
        order_parts = defaultdict(list)
        for parts in portions.values():
            for part in parts:
                if isinstance(part.record, Order):
                    order = part.record
                    order_parts[order.pk].append(part)
                    if not part.restricted or order.pk in root_ids["order"]:
                        all_orders[order.pk] = order
        order_ids = {pk for pk in all_orders if not any(p.restricted for p in order_parts[pk])}
        gio_qty = {}
        conflicts = set()
        for row in GIOItem.objects.filter(order_id__in=order_ids, gio__is_deleted=False).order_by().values(
                "order_id").annotate(total=Sum("quantity"), smallest=Min("quantity")):
            oid = row["order_id"]
            gio_qty[oid] = row["total"]
            if row["smallest"] < 0:
                conflicts.add(oid)

        packing_rows = list(
            PackingItem.objects.filter(order_id__in=order_ids, packing__is_deleted=False).order_by("packing_id", "pk")
            .values(
                "order_id",
                "quantity",
                "pk", "wh_destination", "packing_id",
                "packing__departure_date",
                "packing__last_work_flow__current_state_name",
            )
        )
        packing_by_order = defaultdict(list)
        for row in packing_rows:
            packing_by_order[row["order_id"]].append(row)

        for oid in order_ids:
            try:
                required = quantity_of(all_orders[oid].final_quantity)
                packed = sum((quantity_of(r["quantity"] or 0) for r in packing_by_order[oid]), ZERO)
                if packed > required or quantity_of(gio_qty.get(oid, 0)) > required:
                    conflicts.add(oid)
            except ValueError:
                conflicts.add(oid)

        context = {
            "evidence": Evidence(
                {pk for pk in order_ids if source_type(all_orders[pk]) == "FOREIGN"},
                {r["pk"]: r["wh_destination"] for r in packing_rows}) if with_timing else None,
            "part_keys": {} if trace else None,
            "invoice_evidence": invoice_evidence,
            "conflicts": conflicts,
            "cris": cris,
            "qis": qis,
            "fis": fis,
            "orders": all_orders,
            "qis_by_cri": qis_by_cri,
            "fis_by_qi": fis_by_qi,
            "fis_by_cri": fis_by_cri,
            "portions": portions, "problems": problems, "order_parts": order_parts,
            "direct_orders_by_qi": direct_orders_by_qi,
            "direct_orders_by_cri": direct_orders_by_cri,
            "gio_qty": gio_qty,
            "packing_by_order": packing_by_order,
        }
        if detail or retain_context:
            self.context = context
        return [self._build_candidate(candidate, context) for candidate in candidates]

    def _qi_queryset(self):
        return scope.quotations(self.ids).select_related(
            "quotation",
            "quotation__customer_party_id",
            "quotation__last_work_flow",
            "goods_code_fk",
        )

    def _fi_queryset(self):
        return scope.invoices(self.ids).select_related(
            "factor",
            "factor__customer_party_id",
            "factor__q",
            "factor__q__customer_party_id",
            "factor__last_work_flow",
            "goods_code",
            "qi__quotation",
            "supply_locations",
            "supply_locations__last_work_flow",
            "supply_locations__item",
            "supply_locations__item_trade",
        )

    def _order_queryset(self):
        return scope.independent_orders(self.ids).select_related(
            "customer_party_id",
            "last_work_flow",
            "item",
            "item_trade",
            "qi__quotation",
        )

    def _build_candidate(self, candidate, ctx):
        if candidate.source_type == "cri":
            root = ctx["cris"].get(candidate.source_id)
            if not root:
                return None
            return self._summary_for_cri(root, ctx)

        if candidate.source_type == "qi":
            root = ctx["qis"].get(candidate.source_id)
            if not root:
                return None
            return self._summary_for_qi(root, ctx)

        if candidate.source_type == "fi":
            root = ctx["fis"].get(candidate.source_id)
            if not root:
                return None
            return self._summary_for_fi(root, ctx)

        root = ctx["orders"].get(candidate.source_id)
        if not root:
            return None
        return self._summary_for_order(root, ctx)

    def _summary_for_cri(self, cri, ctx):
        qis = ctx["qis_by_cri"].get(cri.pk, [])
        fis = list(ctx["fis_by_cri"].get(cri.pk, []))
        orders = list(ctx["direct_orders_by_cri"].get(cri.pk, []))
        for qi in qis:
            fis.extend(ctx["fis_by_qi"].get(qi.pk, []))
            orders.extend(ctx["direct_orders_by_qi"].get(qi.pk, []))

        return self._assemble_summary(
            tracking_id=f"cri:{cri.pk}",
            origin_type="REQUEST",
            origin_id=cri.cr_id,
            origin_row_id=cri.pk,
            origin_number=cri.cr_id,
            customer=cri.cr.customer,
            item={
                "id": None,
                "sku": cri.customer_sku,
                "part_number": cri.customer_part_number,
            },
            quantity=cri.quantity,
            request_id=cri.pk,
            quotation=qis[0] if qis else None,
            factor_item=fis[0] if fis else None,
            root_status=status("UNDER_REVIEW"),
            root_delivery=self.delivery.estimate(),
            fis=fis,
            direct_orders=orders,
            ctx=ctx,
        )

    def _summary_for_qi(self, qi, ctx):
        fis = list(ctx["fis_by_qi"].get(qi.pk, []))
        orders = list(ctx["direct_orders_by_qi"].get(qi.pk, []))
        return self._assemble_summary(
            tracking_id=f"qi:{qi.pk}",
            origin_type="QUOTATION",
            origin_id=qi.quotation_id,
            origin_row_id=qi.pk,
            origin_number=qi.quotation.sepidar_number or qi.quotation_id,
            customer=qi.quotation.customer_party_id,
            item=self._item(qi.goods_code_fk, qi.goods_code, qi.customer_goods_code),
            quantity=qi.quantity,
            request_id=qi.customer_request_item_id,
            quotation=qi,
            factor_item=None,
            root_status=self.status.quotation(qi.quotation),
            root_delivery=self.delivery.estimate(
                qi.supply_date,
                qi.delivery_time or qi.quotation.delivery_time,
            ),
            fis=fis,
            direct_orders=orders,
            ctx=ctx,
        )

    def _summary_for_fi(self, fi, ctx):
        factor = fi.factor
        customer = factor.customer_party_id or (
            factor.q.customer_party_id if factor.q_id else None
        )
        return self._assemble_summary(
            tracking_id=f"fi:{fi.pk}",
            origin_type="FACTOR",
            origin_id=factor.pk,
            origin_row_id=fi.pk,
            origin_number=factor.sepidar_number or factor.pk,
            customer=customer,
            item=self._item(fi.goods_code, None, fi.part_number_show),
            quantity=fi.quantity,
            request_id=fi.customer_request_item_id,
            quotation=fi.qi,
            factor_item=fi,
            root_status=self.status.factor(factor),
            root_delivery=self.delivery.estimate(
                getattr(fi.qi, "supply_date", None) if fi.qi_id else None,
                fi.delivery_time or factor.delivery_time,
            ),
            fis=[fi],
            direct_orders=[],
            ctx=ctx,
        )

    def _summary_for_order(self, order, ctx):
        parts = ctx["order_parts"][order.pk]
        restricted = any(p.restricted for p in parts)
        try:
            required = quantity_of(order.final_quantity)
        except ValueError:
            required = ZERO
        amount = sum((p.amount for p in parts), ZERO) if parts else required
        if amount > required:
            return None
        breakdown = self._order_breakdown(order, amount, ctx, restricted=restricted,
                                          received=sum((p.received for p in parts), ZERO))
        return {
            "tracking_id": f"order:{order.pk}",
            "customer": None if restricted else self._customer(order.customer_party_id),
            "origin": {
                "type": "ORDER",
                "id": order.pk,
                "row_id": order.pk,
                "number": order.order_number or order.pk,
            },
            "item": self._item(order.final_item),
            "quantity": float(amount),
            "pricing": self._empty_pricing(),
            "delivery": self.delivery.estimate(None if restricted else order.commitment_date_to_customer),
            "supply": {
                "availability": availability(
                    f"order:{order.pk}", amount, parts, ctx["evidence"],
                    discrepancy=order.pk in ctx["conflicts"],
                    informational=order if not parts else None) if ctx["evidence"] else None,
                "reconciliation": metrics(amount, parts, "discrepancy" if order.pk in ctx["conflicts"] else None),
                "types": [{
                    "type": self._supply_type(order),
                    "quantity": float(amount),
                }]
            },
            "transportation": {
                "methods": [order.transportation_method] if not restricted and order.transportation_method else []
            },
            "documents": {
                "request": (
                    {"id": order.customer_request_item_id}
                    if not restricted and order.customer_request_item_id else None
                ),
                "quotation": (
                    self._quotation_document(order.qi)
                    if not restricted and order.qi_id else None
                ),
                "factors": [],
            },
            "statuses": breakdown,
            "is_partial": len(breakdown) > 1,
        }

    def _assemble_summary(
        self,
        *,
        tracking_id,
        origin_type,
        origin_id,
        origin_row_id,
        origin_number,
        customer,
        item,
        quantity,
        request_id,
        quotation,
        factor_item,
        root_status,
        root_delivery,
        fis,
        direct_orders,
        ctx,
    ):
        statuses = []
        supply = defaultdict(float)
        methods = set()
        all_parts = []
        discrepancy = False
        factor_branches = []

        for fi in self._unique(fis):
            factor_status = self.status.factor(fi.factor)
            supply_statuses = []
            branch_supply = defaultdict(float)
            parts = ctx["portions"][fi.pk]
            issue = ctx["problems"].get(fi.pk)
            try:
                line_qty = quantity_of(fi.quantity or 0)
            except ValueError:
                line_qty = ZERO
                issue = "discrepancy"

            if fi.factor.cancel:
                latest_statuses = [{
                    **status("CANCELED"),
                    "quantity": float(fi.quantity or 0),
                }]
            else:
                all_parts.extend(parts)
                for part in parts:
                    if isinstance(part.record, Order) and part.record.pk in ctx["conflicts"]:
                        issue = "discrepancy"
                    qty = float(part.amount)
                    supply[part.source] += qty
                    branch_supply[part.source] += qty
                    supply_statuses.extend(self.part_statuses(part, ctx))
                    if not part.restricted and getattr(part.record, "transportation_method", None):
                        methods.add(part.record.transportation_method)
                remainder = float(line_qty - sum((p.amount for p in parts), ZERO))
                if remainder > 0 and (parts or fi.pk in ctx["problems"]):
                    supply_statuses.append({**status("UNDER_REVIEW"), "quantity": remainder})

                # "statuses" means the latest customer-facing status for this
                # quantity. Once the Factor lifecycle has progressed beyond
                # supply, Factor status wins; supply_statuses remain available
                # separately for auditability.
                if factor_status["code"] in {
                    "WAITING_FINANCIAL_APPROVAL",
                    "PACKING",
                    "SENT",
                    "DELIVERED",
                    "DELIVERY_CONFIRMED",
                }:
                    latest_statuses = [{
                        **factor_status,
                        "quantity": float(fi.quantity or 0),
                    }]
                elif supply_statuses:
                    latest_statuses = self._group_statuses(supply_statuses)
                else:
                    latest_statuses = [{
                        **factor_status,
                        "quantity": float(fi.quantity or 0),
                    }]

            discrepancy |= issue == "discrepancy"
            statuses.extend(latest_statuses)
            factor_branches.append(
                self._factor_branch(
                    fi,
                    latest_statuses,
                    supply_statuses,
                    branch_supply,
                    metrics(line_qty, parts, issue),
                    availability(f"fi:{fi.pk}", line_qty, parts, ctx["evidence"],
                                 discrepancy=issue == "discrepancy", part_keys=ctx["part_keys"])
                    if ctx["evidence"] else None,
                )
            )

        # Direct associations are visible, but are not invoice allocations.
        try:
            demand = quantity_of(quantity or 0)
            covered = sum((quantity_of(fi.quantity or 0) for fi in self._unique(fis)), ZERO)
        except ValueError:
            discrepancy = True
            demand = covered = ZERO
            statuses.clear()
            supply.clear()
        remaining_at_root = max(ZERO, demand - covered)
        if covered > demand:
            discrepancy = True
            statuses = [{**status("UNDER_REVIEW"), "quantity": float(demand)}]
            supply.clear()
        elif remaining_at_root or not fis:
            statuses.append({**root_status, "quantity": float(remaining_at_root)})
        grouped_statuses = self._group_statuses(statuses)
        reconciliation = metrics(demand, all_parts, "discrepancy" if discrepancy else None)

        # Do not project competing quotation branches onto one request.
        # Keep each invoice branch independently accessible.
        if ctx["evidence"] is None:
            timeline = None
        elif origin_type == "FACTOR" and factor_branches:
            timeline = factor_branches[0]["supply"]["availability"]
        else:
            active = [fi for fi in self._unique(fis) if not fi.factor.cancel
                      and not (fi.qi_id and fi.qi.quotation.cancel)]
            alternatives = (origin_type == "REQUEST" and
                            len({fi.qi.quotation_id for fi in active if fi.qi_id}) > 1)
            if alternatives:
                active = [fi for fi in active if not fi.qi_id]
            selected = [p for fi in active for p in ctx["portions"][fi.pk]]
            invoices = [(fi.quantity, ctx["invoice_evidence"].get(fi.pk, {"result": None}))
                        for fi in active]
            remainders = []
            try:
                remainders = [(fi.pk, quantity_of(fi.quantity) -
                               sum((p.amount for p in ctx["portions"][fi.pk]), ZERO))
                              for fi in active]
                invalid = (sum((quantity_of(fi.quantity) for fi in active), ZERO) > demand or
                           any(ctx["problems"].get(fi.pk) == "discrepancy" for fi in active) or
                           any(isinstance(p.record, Order) and p.record.pk in ctx["conflicts"]
                               for p in selected))
            except ValueError:
                invalid = True
            timeline = availability(tracking_id, demand, selected, ctx["evidence"],
                                    discrepancy=invalid, alternatives=alternatives,
                                    line_remainders=remainders,
                                    quotation_lines=invoices if origin_type == "QUOTATION" else None)

        # Header fields belong to the current level, not to an arbitrary child.
        pricing = (
            self._factor_pricing(factor_item)
            if factor_item
            else self._quotation_pricing(quotation)
            if quotation
            else self._empty_pricing()
        )
        delivery = root_delivery

        factors = self._unique([fi.factor for fi in fis if fi.factor_id])

        return {
            "tracking_id": tracking_id,
            "customer": self._customer(customer),
            "origin": {
                "type": origin_type,
                "id": origin_id,
                "row_id": origin_row_id,
                "number": origin_number,
            },
            "item": item,
            "quantity": quantity,
            "pricing": pricing,
            "delivery": delivery,
            "supply": {
                "reconciliation": reconciliation,
                "availability": timeline,
                "types": [
                    {"type": key, "quantity": value}
                    for key, value in sorted(supply.items())
                ]
            },
            "transportation": {"methods": sorted(methods)},
            "documents": {
                "request": {"id": request_id} if request_id else None,
                "quotation": self._quotation_document(quotation),
                "factors": [self._factor_document(f) for f in factors],
            },
            "branches": {
                "factors": factor_branches,
                "direct_orders": [
                    {
                        "id": o.pk,
                        "number": o.order_number or o.pk,
                        "quantity": float(o.final_quantity or 0),
                        "supply_type": self._supply_type(o),
                    }
                    for o in self._unique(direct_orders)
                ],
            },
            "remaining_at_origin": float(remaining_at_root),
            "statuses": grouped_statuses,
            "is_partial": len(grouped_statuses) > 1,
        }

    def _factor_branch(
        self,
        fi,
        latest_statuses,
        supply_statuses,
        branch_supply,
        reconciliation,
        timeline,
    ):
        factor = fi.factor
        factor_status = self.status.factor(factor)
        return {
            "factor": self._factor_document(factor),
            "row_id": fi.pk,
            "quantity": float(fi.quantity or 0),
            "status": factor_status,
            "factor_status": factor_status,
            "statuses": self._group_statuses(latest_statuses),
            "supply_statuses": self._group_statuses(supply_statuses),
            "supply": {
                "reconciliation": reconciliation,
                "availability": timeline,
                "types": [
                    {"type": key, "quantity": value}
                    for key, value in sorted(branch_supply.items())
                ]
            },
        }

    def part_statuses(self, part, ctx):
        if part.source == "WAREHOUSE" and hasattr(part.record, "wh_reserve_id"):
            return [{**status("WAREHOUSE_STOCK"), "quantity": float(part.amount)}]
        if hasattr(part.record, "order_bazar_id"):
            rows = []
            if part.received:
                rows.append({**status("AVAILABLE"), "quantity": float(part.received)})
            if part.amount > part.received:
                rows.append({**status("DOMESTIC_SUPPLY"), "quantity": float(part.amount - part.received)})
            return rows
        return self._order_breakdown(part.record, part.amount, ctx, restricted=part.restricted,
                                     received=part.received)

    def _order_breakdown(self, order, quantity, ctx, *, restricted=False, received=ZERO):
        total = float(quantity or 0)
        if total <= 0:
            return []

        if order.cancel or order.sales_admin_cancel:
            return [{**status("CANCELED"), "quantity": total}]
        if order.pk in ctx["conflicts"]:
            return [{**status("UNDER_REVIEW"), "quantity": total}]
        if received or restricted or order.receipt_in_wh or order.is_over:
            rows = []
            if received:
                rows.append({**status("AVAILABLE"), "quantity": float(received)})
            if total > received:
                rows.append({**status("UNDER_REVIEW"), "quantity": total - float(received)})
            return rows
        records = ctx["packing_by_order"].get(order.pk, [])
        # GIO is not additive to Packing. Without item links, preserve the
        # documents in detail but do not assign their overlap a second stage.
        packed = []
        for row in records:
            code = self._packing_code(row)
            if code:
                packed.append({"quantity": row["quantity"],
                               "status": status("UNDER_REVIEW" if code == "AVAILABLE" else code)})
        gios = [] if records else [{"quantity": ctx["gio_qty"].get(order.pk, 0)}]
        if records and not (order.is_wh or order.is_bazar):
            unresolved = total - sum(float(p["quantity"] or 0) for p in packed)
            if unresolved > 0:
                packed.append({"quantity": unresolved, "status": status("UNDER_REVIEW")})
        return self._group_statuses(self.status.breakdown(order, total, gios, packed))

    @staticmethod
    def _packing_code(row):
        state_name = row["packing__last_work_flow__current_state_name"]
        if state_name == "انبار":
            return "AVAILABLE"
        if state_name in PACKING_CUSTOMS_STATES:
            return "CUSTOMS"
        if state_name in PACKING_SHIPPED_STATES or row["packing__departure_date"]:
            return "SHIPPED"
        return None

    @staticmethod
    def _group_statuses(rows):
        grouped = {}
        for row in rows:
            code = row["code"]
            if code not in grouped:
                grouped[code] = {
                    "code": code,
                    "title": row.get("title") or STATUS_TITLES.get(code, code),
                    "quantity": 0.0,
                }
            grouped[code]["quantity"] += float(row.get("quantity") or 0)
        return list(grouped.values())

    @staticmethod
    def _unique(objects):
        seen = set()
        result = []
        for obj in objects:
            if obj.pk in seen:
                continue
            seen.add(obj.pk)
            result.append(obj)
        return result

    def _factor_pricing(self, fi):
        if not fi:
            return self._empty_pricing()
        return {
            "agreed_amount": fi.total_price_after_discount,
            "unit_price": fi.price,
            "discount_per_item": fi.total_discount_per_item,
            "unit_price_after_discount": fi.fee_after_discount,
            "prepayment": {
                "has_pre_payment": bool(getattr(fi.qi, "pre_paid_amount", None)) if fi.qi_id else False,
                "amount": getattr(fi.qi, "pre_paid_amount", None) if fi.qi_id else None,
            },
        }

    def _quotation_pricing(self, qi):
        if not qi:
            return self._empty_pricing()
        unit = qi.final_price
        discount = qi.discount_per_item or 0
        after_discount = (unit - discount) if unit is not None else None
        amount = qi.final_amount
        if amount is None and after_discount is not None and qi.quantity is not None:
            amount = after_discount * qi.quantity
        return {
            "agreed_amount": amount,
            "unit_price": unit,
            "discount_per_item": discount,
            "unit_price_after_discount": after_discount,
            "prepayment": {
                "has_pre_payment": bool(qi.pre_paid_amount or qi.quotation.prepayment),
                "amount": qi.pre_paid_amount if qi.pre_paid_amount is not None else qi.quotation.prepayment,
            },
        }

    @staticmethod
    def _quotation_document(qi):
        if not qi:
            return None
        q = qi.quotation
        return {
            "id": q.pk,
            "number": q.sepidar_number or q.pk,
            "portal_url": reverse("micmod_base:quotations.view", kwargs={"pk": q.pk}),
        }

    def _factor_document(self, factor):
        if not factor:
            return None
        return {
            "id": factor.pk,
            "number": factor.sepidar_number or factor.pk,
            "document_type": self.status.factor_document(factor),
            "portal_url": reverse("factor:factor.view", kwargs={"pk": factor.pk}),
        }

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

    _supply_type = staticmethod(source_type)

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
