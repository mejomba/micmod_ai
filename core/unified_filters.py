"""Opt-in, read-only filter contracts. No views, models or global registration.

Wire format: strings for scalar values, repeated strings for multichoice.
Validation is authoritative on the server. Page access and row scope are separate:
the caller must supply its existing authorized queryset.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import re
from types import MappingProxyType
from typing import Callable

KEY = re.compile(r"[a-z][a-z0-9_]{0,63}\Z")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
INTEGER = re.compile(r"-?[0-9]+\Z")
DECIMAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?\Z")
KINDS = frozenset(("text", "integer", "decimal", "boolean", "date", "choice", "multichoice"))
NATIVE_KEYS = frozenset(("draw", "start", "length", "search", "order", "columns"))
MAX_FIELDS = 64
MAX_VALUES = 100


class FilterAccessError(PermissionError):
    """The caller must translate this to HTTP 403 (not an unfiltered queryset)."""


class FilterValidationError(ValueError):
    def __init__(self, errors):
        self.errors = dict(errors)
        super().__init__("Invalid filter parameters")


def _allowed(user, permission):
    return bool(getattr(user, "is_authenticated", False) and permission(user))


def _values(data, key):
    # QueryDict.get() silently takes the last value; never do that for scalars.
    if hasattr(data, "getlist"):
        return data.getlist(key)
    value = data[key]
    return list(value) if isinstance(value, (tuple, list)) else [value]


def _scalar(value, field):
    if not isinstance(value, str):
        raise ValueError("type")
    if len(value) > field.max_length:
        raise ValueError("too_long")
    if field.kind == "text":
        return value
    if field.kind == "integer":
        if not INTEGER.fullmatch(value):
            raise ValueError("integer")
        parsed = int(value)
    elif field.kind == "decimal":
        if not DECIMAL.fullmatch(value):
            raise ValueError("decimal")
        try:
            parsed = Decimal(value)
        except InvalidOperation:
            raise ValueError("decimal") from None
    elif field.kind == "boolean":
        if value not in ("true", "false"):
            raise ValueError("boolean")
        return value == "true"
    elif field.kind == "date":
        if not ISO_DATE.fullmatch(value):
            raise ValueError("date")
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise ValueError("date") from None
    elif field.kind in ("choice", "multichoice"):
        if value not in field.choices:
            raise ValueError("choice")
        return value
    else:
        raise ValueError("type")
    if field.minimum is not None and parsed < field.minimum:
        raise ValueError("minimum")
    if field.maximum is not None and parsed > field.maximum:
        raise ValueError("maximum")
    return parsed


@dataclass(frozen=True)
class FieldSpec:
    key: str
    kind: str
    label: str
    choices: tuple = ()
    max_length: int = 120
    max_values: int = 30
    minimum: object = None
    maximum: object = None
    permission: Callable = lambda user: True
    # Trusted server code only; callback returns Q, never a new queryset.
    predicate: Callable = None

    def __post_init__(self):
        if not KEY.fullmatch(self.key) or self.kind not in KINDS:
            raise ValueError("Invalid field definition")
        if not 1 <= self.max_length <= 1024 or not 1 <= self.max_values <= MAX_VALUES:
            raise ValueError("Invalid field limits")
        if not callable(self.permission) or (self.predicate is not None and not callable(self.predicate)):
            raise ValueError("Invalid field callbacks")
        object.__setattr__(self, "choices", tuple(self.choices))
        if self.kind in ("choice", "multichoice"):
            if not self.choices or any(not isinstance(x, str) or not x or len(x) > self.max_length for x in self.choices):
                raise ValueError("Invalid choices")
            if len(set(self.choices)) != len(self.choices):
                raise ValueError("Duplicate choices")
        elif self.choices:
            raise ValueError("Choices require a choice field")
        if self.minimum is not None or self.maximum is not None:
            if self.kind not in ("integer", "decimal"):
                raise ValueError("Numeric bounds require a numeric field")
            if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
                raise ValueError("Invalid bounds")

    def clean(self, values):
        if self.kind != "multichoice":
            if len(values) != 1:
                raise ValueError("multiple_values")
            if values[0] == "":
                return None
            return _scalar(values[0], self)
        if len(values) > self.max_values:
            raise ValueError("too_many_values")
        if values == [""] or not values:
            return None
        if "" in values:
            raise ValueError("empty_choice")
        return tuple(dict.fromkeys(_scalar(value, self) for value in values))


@dataclass(frozen=True)
class PageSpec:
    key: str
    fields: tuple
    permission: Callable
    preset: str = None
    # Each check receives typed values; returns {field_key: error_code} or {}.
    checks: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "fields", tuple(self.fields))
        object.__setattr__(self, "checks", tuple(self.checks))
        if not KEY.fullmatch(self.key) or not callable(self.permission):
            raise ValueError("Invalid page definition")
        if len(self.fields) > MAX_FIELDS or len({f.key for f in self.fields}) != len(self.fields):
            raise ValueError("Duplicate or too many fields")
        if self.preset is not None and not any(f.key == self.preset and f.kind == "choice" for f in self.fields):
            raise ValueError("Preset must be a scalar choice")
        if any(not callable(check) for check in self.checks):
            raise ValueError("Invalid check")

    def visible_fields(self, user):
        if not _allowed(user, self.permission):
            raise FilterAccessError(self.key)
        return tuple(f for f in self.fields if _allowed(user, f.permission))

    def schema(self, user):
        """JSON-friendly, permission-filtered metadata; no ORM paths/callbacks."""
        fields = self.visible_fields(user)
        return {"page": self.key, "version": 1,
                "preset": self.preset if any(f.key == self.preset for f in fields) else None,
                "fields": [{"key": f.key, "kind": f.kind, "label": str(f.label),
                            "choices": list(f.choices), "maxLength": f.max_length,
                            "maxValues": f.max_values} for f in fields]}

    def validate(self, user, data):
        allowed = {f.key: f for f in self.visible_fields(user)}
        errors, cleaned = {}, {}
        if len(data) > MAX_FIELDS:
            raise FilterValidationError({"_": "too_many_fields"})
        for key in data:
            if key not in allowed:
                errors[key] = "unknown_or_forbidden"
                continue
            try:
                value = allowed[key].clean(_values(data, key))
                if value is not None:
                    cleaned[key] = value
            except ValueError as exc:
                errors[key] = str(exc)
        if not errors:
            for check in self.checks:
                errors.update(check(MappingProxyType(cleaned)) or {})
        if errors:
            raise FilterValidationError(errors)
        return cleaned

    def apply_predicates(self, user, scoped_queryset, data):
        """AND trusted Q predicates onto an already authorized queryset.

        For specialized existing filters use their adapter instead. Missing
        predicates are configuration errors, never silently dropped filters.
        """
        from django.db.models import Q
        cleaned = self.validate(user, data)
        for field in self.fields:
            if field.key in cleaned:
                if field.predicate is None:
                    raise ValueError("No predicate configured: " + field.key)
                condition = field.predicate(cleaned[field.key], user)
                if not isinstance(condition, Q) or not condition:
                    raise ValueError("Expected nonempty trusted Q predicate")
                scoped_queryset = scoped_queryset.filter(condition)
        return scoped_queryset


class FilterRegistry:
    """Explicit registry instance. Importing this module activates nothing."""
    def __init__(self):
        self._pages = {}

    def register(self, page):
        if page.key in self._pages:
            raise ValueError("Duplicate page: " + page.key)
        self._pages[page.key] = page
        return page

    def get(self, key):
        return self._pages[key]


def ordered_range(start, end):
    """Optional typed inclusive range check; either endpoint may be absent."""
    def check(values):
        low, high = values.get(start), values.get(end)
        return {end: "reversed_range"} if low is not None and high is not None and low > high else {}
    return check


class ParameterAdapter:
    """Only registered keys enter the filter engine; native table keys stay out.

    Namespaced mode rejects unknown uf.* keys. Explicit legacy mapping ignores
    unrelated request parameters (including DataTables transport fields).
    Neither mode applies permissions until PageSpec.validate is called.
    """
    def __init__(self, page, legacy=None):
        self.page = page
        self.mapping = dict(legacy) if legacy is not None else {
            f.key: "uf." + f.key for f in page.fields
        }
        known = {f.key for f in page.fields}
        if not set(self.mapping).issubset(known):
            raise ValueError("Unknown mapped field")
        if len(set(self.mapping.values())) != len(self.mapping):
            raise ValueError("Duplicate wire key")
        if any(not isinstance(v, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,127}", v)
               or v in NATIVE_KEYS or v in ("constructor", "prototype")
               for v in self.mapping.values()):
            raise ValueError("Invalid wire key")
        self.namespaced = legacy is None

    def extract(self, data):
        multi = {f.key for f in self.page.fields if f.kind == "multichoice"}
        aliases = {wire + "[]" for key, wire in self.mapping.items() if key in multi}
        if self.namespaced:
            recognized = set(self.mapping.values()) | aliases
            if any(isinstance(key, str) and key.startswith("uf.") and key not in recognized for key in data):
                raise FilterValidationError({"_": "unknown_filter"})
        result = {}
        for key, wire in self.mapping.items():
            alias = wire + "[]"
            if alias in data:
                if key not in multi or wire in data:
                    raise FilterValidationError({key: "ambiguous_encoding"})
                result[key] = _values(data, alias)
            elif wire in data:
                result[key] = _values(data, wire)
        return result

    def validate(self, user, data):
        # Check page permission before parsing any client-controlled parameter.
        self.page.visible_fields(user)
        return self.page.validate(user, self.extract(data))
