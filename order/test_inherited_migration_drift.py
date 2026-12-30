"""Exercise only the three metadata corrections on PostgreSQL test data."""

from datetime import date

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings

from micmod_base.base import Currency
from micmod_base.models import Month, Quotation, SaleType
from transportation.models import Packing, TransportationCalender

from .models import Order


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class InheritedMigrationDriftTests(TransactionTestCase):
    parents = [
        ('micmod_base', '0110_quotation_sale_type_multi_condition'),
        ('order', '0150_packing_comment'),
        ('transportation', '0016_train_method'),
    ]
    corrections = [
        ('micmod_base', '0111_alter_quotation_can_observe'),
        ('order', '0151_alter_order_pay_operator'),
        ('transportation', '0017_alter_packing_transportation_method_and_more'),
    ]

    def column_definitions(self):
        with connection.cursor() as cursor:
            return {
                model: connection.introspection.get_table_description(cursor, model._meta.db_table)
                for model in (Quotation, Order, Packing, TransportationCalender)
            }

    def test_metadata_only_round_trip_preserves_existing_values(self):
        self.assertEqual(connection.vendor, 'postgresql')
        executor = MigrationExecutor(connection)
        # Isolate the original metadata round trip from the new additive successor.
        successor = ('order', '0152_market_purchase_coordination')
        self.assertEqual([(m.app_label, m.name, reverse)
                          for m, reverse in executor.migration_plan(self.corrections)],
                         [(*successor, True)])
        leaves = executor.loader.graph.leaf_nodes()
        self.addCleanup(self.restore_market_tables, leaves)
        executor.migrate(self.corrections)
        self.assertNotIn('order_marketpurchaseattempt', connection.introspection.table_names())
        self.assertNotIn('order_marketpurchaseattemptline', connection.introspection.table_names())
        executor = MigrationExecutor(connection)
        self.assertEqual(executor.migration_plan(self.corrections), [])
        leaves = executor.loader.graph.leaf_nodes()
        self.assertEqual(
            {((migration.app_label, migration.name), backward)
             for migration, backward in executor.migration_plan(self.parents)},
            {(key, True) for key in self.corrections},
        )
        today = date.today()
        currency = Currency.objects.create(title='Rial', title_en='Rial')
        month = Month.objects.create(title='Cash', month=0)
        sale = SaleType.objects.create(number=1, title='Cash', month=month, currency=currency)
        schema = self.column_definitions()
        try:
            executor.migrate(self.parents)
            historical = executor.loader.project_state(self.parents).apps
            old_quote = historical.get_model('micmod_base', 'Quotation')
            self.assertIs(old_quote._meta.get_field('can_observe').default, True)
            self.assertEqual(
                historical.get_model('order', 'Order')._meta.get_field('pay_operator').verbose_name,
                'مسئول خرید',
            )
            for model, name in ((Packing, 'transportation_method'), (TransportationCalender, 'shipment_type')):
                old_model = historical.get_model('transportation', model.__name__)
                self.assertEqual(dict(old_model._meta.get_field(name).choices)['train'], 'train')

            quotes = old_quote.custom_objects.bulk_create([
                old_quote(request_date=today, sale_type_id=sale.pk, currency_ref_id=currency.pk),
                old_quote(request_date=today, sale_type_id=sale.pk, currency_ref_id=currency.pk, can_observe=False),
            ])
            operators = (None, '', 'mac', 'luise', 'iranpaid')
            orders = Order.objects.bulk_create([Order(pay_operator=code) for code in operators])
            methods = ('express', 'air', 'sea', 'train')
            packings = Packing.objects.bulk_create([
                Packing(
                    pl_number='QA-' + code, transportation_method=code,
                    orders_accept_until=today, payments_until=today, deliver_to_mac_until=today,
                    deliver_to_transportation_company_at=today, transportation_at=today,
                    deliver_to_customs_at=today, clearance_until=today,
                ) for code in methods
            ])
            calendars = TransportationCalender.objects.bulk_create([
                TransportationCalender(capacity_kg=10, shipment_type=code) for code in methods
            ])
            self.assertEqual(self.column_definitions(), schema)
        finally:
            MigrationExecutor(connection).migrate(leaves)

        self.assertEqual(self.column_definitions(), schema)
        for model, rows, name, values in (
            (Quotation, quotes, 'can_observe', (True, False)),
            (Order, orders, 'pay_operator', operators),
            (Packing, packings, 'transportation_method', methods),
            (TransportationCalender, calendars, 'shipment_type', methods),
        ):
            actual = dict(model.objects.filter(pk__in=[row.pk for row in rows]).values_list('pk', name))
            self.assertEqual(actual, {row.pk: value for row, value in zip(rows, values)})

        state = MigrationExecutor(connection).loader.project_state().apps
        for model, name in ((Quotation, 'can_observe'), (Order, 'pay_operator'),
                            (Packing, 'transportation_method'), (TransportationCalender, 'shipment_type')):
            migrated = state.get_model(model._meta.app_label, model.__name__)._meta.get_field(name)
            self.assertEqual(migrated.deconstruct(), model._meta.get_field(name).deconstruct())
        self.assertIs(Quotation().can_observe, False)
        self.assertEqual(Order._meta.get_field('pay_operator').verbose_name, 'مسئول پرداخت')
        self.assertEqual(Packing().transportation_method, 'air')
        for model, name in ((Packing, 'transportation_method'), (TransportationCalender, 'shipment_type')):
            self.assertEqual(dict(model._meta.get_field(name).choices)['train'], 'حمل زمینی')

    def restore_market_tables(self, leaves):
        MigrationExecutor(connection).migrate(leaves)
        self.assertIn('order_marketpurchaseattempt', connection.introspection.table_names())
        self.assertIn('order_marketpurchaseattemptline', connection.introspection.table_names())
