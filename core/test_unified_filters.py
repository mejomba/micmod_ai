"""Phase 1 contract tests; no database, Node.js or application endpoints required."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest import TestCase

from django.db.models import Q
from django.http import QueryDict

from .unified_filters import (
    FieldSpec, FilterAccessError, FilterRegistry, FilterValidationError,
    PageSpec, ParameterAdapter, ordered_range,
)


class UnifiedFilterTests(TestCase):
    def setUp(self):
        self.user = SimpleNamespace(is_authenticated=True, finance=False)
        self.admin = SimpleNamespace(is_authenticated=True, finance=True)
        self.page = PageSpec("orders", (
            FieldSpec("mode", "choice", "Mode", ("all", "active")),
            FieldSpec("text", "text", "Text", max_length=10),
            FieldSpec("qty", "integer", "Quantity", minimum=0, maximum=100,
                      predicate=lambda value, user: Q(quantity=value)),
            FieldSpec("amount", "decimal", "Amount", minimum=0),
            FieldSpec("paid", "boolean", "Paid", permission=lambda user: user.finance),
            FieldSpec("from_date", "date", "From"),
            FieldSpec("to_date", "date", "To"),
            FieldSpec("types", "multichoice", "Types", ("a", "b", "c"), max_values=2),
        ), permission=lambda user: True, preset="mode",
            checks=(ordered_range("from_date", "to_date"),))

    def invalid(self, data, key, code, user=None):
        with self.assertRaises(FilterValidationError) as ctx:
            self.page.validate(user or self.user, data)
        self.assertEqual(ctx.exception.errors[key], code)

    def test_typed_values_preserve_zero_false_and_precision(self):
        data = {"qty": "0", "paid": "false", "amount": "0.123456789",
                "from_date": "2024-02-29", "types": ["b", "a"], "mode": "active"}
        self.assertEqual(self.page.validate(self.admin, data), {
            "qty": 0, "paid": False, "amount": Decimal("0.123456789"),
            "from_date": date(2024, 2, 29), "types": ("b", "a"), "mode": "active"})

    def test_empty_and_absent_are_not_false_or_zero(self):
        self.assertEqual(self.page.validate(self.admin, {"qty": "", "paid": "", "types": []}), {})

    def test_invalid_values(self):
        cases = [
            ({"qty": "-1"}, "qty", "minimum"), ({"qty": "101"}, "qty", "maximum"),
            ({"qty": "1.5"}, "qty", "integer"), ({"amount": "NaN"}, "amount", "decimal"),
            ({"amount": "1e9"}, "amount", "decimal"), ({"paid": "0"}, "paid", "boolean"),
            ({"mode": "new"}, "mode", "choice"), ({"types": ["a", "z"]}, "types", "choice"),
            ({"types": ["a", "b", "c"]}, "types", "too_many_values"),
            ({"types": ["a", ""]}, "types", "empty_choice"),
            ({"from_date": "2025-02-29"}, "from_date", "date"),
            ({"from_date": "2024-2-9"}, "from_date", "date"),
            ({"text": "a" * 11}, "text", "too_long"),
            ({"qty": 0}, "qty", "type"), ({"qty": ["1", "2"]}, "qty", "multiple_values"),
            ({"qty__gt": "1"}, "qty__gt", "unknown_or_forbidden"),
        ]
        for data, key, code in cases:
            with self.subTest(data=data):
                self.invalid(data, key, code, self.admin)

    def test_permissions_schema_and_direct_request(self):
        self.assertNotIn("paid", {f["key"] for f in self.page.schema(self.user)["fields"]})
        self.assertIn("paid", {f["key"] for f in self.page.schema(self.admin)["fields"]})
        self.invalid({"paid": "true"}, "paid", "unknown_or_forbidden")
        with self.assertRaises(FilterAccessError):
            self.page.validate(SimpleNamespace(is_authenticated=False), {})
        denied = PageSpec("denied", (), lambda user: False)
        with self.assertRaises(FilterAccessError):
            denied.validate(self.user, {})

    def test_range_and_duplicate_multichoice(self):
        self.invalid({"from_date": "2026-02-02", "to_date": "2026-02-01"},
                     "to_date", "reversed_range")
        self.assertEqual(self.page.validate(self.user, {"types": ["a", "a"]}), {"types": ("a",)})

    def test_page_registry_isolation_and_duplicates(self):
        one, two = FilterRegistry(), FilterRegistry()
        one.register(self.page)
        other = PageSpec("invoices", (FieldSpec("status", "text", "Status"),), lambda user: True)
        one.register(other)
        with self.assertRaises(KeyError):
            two.get("orders")
        with self.assertRaises(ValueError):
            one.register(self.page)
        with self.assertRaises(FilterValidationError):
            other.validate(self.user, {"qty": "1"})
        with self.assertRaises(ValueError):
            PageSpec("duplicate", (self.page.fields[0], self.page.fields[0]), lambda user: True)

    def test_namespaced_adapter_querydict_and_unknown(self):
        adapter = ParameterAdapter(self.page)
        data = QueryDict("uf.qty=0&uf.types=a&uf.types=b&draw=4&search%5Bvalue%5D=abc")
        self.assertEqual(adapter.validate(self.user, data), {"qty": 0, "types": ("a", "b")})
        with self.assertRaises(FilterValidationError):
            adapter.validate(self.user, QueryDict("uf.qty=1&uf.qty=2"))
        with self.assertRaises(FilterValidationError):
            adapter.validate(self.user, QueryDict("uf.not_registered=1"))

    def test_legacy_mapping_ignores_native_and_cannot_override(self):
        adapter = ParameterAdapter(self.page, {"mode": "q", "qty": "quantity"})
        self.assertEqual(adapter.validate(self.user, QueryDict("q=active&quantity=0&draw=9")),
                         {"mode": "active", "qty": 0})
        with self.assertRaises(ValueError):
            ParameterAdapter(self.page, {"mode": "draw"})
        with self.assertRaises(ValueError):
            ParameterAdapter(self.page, {"mode": "constructor"})
        with self.assertRaises(ValueError):
            ParameterAdapter(self.page, {"qty": "q", "mode": "q"})

    def test_predicates_narrow_existing_scope_only(self):
        class Scope:
            def __init__(self, conditions):
                self.conditions = conditions

            def filter(self, condition):
                return Scope(self.conditions + [condition])

        scope = Scope([Q(creator_id=7)])
        result = self.page.apply_predicates(self.user, scope, {"qty": "0"})
        self.assertEqual(result.conditions, [Q(creator_id=7), Q(quantity=0)])
        self.assertEqual(scope.conditions, [Q(creator_id=7)])
        with self.assertRaises(ValueError):
            self.page.apply_predicates(self.user, scope, {"mode": "active"})

    def test_limits_and_configuration(self):
        with self.assertRaises(FilterValidationError):
            self.page.validate(self.user, {"unknown_" + str(i): "x" for i in range(65)})
        with self.assertRaises(ValueError):
            FieldSpec("bad__field", "unsupported", "Bad")
        with self.assertRaises(ValueError):
            PageSpec("bad_preset", (self.page.fields[1],), lambda user: True, preset="text")

    def test_jquery_multichoice_array_encoding(self):
        adapter = ParameterAdapter(self.page)
        self.assertEqual(adapter.validate(self.user, QueryDict("uf.types%5B%5D=a&uf.types%5B%5D=b")),
                         {"types": ("a", "b")})
        with self.assertRaises(FilterValidationError):
            adapter.validate(self.user, QueryDict("uf.types=a&uf.types%5B%5D=b"))
        with self.assertRaises(FilterValidationError):
            ParameterAdapter(self.page, {"qty": "qty"}).validate(self.user, QueryDict("qty%5B%5D=1"))
