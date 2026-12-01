"""Verify the financial migrations preserve legacy data and tighten NULL checks."""
from datetime import date
from decimal import Decimal

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class ContractFinancialMigrationTests(TransactionTestCase):
    def test_existing_contract_survives_and_inactive_values_are_cleaned(self):
        before = ('extra_data', '0131_customer_legal_profiles')
        first = ('extra_data', '0132_customer_contract_financial_conditions')
        final = ('extra_data', '0133_customer_contract_strict_conditions')
        original_targets = MigrationExecutor(connection).loader.graph.leaf_nodes()

        def move(target):
            executor = MigrationExecutor(connection)
            executor.migrate([target])
            return executor.loader.project_state([target]).apps

        try:
            old_apps = move(before)
            Customer = old_apps.get_model('extra_data', 'Customer')
            Contract = old_apps.get_model('extra_data', 'CustomerContract')
            customer = Customer.objects.create(title='Legacy contract migration test')
            obj = Contract.objects.create(
                customer_id=customer.pk, contract_type='C', description='Legacy content',
                contract_date=date(2025, 1, 1), contract_due_date=date(2026, 1, 1),
            )

            first_apps = move(first)
            Contract = first_apps.get_model('extra_data', 'CustomerContract')
            updated = Contract.objects.get(pk=obj.pk)
            self.assertEqual(updated.financial_contract_type, 'unknown')
            for name in ('has_currency_adjustment', 'currency_change_percent',
                         'has_delay_adjustment', 'delay_change_percent', 'delay_days'):
                self.assertIsNone(getattr(updated, name))
            self.assertEqual(updated.customer_id, customer.pk)
            self.assertEqual(updated.contract_type, 'C')
            self.assertEqual(updated.description, 'Legacy content')
            self.assertEqual(updated.contract_date, date(2025, 1, 1))
            self.assertEqual(updated.contract_due_date, date(2026, 1, 1))

            # The first constraints allowed these NULL-flag rows through SQL UNKNOWN.
            Contract.objects.filter(pk=obj.pk).update(
                currency_change_percent=Decimal('5'), delay_change_percent=Decimal('2'), delay_days=30)
            active = Contract.objects.create(
                customer_id=customer.pk, contract_type='A', description='Active clauses',
                financial_contract_type='rial', has_currency_adjustment=True,
                currency_change_percent=Decimal('8.50'), has_delay_adjustment=True,
                delay_change_percent=Decimal('2.25'), delay_days=15,
            )

            final_apps = move(final)
            Contract = final_apps.get_model('extra_data', 'CustomerContract')
            updated = Contract.objects.get(pk=obj.pk)
            self.assertIsNone(updated.currency_change_percent)
            self.assertIsNone(updated.delay_change_percent)
            self.assertIsNone(updated.delay_days)
            self.assertEqual(updated.description, 'Legacy content')
            active = Contract.objects.get(pk=active.pk)
            self.assertEqual(active.currency_change_percent, Decimal('8.50'))
            self.assertEqual(active.delay_change_percent, Decimal('2.25'))
            self.assertEqual(active.delay_days, 15)
        finally:
            # Always restore the current schema in the isolated Django test database.
            MigrationExecutor(connection).migrate(original_targets)
