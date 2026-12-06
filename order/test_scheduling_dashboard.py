"""14A: date buckets, workload measures, scope and centre drill-down parity."""
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.db import connection, transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from extra_data.models import Item, ItemWeight, PurchaseGroup
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from . import test_scheduling_center as centre_tests
from .gio_planning import GIO_STAGE
from .milestone_history import choices
from .models import Order, GIO, GIOItem, Packing, PackingItem
from .scheduling_dashboard import Totals
from .scheduling_profile import profile_run, phase, record_query, profile_summary
from .management.commands.benchmark_scheduling_center import QueryMetrics
from .scheduling_profile_detail import detail_run, detail_span, timed_iterator, detail_summary, summarize_plan
from .scheduling_seed import seed_policy


class ProfileTests(SimpleTestCase):
    def test_isolated_metrics_and_no_payload(self):
        metrics = QueryMetrics()
        with profile_run() as stats:
            with phase('planned'):
                metrics(lambda *args: 'result','SECRET SQL',['private'],False,{})
            with phase('planned'):
                record_query(.001)
            with phase('layout'):
                pass
        result = profile_summary(stats)
        self.assertEqual(result['planned']['queries'],2)
        self.assertGreaterEqual(result['planned']['db_ms'],1)
        self.assertEqual(result['layout']['queries'],0)
        self.assertEqual(set(result['planned']),{'wall_ms','db_ms','queries'})
        self.assertNotIn('private',str(result))
        record_query(1)
        self.assertEqual(stats['planned']['queries'],2)
        with profile_run() as new:
            self.assertEqual(new,{})
            with phase('template'):
                record_query(.002)
        self.assertEqual(profile_summary(new)['template']['db_ms'],2)
        self.assertNotIn('planned',new)

    def test_exception_resets_phase_and_run(self):
        with self.assertRaises(RuntimeError):
            with profile_run() as stats:
                with phase('planned'):
                    raise RuntimeError('fixture')
        record_query(1)
        self.assertEqual(stats['planned']['queries'],0)
        with profile_run() as new:
            record_query(1)
            self.assertEqual(new,{})

    def test_detail_iterator_metrics_and_cleanup(self):
        from django.db.models.sql.compiler import SQLCompiler
        from django.db.backends.utils import CursorWrapper
        compiler, cursor = SQLCompiler.as_sql, CursorWrapper.__getattr__
        metrics = QueryMetrics()

        def rows():
            metrics(lambda *args: None, 'SELECT secret', ('private',), False, {})
            yield ('private',)
            yield ('hidden',)

        with profile_run() as phases:
            with detail_run(capture=True) as detail:
                with phase('live_gio_ready'):
                    with detail_span('build_ms'):
                        pass
                    self.assertEqual(list(timed_iterator(rows())), [('private',), ('hidden',)])
                values = detail_summary(detail, phases)['live_gio_ready']
                self.assertEqual(values['rows'], 2)
                self.assertEqual(values['execute_calls'], 1)
                self.assertEqual(values['sql_bytes'], len('SELECT secret'))
                self.assertEqual(values['parameter_count'], 1)
                self.assertNotIn('private', str(values))
                self.assertEqual(len(detail['selects']), 1)
            self.assertEqual(detail['selects'], {})
        self.assertIs(SQLCompiler.as_sql, compiler)
        self.assertIs(CursorWrapper.__getattr__, cursor)
        with self.assertRaises(RuntimeError):
            with detail_run():
                raise RuntimeError('fixture')
        self.assertIs(SQLCompiler.as_sql, compiler)
        self.assertIs(CursorWrapper.__getattr__, cursor)

    def test_estimated_plan_is_redacted(self):
        payload = [{'Plan': {'Plan Rows': 2, 'Plan Width': 8, 'Startup Cost': 1,
            'Total Cost': 9, 'Relation Name': 'private_table', 'Filter': 'private_value',
            'Plans': [{'Parent Relationship': 'SubPlan', 'Index Name': 'private_index'}]},
            'JIT': {}}]
        result = summarize_plan(payload)
        self.assertEqual(result['node_count'], 2)
        self.assertEqual(result['subplan_count'], 1)
        self.assertEqual(result['estimated_rows'], 2)
        self.assertTrue(result['jit'])
        self.assertNotIn('private', str(result))


class WorkloadTotalsTests(SimpleTestCase):
    def test_partial_and_nonfinite_values(self):
        totals = Totals()
        totals.add(10,Decimal('2.5'))
        totals.add(3,None,True)
        totals.add(float('nan'),float('inf'))
        totals.add(1,0)
        self.assertEqual((totals.count,totals.quantity,totals.weight,
                          totals.quantity_unknown,totals.weight_unknown),(4,14,Decimal('2.5'),2,2))


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingDashboardTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='phase14-admin',password=None)
        self.viewer = User.objects.create_user(username='phase14-viewer')
        self.policy,_ = seed_policy('order',user=self.admin,publish=True)
        self.packing_policy,_ = seed_policy('packing',user=self.admin,publish=True)
        self.today = timezone.localdate()
        self.now = timezone.now()
        self.url = reverse('order:scheduling.dashboard')
        self.centre = reverse('order:scheduling.center')
        self.grant('workflow.view_workflowforecast','order.view_order')
        self.client.force_login(self.viewer)

    def grant(self,*permissions):
        for name in permissions:
            app,codename = name.split('.')
            self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label=app,codename=codename))

    def order(self,**kw):
        kw.setdefault('creator_user',self.viewer)
        kw.setdefault('quantity',100)
        return Order.objects.create(**kw)

    def forecast(self,obj,days,**kwargs):
        return centre_tests.SchedulingCenterTests.forecast(self,obj,days,**kwargs)

    def stage(self,obj,name):
        event = WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.pk,state=name,current_state_name=name,wf_status=3,to_user=self.viewer)
        type(obj).objects.filter(pk=obj.pk).update(last_work_flow=event)

    def get(self,**filters):
        response = self.client.get(self.url,{'lang':'en',**filters})
        self.assertEqual(response.status_code,200)
        return response

    def panel(self,response,key):
        return next(p for p in response.context['panels'] if p['key']==key)

    def drill(self,row,count):
        response = self.client.get(row['url'])
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['page'].paginator.count,count)
        return response

    def test_date_boundaries_actual_and_active_scope_drilldown(self):
        today,end,outside,late,done,queued,missing,closed,cancelled,hidden = [
            self.order() for _ in range(10)]
        Order.objects.filter(pk__in=[done.pk,closed.pk]).update(is_over=True)
        Order.objects.filter(pk=cancelled.pk).update(cancel=True)
        Order.objects.filter(pk=hidden.pk).update(creator_user=self.admin)
        for obj,days in ((today,0),(end,6),(outside,7),(late,-1),(queued,2),
                         (closed,2),(cancelled,2),(hidden,2)):
            self.forecast(obj,days)
        self.forecast(done,-2,actual=True)
        WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=queued.pk,reason='test')
        response = self.get()
        plan,actual = self.panel(response,'planned'),self.panel(response,'actual')
        self.assertEqual([r['totals'].count for r in plan['rows']],[1,0,0,0,0,0,1])
        self.assertEqual(plan['totals'].count,2)
        self.assertEqual(actual['totals'].count,1)
        self.assertEqual(self.drill(plan,2).context['page'].paginator.count,2)
        self.assertEqual([o.pk for o in self.drill(actual,1).context['page'].object_list],[done.pk])
        self.drill(plan['rows'][0],1)
        self.drill(plan['rows'][1],0)
        self.assertEqual({r['key']:r['count'] for r in response.context['reviews']},
                         {'unknown':2,'queued':1,'overdue':1})
        for row in response.context['reviews']:
            self.drill(row,row['count'])
        export = self.client.get(plan['url']+'&export=xlsx&columns=document')
        self.assertEqual(export.status_code,200)
        self.assertEqual({row[0] for row in list(load_workbook(BytesIO(export.content)).active.values)[1:]},
                         {today.order_number,end.order_number})

    def test_weekly_blocks_and_horizon_bounds(self):
        for day in (0,6,7,13,14,29,30):
            self.forecast(self.order(),day)
        for horizon,expected in ((7,[2]),(14,[2,2]),(30,[2,2,1,0,1])):
            response = self.get(horizon=horizon,grouping='week')
            panel = self.panel(response,'planned')
            self.assertEqual([row['totals'].count for row in panel['rows']],expected)
            self.assertEqual(panel['rows'][-1]['end'],self.today+timedelta(days=horizon-1))
            self.drill(panel,sum(expected))

    def test_final_item_quantity_and_weight_are_context_not_event_volume(self):
        group = PurchaseGroup.objects.create(title='dashboard-test')
        a,b = Item(part_number='dashboard-original',sku='140001',purchase_group=group,sepidar_id_0=140001),Item(
            part_number='dashboard-final',sku='140002',purchase_group=group,sepidar_id_0=140002)
        Item.objects.bulk_create([a,b])
        ItemWeight.objects.bulk_create([ItemWeight(sku=a,weight=3,creator_user=self.viewer),
                                        ItemWeight(sku=b,weight=.5,creator_user=self.viewer)])
        known = self.order(item=a,item_trade=b,quantity_trade=25,transportation_method='air')
        missing = self.order(quantity=10,transportation_method='air')
        other = self.order(quantity=500,transportation_method='sea')
        for obj in (known,missing,other):
            self.forecast(obj,1)
        total = self.panel(self.get(transport='air'),'planned')['totals']
        self.assertEqual((total.count,total.quantity,total.weight,total.quantity_unknown,total.weight_unknown),
                         (2,35,Decimal('12.5'),0,1))

    def test_live_capacity_and_old_readiness_observation(self):
        waiting,partial,full,closed = [self.order() for _ in range(4)]
        for obj in (waiting,partial,full,closed):
            self.stage(obj,GIO_STAGE)
        Order.objects.filter(pk=closed.pk).update(is_over=True)
        gio = GIO.objects.create(gio_date=self.today)
        packing = Packing.objects.create(shipment_type='sea')
        GIOItem.objects.create(order=partial,gio=gio,quantity=60)
        GIOItem.objects.create(order=full,gio=gio,quantity=100)
        PackingItem.objects.create(order=partial,packing=packing,quantity=40)
        PackingItem.objects.create(order=full,packing=packing,quantity=40)
        target,event = choices('order',False)['first_packing_readiness']['target']
        WorkflowForecast.objects.create(content_type=ContentType.objects.get_for_model(Order),
            object_id=partial.pk,policy=self.policy,policy_version=self.policy.version,
            target_stage=target,target_event=event,source_stage='order.payment_gio',as_of=self.now,
            forecast_status='estimated',forecast_source='calculated',effective_estimated_at=self.now,
            calculated_estimated_at=self.now,revision=1,initial_estimated_at=self.now,
            context_snapshot={'result':{'ready_now':True}})
        response = self.get(milestone='first_packing_readiness')
        self.assertEqual(self.panel(response,'planned')['totals'].count,0)
        live = {r['key']:(r['totals'].count,r['totals'].quantity) for r in response.context['live']}
        self.assertEqual(live,{'gio_ready':(2,140),'packing_ready':(1,60),'packing_partial':(1,20)})
        for row in response.context['live']:
            self.drill(row,row['totals'].count)

    def test_packing_weight_partial_rows_and_independent_scope(self):
        self.grant('order.view_packing')
        packing = Packing.objects.create(shipment_type='sea',packing_number='DASH-PACK')
        empty = Packing.objects.create(shipment_type='sea',packing_number='DASH-EMPTY')
        self.stage(packing,'حمل')
        PackingItem.objects.create(packing=packing,quantity=10,net_weight_kg=5)
        PackingItem.objects.create(packing=packing,quantity=3)
        PackingItem.objects.create(packing=packing,net_weight_kg=2)
        removed = PackingItem.objects.create(packing=packing,quantity=100,net_weight_kg=100)
        PackingItem.objects.filter(pk=removed.pk).update(is_deleted=True)
        for obj in (packing,empty):
            self.forecast(obj,2)
        # Without the global group, only actual instance authorization applies.
        # Compare to the centre, without assuming the legacy group policy.
        response = self.get(kind='packing')
        self.drill(self.panel(response,'planned'),self.panel(response,'planned')['totals'].count)
        group,_ = Group.objects.get_or_create(name=Packing.VIEW_ONLY_GROUP)
        self.viewer.groups.add(group)
        response = self.get(kind='packing')
        panel = self.panel(response,'planned')
        t = panel['totals']
        self.assertEqual((t.count,t.quantity,t.weight,t.quantity_unknown,t.weight_unknown),(2,13,7,2,2))
        self.drill(panel,2)
        shipping = next(row for row in response.context['live'] if row['key']=='shipping')
        self.assertEqual((shipping['totals'].count,shipping['totals'].weight),(1,7))
        self.drill(shipping,1)

    def test_permissions_invalid_filters_limit_and_read_only(self):
        self.assertEqual(self.client.get(self.url,{'kind':'packing'}).status_code,403)
        self.assertEqual(self.client.get(self.url,{'kind':'invoice'}).status_code,403)
        for filters in ({'horizon':'8'},{'grouping':'month'},{'milestone':'bad'},{'transport':'bad'}):
            self.assertEqual(self.client.get(self.url,filters).status_code,400)
        self.assertEqual(self.client.post(self.url).status_code,405)
        for _ in range(2):
            self.forecast(self.order(),2)
        with patch('order.scheduling_dashboard.MAX_DOCUMENTS',1):
            response = self.client.get(self.url)
            self.assertEqual(response.status_code,400)
            self.assertTrue(response.context['limit_error'])
            self.assertNotContains(response,'data-sd-panel',status_code=400)
        before = (WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count())
        self.get()
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            with CaptureQueriesContext(connection) as captured:
                result = self.get(lang='fa')
        self.assertContains(result,'داشبورد عملیاتی')
        self.assertIn('no-store',result['Cache-Control'])
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE'))
                             for q in captured.captured_queries))
        self.assertEqual(before,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count()))
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code,302)

    def test_profile_covers_dashboard_and_preserves_drilldown(self):
        self.forecast(self.order(),1)
        baseline = self.get()
        metrics = QueryMetrics()
        with profile_run() as stats:
            with connection.execute_wrapper(metrics):
                result = self.get()
        names = {'permission','scope','planned','actual','reviews','live_gio_ready',
                 'live_packing_ready','live_packing_partial','presentation','layout','template'}
        self.assertEqual(set(stats),names)
        self.assertEqual(self.panel(result,'planned')['totals'],self.panel(baseline,'planned')['totals'])
        self.assertEqual(self.panel(result,'planned')['url'],self.panel(baseline,'planned')['url'])
        self.assertLessEqual(sum(row['queries'] for row in stats.values()),metrics.count)
        self.assertTrue(all(row['wall_ms']>=0 for row in stats.values()))

    def test_detailed_profile_preserves_report_and_query_count(self):
        self.forecast(self.order(),1)
        normal = QueryMetrics()
        with connection.execute_wrapper(normal):
            baseline = self.get()
        measured = QueryMetrics()
        with profile_run() as phases, detail_run() as detail:
            with connection.execute_wrapper(measured):
                result = self.get()
            values = detail_summary(detail, phases)
        self.assertEqual(result.status_code, 200)
        for key in ('planned', 'actual'):
            self.assertEqual(self.panel(result,key)['totals'],self.panel(baseline,key)['totals'])
            self.assertEqual(self.panel(result,key)['url'],self.panel(baseline,key)['url'])
        self.assertEqual(result.context['live'], baseline.context['live'])
        self.assertEqual(result.context['reviews'], baseline.context['reviews'])
        self.assertEqual(set(values), {'planned','actual','live_gio_ready','live_packing_ready','live_packing_partial'})
        self.assertEqual(values['planned']['rows'], 1)
        # Compare actual cohort queries rather than cache-dependent layout queries.
        for key, row in values.items():
            self.assertEqual(row['execute_calls'], phases[key]['queries'])
            self.assertGreaterEqual(row['compile_calls'], 1)
            self.assertGreater(row['sql_bytes'], 0)
            self.assertGreaterEqual(row['fetch_calls'], 1)
        self.assertLessEqual(measured.count, normal.count + 2)

    def test_scoped_jit_is_limited_to_workload_and_preserves_totals(self):
        from . import scheduling_dashboard_views as views
        from .test_scheduling_jit import read_jit, set_jit

        if connection.vendor != 'postgresql' or read_jit() is None:
            self.skipTest('PostgreSQL with the jit setting is required.')
        self.forecast(self.order(),1)
        original_workload, original_render = views.workload, views.render

        def checked_workload(*args, **kwargs):
            self.assertEqual(read_jit(), 'off')
            return original_workload(*args, **kwargs)

        def checked_render(*args, **kwargs):
            self.assertEqual(read_jit(), 'on')
            return original_render(*args, **kwargs)

        with transaction.atomic():
            set_jit('on')
            with override_settings(SCHEDULING_DASHBOARD_DISABLE_JIT=False):
                baseline = self.get()
            self.assertEqual(read_jit(), 'on')
            with override_settings(SCHEDULING_DASHBOARD_DISABLE_JIT=True):
                with patch.object(views, 'workload', side_effect=checked_workload) as workload_call, patch.object(views, 'render', side_effect=checked_render) as render_call:
                    with profile_run(), detail_run() as detail:
                        result = self.get()
                        self.assertEqual(detail['jit_scope'], dict(policy_enabled=True, before='on', effective='off'))
                    workload_call.assert_called_once()
                    render_call.assert_called_once()
                self.assertEqual(read_jit(), 'on')
                with patch('order.scheduling_dashboard.MAX_DOCUMENTS', 0):
                    with patch.object(views, 'render', side_effect=checked_render):
                        rejected = self.client.get(self.url)
                    self.assertEqual(rejected.status_code, 400)
                    self.assertTrue(rejected.context['limit_error'])
                self.assertEqual(read_jit(), 'on')
            for key in ('planned', 'actual'):
                self.assertEqual(self.panel(result,key), self.panel(baseline,key))
            self.assertEqual(result.context['live'], baseline.context['live'])
            self.assertEqual(result.context['reviews'], baseline.context['reviews'])

    def assert_acceptance_export(self, row, expected_documents):
        export = self.client.get(row['url']+'&export=xlsx&columns=document')
        self.assertEqual(export.status_code, 200)
        self.assertEqual(export['Content-Type'],
                         'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        with BytesIO(export.content) as stream:
            workbook = load_workbook(stream, read_only=True)
            try:
                values = list(workbook.active.values)
            finally:
                workbook.close()
        self.assertEqual(len(values[0]), 1)
        self.assertCountEqual([value[0] for value in values[1:]], expected_documents)

    def assert_acceptance_windows(self, kind, planned, actual, document_field, transport):
        # Both sets include an out-of-window fixture (day 30 / -30).
        # Validate bucket membership, not only total counts.
        for horizon in (7, 14, 30):
            expected = {
                'planned': [(day, obj) for day, obj in planned if 0 <= day < horizon],
                'actual': [(day, obj) for day, obj in actual if -horizon < day <= 0],
            }
            for grouping, step, lang in (('day', 1, 'en'), ('week', 7, 'fa')):
                with self.subTest(kind=kind, horizon=horizon, grouping=grouping, lang=lang):
                    response = self.get(kind=kind, horizon=horizon, grouping=grouping,
                                        transport=transport, lang=lang)
                    self.assertContains(response, 'dir="rtl"' if lang == 'fa' else 'dir="ltr"')
                    for key in ('planned', 'actual'):
                        panel = self.panel(response, key)
                        entries = expected[key]
                        start = self.today if key == 'planned' else self.today-timedelta(days=horizon-1)
                        end = start+timedelta(days=horizon-1)
                        counts = [0]*((horizon+step-1)//step)
                        for day, obj in entries:
                            counts[((self.today+timedelta(days=day))-start).days//step] += 1
                        self.assertEqual(panel['totals'].count, len(entries))
                        self.assertEqual([r['totals'].count for r in panel['rows']], counts)
                        self.assertEqual(panel['rows'][0]['start'], start)
                        self.assertEqual(panel['rows'][-1]['end'], end)
                        self.assertEqual(sum(r['totals'].quantity for r in panel['rows']),
                                         panel['totals'].quantity)
                        self.assertEqual(sum(r['totals'].weight for r in panel['rows']),
                                         panel['totals'].weight)
                        centre = self.drill(panel, len(entries))
                        self.assertCountEqual([obj.pk for obj in centre.context['page'].object_list],
                                              [obj.pk for _, obj in entries])
                        # Exercise the actual export for both languages at the
                        # largest horizon, including exact authorized document IDs.
                        if horizon == 30:
                            self.assert_acceptance_export(
                                panel, [getattr(obj, document_field) or str(obj.pk) for _, obj in entries])

    def test_acceptance_order_populated_matrix_and_scope(self):
        planned, actual = [], []
        for days, entries, observed in (
                ((0, 6, 13, 29, 30), planned, False),
                ((0, -6, -13, -29, -30), actual, True)):
            for day in days:
                obj = self.order(transportation_method='air')
                self.forecast(obj, day, actual=observed)
                entries.append((day, obj))
        hidden = self.order(creator_user=self.admin, transportation_method='air')
        wrong_transport = self.order(transportation_method='sea')
        self.forecast(hidden, 2)
        self.forecast(wrong_transport, 2)
        self.assert_acceptance_windows('order', planned, actual, 'order_number', 'air')

    def test_acceptance_packing_populated_matrix_and_scope(self):
        self.grant('order.view_packing')
        group,_ = Group.objects.get_or_create(name=Packing.VIEW_ONLY_GROUP)
        self.viewer.groups.add(group)
        planned, actual = [], []
        for days, entries, observed in (
                ((0, 6, 13, 29, 30), planned, False),
                ((0, -6, -13, -29, -30), actual, True)):
            for day in days:
                obj = Packing.objects.create(shipment_type='sea',
                    packing_number='ACCEPT-%s-%s' % ('A' if observed else 'P', abs(day)))
                PackingItem.objects.create(packing=obj, quantity=10, net_weight_kg=2)
                self.forecast(obj, day, actual=observed)
                entries.append((day, obj))
        wrong_transport = Packing.objects.create(shipment_type='air', packing_number='ACCEPT-AIR')
        removed = Packing.objects.create(shipment_type='sea', packing_number='ACCEPT-DELETED')
        self.forecast(wrong_transport, 2)
        self.forecast(removed, 2)
        Packing.objects.filter(pk=removed.pk).update(is_deleted=True)
        self.assert_acceptance_windows('packing', planned, actual, 'packing_number', 'sea')

    def test_acceptance_live_and_review_exports(self):
        # Compare actual exported membership to the already scoped centre
        # list, including empty cohorts. Existing tests assert exact live
        # capacities/review membership; these assertions add export parity.
        waiting = self.order()
        self.stage(waiting, GIO_STAGE)
        self.forecast(self.order(), -1)
        self.order()  # missing forecast
        response = self.get()
        for row in response.context['live'] + response.context['reviews']:
            count = row['totals'].count if 'totals' in row else row['count']
            with self.subTest(kind='order', cohort=row['key']):
                centre = self.drill(row, count)
                documents = [obj.document_number or str(obj.pk)
                             for obj in centre.context['page'].object_list]
                self.assert_acceptance_export(row, documents)
        self.grant('order.view_packing')
        group,_ = Group.objects.get_or_create(name=Packing.VIEW_ONLY_GROUP)
        self.viewer.groups.add(group)
        packing = Packing.objects.create(shipment_type='sea', packing_number='ACCEPT-LIVE')
        self.stage(packing, 'حمل')
        self.forecast(packing, -1)
        PackingItem.objects.create(packing=packing, quantity=10, net_weight_kg=2)
        response = self.get(kind='packing')
        self.assertEqual(next(row['totals'].count for row in response.context['live']
                              if row['key']=='shipping'), 1)
        for row in response.context['live'] + response.context['reviews']:
            count = row['totals'].count if 'totals' in row else row['count']
            with self.subTest(kind='packing', cohort=row['key']):
                centre = self.drill(row, count)
                documents = [obj.document_number or str(obj.pk)
                             for obj in centre.context['page'].object_list]
                self.assert_acceptance_export(row, documents)

    def test_query_count_does_not_scale_with_order_count(self):
        self.forecast(self.order(),1)
        self.get()
        with CaptureQueriesContext(connection) as small:
            first = self.get()
        for _ in range(12):
            self.forecast(self.order(),1)
        with CaptureQueriesContext(connection) as large:
            second = self.get()
        self.assertEqual(self.panel(second,'planned')['totals'].count,
                         self.panel(first,'planned')['totals'].count+12)
        self.assertLessEqual(len(large),len(small)+2)
