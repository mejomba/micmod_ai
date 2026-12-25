"""Order-list brand and packaging regression tests (real ORM and export)."""
import json
from io import BytesIO
from types import SimpleNamespace

from django.test import RequestFactory, SimpleTestCase, TestCase
from openpyxl import load_workbook

from extra_data.models import Brand, Item, PurchaseGroup
from order.models import Order
from order.order_list_brand_packaging import (
    annotate_brand_packaging, add_brand_packaging_columns, apply_brand_packaging_cells,
)
from order.views import OrderDataTableListView, trade_order_excel


def user(role='trade', admin=False):
    return SimpleNamespace(base_group=role, is_superuser=admin, is_authenticated=True)


def view_for(role='trade', admin=False, data=None):
    request = RequestFactory().post('/order/list/datatable/', data or {'q': 'all'})
    request.user = user(role, admin)
    view = OrderDataTableListView()
    view.setup(request)
    view.initialize(request)
    return view, request


class BrandColumnTests(SimpleTestCase):
    def test_farsi_titles(self):
        request = RequestFactory().post('/order/list/datatable/')
        request.user = user()
        request.COOKIES['portal_scheduling_language'] = 'fa'
        view = OrderDataTableListView()
        view.setup(request)
        columns = {c['name']: c for c in view.get_column_defs(request)}
        self.assertEqual(columns['order_brand_title']['title'], 'برند')
        self.assertEqual(columns['count_in_box']['title'], 'تعداد در جعبه')
        self.assertEqual(columns['count_in_main_box']['title'], 'تعداد در کارتن اصلی')

    def test_render_cells_no_fallback_and_no_hidden_keys(self):
        obj = SimpleNamespace(order_brand_title=None, item_brand='<Alpha>', trade_item_brand='Beta',
                              count_in_box=0, count_in_main_box=None)
        row = dict(order_brand_title=None, item_brand=None, count_in_box=None, count_in_main_box=None)
        apply_brand_packaging_cells(row, obj)
        self.assertEqual(row, dict(order_brand_title='', item_brand='&lt;Alpha&gt;',
                                   count_in_box=0, count_in_main_box=''))

    def test_repeated_column_configuration_preserves_unique_keys(self):
        base = [{'name': 'item', 'visible': True}, {'name': 'item__part_number', 'visible': True},
                {'name': 'item_trade', 'visible': True}, {'name': 'item_trade__part_number', 'visible': True}]
        first = add_brand_packaging_columns(base, user('sales', True), True)
        second = add_brand_packaging_columns(first, user('sales', True), True)
        self.assertEqual([c['name'] for c in first], [c['name'] for c in second])

    def test_role_columns_and_lookup_paths(self):
        for role in ('trade', 'mac', 'sales', 'bazar', None):
            for admin in (False, True):
                with self.subTest(role=role, admin=admin):
                    view, _ = view_for(role, admin)
                    columns = {c['name']: c for c in view.column_specs}
                    self.assertIn('count_in_box', columns)
                    self.assertIn('count_in_main_box', columns)
                    self.assertEqual('order_brand_title' in columns, role == 'trade' or admin)
                    self.assertEqual(columns['item_brand']['lookup_field'], '__icontains')
                    self.assertEqual(view.column_obj('item_brand').get_field_search_path(), 'item__brand__title')
                    if role != 'bazar' or admin:
                        self.assertTrue(columns['trade_item_brand']['searchable'])
                        self.assertEqual(view.column_obj('trade_item_brand').get_field_search_path(), 'item_trade__brand__title')
                    else:
                        self.assertNotIn('trade_item_brand', columns)
        view, _ = view_for()
        names = [c['name'] for c in view.column_specs]
        index = names.index('item__batch_count')
        self.assertEqual(names[index:index+3], ['item__batch_count', 'count_in_box', 'count_in_main_box'])


class BrandQueryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        sale, trade, independent = [Brand.objects.create(title=name) for name in
                                    ('AlphaSale', 'BetaTrade', 'IndependentBrand')]
        group = PurchaseGroup.objects.create(title='Brand packaging test')
        a, b, empty = Item.objects.bulk_create([
            Item(part_number='brand-test-sale', purchase_group=group, brand=sale, count_in_box=0, count_in_main_box=24),
            Item(part_number='brand-test-trade', purchase_group=group, brand=trade, count_in_box=90, count_in_main_box=100),
            Item(part_number='brand-test-empty', purchase_group=group),
        ])
        cls.orders = Order.objects.bulk_create([
            Order(order_number='BR-A', item=a, item_trade=b, brand=independent),
            Order(order_number='BR-B', item=a, item_trade=empty),
            Order(order_number='BR-C', item=empty, item_trade=b),
            Order(order_number='BR-D'),
            Order(order_number='BR-E', item=a, item_trade=b, is_deleted=True),
        ])

    def test_scalar_values_and_query_count(self):
        qs = annotate_brand_packaging(Order.objects.filter(pk__in=[o.pk for o in self.orders]), user()).only('id').order_by('pk')
        with self.assertNumQueries(1):
            values = [(o.order_brand_title, o.item_brand, o.trade_item_brand,
                       o.count_in_box, o.count_in_main_box) for o in qs]
        self.assertEqual(values[:4], [
            ('IndependentBrand', 'AlphaSale', 'BetaTrade', 0, 24),
            (None, 'AlphaSale', None, 0, 24),
            (None, None, 'BetaTrade', None, None),
            (None, None, None, None, None),
        ])

    def test_independent_and_global_search_on_scoped_queryset(self):
        view, request = view_for()
        qs = view.get_initial_queryset(request).filter(pk__in=[o.pk for o in self.orders])
        def numbers(queryset):
            return set(queryset.values_list('order_number', flat=True))
        self.assertEqual(numbers(view.filter_queryset_by_column('item_brand', 'aLPha', qs)), {'BR-A', 'BR-B'})
        self.assertEqual(numbers(view.filter_queryset_by_column('trade_item_brand', 'BETATRADE', qs)), {'BR-A', 'BR-C'})
        both = view.filter_queryset_by_column('item_brand', 'alpha', qs)
        both = view.filter_queryset_by_column('trade_item_brand', 'beta', both)
        self.assertEqual(numbers(both), {'BR-A'})
        self.assertEqual(numbers(view.filter_queryset_all_columns('BetaTrade', qs)), {'BR-A', 'BR-C'})
        self.assertEqual(numbers(view.filter_queryset_all_columns('ALPHASALE', qs)), {'BR-A', 'BR-B'})
        self.assertEqual(numbers(view.filter_queryset_by_column('item_brand', 'alpha', qs.filter(order_number='BR-A'))), {'BR-A'})
        self.assertEqual(numbers(view.filter_queryset_all_columns('IndependentBrand', qs)), set())
        self.assertEqual(numbers(view.filter_queryset_by_column('work_day', '-', qs)), {'BR-A', 'BR-B', 'BR-C', 'BR-D'})
        self.assertEqual(both.count(), 1)
        self.assertEqual(list(both.values_list('order_number', flat=True)[:1]), ['BR-A'])

    def test_datatable_pagination_counts_and_rendered_values(self):
        payload = {
            'q': 'all', 'draw': '1', 'start': '0', 'length': '1',
            'columns[0][name]': 'item_brand', 'columns[0][searchable]': 'true',
            'columns[0][orderable]': 'false', 'columns[0][search][value]': 'ALPHA',
            'columns[1][name]': 'order_number', 'columns[1][searchable]': 'true',
            'columns[1][orderable]': 'true', 'columns[1][search][value]': '',
            'order[0][column]': '1', 'order[0][dir]': 'asc',
        }
        def page(start):
            request = RequestFactory().post('/order/list/datatable/', dict(payload, start=str(start)))
            request.user = user()
            response = OrderDataTableListView.as_view()(request)
            self.assertEqual(response.status_code, 200)
            return json.loads(response.content)
        first, second = page(0), page(1)
        for response in (first, second):
            self.assertEqual(response['recordsFiltered'], 2)
            self.assertEqual(len(response['data']), 1)
            self.assertEqual(response['data'][0]['item_brand'], 'AlphaSale')
            self.assertEqual(response['data'][0]['count_in_box'], 0)
        self.assertEqual(first['data'][0]['order_brand_title'], 'IndependentBrand')
        self.assertEqual(second['data'][0]['order_brand_title'], '')
        self.assertEqual(second['data'][0]['trade_item_brand'], '')

    def test_full_export_projects_brands_and_zero_counts_without_forecast_columns(self):
        from order.datatable_export import order_datatable_export
        from order.test_datatable_export import request_for

        request = request_for('copy', 'trade')
        request.POST = request.POST.copy()
        keys = ['order_number', 'order_brand_title', 'item_brand', 'trade_item_brand',
                'count_in_box', 'count_in_main_box']
        request.POST['export_columns'] = json.dumps(keys)
        for key in request.POST:
            if key.endswith('[search][value]') and request.POST[key] == 'FULL-EXPORT-MATCH':
                request.POST[key] = 'BR-'
        response = order_datatable_export(request)
        self.assertEqual(response.status_code, 200)
        view, _ = view_for()
        columns = [c['name'] for c in view.column_specs if c['name'] in keys]
        rows = [dict(zip(columns, row)) for row in json.loads(response.content)['rows']]
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0], dict(order_number='BR-A', order_brand_title='IndependentBrand',
                                       item_brand='AlphaSale', trade_item_brand='BetaTrade',
                                       count_in_box=0, count_in_main_box=24))
        self.assertEqual(rows[-1]['order_brand_title'], '')
        self.assertEqual(rows[-1]['count_in_box'], '')

    def test_excel_selected_values_and_filter_ignore_pagination(self):
        request = RequestFactory().post('/order/list/trade-excel/', {
            'export_fields[]': ['order_number', 'order_brand_title', 'item_brand',
                                'trade_item_brand', 'count_in_box', 'count_in_main_box'],
            'q': 'all', 'draw': '1', 'start': '0', 'length': '1',
            'columns[0][name]': 'item_brand', 'columns[0][searchable]': 'true',
            'columns[0][orderable]': 'false', 'columns[0][search][value]': 'aLPha',
            'columns[1][name]': 'order_number', 'columns[1][searchable]': 'true',
            'columns[1][orderable]': 'true', 'columns[1][search][value]': '',
            'order[0][column]': '1', 'order[0][dir]': 'asc',
        })
        request.user = user()
        request._dont_enforce_csrf_checks = True
        response = trade_order_excel(request)
        self.assertEqual(response.status_code, 200)
        rows = list(load_workbook(BytesIO(response.content))['Orders'].values)
        self.assertEqual(rows[1], ('BR-A', 'IndependentBrand', 'AlphaSale', 'BetaTrade', 0, 24))
        self.assertEqual(rows[2], ('BR-B', None, 'AlphaSale', None, 0, 24))
        self.assertEqual(len(rows), 3)
