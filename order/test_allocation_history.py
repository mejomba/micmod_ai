"""PostgreSQL integration tests for transactional allocation evidence."""
from datetime import date
from importlib import import_module
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock

from django.db import connection, IntegrityError, transaction
from django.test import SimpleTestCase, TestCase, override_settings

from .allocation_history import allocation_events_for_order
from .models import GIO, GIOItem, Order, OrderAllocationEvent, Packing, PackingItem

migration = import_module('order.migrations.0147_order_allocation_events')


class AllocationMigrationSQLTests(SimpleTestCase):
    def test_complete_sql_statements_and_reversible_triggers(self):
        editor = SimpleNamespace(connection=SimpleNamespace(vendor='postgresql'), execute=Mock())
        migration.install(None, editor)
        sql = [call.args[0] for call in editor.execute.call_args_list]
        self.assertEqual(len(sql), 8)
        for statement, tag in zip(sql[:2], ('$capture$', '$guard$')):
            self.assertEqual(statement.count(tag), 2)
            self.assertTrue(statement.strip().endswith(tag + ';'))
            self.assertEqual(statement.count('CREATE FUNCTION'), 1)
        self.assertTrue(all(statement.startswith('CREATE TRIGGER ') for statement in sql[2:]))
        editor.execute.reset_mock()
        migration.uninstall(None, editor)
        sql = [call.args[0] for call in editor.execute.call_args_list]
        self.assertEqual(len(sql), 8)
        self.assertTrue(all(statement.startswith('DROP TRIGGER ') for statement in sql[:6]))

    def test_non_postgres_does_not_install_sql(self):
        editor = SimpleNamespace(connection=SimpleNamespace(vendor='sqlite'), execute=Mock())
        migration.install(None, editor)
        migration.uninstall(None, editor)
        editor.execute.assert_not_called()


@skipUnless(connection.vendor == 'postgresql', 'Requires PostgreSQL triggers')
@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class AllocationEvidenceTests(TestCase):
    def setUp(self):
        self.order = Order.objects.create(quantity=1000)
        self.gio = GIO.objects.create(gio_date=date.today())
        self.packing = Packing.objects.create(shipment_type='air')

    def events(self, kind, subject_id):
        return OrderAllocationEvent.objects.filter(kind=kind, subject_id=subject_id)

    def test_bulk_create_and_quantity_update_capture_persisted_values(self):
        row = GIOItem.objects.bulk_create([
            GIOItem(order=self.order, gio=self.gio, quantity=400),
        ])[0]
        GIOItem.objects.filter(pk=row.pk).update(quantity=600)
        created, updated = self.events('gio_item', row.pk)
        self.assertEqual(created.operation, 'INSERT')
        self.assertIsNone(created.before)
        self.assertEqual(created.after['quantity'], 400)
        self.assertEqual(updated.operation, 'UPDATE')
        self.assertEqual(updated.before['quantity'], 400)
        self.assertEqual(updated.after['quantity'], 600)
        self.assertEqual(updated.old_order_id, self.order.pk)
        self.assertEqual(updated.new_order_id, self.order.pk)
        self.assertTrue(updated.transaction_id)
        self.assertGreaterEqual(updated.recorded_at, created.recorded_at)

    def test_irrelevant_and_noop_changes_do_not_generate_events(self):
        row = PackingItem.objects.create(order=self.order, packing=self.packing, quantity=100)
        PackingItem.objects.filter(pk=row.pk).update(description='unrelated')
        PackingItem.objects.filter(pk=row.pk).update(quantity=100)
        self.assertEqual(self.events('packing_item', row.pk).count(), 1)

    def test_order_quantity_changes_are_audited_independently(self):
        Order.objects.filter(pk=self.order.pk).update(quantity_trade=800, quantity_mac=700)
        event = self.events('order', self.order.pk).last()
        self.assertEqual(event.operation, 'UPDATE')
        self.assertEqual(event.before['quantity'], 1000)
        self.assertEqual(event.after['quantity_trade'], 800)
        self.assertEqual(event.after['quantity_mac'], 700)

    def test_parent_soft_delete_and_restore_are_in_order_history(self):
        row = GIOItem.objects.create(order=self.order, gio=self.gio, quantity=600)
        GIO.objects.filter(pk=self.gio.pk).update(is_deleted=True)
        GIO._base_manager.filter(pk=self.gio.pk).update(is_deleted=False)
        changes = list(allocation_events_for_order(self.order.pk).filter(kind='gio'))
        self.assertEqual([event.after['is_deleted'] for event in changes], [False, True, False])
        self.assertEqual(self.events('gio_item', row.pk).count(), 1)

    def test_reassignment_and_soft_delete_preserve_both_orders(self):
        other = Order.objects.create(quantity=100)
        row = PackingItem.objects.create(order=self.order, packing=self.packing, quantity=100)
        PackingItem.objects.filter(pk=row.pk).update(order=other)
        PackingItem.objects.filter(pk=row.pk).update(is_deleted=True)
        moved = self.events('packing_item', row.pk).filter(operation='UPDATE').first()
        self.assertEqual(moved.old_order_id, self.order.pk)
        self.assertEqual(moved.new_order_id, other.pk)
        self.assertTrue(allocation_events_for_order(self.order.pk).filter(pk=moved.pk).exists())
        self.assertTrue(allocation_events_for_order(other.pk).filter(pk=moved.pk).exists())
        self.assertTrue(self.events('packing_item', row.pk).last().after['is_deleted'])

    def test_hard_delete_keeps_row_evidence(self):
        row = GIOItem.objects.create(order=self.order, gio=self.gio, quantity=100)
        pk = row.pk
        # Raw DELETE bypasses soft deletion and ORM signals.
        with connection.cursor() as cursor:
            cursor.execute('DELETE FROM order_gioitem WHERE id = %s', [pk])
        event = self.events('gio_item', pk).last()
        self.assertEqual(event.operation, 'DELETE')
        self.assertEqual(event.before['quantity'], 100)
        self.assertIsNone(event.after)
        self.assertTrue(allocation_events_for_order(self.order.pk).filter(pk=event.pk).exists())

    def test_rollback_removes_operational_change_and_event(self):
        row = GIOItem.objects.create(order=self.order, gio=self.gio, quantity=100)
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                GIOItem.objects.filter(pk=row.pk).update(quantity=200)
                self.assertEqual(self.events('gio_item', row.pk).count(), 2)
                raise RuntimeError('rollback')
        row.refresh_from_db()
        self.assertEqual(row.quantity, 100)
        self.assertEqual(self.events('gio_item', row.pk).count(), 1)

    def test_update_and_delete_of_evidence_are_blocked(self):
        qs = self.events('order', self.order.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            qs.update(transaction_id='modified')
        with self.assertRaises(IntegrityError), transaction.atomic():
            qs.delete()
        self.assertEqual(qs.count(), 1)
