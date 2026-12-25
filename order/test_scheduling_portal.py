import json
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, Client
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from order.forecast_service import recalculate
from order.forecast_presentation import annotate_order_forecasts, filter_order_forecasts, order_forecast_cells, panel_context
from order.models import Order
from order.scheduling_seed import seed_policy
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowCalendarException, WorkflowForecast, WorkflowForecastRefresh, WorkflowSchedulePolicy
from workflow.scheduling.policies import clone_policy
from workflow.scheduling.registry import registry
from workflow.scheduling.editor_forms import RuleForm, CalendarForm, TransitionForm


class SchedulingPortalTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='scheduling_ui_admin', password=None)
        self.viewer = User.objects.create_user(username='scheduling_ui_viewer', password=None)
        self.policy, _ = seed_policy('order',user=self.admin,publish=True)
        self.draft = clone_policy(self.policy.pk,user=self.admin)
        self.binding = registry.by_key('order')
        self.order = Order.objects.create(quantity=10,production_lead_time=0,transportation_method='air')
        WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(Order),object_id=self.order.pk,
            state='تایید مدیر فروش',current_state_name='تایید بازرگانی',wf_status=3,to_user=self.admin)
        self.client.force_login(self.admin)

    def url(self,name,*args):
        return reverse('scheduling:'+name,args=args)

    def grant(self,*codes):
        for code in codes:
            self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label='workflow',codename=code))

    def test_index_and_detail_render(self):
        self.client.cookies['portal_scheduling_language'] = 'fa'
        response = self.client.get(self.url('index'))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'مدیریت زمان‌بندی گردش کار')
        response = self.client.get(self.url('detail',self.policy.pk))
        self.assertContains(response,'v1')
        self.assertNotContains(response,self.url('add',self.policy.pk,'rule'))
        response = self.client.get(self.url('add',self.draft.pk,'rule'))
        self.assertContains(response,'condition-builder')
        self.assertContains(response,'scheduling-field-metadata')

    def test_permission_separation_and_read_only_published(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.url('index')).status_code,403)
        self.grant('view_workflowschedulepolicy')
        self.assertEqual(self.client.get(self.url('index')).status_code,200)
        self.assertEqual(self.client.post(self.url('clone',self.policy.pk)).status_code,403)
        self.assertEqual(self.client.post(self.url('publish',self.draft.pk)).status_code,403)
        self.assertEqual(self.client.get(self.url('history','order',self.order.pk)).status_code,403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(self.url('add',self.policy.pk,'policy'),{'name':'changed'}).status_code,403)
        self.policy.refresh_from_db()
        self.assertNotEqual(self.policy.name,'changed')

    def test_create_visual_rule_and_cross_version_rejected(self):
        timing = self.draft.stage_timings.get(workflow_key='packing',stage_key='draft')
        other = self.policy.stage_timings.get(workflow_key='packing',stage_key='draft')
        data = dict(stage_timing=timing.pk,name='Heavy',description='',priority=20,is_active='on',
            operation='set_duration',duration=4,condition_json=json.dumps({'field':'gio_weight_kg','operator':'gt','value':15000}))
        url = self.url('add',self.draft.pk,'rule')
        response = self.client.post(url,data)
        self.assertEqual(response.status_code,302)
        self.assertEqual(timing.rules.get(name='Heavy').effect_json,{'operation':'set_duration','value':4})
        response = self.client.post(url,dict(data,stage_timing=other.pk,name='Forbidden'))
        self.assertEqual(response.status_code,200)
        self.assertFalse(other.rules.filter(name='Forbidden').exists())

    def test_invalid_rule_and_transition_forms_do_not_raise(self):
        timing = self.draft.stage_timings.first()
        data = dict(stage_timing=timing.pk,name='Invalid',priority=0,is_active='on',
                    operation='set_duration',duration='',condition_json='{}')
        form = RuleForm(data,policy=self.draft,binding=self.binding)
        self.assertFalse(form.is_valid())
        form = RuleForm(dict(data,duration=2,condition_json='{"field":"private","operator":"eq","value":1}'),
                        policy=self.draft,binding=self.binding)
        self.assertFalse(form.is_valid())
        form = TransitionForm(dict(source='order.trade_approval',target='order.trade_approval',priority=0,
                    is_active='on',condition_json='{}'),policy=self.draft,binding=self.binding)
        form.instance.policy = self.draft
        self.assertFalse(form.is_valid())

    def test_calendar_weekdays_and_exception(self):
        data = dict(name='Weekend',code='special',timezone='Asia/Tehran',working_weekdays=['5','6','0'],is_active='on')
        response = self.client.post(self.url('add',self.draft.pk,'calendar'),data)
        self.assertEqual(response.status_code,302)
        calendar = self.draft.calendars.get(code='special')
        self.assertEqual(set(calendar.working_weekdays),{0,5,6})
        response = self.client.post(self.url('add',self.draft.pk,'exception'),dict(calendar=calendar.pk,
                   date='2026-11-26',is_working_day='on',description='Working exception'))
        self.assertEqual(response.status_code,302)
        self.assertTrue(calendar.exceptions.get().is_working_day)

    def test_calendar_timezone_select_and_help_are_server_validated(self):
        self.client.cookies['portal_scheduling_language'] = 'fa'
        response = self.client.get(self.url('add', self.draft.pk, 'calendar'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<select name="timezone"', html=False)
        self.assertContains(response, 'Asia/Tehran (UTC')
        self.assertContains(response, 'help_id_code')
        self.assertContains(response, 'help_id_timezone')
        bad = dict(name='Bad timezone', code='bad_zone', timezone='Mars/Olympus',
                   working_weekdays=['0', '1'], is_active='on')
        response = self.client.post(self.url('add', self.draft.pk, 'calendar'), bad)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.draft.calendars.filter(code='bad_zone').exists())
        good = dict(bad, timezone='Asia/Tehran')
        self.assertEqual(self.client.post(self.url('add', self.draft.pk, 'calendar'), good).status_code, 302)

    def test_exception_jalali_selector_unchecked_means_holiday(self):
        self.client.cookies['portal_scheduling_language'] = 'fa'
        response = self.client.get(self.url('add', self.draft.pk, 'exception'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-scheduling-jalali="true"')
        self.assertContains(response, 'scheduling-jalali-picker.js')
        self.assertContains(response, 'بدون تیک = تعطیل')
        calendar = self.draft.calendars.first()
        response = self.client.post(self.url('add', self.draft.pk, 'exception'),
                                    {'calendar': calendar.pk, 'date': '2027-07-14',
                                     'description': 'QA holiday'})
        self.assertEqual(response.status_code, 302)
        entry = calendar.exceptions.get(date='2027-07-14')
        self.assertFalse(entry.is_working_day)

    def test_exception_rows_are_date_ordered_not_insert_order(self):
        self.client.cookies['portal_scheduling_language'] = 'fa'
        calendar = self.draft.calendars.first()
        for day in ('2027-12-10', '2027-01-12', '2027-06-08'):
            WorkflowCalendarException.objects.create(calendar=calendar, date=day, description=day)
        response = self.client.get(self.url('detail', self.draft.pk))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertLess(html.index('2027-01-12'), html.index('2027-06-08'))
        self.assertLess(html.index('2027-06-08'), html.index('2027-12-10'))

    def test_policy_tables_have_headers_and_stage_examples(self):
        self.client.cookies['portal_scheduling_language'] = 'fa'
        index = self.client.get(self.url('index'))
        self.assertContains(index, 'table-row-bordered align-middle text-center')
        detail = self.client.get(self.url('detail', self.draft.pk))
        self.assertContains(detail, 'مدت استاندارد')
        self.assertContains(detail, 'مدت اضافه در تأخیر')
        self.assertContains(detail, 'عنوان / شناسه تقویم')
        self.assertContains(detail, 'تاریخ مؤثر (میلادی)')
        self.assertGreaterEqual(detail.content.decode().count('<thead>'), 5)
        stage = self.client.get(self.url('add', self.draft.pk, 'stage'))
        self.assertContains(stage, 'راهنمای محاسبه با مثال')
        self.assertContains(stage, 'elapsed')
        self.assertContains(stage, 'restart')
        self.assertContains(stage, 'help_id_overdue_duration')

    def test_scheduling_table_header_alignment_and_route_help(self):
        self.client.cookies['portal_scheduling_language'] = 'fa'
        index = self.client.get(self.url('index'))
        self.assertEqual(index.status_code, 200)
        self.assertContains(index, 'scheduling-policy-table')
        self.assertContains(index, 'css/scheduling-policy-tables.css')
        detail = self.client.get(self.url('detail', self.draft.pk))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, 'scheduling-policy-table')
        self.assertContains(detail, 'css/scheduling-policy-tables.css')
        self.assertContains(detail, 'data-scheduling-route-help')
        self.assertContains(detail, 'مسیرها')
        self.assertContains(detail, 'مبدأ مرحله شروع')
        self.assertContains(detail, 'alternatives')
        self.assertContains(detail, 'parallel')
        self.assertContains(detail, 'این تنظیم وضعیت واقعی سفارش را تغییر نمی‌دهد')

        self.client.cookies['portal_scheduling_language'] = 'en'
        detail_en = self.client.get(self.url('detail', self.draft.pk))
        self.assertContains(detail_en, 'Transitions define allowed links')
        self.assertContains(detail_en, 'This does not change the actual order workflow status.')

    def test_preview_no_history_or_document_writes(self):
        response = self.client.post(self.url('preview',self.draft.pk),{'document_id':self.order.pk})
        self.assertEqual(response.status_code,200)
        self.assertIsNotNone(response.context['preview_result']['complete_arrival'])
        self.assertFalse(WorkflowForecast.objects.exists())
        self.order.refresh_from_db()
        self.assertIsNone(self.order.trade_commitment_date)

    def test_publish_and_apply_to_open_documents(self):
        response = self.client.post(self.url('publish',self.draft.pk),{})
        self.assertEqual(response.status_code,302)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status,'published')
        response = self.client.post(self.url('refresh_open',self.draft.pk))
        self.assertEqual(response.status_code,200)
        self.assertTrue(WorkflowForecastRefresh.objects.filter(workflow_key='order',object_id=self.order.pk,latest_policy=True).exists())
        self.assertFalse(WorkflowForecastRefresh.objects.filter(workflow_key='packing').exists())
        self.assertEqual(self.client.post(self.url('refresh_open',self.policy.pk)).status_code,403)

    def test_database_filter_sort_and_no_row_queries(self):
        forecast,_=recalculate('order',self.order.pk,reason='backfill')
        missing=Order.objects.create(quantity=10,transportation_method='air')
        qs=annotate_order_forecasts(Order.objects.all())
        found=filter_order_forecasts(qs,{'forecast_status':forecast.forecast_status}).order_by('estimated_arrive_date')
        self.assertEqual(list(found.values_list('pk',flat=True)),[self.order.pk])
        self.assertIn(missing.pk,list(filter_order_forecasts(qs,{'forecast_status':'missing'}).values_list('pk',flat=True)))
        self.assertEqual(list(filter_order_forecasts(qs,{'forecast_from':timezone.localdate(forecast.effective_estimated_at).isoformat(),
            'forecast_to':timezone.localdate(forecast.effective_estimated_at).isoformat()}).values_list('pk',flat=True)),[self.order.pk])
        obj=qs.get(pk=self.order.pk)
        with self.assertNumQueries(0):
            cells=order_forecast_cells(obj,True)
        self.assertNotEqual(cells['estimated_arrive_date'],'—')
        self.assertEqual(obj.forecast_delay,timedelta(0))

    def test_history_permission_and_selected_revision(self):
        first,_=recalculate('order',self.order.pk,reason='backfill')
        Order.objects.filter(pk=self.order.pk).update(production_lead_time=10)
        second,_=recalculate('order',self.order.pk)
        url=self.url('history','order',self.order.pk)
        response=self.client.get(url,{'revision':first.revision})
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.context['selected_panel']['historical'])
        self.assertEqual(response.context['selected_panel']['current'].pk,first.pk)
        self.assertFalse(response.context['selected_panel']['actual_stages'])
        self.assertEqual(WorkflowForecast.objects.filter(target_stage='packing.warehouse', target_event='exit').count(),2)
        restricted=panel_context(self.order,'order',self.viewer,True)
        self.assertFalse(restricted['can_history'])
        self.assertNotIn('steps',restricted)
        self.assertEqual(restricted['current'].pk,second.pk)

    def test_read_only_panel_renders_both_languages(self):
        recalculate('order',self.order.pk,reason='backfill')
        for fa, title in ((True,'زمان‌بندی رسید کالا'),(False,'Arrival scheduling')):
            context = panel_context(self.order,'order',self.admin,fa)
            output = render_to_string('order/scheduling/panel.html',context)
            self.assertIn(title,output)
            self.assertIn('data-forecast-panel',output)
            self.assertIn(self.url('history','order',self.order.pk),output)
        self.assertEqual(WorkflowForecast.objects.filter(target_stage='packing.warehouse', target_event='exit').count(),1)

    def test_mutations_require_post_and_csrf(self):
        self.assertEqual(self.client.get(self.url('clone',self.policy.pk)).status_code,405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        self.assertEqual(csrf_client.post(self.url('clone',self.policy.pk)).status_code,403)
        self.assertEqual(WorkflowSchedulePolicy.objects.count(),2)

    def test_order_list_payment_and_forecast_filters_share_summary_and_export(self):
        from datetime import date
        from io import BytesIO
        from types import SimpleNamespace
        from unittest.mock import patch
        from ajax_datatable import AjaxDatatableView
        from django.core.paginator import Paginator
        from django.test import RequestFactory
        from openpyxl import load_workbook
        from micmod_base.base import Currency
        from order.models import OrderPaymentItem
        from order.views import OrderDataTableListView, trade_order_excel

        today = date(2026, 11, 28)
        currency = Currency.objects.create(title='Merge test USD', title_en='USD')
        Order.objects.filter(pk=self.order.pk).update(order_number='MERGE-MATCH', currency=currency)
        forecast, _ = recalculate('order', self.order.pk, reason='backfill')
        other = Order.objects.create(order_number='MERGE-NO-FORECAST', quantity=10, currency=currency)
        OrderPaymentItem.objects.bulk_create([
            OrderPaymentItem(order=self.order, pay_date=date(2026, 11, 29), total_amount=25),
            OrderPaymentItem(order=other, pay_date=date(2026, 11, 29), total_amount=90),
        ])
        # The forecast filter excludes the other order despite its future payment.
        request = RequestFactory().post('/order/list/trade-excel/', {
            'q': 'active', 'payment_filter': 'scheduled',
            'forecast_status': forecast.forecast_status,
            'export_fields[]': ['order_number', 'scheduled'],
            'draw': '1', 'start': '0', 'length': '1',
            'columns[0][name]': 'order_number', 'columns[0][searchable]': 'true',
            'columns[0][orderable]': 'true', 'columns[0][search][value]': 'MERGE-',
            'order[0][column]': '0', 'order[0][dir]': 'asc',
        })
        request.user = SimpleNamespace(is_authenticated=True, base_group='trade', is_superuser=True)
        request._dont_enforce_csrf_checks = True
        view = OrderDataTableListView()
        view.setup(request)
        with patch('order.views.timezone.localdate', return_value=today):
            qs = view.get_initial_queryset(request).filter(pk__in=[self.order.pk, other.pk])
            self.assertEqual(list(qs.values_list('pk', flat=True)), [self.order.pk])
            with patch.object(AjaxDatatableView, 'get_response_dict', return_value={'draw': 1, 'data': []}):
                summary = view.get_response_dict(request, Paginator(qs, 1), 1, 0)['payment_summary']
            self.assertEqual(summary['order_count'], 1)
            self.assertEqual(summary['totals']['scheduled'], [{'currency': 'USD', 'amount': '25', 'count': 1}])
            response = trade_order_excel(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(load_workbook(BytesIO(response.content))['Orders'].values)[1:],
                         [('MERGE-MATCH', '25 USD')])
        from order.test_datatable_export import request_for
        from order.datatable_export import order_datatable_export, plain_cell, selected_export_columns

        full = request_for('copy', 'trade', start=0)
        full.POST = full.POST.copy()
        full.POST.update({'q': 'active', 'payment_filter': 'scheduled',
                          'forecast_status': forecast.forecast_status,
                          'export_columns': json.dumps(['order_number', 'future_payments', 'forecast_status_code'])})
        for key in full.POST:
            if key.endswith('[search][value]') and full.POST[key] == 'FULL-EXPORT-MATCH':
                full.POST[key] = 'MERGE-'
        with patch('order.views.timezone.localdate', return_value=today):
            listing = OrderDataTableListView.as_view()(full)
            exported = order_datatable_export(full)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(exported.status_code, 200)
        payload = json.loads(listing.content)
        self.assertEqual(payload['recordsFiltered'], 1)
        self.assertEqual(payload['payment_summary'], summary)
        full_view = OrderDataTableListView()
        full_view.setup(full)
        full_view.initialize(full)
        chosen = selected_export_columns(full_view, full.user, full.POST)
        self.assertEqual(json.loads(exported.content)['rows'], [
            [plain_cell(payload['data'][0][column['name']]) for column in chosen],
        ])
        self.assertIn('25 USD', payload['data'][0]['future_payments'])
        columns = [column['name'] for column in view.get_column_defs(request)]
        for name in ('estimated_arrive_date', 'forecast_source_code', 'forecast_status_code',
                     'forecast_delay', 'future_payments', 'past_payments'):
            self.assertEqual(columns.count(name), 1)

    def test_scheduling_pages_initialize_layout_without_prior_page_visit(self):
        from unittest.mock import patch
        from _keenthemes.libs.theme import KTTheme

        for url in (self.url('index'), self.url('detail', self.draft.pk),
                    self.url('add', self.draft.pk, 'rule'),
                    self.url('history', 'order', self.order.pk)):
            with self.subTest(url=url), patch.object(KTTheme, 'htmlAttributes', {}), \
                    patch.object(KTTheme, 'htmlClasses', {}):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'id="kt_app_body"')
                self.assertContains(response, 'id="kt_app_sidebar"')
                self.assertContains(response, 'data-kt-app-sidebar-enabled="true"')
