from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.test import TestCase, SimpleTestCase, override_settings
from django.template.loader import render_to_string
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from extra_data.models import Item, PurchaseGroup, ItemStockSummary
from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from factor.services.supply_schedule_read import load_invoice_supply, stored_completion, order_evidence
from micmod_base.models import Month, SaleType
from micmod_base.base import Currency
from order.models import Order, OrderBazar, WhReserve, Packing, PackingItem, PackingSepidarTransfer, PackingSepidarTransferItem
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from order.scheduling_seed import seed_policy
from order.scheduling_rules import Shipment, summarize_shipments, TARGET
from workflow.scheduling.history import record_forecast


class EvidenceTests(SimpleTestCase):
    def test_supply_summary_has_no_separator_and_reserves_row_id_space(self):
        placeholder = render_to_string("factor/partial/supply_schedule_placeholder.html", {
            "supply_line": SimpleNamespace(pk=123, factor_id=456),
            "perms": {"factor": {"view_factor": True}},
        })
        self.assertIn("padding-right: 5rem;", placeholder)
        self.assertIn('data-invoice-supply="123"', placeholder)
        for fa in (True, False):
            with self.subTest(fa=fa):
                fragment = render_to_string("factor/partial/supply_schedule_result.html", {
                    "fa": fa, "summary": {"status": "Ready"},
                })
                self.assertNotIn("border-top", fragment)
                self.assertIn("<details>", fragment)
                self.assertIn('<summary class="cursor-pointer">', fragment)
                self.assertIn("</details>", fragment)

    def test_hover_summary_keeps_open_and_keyboard_states_accessible(self):
        fragment = render_to_string("factor/partial/supply_schedule_script.html")
        self.assertIn("@media (hover: hover) and (pointer: fine)", fragment)
        self.assertIn(".invoice-supply-row:not(:hover) > [data-invoice-supply]", fragment)
        self.assertIn(":not(:has(details[open], :focus-visible))", fragment)
        self.assertIn("position: absolute;", fragment)
        self.assertIn("clip-path: inset(50%);", fragment)
        reason = render_to_string("factor/partial/supply_schedule_result.html", {
            "fa": True, "reason": "Not available",
        })
        self.assertIn('tabindex="0"', reason)

    def test_stored_forecast_requires_full_current_coverage(self):
        today = timezone.localdate()
        end = today + timedelta(days=7)
        f = SimpleNamespace(forecast_status='estimated', actual_at=None,
            effective_estimated_at=end, context_snapshot={'result':{
            'allocation_discrepancy':False,'received_quantity':'30','remaining_quantity':'70',
            'shipments':[{'quantity':'30','actual':today.isoformat()},
                         {'quantity':'70','calculated':end.isoformat(),'status':'estimated'}]}})
        self.assertEqual(stored_completion(f,Decimal(100),Decimal(30),today),(end,'order_complete_receipt'))
        self.assertIsNone(stored_completion(f,Decimal(100),Decimal(20),today)[0])
        self.assertIsNone(stored_completion(f,Decimal(100),Decimal(30),today,queued=True)[0])
        self.assertIsNone(stored_completion(f,Decimal(100),Decimal(30),end+timedelta(days=1))[0])
        f.context_snapshot['result']['allocation_discrepancy'] = True
        self.assertIsNone(stored_completion(f,Decimal(100),Decimal(30),today)[0])

    def test_shared_order_receipt_is_not_attributed_automatically(self):
        o = SimpleNamespace(pk=1,is_deleted=False,cancel=False,sales_admin_cancel=False,
                            is_wh=False,is_bazar=False,final_quantity=100,item_trade_id=None,item_id=1)
        def claim(qty, actual=None):
            return SimpleNamespace(quantity=qty,wh_receipt_quantity=actual,wh_code=2,
                                   wh_reserve_id=None,order_id=1,order_bazar_id=None,
                                   fi=SimpleNamespace(goods_code_id=1))
        self.assertEqual(order_evidence(o,'foreign',[claim(50),claim(50)],Decimal(30),stockref=2)[3],
                         'order_coverage_unknown')
        self.assertIsNone(order_evidence(o,'foreign',[claim(50,30),claim(50)],Decimal(30),stockref=2)[3])
        self.assertEqual(order_evidence(o,'foreign',[claim(50,30),claim(50,30)],Decimal(30),stockref=2)[3],
                         'order_claim_conflict')


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class InvoiceSupplyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_superuser(username='phase12a-admin',password='test-password')
        cls.viewer = User.objects.create_user(username='phase12a-viewer',password='test-password')
        cls.viewer.user_permissions.add(Permission.objects.get(content_type__app_label='factor',codename='view_factor'))
        cls.currency = Currency.objects.create(title='Rial',title_en='Rial')
        month = Month.objects.create(title='Cash',month=0)
        cls.sale = SaleType.objects.create(number=1,title='Cash',month=month,currency=cls.currency)
        group = PurchaseGroup.objects.create(title='phase12a')
        cls.item = Item(part_number='phase12a-pn',sku='123456',purchase_group=group,sepidar_id_0=123)
        Item.objects.bulk_create([cls.item])
        cls.factor = Factor.objects.create(is_safe=True,sale_type=cls.sale,currency_ref=cls.currency,creator_user=cls.admin)
        cls.other = Factor.objects.create(is_safe=True,sale_type=cls.sale,currency_ref=cls.currency,creator_user=cls.viewer)

    def line(self, qty, factor=None):
        factor = factor or self.factor
        return FactorItem.objects.create(factor=factor,goods_code=self.item,quantity=qty,creator_user=factor.creator_user)

    def result(self, line):
        return load_invoice_supply(line.factor,self.admin,[line.pk])[line.pk]['result']

    def warehouse(self, line, qty, actual=None, **extra):
        code = settings.SEPIDAR_CONST_DATA['central_wh_id']
        wh = WhReserve.objects.create(item=self.item,sepidar_wh_code=code,quantity=qty,creator_user=self.admin)
        return FactorItemSupplyLocation.objects.create(fi=line,wh_reserve=wh,quantity=qty,
                                                        wh_receipt_quantity=actual,wh_code=code,**extra)

    def stock(self, qty):
        config = settings.SEPIDAR_CONST_DATA
        return ItemStockSummary.objects.create(item=self.item,stockref=config['central_wh_id'],
                                              fiscalyearref=config['fiscalyearref'],quantity=qty)

    def test_only_reserved_stock_counts_and_competing_claims_must_fit(self):
        line = self.line(100)
        self.stock(1000)
        self.assertEqual(self.result(line).confirmed,0)
        self.warehouse(line,40)
        self.assertEqual(self.result(line).confirmed,40)
        self.warehouse(self.line(980,self.other),980)
        self.assertEqual(self.result(line).status,'discrepancy')

    def test_converted_partial_reserve_does_not_count_twice(self):
        line = self.line(100)
        self.stock(30)
        bazar = OrderBazar.objects.create(item=self.item,quantity=100,creator_user=self.admin)
        self.warehouse(line,100,actual=30,original_source_type='bazar_order',original_source_id=bazar.pk)
        r = self.result(line)
        self.assertEqual((r.confirmed,r.remaining,r.unknown),(30,70,70))
        self.assertEqual(r.sources['market']['allocated'],0)
        self.assertIsNone(r.complete_date)

    def test_missing_stock_and_cancelled_reserve(self):
        line = self.line(100)
        allocation = self.warehouse(line,100)
        self.assertEqual(self.result(line).confirmed,0)
        self.stock(100)
        WhReserve.objects.filter(pk=allocation.wh_reserve_id).update(cancel=True)
        self.assertEqual(self.result(line).status,'discrepancy')

    def test_foreign_partial_receipt_only_counts_attributed_share(self):
        a,b = self.line(50),self.line(50,self.other)
        order = Order.objects.create(item=self.item,quantity=100,creator_user=self.admin)
        code = settings.SEPIDAR_CONST_DATA['central_wh_id']
        claim = FactorItemSupplyLocation.objects.create(fi=a,order=order,quantity=50,wh_code=code)
        FactorItemSupplyLocation.objects.create(fi=b,order=order,quantity=50,wh_code=code)
        packing = Packing.objects.create(shipment_type='air')
        row = PackingItem.objects.create(packing=packing,order=order,quantity=100)
        transfer = PackingSepidarTransfer.objects.create(packing=packing,transfer_type='normal',
            source_stock_ref=91,destination_stock_ref=code,status='success',receipt_id=501,sent_at=timezone.now())
        PackingSepidarTransferItem.objects.create(transfer=transfer,packing_item=row,item_ref=123,quantity=30)
        self.assertEqual(self.result(a).confirmed,0)
        self.assertEqual(self.result(b).confirmed,0)
        FactorItemSupplyLocation.objects.filter(pk=claim.pk).update(wh_receipt_quantity=30)
        self.assertEqual(self.result(a).confirmed,30)
        self.assertEqual(self.result(b).confirmed,0)
        self.assertIsNone(self.result(a).complete_date)

    def test_ajax_permissions_language_and_read_only(self):
        line,other = self.line(100),self.line(100,self.other)
        self.client.force_login(self.viewer)
        url = reverse('factor:invoice_supply_schedule',args=[self.factor.pk])
        self.assertEqual(self.client.get(url,{'ids':line.pk}).status_code,404)
        own_url = reverse('factor:invoice_supply_schedule',args=[self.other.pk])
        self.assertEqual(self.client.get(own_url,{'ids':'bad'}).status_code,400)
        self.assertEqual(self.client.post(own_url,{'ids':other.pk}).status_code,405)
        before = (WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count(),FactorItemSupplyLocation.objects.count())
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            response = self.client.get(own_url,{'ids':f'{other.pk},{line.pk}','lang':'en'})
        self.assertEqual(response.status_code,200)
        fragments = response.json()['rows']
        self.assertEqual(set(fragments),{str(other.pk)})
        self.assertIn('Unknown',fragments[str(other.pk)])
        fa = self.client.get(own_url,{'ids':other.pk,'lang':'fa'}).json()['rows'][str(other.pk)]
        self.assertIn('نامشخص',fa)
        self.assertIn('no-store',response['Cache-Control'])
        self.assertEqual(before,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count(),FactorItemSupplyLocation.objects.count()))

    def test_batch_does_not_query_each_line(self):
        self.stock(1000)
        lines = [self.line(10) for _ in range(12)]
        for line in lines:
            self.warehouse(line,10)
        with CaptureQueriesContext(connection) as single:
            load_invoice_supply(self.factor,self.admin,[lines[0].pk])
        with CaptureQueriesContext(connection) as multiple:
            result = load_invoice_supply(self.factor,self.admin,[line.pk for line in lines])
        self.assertEqual(len(result),12)
        self.assertTrue(all(entry['result'].confirmed==10 for entry in result.values()))
        self.assertLessEqual(len(multiple),len(single)+1)
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE')) for q in multiple.captured_queries))

    def save_forecast(self, order, days):
        policy, _ = seed_policy('order',user=self.admin,publish=True)
        now = timezone.now()
        shipments = [Shipment('remaining',Decimal(str(order.final_quantity)),
                              calculated=now+timedelta(days=days),status='estimated')]
        result = dict(summarize_shipments(order.final_quantity,shipments),shipments=shipments)
        forecast, _ = record_forecast(order,policy=policy,target=TARGET,
            source='order.trade_approval',entered_at=now,result=result,context={},
            as_of=now,reason='test-invoice-supply')
        return forecast

    def test_multi_source_current_revision_and_queue(self):
        line = self.line(1000)
        self.stock(400)
        self.warehouse(line,400)
        orders = [Order.objects.create(item=self.item,quantity=300,creator_user=self.admin)
                  for _ in range(2)]
        for order in orders:
            FactorItemSupplyLocation.objects.create(fi=line,order=order,quantity=300)
        old = self.save_forecast(orders[0],1)
        current = self.save_forecast(orders[0],3)
        latest = self.save_forecast(orders[1],7)
        old.refresh_from_db()
        self.assertFalse(old.is_current)
        self.assertNotEqual(old.pk,current.pk)
        r = self.result(line)
        self.assertEqual((r.confirmed,r.remaining,r.unknown),(400,600,0))
        self.assertEqual((r.next_quantity,r.next_date,r.complete_date),
                         (300,timezone.localdate(current.effective_estimated_at),
                          timezone.localdate(latest.effective_estimated_at)))
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=orders[1].pk,reason='test')
        r = self.result(line)
        self.assertEqual(r.unknown,300)
        self.assertIsNone(r.complete_date)

    def test_market_order_without_forecast_and_posted_invoice(self):
        line = self.line(100)
        code = settings.SEPIDAR_CONST_DATA['central_wh_id']
        bazar = OrderBazar.objects.create(item=self.item,quantity=100,creator_user=self.admin)
        FactorItemSupplyLocation.objects.create(fi=line,order_bazar=bazar,quantity=100,wh_code=code)
        self.assertEqual(self.result(line).confirmed,0)
        self.assertIsNone(self.result(line).complete_date)
        Factor.objects.filter(pk=self.factor.pk).update(sepidar_id=1234)
        self.factor.refresh_from_db()
        entry = load_invoice_supply(self.factor,self.admin,[line.pk])[line.pk]
        self.assertEqual(entry['reason'],'posted_invoice')
        self.assertIsNone(entry['result'])
