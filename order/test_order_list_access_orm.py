"""Integration checks for the shared order-list toolbar and payment columns."""
from types import SimpleNamespace

from django.http import Http404
from django.template.loader import render_to_string
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from order.order_list_access import can_view_order_payments
from order.trade_order_excel import EXPORT_FIELDS
from order.models import Order
from order.views import OrderDataTableListView, SafeOrderView, OrderView
from order.serializers import OrderSerializer, visible_api_orders


class OrderListAccessIntegrationTests(SimpleTestCase):
    def user(self, role, admin):
        return SimpleNamespace(base_group=role, is_superuser=admin)

    def test_payment_columns_present_exactly_once_for_authorized_roles(self):
        for role in ('trade', 'sales', 'mac', 'bazar', None):
            for admin in (False, True):
                with self.subTest(role=role, admin=admin):
                    view = OrderDataTableListView()
                    request = SimpleNamespace(user=self.user(role, admin))
                    view.request = request
                    columns = [c['name'] for c in view.get_column_defs(request)]
                    expected = int(admin or role == 'trade')
                    self.assertEqual(columns.count('future_payments'), expected)
                    self.assertEqual(columns.count('past_payments'), expected)

    def test_payment_partials_share_visibility(self):
        for role, admin in [('trade', False), ('sales', True), ('sales', False), ('mac', True)]:
            user = self.user(role, admin)
            request = RequestFactory().get('/order/list/')
            request.user = user
            context = {'can_view_order_payments': can_view_order_payments(user), 'trade_export_fields': EXPORT_FIELDS}
            for template, marker in [
                ('trade_payment_filters', 'id="tradePaymentPanel"'),
                ('trade_payment_summary', 'id="tradePaymentSummary"'),
                ('trade_order_export', 'id="tradeOrderExport"'),
            ]:
                with self.subTest(role=role, admin=admin, template=template):
                    html = render_to_string('order/partial/' + template + '.html', context, request=request)
                    self.assertEqual(html.count(marker), int(admin or role == 'trade'))

    def test_payment_toolbar_has_short_labels_and_inline_calendar(self):
        from html.parser import HTMLParser

        class ToolbarParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.stack = []
                self.calendar_in_toolbar = False
                self.labels = {}
                self.mode = None

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == 'div':
                    if attrs.get('id') == 'tradePaymentDateControls':
                        self.calendar_in_toolbar = 'tp-filter-toolbar' in self.stack
                    self.stack.append(attrs.get('class', '').split(' ')[0])
                if tag == 'button':
                    self.mode = attrs.get('data-payment-mode')

            def handle_data(self, data):
                if self.mode:
                    self.labels[self.mode] = self.labels.get(self.mode, '') + data

            def handle_endtag(self, tag):
                if tag == 'div':
                    self.stack.pop()
                if tag == 'button':
                    self.mode = None

        request = RequestFactory().get('/order/list/')
        request.user = self.user('trade', False)
        html = render_to_string('order/partial/trade_payment_filters.html',
                                {'can_view_order_payments': True}, request=request)
        parser = ToolbarParser()
        parser.feed(html)
        self.assertTrue(parser.calendar_in_toolbar)
        self.assertEqual(set(parser.labels), {'scheduled', 'overdue', 'today', 'due_until', 'date_range'})
        self.assertTrue(all('پرداخت' not in label for label in parser.labels.values()))
        for field in ('tradePaymentStart', 'tradePaymentEnd', 'tradePaymentApply', 'tradePaymentClear'):
            self.assertEqual(html.count('id="' + field + '"'), 1)


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class MacPriceAccessTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='mac-price-viewer')
        self.user.groups.add(Group.objects.get_or_create(name='mac')[0])
        self.client.force_login(self.user)
        self.order, self.outside = Order.objects.bulk_create([
            Order(creator_user=self.user, buy_operator='mac', apply_mac=True, price_mac=7,
                  price_trade=8, price=9, quantity=4, static_price_inquiry_result=456789,
                  order_report_data={'secret': 'private-report'}, has_customer_prepaid=True),
            Order(creator_user=self.user, price_mac=999999, quantity=4),
        ])

    def test_detail_scope_and_existing_field_permissions(self):
        factory = RequestFactory()
        request = factory.get('/order/view/')
        request.user = self.user
        before = list(Order.objects.order_by('pk').values())
        for cls, route in ((SafeOrderView, 'order:order.view.safe'), (OrderView, 'order:order.view')):
            with self.subTest(route=route):
                view = cls()
                view.request = request
                self.assertEqual(list(view.get_queryset().values_list('pk', flat=True)), [self.order.pk])
                url = reverse(route, args=[self.outside.pk])
                self.assertEqual(self.client.get(url).status_code, 404)

                # Both views accept POST. The scoped lookup must fail before the save handler.
                data = {'draft': '', 'last_version': self.outside.version, 'price_mac': 123}
                post = factory.post(url, data)
                post.user = self.user
                with self.assertRaises(Http404):
                    cls.as_view()(post, pk=self.outside.pk)
                self.assertEqual(list(Order.objects.order_by('pk').values()), before)

                # The portal's GET-only handler404 renders a POST Http404 as 405.
                response = self.client.post(url, data)
                self.assertEqual(response.status_code, 405)
                self.assertCountEqual(response['Allow'].split(', '), ['GET', 'HEAD', 'OPTIONS'])
                self.assertEqual(list(Order.objects.order_by('pk').values()), before)
        self.user.user_permissions.add(Permission.objects.get_or_create(
            content_type=ContentType.objects.get_for_model(Order), codename='cp_order_mac',
            defaults={'name': 'MAC test access'},
        )[0])
        safe = SafeOrderView()
        safe.request = request
        safe.state_index = 1
        form = safe._build_order_form(instance=self.order)
        self.assertNotIn('price_mac', form.fields)
        self.assertNotIn('price_trade', form.fields)
        self.assertNotIn('_price_inquiry_result', form.only_show)
        safe.state_index = 2
        form = safe._build_order_form(instance=self.order)
        self.assertIn('price_mac', form.fields)
        self.assertNotIn('price_trade', form.fields)
        self.assertNotIn('final_price', form.fields)
        self.assertNotIn('total_price', form.fields)

    def test_order_price_summary_is_read_only_and_contains_no_financial_records(self):
        from order.order_list_access import order_price_values

        html = render_to_string('order/partial/order_prices.html', {'prices': order_price_values(self.order)})
        for label in ('MAC', 'Trade', 'Final', 'Order total'):
            self.assertIn(label + ' <b>', html)
        for marker in ('<input', 'payment', '456789', 'private-report'):
            self.assertNotIn(marker, html)
        self.assertEqual(render_to_string('order/partial/order_prices.html', {}).strip(), '')

    def test_scoped_serializer_and_direct_lookups(self):
        request = RequestFactory().get('/order/')
        request.user = self.user
        queryset = visible_api_orders(Order.objects.all(), self.user)
        data = OrderSerializer(queryset, many=True, context={'request': request}).data
        self.assertEqual(len(data), 1)
        self.assertEqual([data[0][key] for key in ('price_mac', 'price_trade', 'final_price', 'total_price')],
                         [7, 8, 9, 36])
        for field in ('price', 'price_inquiry_result', 'static_price_inquiry_result',
                      'order_report_data', 'has_customer_prepaid', 'total_paid'):
            self.assertNotIn(field, data[0])
        for field in ('total_paid', 'payment_info', 'remaining_amount', 'price_inquiry_result__price',
                      'order_payment_items__first', 'price', 'order_report_data'):
            lookup = reverse('core:select2.base.search', args=['order', 'order', field])
            self.assertEqual(self.client.get(lookup, {'q': self.order.pk}).status_code, 403)
        self.assertEqual(self.client.get(reverse('order:order.select2-search', args=['inquiry'])).status_code, 403)
        lookup = reverse('core:select2.base.search', args=['order', 'order', 'item__part_number'])
        params = {'view_name': 'packing_item_order_select2', 'q': self.order.pk}
        item = self.client.get(lookup, params).json()['items'][0]
        self.assertEqual((item['price_mac'], item['price_trade'], item['final_price'], item['total_price']),
                         (7, 8, 9, 36))
        self.assertEqual(self.client.get(lookup, {**params, 'q': self.outside.pk}).json()['items'], [])

    def test_direct_payment_routes_are_denied(self):
        for route in ('order:order.payment.list', 'order:order.payment.list.datatable',
                      'order:order.payment_item.list.datatable', 'order:order.payment.view',
                      'order:order.paymentitem.view'):
            self.assertEqual(self.client.get(reverse(route)).status_code, 403, route)
        response = self.client.get(reverse('order:order_and_sepidar'), {
            'view_name': 'payment_for_order_to_sepidar_preview', 'payment_id': 1,
        })
        self.assertEqual(response.status_code, 403)
