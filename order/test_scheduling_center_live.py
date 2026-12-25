"""Phase 13C-1: live fragments, scoped lookups, and normal GET fallback."""
from io import BytesIO
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook

from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from . import test_scheduling_center_sales as sales_tests
from .models import Packing


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingCentreLiveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Reuse the proven sales fixture, including shared and hidden orders.
        sales_tests.SchedulingCentreSalesTests.setUpTestData.__func__(cls)

    def setUp(self):
        self.url = reverse('order:scheduling.center')
        self.client.force_login(self.viewer)

    def lookup(self,field,term,kind='order'):
        return self.client.get(self.url,{'kind':kind,'lookup':field,'term':term})

    def test_fragment_and_full_page_share_results_and_export(self):
        params = {'kind':'order','lang':'en','factor_id':self.invoice.pk,
                  'columns':['document'],'facet':'all'}
        full = self.client.get(self.url,params)
        fragment = self.client.get(self.url,{**params,'_fragment':'1'})
        self.assertEqual(full.status_code,200)
        self.assertEqual(fragment.status_code,200)
        self.assertEqual(fragment['X-Scheduling-Fragment'],'1')
        self.assertFalse(full.has_header('X-Scheduling-Fragment'))
        self.assertContains(fragment,'data-sc-root')
        self.assertContains(fragment,'data-scheduling-center-filters')
        self.assertContains(fragment,'data-scheduling-center-cards')
        self.assertContains(fragment,'data-scheduling-center-table')
        self.assertNotContains(fragment,'<html')
        self.assertNotContains(fragment,'_fragment=')
        self.assertNotContains(fragment,'<script')
        self.assertEqual(full.context['cards'],fragment.context['cards'])
        self.assertEqual([o.pk for o in fragment.context['page'].object_list],[self.shared.pk])
        export = self.client.get(self.url,{**params,'export':'xlsx','_fragment':'1'})
        self.assertEqual(export.status_code,200)
        self.assertFalse(export.has_header('X-Scheduling-Fragment'))
        self.assertEqual(list(load_workbook(BytesIO(export.content)).active.values),
                         [('Document',),(self.shared.order_number,)])
        self.assertIn('no-store',fragment['Cache-Control'])

    def test_invoice_and_packing_fragments_and_validation(self):
        fragment = self.client.get(self.url,{'kind':'invoice','factor_id':self.invoice.pk,'_fragment':'1','lang':'en'})
        self.assertEqual(fragment.status_code,200)
        self.assertEqual(fragment['X-Scheduling-Fragment'],'1')
        self.assertContains(fragment,'data-invoice-supply-cards')
        self.assertNotContains(fragment,self.hidden_customer.title)
        self.assertNotContains(fragment,'_fragment=')
        invalid = self.client.get(self.url,{'kind':'order','milestone':'bad','_fragment':'1'})
        self.assertEqual(invalid.status_code,400)
        self.assertEqual(invalid['X-Scheduling-Fragment'],'1')
        self.assertContains(invalid,'data-sc-root',status_code=400)
        with patch('order.scheduling_center_invoice.MAX_CANDIDATES',0):
            limit = self.client.get(self.url,{'kind':'invoice','_fragment':'1'})
        self.assertEqual(limit.status_code,400)
        self.assertEqual(limit['X-Scheduling-Fragment'],'1')
        self.assertEqual(self.client.get(self.url,{'kind':'packing','_fragment':'1'}).status_code,403)
        self.client.force_login(self.admin)
        Packing.objects.create(shipment_type='sea',packing_number='LIVE-PK')
        packing = self.client.get(self.url,{'kind':'packing','_fragment':'1','lang':'en'})
        self.assertContains(packing,'LIVE-PK')
        self.assertEqual(packing['X-Scheduling-Fragment'],'1')

    def test_customer_and_sku_lookup_scope(self):
        customers = self.lookup('customer','Phase13B').json()['results']
        self.assertEqual([row['value'] for row in customers],[str(self.customer.sepidar_party_id)])
        self.assertNotIn(self.hidden_customer.title,str(customers))
        invoice = self.lookup('customer','Phase13B','invoice').json()['results']
        self.assertEqual([row['value'] for row in invoice],[str(self.customer.sepidar_party_id)])
        self.assertEqual(self.lookup('customer',str(self.hidden_customer.sepidar_party_id)).json()['results'],[])
        sku = self.lookup('sku',self.item.sku).json()['results']
        self.assertEqual([row['value'] for row in sku],[self.item.sku])
        self.assertEqual(self.lookup('sku',self.other_item.sku,'invoice').json()['results'],[])
        self.assertEqual(self.lookup('sku','x').json(),{'results':[],'more':False})
        with patch('order.scheduling_center_lookup.LIMIT',0):
            capped = self.lookup('sku',self.item.sku).json()
        self.assertEqual(capped,{'results':[],'more':True})

    def test_document_lookups_and_allowlists(self):
        term = str(self.invoice.pk)
        response = self.lookup('factor_id',term,'invoice')
        self.assertEqual(response.status_code,200)
        self.assertIn({'value':term,'label':term},response.json()['results'])
        self.assertNotIn(str(self.hidden_invoice.pk),[row['value'] for row in response.json()['results']])
        quote = self.lookup('quotation_id',str(self.quote.pk)).json()['results']
        self.assertIn(str(self.quote.pk),[row['value'] for row in quote])
        self.assertNotIn(str(self.hidden_quote.pk),[row['value'] for row in quote])
        self.assertEqual(self.lookup('factor_id','not-id').json()['results'],[])
        self.assertEqual(self.lookup('secret','ab').status_code,400)
        self.assertEqual(self.lookup('quotation_id','12','invoice').status_code,400)
        self.assertEqual(self.lookup('sku','12','packing').status_code,403)
        self.assertEqual(self.lookup('sku','x'*151).status_code,400)

    def test_lookup_and_fragments_are_read_only(self):
        before = (WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count())
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            self.assertEqual(self.lookup('customer','Phase13B').status_code,200)
            self.assertEqual(self.client.get(self.url,{'_fragment':'1'}).status_code,200)
        self.assertEqual(before,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count()))
        self.assertEqual(self.client.post(self.url,{'lookup':'sku','term':'12'}).status_code,405)
        self.client.logout()
        self.assertEqual(self.lookup('customer','Phase13B').status_code,302)
