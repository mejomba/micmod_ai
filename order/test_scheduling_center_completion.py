"""13C-3B: new criteria, independent authorization, history and snapshot parity."""
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from extra_data.models import Customer, CustomerGroup
from workflow.scheduling.history import record_forecast
from workflow.scheduling.models import WorkflowForecastRefresh
from . import test_scheduling_center_sales as sales_tests
from .gio_planning import scoped_orders
from .models import GIO, GIOItem, Order, Packing, PackingItem
from .milestone_history import choices
from .scheduling_center import document_queryset
from .scheduling_seed import seed_policy
from .scheduling_rules import Shipment, summarize_shipments


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingCentreCompletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        sales_tests.SchedulingCentreSalesTests.setUpTestData.__func__(cls)

    def setUp(self):
        self.url = reverse('order:scheduling.center')
        self.client.force_login(self.viewer)

    def ids(self,**criteria):
        return set(document_queryset(self.viewer,'order',criteria).values_list('pk',flat=True))

    def grant(self,app,code):
        self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label=app,codename=code))
        # Direct queryset calls reuse the fixture user; discard permission caches.
        for key in ('_perm_cache','_user_perm_cache','_group_perm_cache'):
            self.viewer.__dict__.pop(key,None)

    def export(self,**params):
        response = self.client.get(self.url,{'lang':'en','export':'xlsx',**params})
        self.assertEqual(response.status_code,200)
        return list(load_workbook(BytesIO(response.content)).active.values)

    def test_direct_customer_and_current_customer_group_owner(self):
        group = CustomerGroup.objects.create(title='Centre customer owner',current_user=self.admin)
        Customer.objects.filter(pk=self.customer.pk).update(customer_group=group)
        direct = Order.objects.create(item=self.item,quantity=10,creator_user=self.viewer,customer_party_id=self.customer)
        self.assertEqual(self.ids(customer=str(self.customer.sepidar_party_id)),{direct.pk,self.shared.pk,self.direct.pk})
        self.assertEqual(self.ids(customer_owner=self.admin.username),{direct.pk,self.shared.pk,self.direct.pk})
        self.assertEqual(self.ids(customer_owner=self.viewer.username),set())
        self.assertEqual(self.ids(customer_owner=self.admin.username,factor_id=self.invoice.pk),{self.shared.pk})
        self.assertEqual(self.ids(customer_owner=self.admin.username,sales_creator=self.viewer.username),{self.shared.pk,self.direct.pk})
        self.assertEqual(self.ids(customer=str(self.hidden_customer.sepidar_party_id)),set())
        response = self.client.get(self.url,{'kind':'invoice','customer_owner':self.admin.username})
        self.assertEqual(response.context['page'].paginator.count,1)
        lookup = self.client.get(self.url,{'lookup':'customer','term':str(self.customer.sepidar_party_id)})
        self.assertEqual([x['value'] for x in lookup.json()['results']],[str(self.customer.sepidar_party_id)])

    def test_customer_column_does_not_expose_hidden_claim(self):
        rows = self.export(factor_id=self.invoice.pk,columns=['document','customers'])
        self.assertEqual(rows,[('Document','Permitted related customers'),(self.shared.order_number,self.customer.title)])
        self.assertNotIn(self.hidden_customer.title,str(rows))
        self.client.force_login(self.admin)
        rows = self.export(search=str(self.shared.pk),columns=['document','customers'])
        names = next(row[1] for row in rows[1:] if row[0]==self.shared.order_number)
        self.assertEqual(set(names.split('؛ ')),{self.customer.title,self.hidden_customer.title})

    def test_gio_and_packing_filters_require_independent_access(self):
        gio = GIO.objects.create(gio_date=timezone.localdate(),creator_user=self.viewer)
        hidden_gio = GIO.objects.create(gio_date=timezone.localdate(),creator_user=self.admin)
        pack = Packing.objects.create(shipment_type='sea',creator_user=self.viewer)
        GIOItem.objects.create(order=self.shared,gio=gio,quantity=10)
        GIOItem.objects.create(order=self.shared,gio=hidden_gio,quantity=10)
        GIOItem.objects.create(order=self.hidden_order,gio=gio,quantity=1)
        PackingItem.objects.create(order=self.shared,packing=pack,quantity=10)
        self.assertEqual(self.ids(gio_id=gio.pk),set())
        self.assertEqual(self.ids(packing_id=pack.pk),set())
        self.grant('order','view_gio')
        self.grant('order','view_packing')
        self.assertEqual(self.ids(gio_id=gio.pk),{self.shared.pk})
        self.assertEqual(self.ids(gio_id=hidden_gio.pk),set())
        self.assertEqual(self.ids(packing_id=pack.pk),set())
        group,_ = Group.objects.get_or_create(name=Packing.VIEW_ONLY_GROUP)
        self.viewer.groups.add(group)
        self.assertEqual(self.ids(gio_id=gio.pk,packing_id=pack.pk),{self.shared.pk})
        self.assertEqual(self.export(gio_id=gio.pk,packing_id=pack.pk,columns=['document']),
                         [('Document',),(self.shared.order_number,)])
        GIOItem.objects.filter(gio=gio).update(is_deleted=True)
        self.assertEqual(self.ids(gio_id=gio.pk),set())
        Packing.objects.filter(pk=pack.pk).update(is_deleted=True)
        self.assertEqual(self.ids(packing_id=pack.pk),set())

    def test_lifecycle_and_saved_filter_are_read_only(self):
        closed = Order.objects.create(item=self.item,quantity=10,creator_user=self.viewer,is_over=True)
        cancelled = Order.objects.create(item=self.item,quantity=10,creator_user=self.viewer,cancel=True)
        sales_cancelled = Order.objects.create(item=self.item,quantity=10,creator_user=self.viewer,sales_admin_cancel=True)
        Order.objects.create(item=self.item,quantity=10,creator_user=self.admin,cancel=True)
        Order.objects.create(item=self.item,quantity=10,creator_user=self.viewer,cancel=True,is_bazar=True)
        self.assertEqual(self.ids(lifecycle='closed'),{closed.pk})
        self.assertNotIn(closed.pk,self.ids(lifecycle='open'))
        self.assertEqual(self.ids(lifecycle='cancelled'),{cancelled.pk,sales_cancelled.pk})
        self.assertNotIn(cancelled.pk,self.ids())
        self.assertFalse(scoped_orders(self.viewer).filter(pk=cancelled.pk).exists())
        self.assertEqual(self.client.get(self.url,{'lifecycle':'cancelled','trade_view':'gio_ready'}).status_code,400)
        self.assertEqual(self.client.get(self.url,{'lifecycle':'cancelled','columns':['gio_capacity']}).status_code,400)
        rows = self.export(lifecycle='cancelled',columns=['document','lifecycle_state'])
        self.assertEqual(set(rows[1:]),{(cancelled.order_number,'Cancelled'),(sales_cancelled.order_number,'Cancelled')})
        action = self.client.post(reverse('order:scheduling.saved_views'),{'action':'create','name':'Cancelled orders',
            'kind':'order','lang':'en','query':'kind=order&milestone=complete_receipt&lifecycle=cancelled&columns_selected=1&columns=document&columns=lifecycle_state'},
            HTTP_ACCEPT='application/json')
        self.assertEqual(action.status_code,200)
        from .models import SchedulingSavedView
        view = SchedulingSavedView.objects.get(owner=self.viewer,name='Cancelled orders')
        applied = self.client.get(self.url,{'saved_view':view.pk,'_fragment':'1','lang':'en'})
        self.assertEqual(applied.status_code,200)
        self.assertEqual(applied.context['page'].paginator.count,2)

    def receipt(self,obj,portions,key='complete_receipt'):
        policy = seed_policy('order',user=self.admin,publish=True)[0]
        now = timezone.now()
        target,event = choices('order',False)[key]['target']
        result = dict(summarize_shipments(obj.final_quantity,portions),shipments=portions)
        return record_forecast(obj,policy=policy,target=target,target_event=event,
            source='order.trade_approval',entered_at=now,result=result,context={},as_of=now,reason='test-completion')[0]

    def test_receipt_snapshot_and_cancelled_prediction(self):
        now = timezone.now()
        self.receipt(self.shared,[Shipment('arrived',Decimal(60),actual=now-timedelta(days=1),status='actual'),
                                  Shipment('future',Decimal(140),calculated=now+timedelta(days=2),status='estimated')])
        params = dict(factor_id=self.invoice.pk,milestone='gio_stage_entry',
                      columns=['document','receipt_snapshot_received','receipt_snapshot_remaining'])
        self.assertEqual(self.export(**params)[1],(self.shared.order_number,60,140))
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=self.shared.pk,reason='test')
        self.assertEqual(self.export(**params)[1],(self.shared.order_number,None,None))
        WorkflowForecastRefresh.objects.filter(workflow_key='order',object_id=self.shared.pk).delete()
        Order.objects.filter(pk=self.shared.pk).update(quantity=201)
        self.assertEqual(self.export(**params)[1],(self.shared.order_number,None,None))
        Order.objects.filter(pk=self.shared.pk).update(cancel=True)
        page = self.client.get(self.url,{'lifecycle':'cancelled','facet':'within7','lang':'en'})
        self.assertEqual(page.status_code,200)
        self.assertEqual(page.context['page'].paginator.count,0)
        rows = self.export(lifecycle='cancelled',columns=['document','effective','ms_complete_receipt'])
        self.assertEqual(rows[1],(self.shared.order_number,'—','Cancelled'))
