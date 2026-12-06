"""Regression coverage for expert selection, existing scope and trade export."""
from datetime import date
from io import BytesIO
from unittest.mock import patch
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import RequestFactory, TestCase
from openpyxl import load_workbook

from order.models import Order
from order.views import OrderDataTableListView, expert_list_api, trade_order_excel
from workflow.models import WorkFlow


class UnifiedOrderExpertTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.operator, cls.expert, cls.sales, cls.inactive, cls.office = User.objects.bulk_create([
            User(username='uof-operator'), User(username='uof-expert'), User(username='uof-sales'),
            User(username='uof-inactive', is_active=False), User(username='uof-office'),
        ])
        trade, _ = Group.objects.get_or_create(name='trade_user')
        sales, _ = Group.objects.get_or_create(name='sales_user')
        office, _ = Group.objects.get_or_create(name='office')
        for user in (cls.operator, cls.expert, cls.inactive, cls.office):
            user.groups.add(trade)
        cls.sales.groups.add(sales)
        cls.office.groups.add(office)
        trade_wf, engineer_wf = WorkFlow.objects.bulk_create([
            WorkFlow(to_user=cls.expert, current_state_name='تایید بازرگانی'),
            WorkFlow(to_user=cls.expert, current_state_name='تایید مهندس'),
        ])
        orders = Order.objects.bulk_create([
            Order(order_number='UX-EXPERT-A', creator_user=cls.operator, trade_user=cls.expert, last_work_flow=trade_wf),
            Order(order_number='UX-EXPERT-B', creator_user=cls.expert, trade_user=cls.expert, last_work_flow=engineer_wf),
            Order(order_number='UX-EXPERT-C', creator_user=cls.expert, trade_user=cls.operator, last_work_flow=trade_wf),
            Order(order_number='UX-EXPERT-D', creator_user=cls.operator, trade_user=cls.expert, last_work_flow=trade_wf, is_deleted=True),
            Order(order_number='UX-EXPERT-E', creator_user=cls.operator, trade_user=cls.expert, last_work_flow=trade_wf, is_bazar=True),
            Order(order_number='UX-EXPERT-F', creator_user=cls.operator, trade_user=cls.expert, last_work_flow=trade_wf, cancel=True),
        ])
        cls.ids = [order.pk for order in orders]

    def names(self, params, marked=True):
        request = RequestFactory().post('/order/list/datatable/', {
            'q': 'all', **params, **({'uf_order_version': '1'} if marked else {}),
        })
        request.user = self.operator
        view = OrderDataTableListView()
        view.setup(request)
        with patch('order.views.timezone.localdate', return_value=date(2026, 12, 6)):
            qs = view.get_initial_queryset(request).filter(pk__in=self.ids)
            result = list(qs.order_by('order_number').values_list('order_number', flat=True))
        self.assertFalse(view.unified_filter_errors)
        return result

    def test_existing_api_active_trade_users_and_role_precedence(self):
        request = RequestFactory().get('/order/expert_list_api/')
        request.user = self.operator
        rows = {row['id']: row['username'] for row in json.loads(expert_list_api(request).content)}
        self.assertEqual(rows[self.expert.pk], self.expert.username)
        self.assertIn(self.operator.pk, rows)
        for user in (self.sales, self.inactive, self.office):
            self.assertNotIn(user.pk, rows)

    def test_legacy_and_pilot_expert_stage_and_scope_match(self):
        for params, expected in [
            ({'filter_type': 'specific_expert', 'filter_value': str(self.expert.pk)}, ['UX-EXPERT-A', 'UX-EXPERT-B']),
            ({'filter_type': 'specific_expert', 'filter_value': str(self.expert.pk), 'filter_stage': 'تایید بازرگانی'}, ['UX-EXPERT-A']),
            ({'filter_type': 'specific_expert', 'filter_value': str(self.expert.pk), 'forecast_status': 'missing'}, ['UX-EXPERT-A', 'UX-EXPERT-B']),
            ({'q': 'my_orders'}, ['UX-EXPERT-A']),
            ({'filter_type': 'my_orders'}, ['UX-EXPERT-C']),
        ]:
            with self.subTest(params=params):
                self.assertEqual(self.names(params, marked=False), expected)
                self.assertEqual(self.names(params), expected)

    def export(self, params):
        request = RequestFactory().post('/order/list/trade-excel/', {
            'uf_order_version': '1', 'export_fields[]': ['order_number'],
            'q': 'all', 'filter_type': 'specific_expert', **params,
            'draw': '3', 'start': '0', 'length': '1',
            'columns[0][name]': 'order_number', 'columns[0][searchable]': 'true',
            'columns[0][orderable]': 'true', 'columns[0][search][value]': 'UX-EXPERT',
            'order[0][column]': '0', 'order[0][dir]': 'asc',
        })
        request.user = self.operator
        request._dont_enforce_csrf_checks = True
        with patch('order.views.timezone.localdate', return_value=date(2026, 12, 6)):
            return trade_order_excel(request)

    def test_trade_export_uses_same_expert_and_stage_payload(self):
        response = self.export({'filter_value': str(self.expert.pk), 'filter_stage': 'تایید بازرگانی'})
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content))
        self.assertEqual(list(workbook['Orders'].values)[1:], [('UX-EXPERT-A',)])

    def test_trade_export_rejects_missing_expert(self):
        self.assertEqual(self.export({}).status_code, 400)
