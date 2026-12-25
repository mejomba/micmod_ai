"""Regression tests for the private snapshot used by scheduling signals."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from core.models_contenttype import AbsBaseModel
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


class SchedulingAuditActorTests(SimpleTestCase):
    def test_non_http_save_preserves_explicit_actor(self):
        creator, editor = object(), object()
        instance = SimpleNamespace(
            extra_data=SimpleNamespace(), creator_user=creator, editor_user=editor,
        )
        with patch('builtins.print') as printed:
            AbsBaseModel.save_user(instance)
        self.assertIs(instance.creator_user, creator)
        self.assertIs(instance.editor_user, editor)
        printed.assert_not_called()

    def test_http_save_preserves_creator_and_updates_editor(self):
        creator, editor = object(), object()
        instance = SimpleNamespace(
            extra_data=SimpleNamespace(request=SimpleNamespace(user=editor)),
            creator_user=creator, editor_user=None,
        )
        AbsBaseModel.save_user(instance)
        self.assertIs(instance.creator_user, creator)
        self.assertIs(instance.editor_user, editor)

    def test_http_creation_sets_both_audit_actors(self):
        actor = object()
        instance = SimpleNamespace(
            extra_data=SimpleNamespace(), creator_user=None, editor_user=None,
        )
        AbsBaseModel.save_user(instance, request=SimpleNamespace(user=actor))
        self.assertIs(instance.creator_user, actor)
        self.assertIs(instance.editor_user, actor)
