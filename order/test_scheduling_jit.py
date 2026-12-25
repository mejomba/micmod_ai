"""Real PostgreSQL transaction isolation of the scoped dashboard JIT policy."""
from unittest.mock import patch

from django.db import DatabaseError, connection, transaction
from django.test import SimpleTestCase, TransactionTestCase, override_settings

from .scheduling_jit import dashboard_jit_scope


def read_jit():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('jit', true)")
        return cursor.fetchone()[0]


def set_jit(value, local=True):
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('jit', %s, %s)", [value, local])


class JITPolicyFallbackTests(SimpleTestCase):
    @override_settings(SCHEDULING_DASHBOARD_DISABLE_JIT=False)
    def test_disabled_does_not_open_connection(self):
        with patch('order.scheduling_jit.connections') as connections:
            with dashboard_jit_scope() as state:
                self.assertEqual(state, dict(policy_enabled=False, before=None, effective=None))
            connections.__getitem__.assert_not_called()

    @override_settings(SCHEDULING_DASHBOARD_DISABLE_JIT=True)
    def test_non_postgresql_does_not_open_transaction(self):
        with patch('order.scheduling_jit.connections') as connections, patch('order.scheduling_jit.transaction.atomic') as atomic:
            connections.__getitem__.return_value.vendor = 'sqlite'
            with dashboard_jit_scope() as state:
                self.assertIsNone(state['effective'])
            atomic.assert_not_called()
            connections.__getitem__.return_value.cursor.assert_not_called()


@override_settings(SCHEDULING_DASHBOARD_DISABLE_JIT=True)
class PostgreSQLJITScopeTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != 'postgresql' or read_jit() is None:
            self.skipTest('PostgreSQL with the jit setting is required.')

    def test_autocommit_restores_session_on_and_off(self):
        self.assertTrue(connection.get_autocommit())
        previous = read_jit()
        try:
            for initial in ('on', 'off'):
                set_jit(initial, local=False)
                with dashboard_jit_scope() as state:
                    self.assertTrue(connection.in_atomic_block)
                    self.assertEqual(state['before'], initial)
                    self.assertEqual(state['effective'], 'off')
                    self.assertEqual(read_jit(), 'off')
                self.assertTrue(connection.get_autocommit())
                self.assertEqual(read_jit(), initial)
        finally:
            set_jit(previous, local=False)

    def test_nested_scopes_restore_outer_local_value(self):
        session = read_jit()
        with transaction.atomic():
            set_jit('on')
            with dashboard_jit_scope():
                self.assertEqual(read_jit(), 'off')
                with dashboard_jit_scope() as nested:
                    self.assertEqual(nested['before'], 'off')
                    self.assertEqual(read_jit(), 'off')
                self.assertEqual(read_jit(), 'off')
            self.assertEqual(read_jit(), 'on')
        self.assertEqual(read_jit(), session)

    def test_python_exception_rolls_back_savepoint(self):
        with transaction.atomic():
            set_jit('on')
            with self.assertRaises(RuntimeError):
                with dashboard_jit_scope():
                    self.assertEqual(read_jit(), 'off')
                    raise RuntimeError('fixture')
            self.assertEqual(read_jit(), 'on')

    def test_database_error_does_not_mask_original_or_leak_setting(self):
        with transaction.atomic():
            set_jit('on')
            with self.assertRaises(DatabaseError) as raised:
                with dashboard_jit_scope():
                    self.assertEqual(read_jit(), 'off')
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT 1 / 0')
            self.assertEqual(getattr(raised.exception.__cause__, 'pgcode', None), '22012')
            self.assertEqual(read_jit(), 'on')
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
                self.assertEqual(cursor.fetchone()[0], 1)

    def test_rollback_marked_scope_restores_without_cleanup_sql(self):
        with transaction.atomic():
            set_jit('on')
            with dashboard_jit_scope():
                self.assertEqual(read_jit(), 'off')
                transaction.set_rollback(True)
            self.assertEqual(read_jit(), 'on')

    def test_read_only_transaction_remains_read_only(self):
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SET TRANSACTION READ ONLY')
            set_jit('on')
            with dashboard_jit_scope():
                self.assertEqual(read_jit(), 'off')
                with connection.cursor() as cursor:
                    cursor.execute('SHOW transaction_read_only')
                    self.assertEqual(cursor.fetchone()[0], 'on')
            self.assertEqual(read_jit(), 'on')
            with connection.cursor() as cursor:
                cursor.execute('SHOW transaction_read_only')
                self.assertEqual(cursor.fetchone()[0], 'on')
