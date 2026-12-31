"""Public Shop query vocabulary. No request strings become ORM paths."""
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from operator import eq, ge, gt, le, lt

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .constants import STATUS_TITLES
from .projection import FIELDS


MAX_SCAN = 500
BATCH_SIZE = 100
SOURCES = ("WAREHOUSE", "DOMESTIC", "FOREIGN")
TYPES = ("REQUEST", "QUOTATION", "FACTOR", "ORDER")
COMPARISONS = {"eq": eq, "gt": gt, "gte": ge, "lt": lt, "lte": le}
OPS = frozenset(("eq", "in"))
RANGE = OPS | {"gt", "gte", "lt", "lte"}
ROOT_KEYS = {"root.tracking_id", "root.type", "root.row_id", "root.created_at"}
ORDERING = ROOT_KEYS | {
    "root.id", "root.number", "root.quantity", "root.commitment_date",
    "reconciliation.allocated", "reconciliation.unallocated", "availability.ready",
    "availability.required", "availability.forecasted", "availability.unknown_timing",
    "availability.first_date", "availability.next_date", "availability.next_quantity",
    "availability.complete_date",
}


def invalid(code="invalid_query"):
    raise ValidationError({"code": code, "detail": (
        "Narrow the authorized roots by identity, type or creation date." if code == "filter_limit"
        else "Invalid supply-tracking query parameter.")})


@dataclass(frozen=True)
class Field:
    layer: str
    name: str
    kind: str
    operators: frozenset
    choices: tuple
    origin: str
    # All fields require tracking access and the mobile's authorized graph.
    # Nullable means missing on an existing row, never an absent relationship.
    nullable: bool
    strategy: str
    authorization: str = "authenticated and active, superuser or shop member, authorized mobile graph only"


REGISTRY = {}


def register(layer, names, kind, *, nullable=False, choices=(), contains=False):
    for name in names.split():
        alias = layer + "." + name
        ops = RANGE if kind in ("quantity", "date") else OPS
        if nullable:
            ops = ops | {"isnull"}
        if contains:
            ops = ops | {"contains"}
        if alias in ROOT_KEYS:
            origin, strategy = "authorized root discovery", "candidate"
        elif layer in ("root", "availability", "reconciliation"):
            origin, strategy = "bulk list summary", "summary"
        elif layer.startswith("availability."):
            origin, strategy = "qualified root timeline", "same timeline row"
        elif layer == "allocation":
            origin, strategy = "reconciled invoice claim", "same allocation"
        else:
            origin, strategy = "authorized " + layer + " node", "same descendant path"
        REGISTRY[alias] = Field(layer, name, kind, ops, tuple(choices), origin, nullable, strategy)


register("root", "type", "enum", choices=TYPES)
register("root", "is_partial", "bool")
for layer in ("root", "request", "quotation", "invoice", "order", "domestic", "warehouse"):
    register(layer, "id", "id")
    register(layer, "quantity", "quantity", nullable=layer in ("root", "quotation", "invoice", "request"))
    register(layer, "status", "enum", choices=STATUS_TITLES)
    register(layer, "sku part_number", "text", nullable=True, contains=True)
    if layer != "request":
        register(layer, "product_id", "id", nullable=True)
    if layer != "warehouse":
        register(layer, "number", "text", contains=True)
    if layer in ("root", "request", "quotation", "invoice"):
        register(layer, "row_id", "id")
    if layer not in ("domestic", "warehouse"):
        register(layer, "tracking_id", "tracking", nullable=layer == "order")
        register(layer, "created_at", "date", nullable=True)
    if layer in ("root", "quotation", "invoice", "order"):
        register(layer, "commitment_date", "date", nullable=True)

register("invoice", "document_type", "enum", choices=("FACTOR", "SUPPLY_ORDER"))
register("order", "kind", "enum", choices=("ORDER", "ORDER_BAZAR"))
register("order", "supply_type", "enum", choices=SOURCES)
register("order", "transportation_method", "text", nullable=True)
register("warehouse", "warehouse_code", "id", nullable=True)
register("allocation", "source", "enum", choices=SOURCES)
register("allocation", "quantity ready received", "quantity")
for layer in ("gio", "packing"):
    register(layer, "id", "id")
    register(layer, "quantity", "quantity")
register("gio", "date", "date")
register("packing", "number", "text", nullable=True, contains=True)
register("packing", "shipment_type", "text", nullable=True)
register("packing", "status", "enum", nullable=True, choices=("AVAILABLE", "CUSTOMS", "SHIPPED"))
register("packing", "departure_date arrival_date", "date", nullable=True)

register("reconciliation", "allocated unallocated ready received unknown", "quantity")
register("reconciliation", "discrepancy", "bool")
register("availability", "required ready forecasted unknown_timing next_quantity", "quantity")
register("availability", "first_date next_date complete_date", "date", nullable=True)
register("availability", "discrepancy pending_refresh provisional", "bool")
register("availability", "status", "enum", choices=(
    "confirmed", "conditional", "partial", "unknown", "informational", "discrepancy"))
PORTION = "availability.portion"
EVENT = "availability.event"
register(PORTION, "id", "opaque")
register(PORTION, "order_id order_bazar_id packing_id warehouse_code", "id", nullable=True)
register(PORTION, "source", "enum", choices=SOURCES, nullable=True)
register(PORTION, "quantity", "quantity")
register(PORTION, "received ready pending_refresh unknown_timing", "bool")
register(PORTION, "receipt_date declared_date estimated_date arrival_date effective_date", "date", nullable=True)
register(PORTION, "forecast_status", "enum", nullable=True, choices=(
    "estimated", "declared", "provisional", "pending", "missing", "incomplete", "overdue", "stale_or_invalid"))
register(PORTION, "date_source", "enum", nullable=True, choices=("declared", "calculated"))
register(PORTION, "scope", "enum", nullable=True, choices=("packing", "order_shipment", "order_completion_bound"))
register(EVENT, "date", "date")
register(EVENT, "quantity cumulative_quantity", "quantity")


def parse_value(field, value, operator):
    if not value.strip() or len(value) > 128 or any(not c.isprintable() for c in value):
        invalid()
    kind = "bool" if operator == "isnull" else field.kind
    if kind == "bool":
        if value not in ("true", "false"):
            invalid()
        return value == "true"
    if kind == "quantity":
        if not re.fullmatch(r"[0-9]{1,20}(?:[.][0-9]{1,12})?", value):
            invalid()
        return Decimal(value)
    if kind == "date":
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            invalid()
        try:
            return date.fromisoformat(value)
        except ValueError:
            invalid()
    if kind in ("id", "tracking"):
        prefix, _, number = value.rpartition(":")
        if kind == "tracking":
            if prefix not in ("cri", "qi", "fi", "order"):
                invalid()
        elif number != value:
            invalid()
        if not re.fullmatch(r"[1-9][0-9]{0,18}", number) or int(number) > 2**63 - 1:
            invalid()
        return value if kind == "tracking" else int(number)
    if kind == "opaque" and not re.fullmatch("[0-9a-f]{64}", value):
        invalid()
    if field.choices and value not in field.choices:
        invalid()
    if operator == "contains":
        if not 3 <= len(value.strip()) or len(value) > 64:
            invalid()
        return value.casefold()
    return value


def normalized(field, value):
    if value is None:
        return None
    if field.kind == "date":
        if isinstance(value, str):
            value = datetime.fromisoformat(value) if len(value) > 10 else date.fromisoformat(value)
        if isinstance(value, datetime):
            return timezone.localdate(value) if timezone.is_aware(value) else value.date()
    if field.kind == "quantity":
        return Decimal(str(value))
    if field.kind == "text":
        return str(value)
    return value


@dataclass(frozen=True)
class Condition:
    field: Field
    operator: str
    value: object

    def matches(self, raw):
        if self.operator == "isnull":
            return (raw is None) == self.value
        if raw is None:
            return False
        value = normalized(self.field, raw)
        if self.operator == "in":
            return value in self.value
        if self.operator == "contains":
            return self.value in value.casefold()
        return COMPARISONS[self.operator](value, self.value)


class TrackingQuery:
    def __init__(self, params, *, detail=False):
        self.filters = defaultdict(list)
        self.fields = {}
        self.ordering = "-root.created_at"
        count = size = selected = 0
        for key, values in params.lists():
            namespace, _, alias = key.partition(".")
            if namespace not in ("filter", "fields", "ordering"):
                continue
            if len(values) != 1 or not values[0]:
                invalid()
            raw = values[0]
            size += len(key) + len(raw)
            if size > 4096:
                invalid()
            if namespace == "fields":
                names = raw.split(",")
                selected += len(names)
                if (alias not in FIELDS or selected > 96 or len(set(names)) != len(names)
                        or not set(names) <= FIELDS[alias]):
                    invalid()
                self.fields[alias] = frozenset(names)
            elif detail:
                invalid()
            elif namespace == "ordering":
                if key != "ordering" or raw.removeprefix("-") not in ORDERING:
                    invalid()
                self.ordering = raw
            else:
                count += 1
                path, _, op = alias.rpartition(".")
                field = REGISTRY.get(path)
                if count > 16 or not field or op not in field.operators:
                    invalid()
                if op == "in":
                    parts = raw.split(",")
                    if len(parts) > 25:
                        invalid()
                    value = frozenset(parse_value(field, v, op) for v in parts)
                else:
                    value = parse_value(field, raw, op)
                self.filters[field.layer].append(Condition(field, op, value))

        self.sort_field = REGISTRY[self.ordering.removeprefix("-")]
        self.scan = (self.sort_field.strategy != "candidate" or any(
            c.field.strategy != "candidate" for group in self.filters.values() for c in group))
        self.graph = bool(self.filters.keys() - {"root", "reconciliation", "availability", PORTION, EVENT})
        self.timeline = (self.sort_field.layer == "availability" or
                         bool(self.filters.keys() & {"availability", PORTION, EVENT}))

    def matches(self, layer, values):
        return all(c.matches(values.get(c.field.name)) for c in self.filters.get(layer, ()))
