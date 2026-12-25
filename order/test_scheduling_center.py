"""Phase 13: centre scopes, filters, current history, and export parity."""
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission, Group
from django.db import connection
from django.test import TestCase, SimpleTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from order.models import Order, Packing
from order.scheduling_center import annotated_queryset, selected_queryset, summary
from order.scheduling_center_views import CenterFilters
from order.scheduling_rules import TARGET, Shipment, summarize_shipments
from order.scheduling_seed import seed_policy
from workflow.scheduling.history import record_forecast
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh


class CenterFormTests(SimpleTestCase):
    def test_allowlists_and_ranges(self):
        for data in ({'milestone':'unknown'}, {'milestone':'complete_receipt','columns':['private']},
                     {'milestone':'complete_receipt','sort':'password'},
                     {'milestone':'complete_receipt','date_from':'2026-12-01','date_to':'2026-11-01'}):
            self.assertFalse(CenterFilters(data,'order',False).is_valid())
        self.assertFalse(CenterFilters({'milestone':'gio_stage_entry'},'packing',False).is_valid())
        self.assertFalse(CenterFilters({'milestone':'complete_receipt','columns':['supplier']},'packing',False).is_valid())
        self.assertTrue(CenterFilters({'milestone':'complete_receipt'},'order',True).is_valid())


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingCenterTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='phase13-admin',password=None)
        self.viewer = User.objects.create_user(username='phase13-viewer')
        self.policy,_ = seed_policy('order',user=self.admin,publish=True)
        self.packing_policy,_ = seed_policy('packing',user=self.admin,publish=True)
        self.today = timezone.localdate()
        self.now = timezone.now()
        self.url = reverse('order:scheduling.center')
        self.client.force_login(self.admin)

    def order(self, **kw):
        return Order.objects.create(quantity=100,transportation_method='air',**kw)

    def forecast(self, obj, days, *, actual=False, target=TARGET, event='exit'):
        at = self.now+timedelta(days=days)
        portion = Shipment('receipt',Decimal(100),actual=at if actual else None,
            calculated=None if actual else at,status='actual' if actual else 'estimated')
        result = dict(summarize_shipments(100,[portion]),shipments=[portion])
        return record_forecast(obj,policy=self.policy if isinstance(obj,Order) else self.packing_policy,
            target=target,target_event=event,source='order.trade_approval' if isinstance(obj,Order) else 'packing.draft',
            entered_at=self.now,result=result,context={},as_of=self.now,reason='test-centre')[0]

    def grant(self, *permissions):
        for name in permissions:
            app,codename = name.split('.')
            self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label=app,codename=codename))

    def test_current_revision_facets_and_missing(self):
        due,late,done,missing,queued = [self.order() for _ in range(5)]
        self.forecast(due,1)
        self.forecast(due,3)
        self.forecast(late,-2)
        self.forecast(done,-1,actual=True)
        self.forecast(queued,2)
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=queued.pk,reason='test')
        qs = annotated_queryset(self.admin,'order','complete_receipt',{})
        counts = summary(qs,self.today)
        self.assertEqual(counts,{'all':5,'actual':1,'within3':1,'within7':1,
            'overdue':1,'slipped':1,'unknown':2,'queued':1})
        self.assertEqual(set(selected_queryset(qs,{'facet':'unknown'},self.today).values_list('pk',flat=True)),
                         {missing.pk,queued.pk})
        self.assertEqual(selected_queryset(qs,{'facet':'overdue'},self.today).get().pk,late.pk)
        response = self.client.get(self.url,{'facet':'within3','lang':'en'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['page'].paginator.count,1)
        self.assertContains(response,'Scheduling centre')
        self.assertContains(response,'data-scheduling-center-cards')

    def test_empty_facet_keeps_cards_and_filters(self):
        self.order()
        response = self.client.get(self.url,{'facet':'actual','lang':'fa'})
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'data-scheduling-center-cards')
        self.assertContains(response,'نتیجه‌ای وجود ندارد')

    def test_scope_and_no_cross_kind_access(self):
        own = self.order(creator_user=self.viewer)
        other = self.order(creator_user=self.admin)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.grant('workflow.view_workflowforecast','order.view_order')
        response = self.client.get(self.url,{'lang':'en'})
        self.assertEqual(response.status_code,200)
        self.assertEqual([obj.pk for obj in response.context['page'].object_list], [own.pk])
        self.assertEqual(self.client.get(self.url,{'kind':'packing'}).status_code,403)
        self.assertEqual(self.client.get(self.url,{'kind':'packing','export':'xlsx'}).status_code,403)
        response = self.client.get(self.url,{'export':'xlsx','columns':['document'],'lang':'en'})
        self.assertEqual(response.status_code,200)
        rows = list(load_workbook(BytesIO(response.content)).active.values)
        self.assertEqual(rows,[('Document',),(own.order_number,)])
        self.assertNotEqual(own.order_number,other.order_number)

    def test_packing_global_view_and_target_allowlist(self):
        packing = Packing.objects.create(shipment_type='sea',packing_number='PK-13')
        self.forecast(packing,4)
        self.grant('workflow.view_workflowforecast','order.view_packing')
        group,_ = Group.objects.get_or_create(name=Packing.VIEW_ONLY_GROUP)
        self.viewer.groups.add(group)
        self.client.force_login(self.viewer)
        response = self.client.get(self.url,{'kind':'packing','lang':'en'})
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'PK-13')
        self.assertEqual(self.client.get(self.url,{'kind':'packing','milestone':'gio_stage_entry'}).status_code,400)

    def test_export_matches_filters_and_preserves_literal_text(self):
        a,b = self.order(),self.order()
        self.forecast(a,1)
        self.forecast(b,9)
        Order.objects.filter(pk=a.pk).update(order_number='=1+1')
        response = self.client.get(self.url,{'facet':'within3','export':'xlsx',
            'columns':['document','effective','distance'],'lang':'en'})
        self.assertEqual(response.status_code,200)
        sheet = load_workbook(BytesIO(response.content)).active
        self.assertEqual(sheet.max_row,2)
        self.assertEqual(sheet.max_column,3)
        self.assertEqual(sheet['A2'].value,'=1+1')
        self.assertEqual(sheet['A2'].data_type,'s')
        self.assertEqual(sheet['C2'].value,1)
        self.assertEqual(self.client.get(self.url,{'columns':['secret']}).status_code,400)

    def test_read_only_and_invalid_range(self):
        self.order()
        before = (WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count())
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            with CaptureQueriesContext(connection) as queries:
                response = self.client.get(self.url,{'lang':'en'})
        self.assertEqual(response.status_code,200)
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE'))
                             for q in queries.captured_queries))
        self.assertEqual(before,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count()))
        self.assertEqual(self.client.post(self.url).status_code,405)
        self.assertEqual(self.client.get(self.url,{'date_from':'2026-12-02','date_to':'2026-12-01'}).status_code,400)
