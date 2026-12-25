"""Phase 13C-3A: report projections, bounded pagination/export and query metrics."""
from io import BytesIO
from unittest.mock import patch

from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.test import TestCase, SimpleTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from factor.models import FactorItem
from workflow.models import WorkFlow
from . import test_scheduling_center_sales as sales_tests
from .models import Order, Packing
from .scheduling_center import annotated_queryset, selected_queryset, summary
from .scheduling_center_views import cell_values
from .scheduling_center_invoice import presentation_row
from .scheduling_center_performance import CountedPaginator, report_rows
from .management.commands.benchmark_scheduling_center import QueryMetrics


class MetricsTests(SimpleTestCase):
    def test_metrics_never_store_sql_or_parameters(self):
        metrics = QueryMetrics()
        self.assertEqual(metrics(lambda *args: 'result','SECRET SQL',['customer'],False,{}),'result')
        self.assertEqual(metrics.count,1)
        self.assertGreaterEqual(metrics.seconds,0)
        self.assertEqual(set(vars(metrics)),{'count','seconds'})


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingCentrePerformanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        sales_tests.SchedulingCentreSalesTests.setUpTestData.__func__(cls)

    def setUp(self):
        self.url = reverse('order:scheduling.center')
        self.client.force_login(self.viewer)
        self.today = timezone.localdate()

    def test_projection_preserves_cells_and_does_not_fetch_deferred_fields(self):
        order = self.shared
        packing = Packing.objects.create(shipment_type='sea',packing_number='PERF-PACKING')
        cols = ['document','stage','assignee','sku','supplier','effective','revision',
                'order_qty','packing_capacity','diagnostic_reason','ms_first_receipt']
        for kind,obj in (('order',order),('packing',packing)):
            flow = WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(obj),
                object_id=obj.pk,state='تایید بازرگانی',current_state_name='تایید بازرگانی',
                wf_status=3,to_user=self.viewer)
            type(obj).objects.filter(pk=obj.pk).update(last_work_flow=flow)
            selected_cols = cols if kind=='order' else [k for k in cols if k not in
                ('sku','supplier','order_qty','packing_capacity')]
            qs = annotated_queryset(self.admin,kind,'complete_receipt',{'columns':selected_cols},today=self.today)
            full = qs.select_related('last_work_flow__to_user').get(pk=obj.pk)
            narrow = report_rows(qs,kind).get(pk=obj.pk)
            self.assertTrue(narrow.get_deferred_fields())
            expected,flags = cell_values(full,kind,False,self.today,columns=selected_cols)
            with self.assertNumQueries(0):
                actual,actual_flags = cell_values(narrow,kind,False,self.today,columns=selected_cols)
                self.assertEqual({key:actual[key] for key in selected_cols},
                                 {key:expected[key] for key in selected_cols})
                self.assertEqual(flags,actual_flags)
            self.assertEqual(actual['assignee'],self.viewer.username)

    def test_selected_count_reused_and_paging_scope(self):
        Order.objects.bulk_create([Order(quantity=1,creator_user=self.viewer,
            item=self.item,order_number='PERF-%03d'%i) for i in range(55)])
        filters = {'columns':['document'],'facet':'unknown','sort':'document'}
        qs = annotated_queryset(self.viewer,'order','complete_receipt',filters,today=self.today)
        counts = summary(qs,self.today)
        selected = selected_queryset(qs,filters,self.today)
        expected = list(selected.values_list('pk',flat=True))
        self.assertGreater(len(expected),50)
        self.assertNotIn(self.hidden_order.pk,expected)
        paginator = CountedPaginator(report_rows(selected,'order'),50,total=counts['unknown'])
        with self.assertNumQueries(0):
            self.assertEqual(paginator.count,len(expected))
            self.assertEqual(paginator.num_pages,2)
            page = paginator.get_page(2)
        with self.assertNumQueries(1):
            self.assertEqual([row.pk for row in page],expected[50:])
        response = self.client.get(self.url,{'facet':'unknown','columns':['document'],'sort':'document','page':2,'lang':'en'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['page'].paginator.count,len(expected))
        self.assertEqual([row.pk for row in response.context['page'].object_list],expected[50:])
        self.assertEqual({c['key']:c['count'] for c in response.context['cards']}['unknown'],len(expected))

    def test_export_limit_exact_boundary_and_no_partial_workbook(self):
        params = {'kind':'order','lang':'en','columns':['document'],'export':'xlsx'}
        with patch('order.scheduling_center_views.MAX_EXPORT',1):
            exact = self.client.get(self.url,{**params,'factor_id':self.invoice.pk})
            self.assertEqual(exact.status_code,200)
            self.assertEqual(list(load_workbook(BytesIO(exact.content)).active.values),
                             [('Document',),(self.shared.order_number,)])
            excess = self.client.get(self.url,params)
            self.assertEqual(excess.status_code,400)
            self.assertFalse(excess.has_header('Content-Disposition'))

    def test_invoice_formats_visible_page_only_but_exports_all(self):
        FactorItem.objects.bulk_create([FactorItem(factor=self.invoice,goods_code=self.item,
            quantity=1,creator_user=self.viewer) for _ in range(55)])
        params = {'kind':'invoice','factor_id':self.invoice.pk,'lang':'en','facet':'review'}
        def project(lines,*args,**kwargs):
            return {line.pk:{'result':None,'reason':None} for line in lines}
        with patch('order.scheduling_center_invoice.load_supply_lines',side_effect=project) as loader:
            with patch('order.scheduling_center_invoice.presentation_row',wraps=presentation_row) as render:
                page = self.client.get(self.url,{**params,'page':2})
                self.assertEqual(page.status_code,200)
                self.assertEqual(page.context['page'].paginator.count,56)
                self.assertEqual(len(loader.call_args.args[0]),56)
                self.assertEqual(render.call_count,6)
                render.reset_mock()
                exported = self.client.get(self.url,{**params,'export':'xlsx'})
                self.assertEqual(exported.status_code,200)
                self.assertEqual(render.call_count,56)
                sheet = load_workbook(BytesIO(exported.content)).active
                self.assertEqual(sheet.max_row,57)
                self.assertEqual([row['cells'][1] for row in page.context['page']],
                    [r[1] for r in list(sheet.values)[51:]])

    def test_unused_management_projection_and_lookup_scope(self):
        simple = annotated_queryset(self.viewer,'order','complete_receipt',{'columns':['document']},today=self.today)
        self.assertNotIn('mg_declared_day',simple.query.annotations)
        diagnostic = annotated_queryset(self.viewer,'order','complete_receipt',
            {'columns':['document','diagnostic_reason']},today=self.today)
        self.assertIn('mg_declared_day',diagnostic.query.annotations)
        with patch('order.scheduling_center_lookup.visible_invoices',side_effect=AssertionError('unused invoice scope')):
            response = self.client.get(self.url,{'kind':'order','lookup':'sku','term':self.item.sku})
            self.assertEqual(response.status_code,200)
            self.assertEqual([row['value'] for row in response.json()['results']],[self.item.sku])
            quote = self.client.get(self.url,{'kind':'order','lookup':'quotation_id','term':str(self.quote.pk)})
            self.assertEqual(quote.status_code,200)
            self.assertIn(str(self.quote.pk),[row['value'] for row in quote.json()['results']])

    def test_fragment_query_count_does_not_grow_per_order(self):
        params = {'kind':'order','columns':['document','stage','assignee','effective'],
                  'lang':'en','_fragment':'1'}
        self.client.get(self.url,params)
        with CaptureQueriesContext(connection) as small:
            first = self.client.get(self.url,params)
        Order.objects.bulk_create([Order(quantity=1,creator_user=self.viewer,item=self.item,
            order_number='QUERY-%03d'%i) for i in range(20)])
        with CaptureQueriesContext(connection) as large:
            second = self.client.get(self.url,params)
        self.assertEqual(first.status_code,200)
        self.assertEqual(second.status_code,200)
        self.assertEqual(second.context['page'].paginator.count,first.context['page'].paginator.count+20)
        self.assertLessEqual(len(large),len(small)+2)
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE'))
                             for q in large.captured_queries))
