"""Read current, pinned, customer-eligible arrival evidence in page-sized batches."""
from collections import defaultdict

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.utils import timezone

from factor.services.supply_schedule import ZERO, order_completion_portion, quantity
from factor.services.supply_schedule_read import _day, stored_completion
from order.forecast_coverage import _date, _evidence, _group, _portions, check_shipment_route
from order.models import Order
from order.scheduling_adapters import order_context, packing_route_context
from order.scheduling_milestones import ORDER_HISTORY_STAGES
from order.scheduling_rules import POLICY_CODE, TARGET, stage_state
from order.shipment_milestones import _shipment
from workflow.models import WorkFlow
from workflow.scheduling.coverage_values import with_calendar_coverage
from workflow.scheduling.engine import SchedulingError
from workflow.scheduling.history import TRANSITION_FIELDS, policy_snapshot_from_rows
from workflow.scheduling.history_values import arrival_dates, json_value
from workflow.scheduling.models import (
    WorkflowCalendar, WorkflowForecast, WorkflowForecastRefresh,
    WorkflowScheduleTransition, WorkflowStageTiming,
)

from .availability import portion


INVALID = (AttributeError, KeyError, TypeError, ValueError, OverflowError, SchedulingError, ValidationError)


def _qualifications(row):
    """Index safe codes once. Never forward free text, scenarios or other item identities."""
    notes = defaultdict(set)
    for note in row.assumptions:
        if isinstance(note, dict):
            code = "policy_assumption"
            if (note.get("field") in ("packing_origin", "supplier_country") and
                    note.get("mode") == "USE_DEFAULT" and note.get("value") == "CHN"):
                code = "provisional_china_default"
            notes[note.get("shipment")].add(code)
            notes[None].add(code)
        elif row.forecast_status == "provisional":
            notes[None].add("policy_assumption")
    coverage = row.context_snapshot["result"].get("calendar_coverage", {})
    for warning in coverage.get("warnings", []):
        notes[warning["shipment"]].add("calendar_coverage")
        notes[None].add("calendar_coverage")
    return notes


def _policy_pins(rows):
    policies = {r.policy_id: r.policy for r in rows}
    calendars = _group(WorkflowCalendar.objects.filter(policy_id__in=policies)
                       .prefetch_related("exceptions").order_by("code"), "policy_id")
    timings = _group(WorkflowStageTiming.objects.filter(policy_id__in=policies)
                     .select_related("calendar").prefetch_related("rules")
                     .order_by("workflow_key", "stage_key"), "policy_id")
    transitions = defaultdict(list)
    for entry in WorkflowScheduleTransition.objects.filter(policy_id__in=policies).order_by("pk").values(
            "policy_id", *TRANSITION_FIELDS):
        transitions[entry.pop("policy_id")].append(entry)
    pins = {}
    for pk, policy in policies.items():
        try:
            pins[pk] = json_value(policy_snapshot_from_rows(
                policy, calendars[pk], timings[pk], transitions[pk]))
        except INVALID:
            continue
    return pins


def _snapshot(row, kind, canonical, now):
    """Check the saved revision against its own published pin, never a newer policy."""
    policy = row.policy
    pin = row.policy_snapshot
    result = row.context_snapshot["result"]
    if (policy.workflow_key != kind or policy.code != POLICY_CODE or policy.status != "published"
            or row.policy_version != policy.version or pin != canonical or result.get("policy_id") != policy.pk
            or (policy.effective_from and policy.effective_from > row.as_of)
            or row.as_of > now or row.forecast_status in ("actual", "cancelled")
            or result["allocation_discrepancy"] is not False):
        raise ValueError("invalid revision")
    linked = pin.get("central_calendars", {}).get("versions", {})
    if row.calculation_version != ("3" if linked else "2"):
        raise ValueError("invalid calendar pin")
    versions = {c["code"]: {k: linked[c["code"]][k] for k in ("version_id", "version")}
                for c in pin["calendars"] if c["active"] and c["code"] in linked}
    if versions and not result.get("calendar_coverage"):
        raise ValueError("missing coverage")
    checked = with_calendar_coverage(result, versions)
    if checked["status"] != result["status"]:
        raise ValueError("unqualified calendar warning")
    saved = {}
    for raw in result["shipments"]:
        item = _shipment(raw, preserve_details=True)
        if (item.key in saved or not item.quantity or bool(item.actual) != (item.status == "actual")
                or item.status not in ("estimated", "provisional", "declared", "incomplete", "actual")):
            raise ValueError("inconsistent shipment identity")
        saved[item.key] = item
    complete = _date(result["complete_arrival"])
    if bool(complete) == (result["status"] == "incomplete"):
        raise ValueError("inconsistent status")
    if complete and (not saved or any(not s.effective for s in saved.values())
                     or complete != max(s.effective for s in saved.values())):
        raise ValueError("inconsistent completion")
    dates = arrival_dates(dict(result, shipments=list(saved.values()), complete_arrival=complete))
    if (any(getattr(row, field) != value for field, value in dates.items())
            or row.effective_estimated_at != (row.declared_at or row.calculated_estimated_at)
            or row.forecast_source != ("declared" if row.declared_at else
                                       "calculated" if row.calculated_estimated_at else "none")):
        raise ValueError("inconsistent forecast dates")
    return saved


class Evidence:
    def __init__(self, ids, destinations):
        self.now = timezone.now()
        self.today = timezone.localdate(self.now)
        self.destinations = destinations
        self.orders = {}
        self.saved = {}
        self.errors = {}
        self.pending = set()
        self.blocked = set()
        self.contexts = {}
        self.gio_parts = defaultdict(dict)
        self.rows = defaultdict(list)
        if not ids or settings.SEPIDAR_CONST_DATA.get("central_wh_id") != 2:
            return
        ct = ContentType.objects.filter(app_label="order", model="order").first()
        if not ct:
            return
        self.orders = {o.pk: o for o in Order.objects.filter(pk__in=ids).select_related(
            "supplier_mac", "supplier_trade")}
        # The coverage reader batches current arrivals, allocation changes, active
        # and deleted links, successful transfers, GIO weights and Packing states.
        (arrivals, _, queued, changes, gios, items, self.transfers,
         weight_data, self.states) = _evidence(ids, ct, self.now)
        weights, candidates = weight_data
        self.pending.update(("order", pk) for pk in queued)
        self.missing_weight = {pk for pk, group in candidates.items() if group and
                               (len(group) != 1 or weights.get(next(iter(group))) is None)}
        self.missing_order_weight = {pk for pk, group in gios.items() if any(
            not g.is_deleted and not g.gio.is_deleted and weights.get(g.gio_id) is None for g in group)}
        for oid, group in gios.items():
            for line in group:
                if not line.is_deleted and not line.gio.is_deleted:
                    key = f"gio:{line.gio_id}"
                    try:
                        self.gio_parts[oid][key] = self.gio_parts[oid].get(key, ZERO) + quantity(line.quantity)
                    except ValueError:
                        self.blocked.add(oid)
        packing_map = {}
        for oid, group in items.items():
            for item in group:
                if not item.is_deleted and not item.packing.is_deleted:
                    self.rows[oid].append(item)
                    packing_map[item.packing_id] = item.packing
        self.pending.update(("packing", pk) for pk in WorkflowForecastRefresh.objects.filter(
            workflow_key="packing", object_id__in=packing_map).values_list("object_id", flat=True))
        packed = list(WorkflowForecast.objects.filter(
            content_type__app_label="order", content_type__model="packing", object_id__in=packing_map,
            target_stage=TARGET, target_event="exit", is_current=True).select_related("policy"))
        pins = _policy_pins([*arrivals.values(), *packed])
        live = {}
        for oid, obj in self.orders.items():
            try:
                flags = set()
                live[oid], contexts = _portions(obj, gios[oid], items[oid], self.transfers,
                                                weight_data, self.states, flags)
                self.contexts[oid] = contexts
                if "allocation_discrepancy" in flags:
                    self.blocked.add(oid)
            except INVALID:
                self.blocked.add(oid)
        histories = _group(WorkFlow.objects.filter(content_type=ct, object_id__in=arrivals,
            created_date__lte=self.now).order_by("created_date", "pk"), "object_id")
        for kind, records in (("order", arrivals.values()), ("packing", packed)):
            for row in records:
                pk = row.object_id
                key = kind, pk
                try:
                    saved = _snapshot(row, kind, pins[row.policy_id], self.now)
                    if kind == "order":
                        obj = self.orders[pk]
                        state = stage_state(histories[pk], ORDER_HISTORY_STAGES, kind)
                        context = order_context(obj, row.policy.unknown_policies)
                        if (changes.get(pk, row.as_of) > row.as_of or
                                any(g.gio.last_update_date > row.as_of for g in gios[pk]) or
                                any(i.packing.last_update_date > row.as_of for i in items[pk]) or
                                {k: (s.quantity, s.actual, s.declared) for k, s in saved.items()} != live[pk]):
                            raise ValueError("changed allocation")
                    else:
                        obj = packing_map[pk]
                        state = self.states[pk]
                        group = candidates[pk]
                        weight = weights.get(next(iter(group))) if len(group) == 1 else None
                        context = packing_route_context(obj, weight, row.policy.unknown_policies)
                    if (obj.last_update_date > row.as_of or not state.stage or state.stage != row.source_stage
                            or state.entered_at != _date(row.context_snapshot["entered_at"])
                            or json_value(context) != row.context_snapshot["document"]):
                        raise ValueError("stale revision")
                    raw = {p["key"]: p for p in row.context_snapshot["result"]["shipments"]}
                    self.saved[key] = row, saved, raw, _qualifications(row)
                except INVALID:
                    self.errors[key] = "stale_or_invalid"

    def _forecast(self, out, order, item, amount, received, residual_key=None):
        oid = order.pk
        pid = item.packing_id if item else None
        order_key, packing_key = ("order", oid), ("packing", pid)
        if (order_key in self.pending or packing_key in self.pending or
                (not item and any(("packing", i.packing_id) in self.pending for i in self.rows[oid]))):
            out.update(pending_refresh=True, qualifications=["pending_refresh"])
            return
        current = self.orders[oid]
        if (order.last_update_date != current.last_update_date
                or quantity(current.final_quantity) != quantity(order.final_quantity)
                or current.is_wh or current.is_bazar):
            out["qualifications"] = ["stale_or_invalid"]
            return
        if current.is_over or current.receipt_in_wh or current.cancel or current.sales_admin_cancel:
            out["qualifications"] = ["closed_or_received"]
            return
        if item:
            if out["warehouse_code"] != 2:
                out["qualifications"] = ["destination_unverified"]
                return
            if not self.states[pid].stage or self.states[pid].stage == "packing.done":
                out["qualifications"] = ["packing_stage_unverified"]
                return
            if any(r.transfer.transfer_type != "normal" or r.transfer.destination_stock_ref != 2
                   for r in self.transfers[item.pk]):
                out["qualifications"] = ["noncentral_receipt"]
                return
        key = packing_key if item and (packing_key in self.saved or packing_key in self.errors) else order_key
        if key not in self.saved:
            out["qualifications"] = [self.errors.get(key, "missing_forecast")]
            return
        row, saved, raw, qualifications = self.saved[key]
        shipment_key = f"packing:{item.pk}" if item else residual_key
        flags = set()
        for name in ([shipment_key] if shipment_key else saved):
            check_shipment_route(row, raw[name], saved[name], self.contexts[oid], flags)
        if flags:
            out["qualifications"] = ["stale_or_invalid"]
            return
        if item:
            shipment = saved.get(shipment_key)
            if (not shipment or shipment.quantity != amount or shipment.actual
                    or (shipment.details or {}).get("packing_id") != pid
                    or _day(shipment.declared) != item.packing.estimated_arrive_to_wh_date
                    or (shipment.details or {}).get("noncentral_receipt")):
                out["qualifications"] = ["stale_or_invalid"]
                return
            if pid in self.missing_weight and not shipment.declared:
                out["qualifications"] = ["missing_weight"]
                return
            if shipment.status not in ("estimated", "declared", "provisional") and not shipment.declared:
                out["qualifications"] = ["incomplete"]
                return
            declared, calculated = _day(shipment.declared), _day(shipment.calculated)
            scope = "packing" if key == packing_key else "order_shipment"
            provisional = shipment.status == "provisional"
        elif residual_key:
            shipment = saved[residual_key]
            if residual_key.startswith("gio:") and self.contexts[oid][residual_key][1] is None:
                out["qualifications"] = ["missing_weight"]
                return
            if (shipment.quantity != amount or shipment.actual or
                    shipment.status not in ("estimated", "provisional")):
                out["qualifications"] = ["incomplete"]
                return
            declared, calculated = None, _day(shipment.calculated)
            scope, provisional = "order_shipment", shipment.status == "provisional"
        else:
            if any(str(self.destinations.get(i.pk)) != "2" for i in self.rows[oid]):
                out["qualifications"] = ["destination_unverified"]
                return
            if oid in self.missing_order_weight:
                out["qualifications"] = ["missing_weight"]
                return
            day, reason = stored_completion(row, quantity(order.final_quantity), received, self.today)
            if not order_completion_portion(amount, order.final_quantity, order.final_quantity, day,
                                            coverage_verified=bool(day)):
                out["qualifications"] = [reason]
                return
            declared, calculated = _day(row.declared_at), _day(row.calculated_estimated_at)
            shipment_key, scope, provisional = None, "order_completion_bound", False
        day = declared or calculated
        if not day or day < self.today:
            out["qualifications"] = ["overdue" if day else "incomplete"]
            return
        notes = sorted(qualifications[shipment_key] - ({"calendar_coverage"} if declared else set()))
        # A document-wide qualification can belong to another Packing item.
        provisional |= not declared and ((not shipment_key and row.forecast_status == "provisional")
                                        or bool(notes))
        if residual_key and residual_key.startswith("gio:"):
            provisional = True
            notes.append("virtual_packing")
        if provisional and not notes:
            notes.append("provisional_forecast")
        out.update(declared_date=declared, estimated_date=calculated, arrival_date=day,
                   date_source="declared" if declared else "calculated", scope=scope,
                   forecast_status="provisional" if provisional else "declared" if declared else "estimated",
                   qualifications=notes)

    def order_parts(self, key, order, amount, received, can_project):
        if not amount:
            return
        if order.pk not in self.orders:
            yield portion(key + ":remaining", amount, "FOREIGN", order=order.pk, issue="unknown")
            return
        units = []
        balance = amount
        actual = ZERO
        try:
            for item in self.rows[order.pk]:
                qty = quantity(item.quantity)
                balance -= qty
                for line in self.transfers[item.pk]:
                    t = line.transfer
                    if t.transfer_type != "normal" or t.destination_stock_ref != 2 or t.packing_id != item.packing_id:
                        continue
                    value = quantity(line.quantity)
                    if not value:
                        continue
                    qty -= value
                    actual += value
                    units.append(portion(f"{key}:receipt:{line.pk}", value, "FOREIGN", order=order.pk,
                                         packing=item.packing_id, warehouse=2, received=True,
                                         receipt_date=_day(t.sent_at), issue="receipt_only"))
                if qty < 0:
                    raise ValueError("excess receipt")
                if qty:
                    dest = self.destinations.get(item.pk)
                    code = int(dest) if str(dest).isascii() and str(dest).isdigit() else None
                    units.append((item, qty, code, None))
            if balance < 0:
                raise ValueError("excess Packing")
            # With no Packing overlap the GIO identities are independent.
            # Otherwise expose one outstanding balance without inventing FIFO links.
            distinct = not self.rows[order.pk] and self.gio_parts[order.pk]
            if distinct:
                for name, value in distinct.items():
                    if value:
                        units.append((None, value, 2, name))
                        balance -= value
                if balance < 0:
                    raise ValueError("excess GIO")
            if balance:
                units.append((None, balance, 2, "unallocated" if distinct else None))
        except INVALID:
            yield portion(key + ":unresolved", amount, "FOREIGN", order=order.pk, issue="discrepancy")
            return
        if received != actual:
            # Never map an attributed subtotal onto an arbitrary receipt.
            if received:
                yield portion(key + ":received", received, "FOREIGN", order=order.pk,
                              warehouse=2, received=True, issue="receipt_only")
            if amount > received:
                yield portion(key + ":unresolved", amount - received, "FOREIGN", order=order.pk,
                              issue="receipt_attribution_unknown")
            return
        for unit in units:
            if isinstance(unit, dict):
                yield unit
                continue
            item, qty, code, residual_key = unit
            suffix = f"packing:{item.pk}" if item else residual_key or "remaining"
            out = portion(f"{key}:{suffix}", qty, "FOREIGN", order=order.pk,
                          packing=item.packing_id if item else None, warehouse=code)
            if item:
                out["declared_date"] = item.packing.estimated_arrive_to_wh_date
            try:
                if order.pk in self.blocked:
                    out["qualifications"] = ["discrepancy"]
                else:
                    self._forecast(out, order, item, qty, actual, residual_key)
            except INVALID:
                out["qualifications"] = ["stale_or_invalid"]
            if can_project and out["arrival_date"]:
                out["effective_date"] = out["arrival_date"]
            elif not can_project:
                out["qualifications"].append("informational_only")
            yield out
