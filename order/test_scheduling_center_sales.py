"""Phase 13B-1: scoped sales relationships and invoice supply report."""
from io import BytesIO
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from extra_data.models import Customer, Item, PurchaseGroup, ItemStockSummary
from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from micmod_base.base import Currency
from micmod_base.models import Month, SaleType, Quotation, QuotationItem
from order.models import Order, WhReserve
from order.scheduling_center import document_queryset
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingCentreSalesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_superuser(username='phase13b-admin',password=None)
        cls.viewer = User.objects.create_user(username='phase13b-sales')
        for app,code in [('workflow','view_workflowforecast'),('order','view_order'),
                         ('factor','view_factor'),('micmod_base','view_quotation')]:
            cls.viewer.user_permissions.add(Permission.objects.get(
                content_type__app_label=app,codename=code))
        cls.currency = Currency.objects.create(title='Rial',title_en='Rial')
        month = Month.objects.create(title='Cash',month=0)
        cls.sale = SaleType.objects.create(number=1,title='Cash',month=month,currency=cls.currency)
        group = PurchaseGroup.objects.create(title='phase13b-group')
        cls.item = Item(part_number='phase13b-part',sku='123456',purchase_group=group,sepidar_id_0=123)
        cls.other_item = Item(part_number='other-part',sku='654321',purchase_group=group,sepidar_id_0=124)
        Item.objects.bulk_create([cls.item,cls.other_item])
        cls.customer = Customer(title='Phase13B allowed customer',sepidar_party_id=880001)
        cls.hidden_customer = Customer(title='Phase13B confidential customer',sepidar_party_id=880002)
        Customer.objects.bulk_create([cls.customer,cls.hidden_customer])
        cls.quote = Quotation(request_date=timezone.localdate(),sale_type=cls.sale,
            currency_ref=cls.currency,creator_user=cls.viewer,customer_party_id=cls.customer)
        cls.hidden_quote = Quotation(request_date=timezone.localdate(),sale_type=cls.sale,
            currency_ref=cls.currency,creator_user=cls.admin,customer_party_id=cls.hidden_customer)
        Quotation.objects.bulk_create([cls.quote,cls.hidden_quote])
        cls.qi = QuotationItem(quotation=cls.quote,goods_code=cls.item.sku,
            goods_code_fk=cls.item,quantity=100,creator_user=cls.viewer)
        cls.hidden_qi = QuotationItem(quotation=cls.hidden_quote,goods_code=cls.item.sku,
            goods_code_fk=cls.item,quantity=100,creator_user=cls.admin)
        QuotationItem.objects.bulk_create([cls.qi,cls.hidden_qi])
        cls.invoice = Factor.objects.create(is_safe=True,sale_type=cls.sale,currency_ref=cls.currency,
            creator_user=cls.viewer,q=cls.quote,customer_party_id=cls.customer)
        cls.hidden_invoice = Factor.objects.create(is_safe=True,sale_type=cls.sale,currency_ref=cls.currency,
            creator_user=cls.admin,q=cls.hidden_quote,customer_party_id=cls.hidden_customer)
        cls.line = FactorItem.objects.create(factor=cls.invoice,qi=cls.qi,goods_code=cls.item,
            quantity=100,creator_user=cls.viewer)
        cls.hidden_line = FactorItem.objects.create(factor=cls.hidden_invoice,qi=cls.hidden_qi,
            goods_code=cls.item,quantity=100,creator_user=cls.admin)
        cls.shared = Order.objects.create(item=cls.item,quantity=200,creator_user=cls.viewer)
        FactorItemSupplyLocation.objects.create(fi=cls.line,order=cls.shared,quantity=60)
        FactorItemSupplyLocation.objects.create(fi=cls.hidden_line,order=cls.shared,quantity=100)
        cls.direct = Order.objects.create(item=cls.item,quantity=100,qi=cls.qi,creator_user=cls.viewer)
        cls.hidden_order = Order.objects.create(item=cls.item,quantity=10,qi=cls.qi,creator_user=cls.admin)
        cls.mismatch = Order.objects.create(item=cls.other_item,quantity=100,qi=cls.qi,creator_user=cls.viewer)

    def setUp(self):
        self.url = reverse('order:scheduling.center')
        self.client.force_login(self.viewer)

    def ids(self, **filters):
        return set(document_queryset(self.viewer,'order',filters).values_list('pk',flat=True))

    def test_scoped_order_relationships_and_combined_filters(self):
        self.assertEqual(self.ids(customer='880001'),{self.shared.pk,self.direct.pk})
        self.assertEqual(self.ids(customer='880002'),set())
        self.assertEqual(self.ids(factor_id=self.invoice.pk),{self.shared.pk})
        self.assertEqual(self.ids(factor_id=self.hidden_invoice.pk),set())
        self.assertEqual(self.ids(quotation_id=self.quote.pk),{self.shared.pk,self.direct.pk})
        self.assertEqual(self.ids(quotation_id=self.hidden_quote.pk),set())
        self.assertEqual(self.ids(factor_id=self.invoice.pk,quotation_id=self.quote.pk),{self.shared.pk})
        self.assertEqual(self.ids(factor_id=self.invoice.pk,quotation_id=self.hidden_quote.pk),set())
        self.assertEqual(self.ids(customer='880001',sku=self.item.sku,category='phase13b-group'),
                         {self.shared.pk,self.direct.pk})
        self.assertEqual(self.ids(customer='880001',sku=self.other_item.sku),set())

    def test_relationships_are_unique_and_order_export_scoped(self):
        # The schema permits one claim per (invoice line, order), not
        # duplicate claims for the same line. Use a second valid invoice
        # line to exercise multiple matching relationships to one order.
        second_line = FactorItem.objects.create(
            factor=self.invoice, goods_code=self.item, quantity=10,
            creator_user=self.viewer)
        FactorItemSupplyLocation.objects.bulk_create([
            FactorItemSupplyLocation(fi=second_line, order=self.shared,
                                     quantity=10, creator_user=self.viewer)
        ])
        self.assertEqual(FactorItemSupplyLocation.objects.filter(
            fi__factor=self.invoice, order=self.shared, is_deleted=False).count(), 2)
        response = self.client.get(self.url,{'factor_id':self.invoice.pk,'lang':'en'})
        self.assertEqual(response.status_code,200)
        self.assertEqual([o.pk for o in response.context['page'].object_list],[self.shared.pk])
        self.assertNotContains(response,self.hidden_customer.title)
        result = self.client.get(self.url,{'factor_id':self.invoice.pk,'lang':'en',
                                           'columns':['document'],'export':'xlsx'})
        self.assertEqual(result.status_code,200)
        self.assertEqual(list(load_workbook(BytesIO(result.content)).active.values),
                         [('Document',),(self.shared.order_number,)])
        self.assertEqual(self.client.get(self.url,{'factor_id':-1}).status_code,400)

    def test_invoice_supply_scope_and_no_double_count(self):
        config = settings.SEPIDAR_CONST_DATA
        wh = WhReserve.objects.create(item=self.item,sepidar_wh_code=config['central_wh_id'],
                                      quantity=40,creator_user=self.viewer)
        FactorItemSupplyLocation.objects.create(fi=self.line,wh_reserve=wh,quantity=40)
        ItemStockSummary.objects.create(item=self.item,stockref=config['central_wh_id'],
            fiscalyearref=config['fiscalyearref'],quantity=1000)
        before = (WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count())
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            response = self.client.get(self.url,{'kind':'invoice','facet':'partial','lang':'en'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['page'].paginator.count,1)
        cells = response.context['page'].object_list[0]['cells']
        self.assertEqual(cells[:3],[self.invoice.pk,self.line.pk,self.customer.title])
        self.assertEqual(cells[4:8],[100,40,60,60])
        self.assertNotContains(response,self.hidden_customer.title)
        self.assertEqual(before,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count()))
        export = self.client.get(self.url,{'kind':'invoice','facet':'partial','lang':'en','export':'xlsx'})
        self.assertEqual(export.status_code,200)
        rows = list(load_workbook(BytesIO(export.content)).active.values)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[1][4:8],(100,40,60,60))
        hidden = self.client.get(self.url,{'kind':'invoice','factor_id':self.hidden_invoice.pk,'lang':'en'})
        self.assertEqual(hidden.context['page'].paginator.count,0)
        ready = self.client.get(self.url,{'kind':'invoice','facet':'ready','lang':'en'})
        self.assertEqual(ready.context['page'].paginator.count,0)
        self.assertEqual({c['title']:c['count'] for c in ready.context['cards']}['Partially supplied'],1)

    def test_invoice_permissions_and_bounded_export(self):
        with patch('order.scheduling_center_invoice.MAX_CANDIDATES',0):
            with patch('order.scheduling_center_invoice.load_supply_lines') as loader:
                result = self.client.get(self.url,{'kind':'invoice','export':'xlsx','lang':'en'})
            self.assertEqual(result.status_code,400)
            loader.assert_not_called()
        self.viewer.user_permissions.remove(Permission.objects.get(
            content_type__app_label='factor',codename='view_factor'))
        self.assertEqual(self.client.get(self.url,{'kind':'invoice'}).status_code,403)
        self.assertEqual(self.client.get(self.url,{'kind':'invoice','export':'xlsx'}).status_code,403)
        result = self.client.get(self.url,{'factor_id':self.invoice.pk})
        self.assertEqual(result.context['page'].paginator.count,0)

    def test_posted_cancelled_and_deleted_lines_are_not_active(self):
        FactorItem.objects.filter(pk=self.line.pk).update(is_deleted=True)
        self.assertEqual(self.client.get(self.url,{'kind':'invoice'}).context['page'].paginator.count,0)
        FactorItem.objects.filter(pk=self.line.pk).update(is_deleted=False)
        Factor.objects.filter(pk=self.invoice.pk).update(sepidar_id=1234)
        self.assertEqual(self.client.get(self.url,{'kind':'invoice'}).context['page'].paginator.count,0)
        Factor.objects.filter(pk=self.invoice.pk).update(sepidar_id=None,cancel=True)
        self.assertEqual(self.client.get(self.url,{'kind':'invoice'}).context['page'].paginator.count,0)
