"""Regression tests for the isolated full-order export."""
import csv
import io
import json
from types import SimpleNamespace
from unittest.mock import patch, PropertyMock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.contrib.contenttypes.models import ContentType
from openpyxl import load_workbook

from order.models import Order
from order.views import OrderDataTableListView
from order.datatable_export import (
    ExportParameterError, export_columns, order_datatable_export, plain_cell, spreadsheet_cell,
    selected_export_columns, validated_parameters,
)


def user(role='sales', admin=False):
    return SimpleNamespace(is_authenticated=True, is_active=True, base_group=role, is_superuser=admin)


def request_for(kind, role='sales', admin=False, start=1):
    factory = RequestFactory()
    request = factory.post('/order/list/export/')
    request.user = user(role, admin)
    view = OrderDataTableListView()
    view.setup(request)
    view.initialize(request)
    payload = {'export_format': kind, 'q': 'all', 'draw': '4', 'start': str(start),
               'length': '1', 'search[value]': ''}
    for i, col in enumerate(view.column_specs):
        prefix = 'columns[%d]' % i
        payload[prefix + '[name]'] = col['name']
        payload[prefix + '[data]'] = col['name']
        payload[prefix + '[searchable]'] = str(col['searchable']).lower()
        payload[prefix + '[orderable]'] = str(col['orderable']).lower()
        payload[prefix + '[search][value]'] = ''
        if col['name'] == 'order_number':
            payload[prefix + '[search][value]'] = 'FULL-EXPORT-MATCH'
            payload['order[0][column]'] = str(i)
            payload['order[0][dir]'] = 'asc'
    request = factory.post('/order/list/export/', payload)
    request.user = user(role, admin)
    request._dont_enforce_csrf_checks = True
    return request


class OrderExportUnitTests(SimpleTestCase):
    def test_text_and_formula_safety(self):
        self.assertEqual(plain_cell('<a href="/x">A</a><hr>B &amp; C'), 'A\nB & C')
        self.assertEqual(plain_cell('<script>secret</script>ok'), 'ok')
        self.assertEqual(spreadsheet_cell(' =2+2'), "' =2+2")
        self.assertEqual(spreadsheet_cell(-2), -2)

    def test_anonymous(self):
        req = RequestFactory().post('/order/list/export/')
        req.user = SimpleNamespace(is_authenticated=False)
        req._dont_enforce_csrf_checks = True
        self.assertEqual(order_datatable_export(req).status_code, 403)

    def test_initial_order_from_real_table_is_accepted(self):
        for role in ('sales', 'trade', 'mac'):
            with self.subTest(role=role):
                req = request_for('excel', role)
                view = OrderDataTableListView()
                view.setup(req)
                view.initialize(req)
                req.POST = req.POST.copy()
                # Use the same initialization ordering that DataTables receives.
                initial = view.fix_initial_order(view.get_initial_order(req))
                for i, (column, direction) in enumerate(initial):
                    req.POST['order[%d][column]' % i] = str(column)
                    req.POST['order[%d][dir]' % i] = direction
                params = validated_parameters(view, req.POST)
                expected = ['-' + view.column_specs[column]['name']
                            for column, direction in initial]
                self.assertEqual([o.get_order_mode() for o in params['orders']], expected)

    def test_invalid_sort_still_rejected_with_specific_message(self):
        req = request_for('excel')
        view = OrderDataTableListView()
        view.setup(req)
        view.initialize(req)
        req.POST = req.POST.copy()
        req.POST['order[0][dir]'] = 'invalid'
        with self.assertRaises(ExportParameterError):
            validated_parameters(view, req.POST)
        response = order_datatable_export(req)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(json.loads(response.content)['error'], 'مرتب‌سازی نامعتبر است.')

    def test_selection_rejects_hidden_unknown_duplicate_and_empty_columns(self):
        for selected in ([], [''], ['payment'], ['future_payments'],
                         ['created_date'], ['password'], ['order_number', 'order_number'],
                         [1], {'order_number': True}, 'order_number'):
            with self.subTest(selected=selected):
                req = request_for('excel')
                req.POST = req.POST.copy()
                req.POST['export_columns'] = json.dumps(selected)
                with patch.object(OrderDataTableListView, 'get_initial_queryset') as queryset:
                    response = order_datatable_export(req)
                self.assertEqual(response.status_code, 400)
                queryset.assert_not_called()

    def test_selection_rejects_malformed_or_repeated_payload(self):
        for payload in (['not-json'], ['["order_number"]', '["description_sale"]']):
            with self.subTest(payload=payload):
                req = request_for('copy')
                req.POST = req.POST.copy()
                req.POST.setlist('export_columns', payload)
                self.assertEqual(order_datatable_export(req).status_code, 400)

    def test_selection_allows_payment_only_for_authorized_users(self):
        for role, admin in [('trade', False), ('sales', True)]:
            req = request_for('excel', role, admin)
            view = OrderDataTableListView()
            view.setup(req)
            view.initialize(req)
            req.POST = req.POST.copy()
            req.POST['export_columns'] = '["payment"]'
            self.assertEqual([col['name'] for col in
                              selected_export_columns(view, req.user, req.POST)], ['payment'])

    def test_roles_and_tampered_column(self):
        for role, admin in [('sales', False), ('trade', False), ('mac', False),
                            ('bazar', False), ('sales', True)]:
            req = request_for('copy', role, admin)
            view = OrderDataTableListView()
            view.setup(req)
            view.initialize(req)
            names = [c['name'] for c in export_columns(view, req.user)]
            self.assertNotIn('', names)
            self.assertEqual('future_payments' in names, role == 'trade' or admin)
            self.assertEqual('past_payments' in names, role == 'trade' or admin)
            self.assertEqual(validated_parameters(view, req.POST)['start'], 0)
            self.assertEqual(validated_parameters(view, req.POST)['length'], -1)
            req.POST = req.POST.copy()
            req.POST['columns[0][name]'] = 'password'
            self.assertEqual(order_datatable_export(req).status_code, 400)


class OrderExportFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Order.objects.bulk_create([
            Order(order_number='FULL-EXPORT-MATCH-B'),
            Order(order_number='FULL-EXPORT-MATCH-A'),
            Order(order_number='FULL-EXPORT-OTHER'),
            Order(order_number='FULL-EXPORT-MATCH-DELETED', is_deleted=True),
        ])

    def render(self, request, batch):
        # Exercise the real filtered queryset, with an isolated cell renderer.
        # Full row rendering also needs item/workflow fixtures from the live project.
        return [{'order_number': '<a>' + obj.order_number + '</a>',
                 'payment': 'PRIVATE', 'description_sale': '=1+1'} for obj in batch]

    def test_excel_accepts_legacy_descending_sort(self):
        for direction in ('des', 'dsc', 'desc'):
            with self.subTest(direction=direction):
                req = request_for('excel')
                req.POST = req.POST.copy()
                req.POST['order[0][dir]'] = direction
                with patch.object(OrderDataTableListView, 'prepare_results', autospec=True,
                                  side_effect=lambda view, request, batch: self.render(request, batch)):
                    response = order_datatable_export(req)
                self.assertEqual(response.status_code, 200)
                try:
                    content = b''.join(response.streaming_content)
                finally:
                    with patch('django.http.response.signals.request_finished.send'):
                        response.close()
                wb = load_workbook(io.BytesIO(content))
                try:
                    headers, *rows = list(wb.active.values)
                    self.assertEqual([row[headers.index('شماره سفارش')] for row in rows],
                                     ['FULL-EXPORT-MATCH-B', 'FULL-EXPORT-MATCH-A'])
                finally:
                    wb.close()

    def test_payment_scope_on_raw_rows_filters_and_both_exports(self):
        from datetime import date
        from inquiry.models import Supplier
        from micmod_base.base import Currency
        from order.models import OrderPayment, OrderPaymentItem

        order = Order.objects.get(order_number='FULL-EXPORT-MATCH-A')
        currency = Currency.objects.create(title='QA dollar', title_en='USD')
        supplier = Supplier.objects.bulk_create([Supplier(title='Payment test supplier')])[0]
        header = OrderPayment.objects.bulk_create([
            OrderPayment(currency=currency, vendor_party=supplier, total_amount=98765),
        ])[0]
        Order.objects.filter(pk=order.pk).update(apply_mac=True, price_trade=76543, quantity=1)
        OrderPaymentItem.objects.bulk_create([
            OrderPaymentItem(order=order, payment=header, total_amount=98765, pay_date=date(2027, 1, 1)),
        ])
        for role, admin in [('trade', False), ('sales', False), ('mac', False), ('sales', True)]:
            with self.subTest(role=role, admin=admin):
                actor = get_user_model().objects.create_user(username=f'payment-{role}-{admin}', is_superuser=admin)
                group = 'mac' if role == 'mac' else role + '_user'
                actor.groups.add(Group.objects.get_or_create(name=group)[0])
                self.client.force_login(actor)
                request = request_for('copy', role, admin, start=0)
                data = request.POST.dict()
                data.update(q='active', length='10')
                authorized = role == 'trade' or admin
                if authorized:
                    data['payment_filter'] = 'scheduled'
                with patch('order.views.timezone.localdate', return_value=date(2026, 12, 24)):
                    response = self.client.post(reverse('order:order.list.datatable'), data)
                    self.assertEqual(response.status_code, 200)
                    payload = response.json()
                    self.assertEqual(payload['recordsFiltered'], 1 if authorized or role == 'mac' else 2)
                    row = payload['data'][0]
                    self.assertIn(order.order_number, row['order_number'])
                    self.assertEqual('payment_summary' in payload, authorized)
                    self.assertEqual('payment' in row, authorized)
                    export = self.client.post(reverse('order:order.list.export'), data)
                    self.assertEqual(export.status_code, 200)
                    self.assertEqual(len(export.json()['rows']), payload['recordsFiltered'])
                    selected = self.client.post(reverse('order:order.list.trade_excel'), {
                        **data, 'export_fields[]': ['order_number', 'scheduled'],
                    })
                    if authorized:
                        self.assertIn(reverse('order:order.payment.update', args=[header.pk]), row['payment'])
                        self.assertEqual(payload['payment_summary']['totals']['scheduled'][0]['amount'], '98,765')
                        self.assertEqual(selected.status_code, 200)
                        self.assertIn('98,765', export.content.decode())
                    else:
                        self.assertEqual(selected.status_code, 403)
                        for raw in (response.content, export.content):
                            self.assertNotIn(b'98,765', raw)
                            self.assertNotIn(b'98765', raw)
                            if role == 'mac':
                                self.assertIn(b'76543', raw)
                            else:
                                self.assertNotIn(b'76,543', raw)
                                self.assertNotIn(b'76543', raw)
                            self.assertNotIn(b'/order/payment/', raw)
                        for forged in ({'q': 'payment_complete'}, {'q': 'payment_incomplete'},
                                       {'payment_filter': 'scheduled'}, {'payment_filter': 'date_range'},
                                       {'columns[0][name]': 'order_payment_items__total_amount'},
                                       {'columns[0][data]': 'payment', 'order[0][column]': '0'}):
                            for route in ('order:order.list.datatable', 'order:order.list.export'):
                                denied = self.client.post(reverse(route), {**data, **forged})
                                self.assertEqual(denied.status_code, 403)
                        view = OrderDataTableListView()
                        request.user = actor
                        view.setup(request)
                        detail = view.render_row_details(order.pk, request)
                        self.assertEqual('76543' in detail, role == 'mac')
                        self.assertNotIn('98765', detail)

    def test_mac_price_projection_in_table_details_excel_and_csv(self):
        from micmod_base.base import Currency
        from order.order_list_access import ORDER_PRICE_COLUMNS

        actor = get_user_model().objects.create_user(username='mac-prices')
        actor.groups.add(Group.objects.get_or_create(name='mac')[0])
        self.client.force_login(actor)
        currency = Currency.objects.create(title='QA dollar', title_en='USD')
        order = Order.objects.get(order_number='FULL-EXPORT-MATCH-A')
        Order.objects.filter(pk=order.pk).update(
            buy_operator='mac', price_trade=7.25, price_mac=8.5, price=9.75, currency=currency,
            quantity=100, quantity_trade=6, quantity_mac=4, static_price_inquiry_result=712345,
            has_customer_prepaid=True,
        )
        other = Order.objects.get(order_number='FULL-EXPORT-MATCH-B')
        Order.objects.filter(pk=other.pk).update(price_mac=998877, price_trade=887766)
        data = request_for('copy', 'mac', start=0).POST.dict()
        result = self.client.post(reverse('order:order.list.datatable'), data)
        self.assertEqual(result.status_code, 200)
        payload = result.json()
        self.assertEqual(payload['recordsFiltered'], 1)
        row = payload['data'][0]
        self.assertEqual([row[key] for key in ORDER_PRICE_COLUMNS], [8.5, 7.25, 9.75, 'USD', 39])
        self.assertFalse({'payment', 'past_payments', 'future_payments', 'total_paid', 'remaining_amount',
                          'price', 'price_inquiry_result', 'static_price_inquiry_result'} & row.keys())
        self.assertNotIn('payment_summary', payload)
        self.assertNotIn('💴', row['order_status_icon'])
        url = reverse('order:order.list.datatable')
        detail = self.client.get(url, {'action': 'details', 'pk': order.pk})
        self.assertContains(detail, 'USD')
        self.assertNotContains(detail, '712345')
        self.assertEqual(self.client.get(url, {'action': 'details', 'pk': other.pk}).status_code, 404)
        for kind in ('excel', 'csv'):
            with self.subTest(kind=kind):
                response = self.client.post(reverse('order:order.list.export'), {
                    **data, 'export_columns': json.dumps(ORDER_PRICE_COLUMNS), 'export_format': kind,
                })
                self.assertEqual(response.status_code, 200)
                try:
                    content = b''.join(response.streaming_content)
                finally:
                    with patch('django.http.response.signals.request_finished.send'):
                        response.close()
                self.assertTrue(response.closed)
                if kind == 'excel':
                    with io.BytesIO(content) as stream:
                        workbook = load_workbook(stream)
                        try:
                            values = list(workbook.active.values)
                        finally:
                            workbook.close()
                else:
                    values = list(csv.reader(io.StringIO(content.decode('utf-8-sig'))))
                self.assertEqual(len(values), 2)
                self.assertEqual([str(v) for v in values[1][:4]], ['8.5', '7.25', '9.75', 'USD'])
                self.assertEqual(float(values[1][4]), 39)
        for column in ('payment', 'remaining_amount', 'total_paid', 'price_inquiry_result', 'price'):
            denied = self.client.post(reverse('order:order.list.export'), {
                **data, 'export_columns': json.dumps([column]),
            })
            self.assertEqual(denied.status_code, 400)
            for route in ('order:order.list.datatable', 'order:order.list.export'):
                denied = self.client.post(reverse(route), {**data, 'columns[0][data]': column})
                self.assertEqual(denied.status_code, 403)

    def test_real_narrow_export_does_not_render_unselected_columns(self):
        req = request_for('copy')
        req.POST = req.POST.copy()
        req.POST['export_columns'] = '["order_number"]'
        with patch.object(OrderDataTableListView, 'render_column', autospec=True,
                          side_effect=lambda view, obj, column: obj.order_number) as render:
            with CaptureQueriesContext(connection) as captured:
                response = order_datatable_export(req)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)['rows'],
                         [['FULL-EXPORT-MATCH-A'], ['FULL-EXPORT-MATCH-B']])
        self.assertEqual([call.args[2] for call in render.call_args_list],
                         ['order_number', 'order_number'])
        self.assertLessEqual(len(captured), 2)
        self.assertFalse(any('workflow_workflowforecast' in query['sql'].lower()
                             for query in captured.captured_queries))

    def test_real_related_export_query_count_does_not_grow_per_order(self):
        # Exercise the actual renderer rather than a patched prepare_results.
        Order.objects.filter(order_number__startswith='FULL-EXPORT-').update(quantity=10)
        ContentType.objects.get_for_model(Order)
        def run(search):
            req = request_for('copy')
            req.POST = req.POST.copy()
            req.POST['export_columns'] = json.dumps([
                'order_number', 'comments', 'co_conf', 'gio_quantity',
                'packing_quantity', 'packing', 'order_status_icon',
            ])
            for key, value in list(req.POST.items()):
                if key.endswith('[search][value]') and value == 'FULL-EXPORT-MATCH':
                    req.POST[key] = search
            with CaptureQueriesContext(connection) as captured:
                response = order_datatable_export(req)
            self.assertEqual(response.status_code, 200)
            return len(captured), json.loads(response.content)
        one_queries, one = run('FULL-EXPORT-MATCH-A')
        many_queries, many = run('FULL-EXPORT-MATCH')
        self.assertEqual(len(one['rows']), 1)
        self.assertEqual(len(many['rows']), 2)
        self.assertEqual(one_queries, many_queries)
        self.assertLessEqual(many_queries, 7)
        self.assertEqual(many['rows'][0], one['rows'][0])

    def test_mac_export_with_missing_item_and_workflow_uses_scoped_packing(self):
        from order.models import Packing, PackingItem

        actor = get_user_model().objects.create_user(username='export_mac')
        actor.groups.add(Group.objects.get_or_create(name='mac')[0])
        order = Order.objects.get(order_number='FULL-EXPORT-MATCH-A')
        Order.objects.filter(pk=order.pk).update(apply_mac=True)
        packing = Packing.objects.create(shipment_type='air')
        allocation = PackingItem.objects.create(packing=packing, order=order, quantity=5)
        allocation.refresh_from_db()
        self.assertEqual(allocation.quantity, 5)
        request = request_for('copy', 'mac')
        request.user = actor
        request.POST = request.POST.copy()
        request.POST['export_columns'] = json.dumps(['packing', 'last_work_flow', 'item_brand'])
        link = reverse('order:quick_packing', args=[packing.pk])
        for allowed in (False, True):
            with self.subTest(allowed=allowed):
                if allowed:
                    actor.groups.add(Group.objects.get_or_create(name='packing_viewer')[0])
                view = OrderDataTableListView()
                view.setup(request)
                view.initialize(request)
                current = view.get_initial_queryset(request).get(pk=order.pk)
                row = view.prepare_results(request, [current])[0]
                self.assertEqual(link in row['packing'], allowed)
                self.assertEqual(row['last_work_flow'], '-')
                self.assertEqual(row['item_brand'], '')
                response = order_datatable_export(request)
                self.assertEqual(response.status_code, 200)
                result = json.loads(response.content)
                columns = selected_export_columns(view, actor, request.POST)
                self.assertEqual(result['rows'], [[plain_cell(row[col['name']]) for col in columns]])
                # The renderer uses the persisted FloatField value in the link text.
                label = f'{allocation.quantity} in {packing.pk}' if allowed else ''
                self.assertEqual(plain_cell(row['packing']), label)

    def test_related_export_matches_interactive_renderer(self):
        from datetime import date
        from comments.models import Comments
        from extra_data.models import Item, PurchaseGroup
        from order.models import GIO, GIOItem, Packing, PackingItem

        group = PurchaseGroup.objects.create(title='Export parity group')
        item = Item.objects.bulk_create([
            Item(sku='EXPT-001', part_number='Export parity item', purchase_group=group),
        ])[0]
        obj = Order.objects.get(order_number='FULL-EXPORT-MATCH-A')
        Order.objects.filter(pk=obj.pk).update(item=item, quantity=10)
        packing = Packing.objects.bulk_create([Packing(packing_number='EX-PACK')])[0]
        gio = GIO.objects.bulk_create([GIO(gio_date=date(2026, 11, 1))])[0]
        PackingItem.objects.bulk_create([
            PackingItem(order=obj, packing=packing, quantity=4, wh_receipt_quantity=3),
            PackingItem(order=obj, packing=packing, quantity=2, wh_receipt_quantity=1),
            PackingItem(order=obj, packing=packing, quantity=99, is_deleted=True),
        ])
        GIOItem.objects.bulk_create([
            GIOItem(order=obj, gio=gio, quantity=7),
            GIOItem(order=obj, gio=gio, quantity=99, is_deleted=True),
        ])
        Comments.objects.bulk_create([
            Comments(content_type=ContentType.objects.get_for_model(Order),
                     object_id=obj.pk, comment_title='R', comment_content='Export parity error'),
        ])
        names = ['order_number', 'comments', 'order_status_icon', 'gio',
                 'gio_quantity', 'packing', 'packing_quantity', 'co_conf',
                 'estimated_arrive_date', 'forecast_status_code']
        req = request_for('copy')
        req.user = get_user_model().objects.create_user(username='export_sales')
        req.user.groups.add(
            Group.objects.get_or_create(name='sales_user')[0],
            Group.objects.get_or_create(name='packing_viewer')[0],
        )
        req.POST = req.POST.copy()
        req.POST['export_columns'] = json.dumps(names)
        for key, value in list(req.POST.items()):
            if key.endswith('[search][value]') and value == 'FULL-EXPORT-MATCH':
                req.POST[key] = 'FULL-EXPORT-MATCH-A'
        view = OrderDataTableListView()
        view.setup(req)
        view.initialize(req)
        columns = selected_export_columns(view, req.user, req.POST)
        baseline = view.get_initial_queryset(req).get(pk=obj.pk)
        with patch.object(Comments, 'elapsed_time', new_callable=PropertyMock, return_value='fixed'):
            old_row = view.prepare_results(req, [baseline])[0]
            self.assertIn(reverse('order:quick_packing', args=[packing.pk]), old_row['packing'])
            expected = [plain_cell(old_row.get(col['name'])) for col in columns]
            response = order_datatable_export(req)
        self.assertEqual(response.status_code, 200)
        result = json.loads(response.content)
        self.assertEqual(result['rows'], [expected])
        self.assertEqual(result['rows'][0][result['headers'].index('تعداد GIO')], 7)
        self.assertEqual(result['rows'][0][result['headers'].index('تعداد پکینگ')], 6)

    def test_payment_filter_survives_without_payment_columns(self):
        from datetime import timedelta
        from django.utils import timezone
        from order.models import OrderPaymentItem
        obj = Order.objects.get(order_number='FULL-EXPORT-MATCH-A')
        OrderPaymentItem.objects.bulk_create([
            OrderPaymentItem(order=obj, total_amount=100,
                             pay_date=timezone.localdate() + timedelta(days=1)),
        ])
        req = request_for('copy', 'trade')
        req.POST = req.POST.copy()
        req.POST['export_columns'] = '["order_number"]'
        req.POST['payment_filter'] = 'scheduled'
        with CaptureQueriesContext(connection) as captured:
            response = order_datatable_export(req)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)['rows'], [['FULL-EXPORT-MATCH-A']])
        self.assertLessEqual(len(captured), 2)

    def test_forecast_filter_survives_without_forecast_columns(self):
        req = request_for('copy')
        req.POST = req.POST.copy()
        req.POST['export_columns'] = '["order_number"]'
        req.POST['forecast_status'] = 'actual'
        response = order_datatable_export(req)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)['rows'], [])

    def test_selected_columns_in_all_formats_keep_table_order_and_all_rows(self):
        for kind in ('copy', 'pdf', 'excel', 'csv'):
            with self.subTest(kind=kind):
                req = request_for(kind)
                req.POST = req.POST.copy()
                req.POST['export_columns'] = json.dumps(['description_sale', 'order_number'])
                with patch.object(OrderDataTableListView, 'prepare_results', autospec=True,
                                  side_effect=lambda view, request, batch: self.render(request, batch)):
                    response = order_datatable_export(req)
                self.assertEqual(response.status_code, 200)
                if kind in ('copy', 'pdf'):
                    data = json.loads(response.content)
                    headers, rows = data['headers'], data['rows']
                else:
                    try:
                        content = b''.join(response.streaming_content)
                    finally:
                        with patch('django.http.response.signals.request_finished.send'):
                            response.close()
                    if kind == 'excel':
                        wb = load_workbook(io.BytesIO(content))
                        try:
                            headers, *rows = list(wb.active.values)
                        finally:
                            wb.close()
                    else:
                        headers, *rows = list(csv.reader(io.StringIO(content.decode('utf-8-sig'))))
                self.assertEqual(list(headers), ['شماره سفارش', 'توضیحات'])
                self.assertEqual([row[0] for row in rows],
                                 ['FULL-EXPORT-MATCH-A', 'FULL-EXPORT-MATCH-B'])
                expected = "'=1+1" if kind == 'csv' else '=1+1'
                self.assertEqual([row[1] for row in rows], [expected, expected])

    def test_unselected_search_column_still_filters_rows(self):
        req = request_for('copy')
        req.POST = req.POST.copy()
        req.POST['export_columns'] = '["description_sale"]'
        with patch.object(OrderDataTableListView, 'prepare_results', autospec=True,
                          side_effect=lambda view, request, batch: self.render(request, batch)):
            response = order_datatable_export(req)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {
            'headers': ['توضیحات'], 'rows': [['=1+1'], ['=1+1']],
        })

    def test_all_formats_ignore_pagination_and_exclude_hidden_keys(self):
        for kind in ('copy', 'pdf', 'excel', 'csv'):
            with self.subTest(kind=kind):
                req = request_for(kind)
                with patch.object(OrderDataTableListView, 'prepare_results', autospec=True,
                                  side_effect=lambda view, request, batch: self.render(request, batch)):
                    response = order_datatable_export(req)
                self.assertEqual(response.status_code, 200)
                if kind in ('copy', 'pdf'):
                    data = json.loads(response.content)
                    headers, rows = data['headers'], data['rows']
                else:
                    try:
                        content = b''.join(response.streaming_content)
                    finally:
                        # RequestFactory bypasses Django's ClientHandler, which
                        # suppresses connection cleanup when closing streaming
                        # responses inside TestCase's outer transaction.
                        # Close the file normally, without emitting the HTTP
                        # lifecycle signal for this direct view invocation.
                        with patch('django.http.response.signals.request_finished.send'):
                            response.close()
                    self.assertTrue(response.closed)
                    # Regression: the connection must remain usable after close.
                    # BaseManager excludes soft-deleted orders by default.
                    fixture_filter = {'order_number__startswith': 'FULL-EXPORT-'}
                    self.assertEqual(Order.objects.filter(**fixture_filter).count(), 3)
                    self.assertEqual(Order.objects.full_queryset(**fixture_filter).count(), 4)
                    if kind == 'excel':
                        wb = load_workbook(io.BytesIO(content))
                        headers, *rows = list(wb.active.values)
                        self.assertTrue(all(cell.data_type != 'f' for row in wb.active for cell in row))
                        wb.close()
                    else:
                        headers, *rows = list(csv.reader(io.StringIO(content.decode('utf-8-sig'))))
                self.assertEqual(len(rows), 2)
                self.assertEqual([row[headers.index('شماره سفارش')] for row in rows],
                                 ['FULL-EXPORT-MATCH-A', 'FULL-EXPORT-MATCH-B'])
                self.assertNotIn('PRIVATE', str(rows))
