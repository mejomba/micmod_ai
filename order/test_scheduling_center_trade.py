"""Phase 13B-2: live trade capacity, scoped future views and export parity."""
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
from .gio_planning import GIO_STAGE
from .milestone_history import choices
from .models import Order, GIO, GIOItem, Packing, PackingItem
from .scheduling_center import annotated_queryset
from .scheduling_seed import seed_policy
from .scheduling_rules import Shipment, summarize_shipments


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingCentreTradeTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='phase13b2-admin',password=None)
        self.viewer = User.objects.create_user(username='phase13b2-viewer')
        self.client.force_login(self.admin)
        self.url = reverse('order:scheduling.center')
        self.today = timezone.localdate()
        self.now = timezone.now()
        self.policies = {key:seed_policy(key,user=self.admin,publish=True)[0] for key in ('order','packing')}

    def stage(self,obj,stage,user=None):
        event = WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.pk,state=stage,current_state_name=stage,wf_status=3,to_user=user or self.admin)
        obj.__class__.objects.filter(pk=obj.pk).update(last_work_flow=event)
        obj.refresh_from_db()
        return obj

    def order(self,stage=GIO_STAGE,**kw):
        kw.setdefault('creator_user',self.admin)
        return self.stage(Order.objects.create(quantity=100,**kw),stage,kw['creator_user'])

    def packing(self,stage='حمل'):
        return self.stage(Packing.objects.create(shipment_type='air'),stage)

    def allocate(self,order,gio=0,packed=0):
        if gio:
            GIOItem.objects.create(order=order,gio=GIO.objects.create(gio_date=self.today),quantity=gio)
        if packed:
            PackingItem.objects.create(order=order,packing=Packing.objects.create(shipment_type='air'),quantity=packed)

    def forecast(self,obj,key,days,*,actual=False,observed=False):
        kind = 'order' if isinstance(obj,Order) else 'packing'
        target,event = choices(kind,False)[key]['target']
        at = self.now+timedelta(days=days)
        if observed:
            return WorkflowForecast.objects.create(content_type=ContentType.objects.get_for_model(obj),
                object_id=obj.pk,policy=self.policies[kind],policy_version=self.policies[kind].version,
                target_stage=target,target_event=event,source_stage='order.payment_gio',as_of=self.now,
                forecast_status='estimated',forecast_source='calculated',effective_estimated_at=at,
                calculated_estimated_at=at,revision=1,initial_estimated_at=at,
                context_snapshot={'result':{'ready_now':True}})
        portion = Shipment('portion',Decimal(100),actual=at if actual else None,
            calculated=None if actual else at,status='actual' if actual else 'estimated')
        result = dict(summarize_shipments(100,[portion]),shipments=[portion])
        return record_forecast(obj,policy=self.policies[kind],target=target,target_event=event,
            source='order.trade_approval' if kind=='order' else 'packing.draft',
            entered_at=self.now,result=result,context={},as_of=self.now,reason='test-trade-centre')[0]

    def qs(self,view,kind='order',milestone='complete_receipt'):
        return annotated_queryset(self.admin,kind,milestone,{'trade_view':view},today=self.today)

    def ids(self,view,kind='order'):
        return set(self.qs(view,kind).values_list('pk',flat=True))

    def test_live_capacity_full_partial_waiting_and_exclusions(self):
        waiting = self.order()
        partial = self.order()
        full = self.order()
        complete = self.order()
        closed = self.order(is_over=True)
        cancelled = self.order(cancel=True)
        self.allocate(partial,gio=60,packed=40)
        self.allocate(full,gio=100,packed=40)
        self.allocate(complete,gio=100,packed=100)
        self.allocate(closed,gio=100)
        self.allocate(cancelled,gio=100)
        # Forecast queue does not remove live registration capacity.
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=waiting.pk,reason='test')
        self.assertEqual(self.ids('gio_ready'),{waiting.pk,partial.pk})
        self.assertEqual(self.ids('awaiting_gio'),{waiting.pk})
        self.assertEqual(self.ids('packing_ready'),{full.pk})
        self.assertEqual(self.ids('packing_partial'),{partial.pk})
        obj = self.qs('packing_partial').get()
        self.assertEqual((obj.effective_quantity,obj.active_gio,obj.active_packing,
                          obj.packing_ready_quantity,obj.future_quantity),(100,60,40,20,40))

    def test_gio_near_is_fresh_and_not_a_historical_entry(self):
        upcoming,queued,overdue,old_actual,far = [self.order('تایید بازرگانی') for _ in range(5)]
        for obj,days in ((upcoming,7),(queued,2),(overdue,-1),(far,8)):
            self.forecast(obj,'gio_stage_entry',days)
        self.forecast(old_actual,'gio_stage_entry',-2,actual=True)
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=queued.pk,reason='test')
        self.assertEqual(self.ids('gio_near'),{upcoming.pk})
        self.assertEqual(self.ids('gio_ready'),set())

    def test_packing_future_uses_remaining_capacity_and_not_old_observations(self):
        partial = self.order()
        waiting = self.order('تایید بازرگانی')
        observed = self.order('تایید بازرگانی')
        queued = self.order('تایید بازرگانی')
        self.allocate(partial,gio=60,packed=40)
        self.forecast(partial,'first_packing_readiness',-2,observed=True)
        self.forecast(partial,'full_packing_readiness',5)
        self.forecast(waiting,'first_packing_readiness',3)
        self.forecast(observed,'first_packing_readiness',2,observed=True)
        self.forecast(queued,'full_packing_readiness',3)
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=queued.pk,reason='test')
        self.assertEqual(self.ids('packing_near'),{partial.pk,waiting.pk})
        self.assertEqual(self.qs('packing_near').get(pk=partial.pk).trade_day,self.today+timedelta(days=5))
        self.assertEqual(self.qs('packing_near').get(pk=waiting.pk).trade_day,self.today+timedelta(days=3))
        self.assertEqual(self.ids('packing_partial'),{partial.pk})

    def test_disputed_allocations_are_review_not_ready(self):
        order = self.order()
        self.allocate(order,gio=60)
        GIO.objects.filter(gioitems__order=order).update(is_deleted=True)
        self.assertNotIn(order.pk,self.ids('gio_ready'))
        self.assertNotIn(order.pk,self.ids('packing_ready'))
        self.assertIn(order.pk,self.ids('order_attention'))

    def test_packing_current_stages_and_expected_receipt(self):
        handover = self.packing('DEP')
        shipping = self.packing('arrive')
        customs = self.packing('اظهار گمرکی')
        warehouse = self.packing('انبار')
        completed = self.packing('اتمام کار')
        queued = self.packing('حمل')
        self.forecast(shipping,'complete_receipt',7)
        self.forecast(warehouse,'complete_receipt',-1,actual=True)
        self.forecast(completed,'complete_receipt',2)
        self.forecast(queued,'complete_receipt',2)
        WorkflowForecastRefresh.objects.create(workflow_key='packing',object_id=queued.pk,reason='test')
        self.assertEqual(self.ids('handover','packing'),{handover.pk})
        self.assertEqual(self.ids('shipping','packing'),{shipping.pk,queued.pk})
        self.assertEqual(self.ids('customs','packing'),{customs.pk})
        self.assertEqual(self.ids('warehouse','packing'),{warehouse.pk})
        self.assertEqual(self.ids('receipt_near','packing'),{shipping.pk})
        self.assertIn(queued.pk,self.ids('packing_attention','packing'))

    def test_scope_read_only_and_export_matches_trade_selection(self):
        own = self.order(creator_user=self.viewer,transportation_method='sea')
        self.order(creator_user=self.admin,transportation_method='sea')
        self.order(creator_user=self.viewer,transportation_method='air')
        for app,code in (('workflow','view_workflowforecast'),('order','view_order')):
            self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label=app,codename=code))
        self.client.force_login(self.viewer)
        before = (WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count(),GIO.objects.count(),Packing.objects.count())
        params = {'trade_view':'gio_ready','transport':'sea','columns':['document','gio_capacity'],'lang':'en'}
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            response = self.client.get(self.url,params)
            exported = self.client.get(self.url,{**params,'export':'xlsx'})
        self.assertEqual(response.status_code,200)
        self.assertEqual([o.pk for o in response.context['page'].object_list],[own.pk])
        self.assertEqual({c['key']:c['count'] for c in response.context['cards']}['all'],1)
        self.assertContains(response,'data-trade-views')
        self.assertEqual(exported.status_code,200)
        wb = load_workbook(BytesIO(exported.content))
        self.assertEqual(list(wb.active.values),[('Document','GIO capacity now'),(own.order_number,100)])
        self.assertIn(('Trade view','GIO capacity now'),list(wb['Info'].values))
        self.assertEqual(before,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count(),GIO.objects.count(),Packing.objects.count()))
        self.assertEqual(self.client.get(self.url,{'kind':'packing','trade_view':'shipping','export':'xlsx'}).status_code,403)
        self.assertEqual(self.client.get(self.url,{'trade_view':'shipping'}).status_code,400)
        self.assertEqual(self.client.get(self.url,{'trade_view':'not-a-view','export':'xlsx'}).status_code,400)
