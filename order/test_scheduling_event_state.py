"""Regression tests for the private snapshot used by scheduling signals."""
from unittest.mock import patch

from django.test import SimpleTestCase

from order.models import Order
from order import scheduling_events as events


class SchedulingEventSnapshotTests(SimpleTestCase):
    def test_snapshot_is_not_a_model_audit_field_and_is_consumed(self):
        order = Order(pk=123)
        old = {'quantity': 5}
        persisted = {'quantity': 7}
        with (
            patch.object(events, 'enabled', return_value=True),
            patch.object(Order._base_manager, 'filter') as query,
            patch.object(events, '_defer') as defer,
        ):
            query.return_value.values.return_value.first.side_effect = [old, persisted]
            events._before(Order, order, 'default', update_fields=['quantity'])
            self.assertNotIn('_scheduling_old', order.__dict__)
            self.assertEqual(order._state._scheduling_old, old)
            events._after(Order, order, 'default', update_fields=['quantity'])
            self.assertFalse(hasattr(order._state, '_scheduling_old'))
            defer.assert_called_once_with(Order, 123, old, persisted)

    def test_repeated_unchanged_save_does_not_enqueue_or_leak_snapshot(self):
        order = Order(pk=123)
        persisted = {'quantity': 7}
        with (
            patch.object(events, 'enabled', return_value=True),
            patch.object(Order._base_manager, 'filter') as query,
            patch.object(events, '_defer') as defer,
        ):
            query.return_value.values.return_value.first.return_value = persisted
            for _ in range(2):
                events._before(Order, order, 'default')
                events._after(Order, order, 'default')
                self.assertFalse(hasattr(order._state, '_scheduling_old'))
                self.assertNotIn('_scheduling_old', order.__dict__)
            defer.assert_not_called()

    def test_disabled_save_clears_stale_snapshot_after_failed_save(self):
        order = Order(pk=123)
        order._state._scheduling_old = {'quantity': 5}
        with (
            patch.object(events, 'enabled', return_value=False),
            patch.object(Order._base_manager, 'filter') as query,
            patch.object(events, '_defer') as defer,
        ):
            events._before(Order, order, 'default')
            events._after(Order, order, 'default')
            self.assertFalse(hasattr(order._state, '_scheduling_old'))
            query.assert_not_called()
            defer.assert_not_called()
