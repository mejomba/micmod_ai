"""Read-only order schedule overview tests."""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.utils import timezone

from .forecast_presentation import panel_context
from .forecast_service import recalculate
from .models import Order, GIO, GIOItem, Packing, PackingItem
from .order_schedule_overview import distance_label, MILESTONES
from .scheduling_seed import seed_policy
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class OrderScheduleOverviewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='overview_admin', password=None)
        self.viewer = User.objects.create_user(username='overview_viewer', password=None)
        self.policy, _ = seed_policy('order', user=self.admin, publish=True)
        self.order = Order.objects.create(quantity=1000, production_lead_time=0, transportation_method='air')
        self.ct = ContentType.objects.get_for_model(Order)
        self.event('تایید بازرگانی')

    def event(self, stage, status=3, user=None, days_ago=0):
        row = WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk,
            wf_status=status, state=stage, current_state_name=stage, to_user=user or self.admin)
        if days_ago:
            WorkFlow.objects.filter(pk=row.pk).update(created_date=timezone.now()-timedelta(days=days_ago))
        return row

    def context(self, fa=True, user=None, order=None):
        return panel_context(order or self.order, 'order', user or self.admin, fa)

    def test_no_forecast_live_stage_and_quantities_without_writes(self):
        context = self.context()
        overview = context['order_overview']
        self.assertTrue(overview['no_forecasts'])
        self.assertEqual(overview['stage'], 'تایید بازرگانی')
        self.assertEqual(overview['quantities'][0]['value'], Decimal(1000))
        self.assertIsNone(overview['quantities'][-1]['value'])
        html = render_to_string('order/scheduling/panel.html', context)
        self.assertIn('data-order-schedule-overview', html)
        self.assertIn('هنوز پیش‌بینی ثبت نشده است', html)
        self.assertFalse(WorkflowForecast.objects.exists())
        self.assertFalse(WorkflowForecastRefresh.objects.exists())

    def test_current_assignment_and_age_survive_reassignment(self):
        WorkFlow.objects.filter(content_type=self.ct, object_id=self.order.pk).update(
            created_date=timezone.now()-timedelta(days=5))
        self.event('تایید تامین کننده', days_ago=3)
        self.event('تایید تامین کننده', status=4, user=self.viewer)
        overview = self.context()['order_overview']
        self.assertEqual(overview['stage'], 'تایید تامین کننده')
        self.assertEqual(overview['stage_days'], 3)
        self.assertEqual(overview['assignee'], str(self.viewer))

    def test_future_milestones_and_timeline_with_unknown_transport(self):
        Order.objects.filter(pk=self.order.pk).update(transportation_method=None)
        self.order.refresh_from_db()
        recalculate('order', self.order.pk)
        overview = self.context(False)['order_overview']
        self.assertEqual(len(overview['milestones']), len(MILESTONES))
        self.assertEqual(len(overview['summary']), 4)
        self.assertNotEqual(overview['summary'][0]['date'], '—')
        self.assertEqual(overview['summary'][-1]['date'], '—')
        self.assertTrue(any(row['phase']=='future' and row['plan'] for row in overview['timeline']))
        self.assertIsNotNone(overview['current_plan'])

    def test_live_partial_readiness_and_stored_quantities_distinguished(self):
        self.event('پرداخت / PACKING / GIO')
        gio = GIO.objects.create(gio_date=date.today(), manual_weight_kg=100)
        GIOItem.objects.create(order=self.order, gio=gio, quantity=600)
        packing = Packing.objects.create(shipment_type='air')
        PackingItem.objects.create(order=self.order, packing=packing, quantity=400)
        context = self.context()
        overview = context['order_overview']
        self.assertEqual(overview['summary'][0]['status_code'], 'ready')
        self.assertEqual(overview['summary'][1]['status_code'], 'ready')
        self.assertEqual(overview['quantities'][3]['value'], Decimal(200))
        self.assertEqual(overview['quantities'][4]['value'], Decimal(400))
        self.assertTrue(overview['quantities'][5]['stored'])
        self.assertIsNone(overview['quantities'][5]['value'])

    def test_return_invalidates_live_gio_readiness_even_with_stored_actual(self):
        self.event('پرداخت / PACKING / GIO')
        recalculate('order', self.order.pk)
        self.event('تایید نهایی بازرگانی', status=2)
        context = self.context()
        overview = context['order_overview']
        self.assertEqual(overview['summary'][0]['status_code'], 'stale')
        self.assertEqual(overview['summary'][0]['date'], '—')
        self.assertTrue(any(row['key']=='order.payment_gio' and row['phase']=='past' for row in overview['timeline']))
        self.assertTrue(any(row['key']=='order.payment_gio' and row['phase']=='future' for row in overview['timeline']))

    def test_language_permissions_and_historical_panel(self):
        arrival, _ = recalculate('order', self.order.pk)
        count = WorkflowForecast.objects.count()
        for fa, title in ((True, 'زمان‌بندی سفارش'), (False, 'Order scheduling')):
            context = self.context(fa, user=self.viewer)
            self.assertFalse(context['can_history'])
            self.assertNotIn('steps', context)
            html = render_to_string('order/scheduling/panel.html', context)
            self.assertIn(title, html)
            self.assertIn('data-order-schedule-timeline', html)
            self.assertNotIn('Shipment breakdown', html)
        historical = panel_context(self.order, 'order', self.admin, False, revision=arrival)
        self.assertNotIn('order_overview', historical)
        self.assertEqual(WorkflowForecast.objects.count(), count)
        self.assertFalse(WorkflowForecastRefresh.objects.exists())

    def test_excluded_orders_do_not_show_overview(self):
        self.order.is_bazar = True
        self.assertFalse(self.context()['show'])
        self.order.is_bazar = False
        self.order.is_wh = True
        self.assertFalse(self.context()['show'])

    def test_distance_is_calendar_days_not_persisted_history(self):
        now = timezone.now()
        self.assertEqual(distance_label(now, actual=False, today=timezone.localdate(now), fa=False), 'Today')
        self.assertEqual(distance_label(now+timedelta(days=3), actual=False, today=timezone.localdate(now), fa=False), 'In 3 days')
        self.assertEqual(distance_label(now-timedelta(days=2), actual=False, today=timezone.localdate(now), fa=False), '2 days overdue')
        self.assertEqual(distance_label(now, actual=True, today=timezone.localdate(now), fa=False), '—')
