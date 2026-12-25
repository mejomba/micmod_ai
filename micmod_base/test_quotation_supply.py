from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.template.loader import get_template, render_to_string
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from extra_data.models import Item, ItemStockSummary, PurchaseGroup
from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from inquiry.models import InquiryResultVariant, PriceInquiryResult
from micmod_base.base import Currency
from micmod_base.models import Month, Quotation, QuotationItem, SaleType
from micmod_base.quotation_supply_read import load_quotation_supply
from order.models import GIO, Order, OrderBazar, Packing, WhReserve
from order.scheduling_rules import Shipment, TARGET, summarize_shipments
from order.scheduling_seed import seed_policy
from transportation.models import TradeTransportationMethod
from workflow.scheduling.history import record_forecast
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh


class QuotationSupplyPresentationTests(SimpleTestCase):
    def test_summary_is_always_visible_and_details_are_collapsed(self):
        row = get_template('micmod-base/quotation/item3.html').template.source
        self.assertNotIn('invoice-supply-row', row)
        self.assertIn('micmod-base/quotation/partial/supply_schedule_placeholder.html', row)
        for fa in (True, False):
            with self.subTest(fa=fa):
                fragment = render_to_string(
                    'micmod-base/quotation/partial/supply_schedule_result.html',
                    {'fa': fa, 'result': {'status': 'Unknown'}})
                self.assertIn('<details>', fragment)
                self.assertIn('<summary class="cursor-pointer">', fragment)
                self.assertNotIn('<details open', fragment)


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class QuotationSupplyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_superuser(username='phase12b-admin',password=None)
        cls.viewer = User.objects.create_user(username='phase12b-viewer')
        cls.viewer.user_permissions.add(Permission.objects.get(
            content_type__app_label='micmod_base',codename='view_quotation'))
        cls.currency = Currency.objects.create(title='Rial',title_en='Rial')
        month = Month.objects.create(title='Cash',month=0)
        cls.sale = SaleType.objects.create(number=1,title='Cash',month=month,currency=cls.currency)
        group = PurchaseGroup.objects.create(title='phase12b')
        cls.item = Item(part_number='phase12b-pn',sku='123456',purchase_group=group,sepidar_id_0=123)
        Item.objects.bulk_create([cls.item])
        cls.quote = Quotation(request_date=timezone.localdate(),sale_type=cls.sale,
                              currency_ref=cls.currency,creator_user=cls.admin)
        cls.other = Quotation(request_date=timezone.localdate(),sale_type=cls.sale,
                              currency_ref=cls.currency,creator_user=cls.viewer)
        Quotation.objects.bulk_create([cls.quote,cls.other])
        cls.variant = InquiryResultVariant.objects.create(title='Foreign',value='foreign',base_group='trade')
        cls.method = TradeTransportationMethod(title='Phase12B air',origin_area='CHN',
            currency_type=cls.currency,fixed_cost=0,variable_cost=0,method='AIR')
        TradeTransportationMethod.objects.bulk_create([cls.method])
        cls.factor = Factor.objects.create(is_safe=True,sale_type=cls.sale,currency_ref=cls.currency,
                                           creator_user=cls.admin,q=cls.quote)

    def line(self, qty=100, quote=None, inquiry=None):
        line = QuotationItem(quotation=quote or self.quote,goods_code=self.item.sku,
                             goods_code_fk=self.item,quantity=qty,selected_price_code=inquiry,
                             creator_user=(quote or self.quote).creator_user)
        QuotationItem.objects.bulk_create([line])
        return line

    def inquiry(self, lead='0', method=True, active=True):
        obj = PriceInquiryResult(sku=self.item,price=10,currency_type=self.currency,
            inquiry_type=self.variant,active=active,lead_time=lead,
            trade_transportation_method=self.method if method else None)
        PriceInquiryResult.objects.bulk_create([obj])
        return obj

    def invoice_line(self, line, qty):
        return FactorItem.objects.create(factor=self.factor,qi=line,goods_code=self.item,
                                        quantity=qty,creator_user=self.admin)

    def reserve(self, fi, qty):
        code = settings.SEPIDAR_CONST_DATA['central_wh_id']
        wh = WhReserve.objects.create(item=self.item,sepidar_wh_code=code,quantity=qty,creator_user=self.admin)
        return FactorItemSupplyLocation.objects.create(fi=fi,wh_reserve=wh,quantity=qty,wh_code=code)

    def stock(self, qty):
        config = settings.SEPIDAR_CONST_DATA
        return ItemStockSummary.objects.create(item=self.item,stockref=config['central_wh_id'],
            fiscalyearref=config['fiscalyearref'],quantity=qty)

    def get(self, line):
        return load_quotation_supply(line.quotation,self.admin,[line.pk])[line.pk]

    def forecast(self, order, days):
        policy, _ = seed_policy('order',user=self.admin,publish=True)
        now = timezone.now()
        shipments = [Shipment('remaining',Decimal(str(order.final_quantity)),
                              calculated=now+timedelta(days=days),status='estimated')]
        result = dict(summarize_shipments(order.final_quantity,shipments),shipments=shipments)
        forecast, _ = record_forecast(order,policy=policy,target=TARGET,
            source='order.trade_approval',entered_at=now,result=result,context={},
            as_of=now,reason='test-quotation-supply')
        return forecast

    def test_stock_is_not_a_reservation(self):
        line = self.line()
        self.stock(1000)
        entry = self.get(line)
        self.assertEqual(entry['stock']['quantity'],1000)
        self.assertEqual(entry['result'].confirmed,0)
        self.assertEqual(entry['scenario_reason'],'missing_inquiry')
        fi = self.invoice_line(line,40)
        claim = self.reserve(fi,40)
        entry = self.get(line)
        self.assertEqual((entry['result'].confirmed,entry['result'].unallocated),(40,60))
        WhReserve.objects.filter(pk=claim.wh_reserve_id).update(cancel=True)
        self.assertEqual(self.get(line)['reason'],'unverified_invoice')

    def test_preview_zero_lead_and_no_writes(self):
        seed_policy('order',user=self.admin,publish=True)
        zero = self.line(inquiry=self.inquiry('0'))
        longer = self.line(inquiry=self.inquiry('7 days'))
        models = [Order,OrderBazar,GIO,Packing,Factor,FactorItem,WhReserve,
                  FactorItemSupplyLocation,WorkflowForecast,WorkflowForecastRefresh]
        before = [m.objects.count() for m in models]
        with CaptureQueriesContext(connection) as queries:
            rows = load_quotation_supply(self.quote,self.admin,[zero.pk,longer.pk])
        a,b = rows[zero.pk],rows[longer.pk]
        self.assertEqual(a['scenario']['lead'],0)
        self.assertEqual(a['scenario']['quantity'],100)
        self.assertGreater(b['scenario']['date'],a['scenario']['date'])
        self.assertEqual(a['result'].confirmed,0)
        self.assertIsNone(a['result'].complete_date)
        self.assertEqual(before,[m.objects.count() for m in models])
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE'))
                             for q in queries.captured_queries))

    def test_missing_lead_method_and_inactive_inquiry(self):
        seed_policy('order',user=self.admin,publish=True)
        for inquiry, reason in [(self.inquiry(None),'missing_lead'),
                                (self.inquiry('3',method=False),'missing_method'),
                                (self.inquiry('3',active=False),'missing_inquiry')]:
            entry = self.get(self.line(inquiry=inquiry))
            self.assertIsNone(entry['scenario'])
            self.assertEqual(entry['scenario_reason'],reason)
            self.assertIsNone(entry['result'].complete_date)

    def test_direct_order_is_informational_and_not_double_counted(self):
        line = self.line(inquiry=self.inquiry())
        order = Order.objects.create(item=self.item,quantity=100,qi=line,creator_user=self.admin)
        self.forecast(order,1)
        current = self.forecast(order,4)
        day = timezone.localdate(current.effective_estimated_at)
        entry = self.get(line)
        self.assertEqual(entry['direct_orders'],[{'quantity':Decimal(100),'date':day}])
        self.assertEqual(entry['scenario_reason'],'existing_order')
        self.assertEqual(entry['result'].confirmed,0)
        self.assertEqual(entry['result'].allocated,0)
        self.stock(40)
        fi = self.invoice_line(line,100)
        self.reserve(fi,40)
        FactorItemSupplyLocation.objects.create(fi=fi,order=order,quantity=60)
        entry = self.get(line)
        self.assertEqual(entry['direct_orders'],[])
        self.assertEqual((entry['result'].confirmed,entry['result'].allocated),(40,100))
        self.assertEqual(entry['result'].complete_date,day)
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=order.pk,reason='test')
        entry = self.get(line)
        self.assertIsNone(entry['result'].complete_date)
        self.assertEqual(entry['result'].unknown,60)

    def test_linked_invoice_over_quote_and_posted_are_unverified(self):
        line = self.line()
        fi = self.invoice_line(line,101)
        self.assertEqual(self.get(line)['reason'],'allocation_discrepancy')
        FactorItem.objects.filter(pk=fi.pk).update(quantity=100)
        Factor.objects.filter(pk=self.factor.pk).update(sepidar_id=1234)
        self.assertEqual(self.get(line)['reason'],'unverified_invoice')

    def test_scope_and_language(self):
        own = self.line(quote=self.other)
        foreign = self.line()
        self.client.force_login(self.viewer)
        url = reverse('micmod_base:quotation_supply_schedule',args=[self.quote.pk])
        self.assertEqual(self.client.get(url,{'ids':foreign.pk}).status_code,404)
        own_url = reverse('micmod_base:quotation_supply_schedule',args=[self.other.pk])
        self.assertEqual(self.client.get(own_url,{'ids':'bad'}).status_code,400)
        self.assertEqual(self.client.post(own_url,{'ids':own.pk}).status_code,405)
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            response = self.client.get(own_url,{'ids':f'{own.pk},{foreign.pk}','lang':'en'})
        self.assertEqual(response.status_code,200)
        fragments = response.json()['rows']
        self.assertEqual(set(fragments),{str(own.pk)})
        self.assertIn('Unknown',fragments[str(own.pk)])
        self.assertIn('not a customer delivery date',fragments[str(own.pk)])
        self.assertIn('no-store',response['Cache-Control'])
        fa = self.client.get(own_url,{'ids':own.pk,'lang':'fa'}).json()['rows'][str(own.pk)]
        self.assertIn('نامشخص',fa)
        self.assertIn('تاریخ تحویل مشتری نیست',fa)
        self.client.logout()
        self.assertEqual(self.client.get(own_url,{'ids':own.pk}).status_code,302)
