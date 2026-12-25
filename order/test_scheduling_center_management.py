"""Phase 13B-3 managerial filters, genuine stage age and bounded export."""
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from workflow.models import WorkFlow
from workflow.scheduling.history import record_forecast
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .milestone_history import choices
from .models import Order
from .scheduling_center import annotated_queryset
from .scheduling_center_management import stage_diagnostics
from .scheduling_rules import Shipment, summarize_shipments
from .scheduling_seed import seed_policy


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingCentreManagementTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='phase13b3-admin',password=None)
        self.viewer = User.objects.create_user(username='phase13b3-viewer')
        self.client.force_login(self.admin)
        self.url = reverse('order:scheduling.center')
        self.now = timezone.now()
        self.today = timezone.localdate(self.now)
        self.ct = ContentType.objects.get_for_model(Order)
        self.policy,_ = seed_policy('order',user=self.admin,publish=True)

    def event(self,obj,stage,days,status=3,user=None):
        event = WorkFlow.objects.create(content_type=self.ct,object_id=obj.pk,
            state=stage,current_state_name=stage,wf_status=status,to_user=user or self.admin)
        WorkFlow.objects.filter(pk=event.pk).update(created_date=self.now-timedelta(days=days))
        Order.objects.filter(pk=obj.pk).update(last_work_flow=event)
        return self.now-timedelta(days=days)

    def order(self,**kwargs):
        kwargs.setdefault('creator_user',self.admin)
        return Order.objects.create(quantity=100,**kwargs)

    def forecast(self,obj,key='complete_receipt',days=4,*,declared_days=None,actual=False,
                 entered=None,source='order.trade_approval',context=None):
        target,event = choices('order',False)[key]['target']
        at = self.now+timedelta(days=days)
        portion = Shipment('portion',Decimal(100),actual=at if actual else None,
            calculated=None if actual else at,
            declared=self.now+timedelta(days=declared_days) if declared_days is not None else None,
            status='actual' if actual else 'estimated')
        result = dict(summarize_shipments(100,[portion]),shipments=[portion])
        return record_forecast(obj,policy=self.policy,target=target,target_event=event,
            source=source,entered_at=entered if entered is not None else self.now,
            result=result,context=context or {},as_of=self.now,reason='test-management-centre')[0]

    def qs(self,view,**filters):
        return annotated_queryset(self.admin,'order','complete_receipt',
            {'management_view':view,**filters},today=self.today)

    def test_selected_milestone_overdue_gap_and_incomplete(self):
        overdue,declared,queued,missing,actual = [self.order() for _ in range(5)]
        self.forecast(overdue,days=-2)
        self.forecast(declared,days=2,declared_days=5)
        self.forecast(queued,days=-3,declared_days=-1)
        self.forecast(actual,days=-2,actual=True)
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=queued.pk,reason='test')
        self.assertEqual(set(self.qs('overdue').values_list('pk',flat=True)),{overdue.pk})
        self.assertEqual(set(self.qs('declaration_gap').values_list('pk',flat=True)),{declared.pk})
        self.assertEqual(set(self.qs('incomplete').values_list('pk',flat=True)),{queued.pk,missing.pk})
        response = self.client.get(self.url,{'management_view':'declaration_gap',
            'columns':['document','declaration_gap'],'lang':'en','export':'xlsx'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(list(load_workbook(BytesIO(response.content)).active.values),
            [('Document','Declared − calculated (days)'),(declared.order_number,3)])

    def test_stage_age_reassignment_return_and_pinned_standard(self):
        stalled,returned,missing = [self.order() for _ in range(3)]
        entered = self.event(stalled,'تایید بازرگانی',10)
        self.event(stalled,'تایید بازرگانی',1,status=4,user=self.viewer)
        self.forecast(stalled,entered=entered,context={'has_price_inquiry':True})
        entered = self.event(returned,'تایید بازرگانی',12)
        self.forecast(returned,entered=entered,context={'has_price_inquiry':True})
        self.event(returned,'تایید مهندس',5)
        self.event(returned,'تایید بازرگانی',1,status=2)
        filters = {'management_view':'stalled','sort':'stage_age'}
        qs,data = stage_diagnostics(self.qs('stalled'), 'order', filters,self.now)
        self.assertEqual(set(qs.values_list('pk',flat=True)),{stalled.pk})
        self.assertEqual(data[stalled.pk]['age'],10)
        self.assertEqual(data[stalled.pk]['standard'],1)
        self.assertGreater(data[stalled.pk]['excess'],0)
        self.assertEqual(data[returned.pk]['age'],1)
        self.assertEqual(data[returned.pk]['review'],'no_standard')
        self.assertEqual(data[missing.pk]['review'],'no_entry')
        unknown,_ = stage_diagnostics(self.qs('stage_unknown'),'order',
            {'management_view':'stage_unknown'},self.now)
        self.assertEqual(set(unknown.values_list('pk',flat=True)),{returned.pk,missing.pk})

    def test_unknown_rule_input_and_queue_not_classified_as_stalled(self):
        no_input,queued = self.order(),self.order()
        for obj in (no_input,queued):
            entered = self.event(obj,'تایید بازرگانی',20)
            self.forecast(obj,entered=entered,context={'has_price_inquiry':True} if obj==queued else {})
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=queued.pk,reason='test')
        qs,data = stage_diagnostics(self.qs('stalled'),'order',{'management_view':'stalled'},self.now)
        self.assertFalse(qs.exists())
        for obj in (no_input,queued):
            self.assertEqual(data[obj.pk]['age'],20)
            self.assertEqual(data[obj.pk]['review'],'no_standard')

    def test_multi_milestones_hide_queued_forecast_but_keep_actual(self):
        obj = self.order()
        self.forecast(obj,key='gio_stage_entry',days=-2,actual=True)
        self.forecast(obj,key='first_receipt',days=3)
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=obj.pk,reason='test')
        response = self.client.get(self.url,{'columns':['document','ms_gio_stage_entry','ms_first_receipt'],
                                            'lang':'en','export':'xlsx'})
        self.assertEqual(response.status_code,200)
        rows = list(load_workbook(BytesIO(response.content)).active.values)
        self.assertEqual(rows[0],('Document','GIO stage entry','First central receipt'))
        self.assertEqual(rows[1][1],(self.today-timedelta(days=2)).isoformat()+' · Actual')
        self.assertEqual(rows[1][2],'Refresh needed')
        self.assertEqual(self.client.get(self.url,{'kind':'packing','columns':['ms_gio_stage_entry']}).status_code,400)

    def test_stage_scope_card_export_and_limit(self):
        own = self.order(creator_user=self.viewer)
        other = self.order()
        for obj in (own,other):
            entered = self.event(obj,'تایید بازرگانی',10,user=obj.creator_user)
            self.forecast(obj,entered=entered,context={'has_price_inquiry':True})
        for app,code in (('workflow','view_workflowforecast'),('order','view_order')):
            self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label=app,codename=code))
        self.client.force_login(self.viewer)
        params = {'management_view':'stalled','sort':'stage_age','columns':['document','stage_days'],'lang':'en'}
        before = (WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count())
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            response = self.client.get(self.url,params)
            exported = self.client.get(self.url,{**params,'export':'xlsx'})
        self.assertEqual(response.status_code,200)
        self.assertEqual([o.pk for o in response.context['page'].object_list],[own.pk])
        self.assertEqual({c['key']:c['count'] for c in response.context['cards']}['all'],1)
        self.assertContains(response,'data-management-views')
        self.assertContains(response,'data-stage-summary')
        self.assertEqual(response.context['stage_summary_rows'][0][1:],(1,1,10.0,10,1,0))
        self.assertEqual(exported.status_code,200)
        workbook = load_workbook(BytesIO(exported.content))
        self.assertEqual(list(workbook.active.values),
                         [('Document','Stage age (calendar days)'),(own.order_number,10)])
        self.assertEqual(list(workbook['Stage summary'].values)[1][1:],(1,1,10,10,1,0))
        self.assertEqual(before,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count()))
        with patch('order.scheduling_center_management.MAX_STAGE_CANDIDATES',0):
            self.assertEqual(self.client.get(self.url,params).status_code,400)
            self.assertEqual(self.client.get(self.url,{**params,'export':'xlsx'}).status_code,400)
        self.assertEqual(self.client.get(self.url,{'management_view':'invalid'}).status_code,400)
        self.assertEqual(self.client.get(self.url,{'kind':'packing','management_view':'stalled'}).status_code,403)
