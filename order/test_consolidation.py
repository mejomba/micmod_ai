"""Phase 11C regression tests for live versus conditional consolidation."""
import re
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.test import TestCase, SimpleTestCase, override_settings
from django.test.html import Element, parse_html
from django.test.utils import CaptureQueriesContext
from django.template.loader import get_template
from django.urls import reverse
from django.utils import timezone

from _keenthemes.libs.theme import KTTheme
from extra_data.models import Brand, Item, ItemWeight, PurchaseGroup
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .consolidation import compare
from .gio_planning import GIO_STAGE, ready_orders
from .models import Order, GIO, GIOItem, Packing, PackingItem
from .packing_planning import packing_capacity_queryset
from .scheduling_seed import seed_policy

GIO_TARGET='order.payment_gio'
FIRST='order.first_packing_readiness'
FULL='order.full_packing_readiness'


class ConsolidationArithmeticTests(SimpleTestCase):
    def setUp(self):
        self.today=date(2026,11,30)

    def row(self,pk,**kwargs):
        row=dict(pk=pk,plan_supplier_id=1,supplier_name='Supplier',
            brand_id=None,plan_brand_title=None,transportation_method='air',
            plan_unit_weight=0.25,packing_ready_quantity=20,future_quantity=40,
            packing_problem=False,active_gio=60,active_packing=40,
            validator_gio=60,validator_packed=40,effective_quantity=100,
            first_day=None,full_day=self.today+timedelta(days=3))
        row.update(kwargs)
        return row

    def test_partial_counts_once_and_weights_are_disjoint(self):
        rows=[self.row(1),self.row(2,plan_unit_weight=None)]
        total,groups,deadline=compare(rows,'packing',self.today,3,'supplier')
        self.assertEqual((total.ready_orders,total.added_orders,total.distinct_orders,total.overlap_orders),(2,2,2,2))
        self.assertEqual((total.ready_qty,total.added_qty,total.combined_qty),(40,80,120))
        self.assertEqual((total.ready_known_weight,total.added_known_weight,total.combined_known_weight),(5,10,15))
        self.assertEqual((total.ready_missing,total.added_missing,total.missing_rows),(1,1,1))
        self.assertEqual(groups[0]['totals'],total)
        self.assertEqual(deadline,self.today+timedelta(days=3))

    def test_unknown_invalid_and_explicit_zero_weights(self):
        rows=[self.row(1,plan_unit_weight=None),self.row(2,plan_unit_weight=-1),
              self.row(3,plan_unit_weight=float('nan')),self.row(4,plan_unit_weight=0)]
        total,_,_=compare(rows[:3],'packing',self.today,3,'brand')
        self.assertIsNone(total.ready_known_weight)
        self.assertIsNone(total.added_known_weight)
        self.assertIsNone(total.combined_known_weight)
        self.assertEqual(total.missing_rows,3)
        total,_,_=compare(rows,'packing',self.today,3,'brand')
        self.assertEqual(total.combined_known_weight,0)
        self.assertEqual(total.missing_rows,3)

    def test_first_event_never_invents_unregistered_quantity(self):
        first=self.today+timedelta(days=1)
        later=self.today+timedelta(days=5)
        rows=[self.row(1,packing_ready_quantity=0,future_quantity=60,first_day=first,full_day=later),
              self.row(2,packing_ready_quantity=0,future_quantity=100,active_gio=0,active_packing=0,
                       validator_gio=0,validator_packed=0,first_day=first,full_day=None)]
        total,_,_=compare(rows,'packing',self.today,3,'supplier')
        self.assertEqual((total.ready_qty,total.added_qty,total.excluded_qty),(0,20,140))
        self.assertEqual((total.unknown_orders,total.later_orders),(1,1))
        total,_,_=compare(rows,'packing',self.today,5,'supplier')
        self.assertEqual(total.added_qty,60)

    def test_group_by_identity_not_supplier_label(self):
        rows=[self.row(1),self.row(2,plan_supplier_id=2),self.row(3,plan_supplier_id=None,supplier_name=None)]
        total,groups,_=compare(rows,'packing',self.today,3,'supplier')
        self.assertEqual(len(groups),3)
        self.assertEqual(sum(g['totals'].added_qty for g in groups),total.added_qty)


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class ConsolidationIntegrationTests(TestCase):
    def setUp(self):
        self.admin=get_user_model().objects.create_superuser(username='consolidation_admin',password=None)
        self.client.force_login(self.admin)
        self.client.cookies['portal_scheduling_language']='en'
        self.today=timezone.localdate()
        self.ct=ContentType.objects.get_for_model(Order)
        self.gio_url=reverse('order:quick_gio.consolidation')
        self.packing_url=reverse('order:quick_packing.consolidation')
        self.policy=None

    def order(self,stage=GIO_STAGE,**kwargs):
        order=Order.objects.create(quantity=100,creator_user=self.admin,**kwargs)
        event=WorkFlow.objects.create(content_type=self.ct,object_id=order.pk,state=stage,
            current_state_name=stage,wf_status=3,to_user=self.admin)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        order.refresh_from_db()
        return order

    def allocate(self,order,gio,packed=0,manual=None):
        document=GIO.objects.create(gio_date=self.today,manual_weight_kg=manual)
        GIOItem.objects.create(order=order,gio=document,quantity=gio)
        if packed:
            PackingItem.objects.create(order=order,packing=Packing.objects.create(shipment_type='air'),quantity=packed)
        return document

    def forecast(self,order,target,days,status='provisional',observed=False):
        if self.policy is None:
            self.policy,_=seed_policy('order',user=self.admin,publish=True)
        when=timezone.now()+timedelta(days=days)
        return WorkflowForecast.objects.create(content_type=self.ct,object_id=order.pk,
            policy=self.policy,policy_version=self.policy.version,target_stage=target,target_event='entry',
            source_stage=GIO_TARGET,as_of=timezone.now(),forecast_status=status,
            forecast_source='calculated',effective_estimated_at=when,calculated_estimated_at=when,
            initial_estimated_at=when,context_snapshot={'result':{'ready_now':observed}})

    def items(self):
        group=PurchaseGroup.objects.create(title='Consolidation test')
        sale,trade=Item.objects.bulk_create([
            Item(sku='C-SALE',part_number='C-SALE',purchase_group=group),
            Item(sku='C-TRADE',part_number='C-TRADE',purchase_group=group)])
        ItemWeight.objects.create(sku=sale,weight=0.1,creator_user=self.admin)
        ItemWeight.objects.create(sku=trade,weight=0.25,creator_user=self.admin)
        return sale,trade

    def test_gio_horizon_excludes_overdue_unknown_cancelled_and_deleted(self):
        sale,trade=self.items()
        ready=self.order(item=sale,item_trade=trade,transportation_method='air')
        self.allocate(ready,30)
        upcoming=self.order('تایید بازرگانی',item=trade,transportation_method='air')
        self.forecast(upcoming,GIO_TARGET,3)
        overdue=self.order('تایید بازرگانی',transportation_method='air')
        self.forecast(overdue,GIO_TARGET,-1)
        self.order('تایید بازرگانی',transportation_method='air')
        later=self.order('تایید بازرگانی',transportation_method='air')
        self.forecast(later,GIO_TARGET,4)
        self.order(cancel=True,transportation_method='air')
        deleted=self.order(transportation_method='air')
        Order.objects.filter(pk=deleted.pk).update(is_deleted=True)
        response=self.client.get(self.gio_url,{'days':3,'group':'transport','transport':'air'})
        self.assertEqual(response.status_code,200)
        total=response.context['total']
        self.assertEqual((total.ready_orders,total.added_orders,total.distinct_orders),(1,1,2))
        self.assertEqual((total.ready_qty,total.added_qty),(70,100))
        self.assertEqual((total.ready_known_weight,total.added_known_weight),(Decimal('17.5'),25))
        self.assertEqual((total.overdue_orders,total.unknown_orders,total.later_orders),(1,1,1))
        self.assertEqual(total.excluded_qty,300)
        self.assertEqual(len(response.context['page']),1)
        # Operational eligibility is broader than physical-stage planning.
        self.assertEqual(ready_orders(self.admin).count(),5)
        self.assertEqual(self.client.get(self.gio_url,{'days':2}).context['total'].added_qty,0)

    def test_packing_partial_full_date_and_existing_gio_manual_weight(self):
        sale,trade=self.items()
        order=self.order(item=sale,item_trade=trade)
        gio=self.allocate(order,60,40,manual=Decimal('123.456'))
        self.forecast(order,FIRST,-1,status='estimated',observed=True)
        self.forecast(order,FULL,3)
        total=self.client.get(self.packing_url,{'days':3}).context['total']
        self.assertEqual((total.ready_qty,total.added_qty,total.combined_qty),(20,40,60))
        self.assertEqual((total.ready_known_weight,total.added_known_weight),(5,10))
        self.assertEqual((total.ready_orders,total.added_orders,total.distinct_orders),(1,1,1))
        self.assertEqual(gio.get_weight_summary().effective_weight_kg,Decimal('123.456'))
        self.assertEqual(gio.get_weight_summary().calculated_weight_kg,15)
        self.assertEqual(packing_capacity_queryset(Order.objects.all()).get(pk=order.pk).packing_ready_quantity,20)
        self.assertEqual(self.client.get(self.packing_url,{'days':2}).context['total'].added_qty,0)

    def test_packing_first_only_and_stale_ready_observation(self):
        order=self.order('تایید بازرگانی')
        self.allocate(order,60,40)
        self.forecast(order,FIRST,1)
        self.forecast(order,FULL,5)
        stale=self.order('تایید بازرگانی')
        self.allocate(stale,60)
        self.forecast(stale,FIRST,1,status='estimated',observed=True)
        first_only=self.order('تایید بازرگانی')
        self.forecast(first_only,FIRST,1)
        response=self.client.get(self.packing_url,{'days':3})
        self.assertEqual(response.status_code,200)
        total=response.context['total']
        self.assertEqual((total.ready_qty,total.added_qty,total.excluded_qty),(0,20,240))
        self.assertEqual(total.unknown_orders,2)
        self.assertIsNone(total.added_known_weight)
        self.assertEqual(total.added_missing,1)

    def test_brand_group_and_filters_and_missing_weight(self):
        b1=Brand.objects.create(title='Consolidation A')
        b2=Brand.objects.create(title='Consolidation B')
        self.order(brand=b1,transportation_method='air')
        self.order(brand=b2,transportation_method='sea')
        self.order(transportation_method='air')
        response=self.client.get(self.gio_url,{'group':'brand'})
        self.assertEqual(response.status_code,200)
        self.assertEqual({r['name'] for r in response.context['page']},{b1.title,b2.title,'Unknown'})
        response=self.client.get(self.gio_url,{'group':'brand','brand':'Consolidation A','transport':'air'})
        self.assertEqual(response.context['total'].ready_qty,100)
        self.assertEqual(response.context['total'].missing_rows,1)
        self.assertIsNone(response.context['total'].ready_known_weight)

    def test_read_only_invalid_permissions_and_query_count(self):
        self.order()
        def counts():
            return tuple(model.objects.count() for model in
                (Order,GIO,GIOItem,Packing,PackingItem,WorkflowForecast,WorkflowForecastRefresh))
        before=counts()
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculated')):
            with CaptureQueriesContext(connection) as small:
                response=self.client.get(self.gio_url)
            self.assertEqual(response.status_code,200)
            self.assertEqual(counts(),before)
            for _ in range(20):
                self.order()
            before=counts()
            with CaptureQueriesContext(connection) as large:
                response=self.client.get(self.gio_url)
            self.assertEqual(response.status_code,200)
            self.assertLessEqual(len(large),len(small)+2)
            self.assertEqual(counts(),before)
        for url in (self.gio_url,self.packing_url):
            self.assertEqual(self.client.get(url,{'days':91}).status_code,400)
            self.assertEqual(self.client.get(url,{'group':'origin'}).status_code,400)
            self.assertEqual(self.client.post(url).status_code,405)
        self.client.force_login(get_user_model().objects.create_user(username='consolidation_denied'))
        for url in (self.gio_url,self.packing_url):
            self.assertEqual(self.client.get(url).status_code,403)

    def test_panels_outside_operational_layouts(self):
        packing=get_template('order/packing/quick_packing_create.html').template.source
        self.assertRegex(packing,r"</aside>\s*</div>\s*{% if show_packing_planning %}.*?%}\s*{% include 'order/consolidation/panel.html'")

        for attribute in ('htmlAttributes', 'htmlClasses', 'javascriptFiles', 'cssFiles',
                          'vendorFiles', 'modeSwitchEnabled', 'modeDefault', 'direction'):
            self.addCleanup(setattr, KTTheme, attribute, getattr(KTTheme, attribute))

        def elements(node):
            for child in node.children:
                if isinstance(child, Element):
                    yield child
                    yield from elements(child)

        def visible_text(node):
            return ''.join(visible_text(child) if isinstance(child, Element) else child
                           for child in node.children)

        viewer = get_user_model().objects.create_user(username='consolidation_order_viewer')
        viewer.user_permissions.add(Permission.objects.get(
            content_type__app_label='order', codename='view_order',
        ))
        panel_ids = ['gio-planning', 'gio-consolidation']
        explanations = (
            (
                'ثبت GIO از مرحله تایید بازرگانی مجاز است؛ این مجوز به معنای آمادگی کالا برای پکینگ نیست.',
                'GIO registration is allowed from Trade approval; this does not mean the goods are ready for Packing.',
            ),
            (
                'جدول برنامه‌ریزی زیر فعلاً تاریخ مرحله پرداخت / PACKING / GIO را نشان می‌دهد؛ '
                'مجوز ثبت در جدول انتخاب بالا مستقل است.',
                'The planning table below still shows the Payment / PACKING / GIO stage timing; '
                'registration eligibility is independent in the picker above.',
            ),
        )
        for user, lang, can_plan in (
            (self.admin, 'fa', True), (self.admin, 'en', True), (viewer, 'en', False),
        ):
            with self.subTest(user=user.username, lang=lang):
                self.client.force_login(user)
                # Clear any layout left by another request, including the previous subtest.
                KTTheme.init()
                self.assertNotIn('body', KTTheme.htmlAttributes)
                response = self.client.get(reverse('order:quick_gio'), {'lang': lang})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'id="kt_app_body"', count=1)
                self.assertIs(response.context['gio_can_plan'], can_plan)
                workspace = re.search(
                    r'<main\b[^>]*\bid="gio-workspace"[^>]*>.*?</main>',
                    response.content.decode(response.charset), re.DOTALL,
                )
                self.assertIsNotNone(workspace)
                workspace_elements = list(elements(parse_html(workspace[0])))
                editor, = [node for node in workspace_elements
                           if dict(node.attributes).get('id') == 'gio-stage-editor']
                grid, = [node for node in editor.children if isinstance(node, Element)
                         and 'gio-layout' in dict(node.attributes).get('class', '').split()]
                panels = [node for node in workspace_elements
                          if dict(node.attributes).get('id') in panel_ids]
                self.assertEqual([dict(node.attributes)['id'] for node in panels],
                                 panel_ids if can_plan else [])
                for panel_id in panel_ids:
                    self.assertContains(response, f'id="{panel_id}"', count=int(can_plan))
                for panel in panels:
                    self.assertTrue(any(child is panel for child in editor.children))
                    self.assertGreater(editor.children.index(panel), editor.children.index(grid))

                editor_elements = list(elements(editor))
                for index, (fa_text, en_text) in enumerate(explanations):
                    matches = [node for node in editor_elements
                               if dict(node.attributes).get('data-plan-en') == en_text]
                    self.assertEqual(len(matches), int(index == 0 or can_plan))
                    for message in matches:
                        self.assertEqual(dict(message.attributes).get('data-plan-fa'), fa_text)
                        self.assertEqual(visible_text(message), fa_text if lang == 'fa' else en_text)
