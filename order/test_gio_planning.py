"""Phase 11A regression: planning is read-only and never grants selection."""
from datetime import date, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .models import Order, GIO, GIOItem
from .gio_planning import (planning_queryset, ready_orders, validate_new_allocation,
                           summary, GIO_STAGE)
from .scheduling_seed import seed_policy
from .forecast_service import recalculate
from .scheduling_milestones import GIO_ENTRY


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class GIOPlanningTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='gio_plan_admin',password=None)
        self.viewer = get_user_model().objects.create_user(username='gio_plan_viewer',password=None)
        self.client.force_login(self.admin)
        self.client.cookies['portal_scheduling_language']='en'
        self.url = reverse('order:quick_gio.planning')
        self.ct = ContentType.objects.get_for_model(Order)

    def order(self, stage='تایید بازرگانی', **kwargs):
        order = Order.objects.create(quantity=100, creator_user=self.admin, **kwargs)
        event = WorkFlow.objects.create(content_type=self.ct, object_id=order.pk,
            state=stage, current_state_name=stage, wf_status=3, to_user=self.admin)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        order.refresh_from_db()
        return order

    def test_future_never_selectable_even_with_direct_post(self):
        future = self.order()
        self.assertFalse(ready_orders(self.admin).filter(pk=future.pk).exists())
        with self.assertRaises(ValueError):
            validate_new_allocation(future,self.admin,1)
        payload = {'gio_date':date.today().isoformat(),'form-TOTAL_FORMS':2,
                   'form-1-order':future.pk,'form-1-quantity':1}
        before = GIO.objects.count()
        response = self.client.post(reverse('order:quick_gio'),payload,content_type='application/json')
        self.assertEqual(response.status_code,400)
        self.assertEqual(GIO.objects.count(),before)
        self.assertFalse(GIOItem.objects.filter(order=future).exists())

    def test_capacity_and_partial_allocations(self):
        ready = self.order(GIO_STAGE)
        gio = GIO.objects.create(gio_date=date.today())
        other = GIO.objects.create(gio_date=date.today())
        GIOItem.objects.create(order=ready,gio=gio,quantity=30)
        GIOItem.objects.create(order=ready,gio=other,quantity=20)
        obj = ready_orders(self.admin).get(pk=ready.pk)
        self.assertEqual(obj.remaining_gio,50)
        self.assertEqual(obj.selection_capacity,50)
        self.assertEqual(validate_new_allocation(ready,self.admin,50),50)
        with self.assertRaises(ValueError):
            validate_new_allocation(ready,self.admin,51)

    def test_cancelled_and_external_scope(self):
        for kwargs in ({'cancel':True},{'sales_admin_cancel':True},{'is_bazar':True},{'is_wh':True}):
            obj = self.order(GIO_STAGE,**kwargs)
            self.assertFalse(ready_orders(self.admin).filter(pk=obj.pk).exists())
            self.assertFalse(planning_queryset(self.admin).filter(pk=obj.pk).exists())

    def test_unknown_pagination_and_no_writes(self):
        for _ in range(26):
            self.order()
        self.order(GIO_STAGE)
        forecasts = WorkflowForecast.objects.count()
        queue = WorkflowForecastRefresh.objects.count()
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculated')):
            response = self.client.get(self.url,{'page':2,'incomplete':'1'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['stats']['unknown'],26)
        self.assertEqual(len(response.context['rows']),1)
        self.assertEqual(WorkflowForecast.objects.count(),forecasts)
        self.assertEqual(WorkflowForecastRefresh.objects.count(),queue)
        self.assertNotContains(response,'gio-pick-order')

    def test_permission_and_scope(self):
        foreign = self.order()
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label='order',codename='view_order'),
            Permission.objects.get(content_type__app_label='workflow',codename='view_workflowforecast'))
        response = self.client.get(self.url)
        self.assertEqual(response.status_code,200)
        self.assertFalse(any(r['order'].pk==foreign.pk for r in response.context['rows']))

    def test_reassignment_does_not_reset_age(self):
        order = self.order()
        WorkFlow.objects.filter(pk=order.last_work_flow_id).update(created_date=timezone.now()-timedelta(days=5))
        event = WorkFlow.objects.create(content_type=self.ct,object_id=order.pk,
            state='تایید بازرگانی', current_state_name='تایید بازرگانی',wf_status=4,to_user=self.viewer)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        response = self.client.get(self.url)
        row = response.context['rows'][0]
        self.assertEqual(row['stage_days'],5)
        self.assertEqual(row['assignee'],self.viewer.username)

    def test_combined_filters_and_invalid_range(self):
        self.order(order_number='A001',transportation_method='sea')
        self.order(order_number='A002',transportation_method='air')
        response=self.client.get(self.url,{'search':'A00','transport':'sea','incomplete':'1'})
        self.assertEqual(response.context['page'].paginator.count,1)
        self.assertEqual(self.client.get(self.url,{'date_from':'2026-12-01','date_to':'2026-11-01'}).status_code,400)
