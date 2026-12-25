"""Phase 11B: separate stored forecasts from live Packing capacity."""
from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import connection, transaction
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.template.loader import get_template
from django.urls import reverse
from django.utils import timezone

from extra_data.models import Item, ItemWeight, PurchaseGroup
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .gio_planning import GIO_STAGE
from .models import Order, GIO, GIOItem, Packing, PackingItem
from .packing_planning import planning_queryset, validate_new_packing_allocation
from .scheduling_seed import seed_policy


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingPlanningTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='packing_plan_admin',password=None)
        self.client.force_login(self.admin)
        self.client.cookies['portal_scheduling_language']='en'
        self.url=reverse('order:quick_packing.planning')
        self.ct=ContentType.objects.get_for_model(Order)
        self.today=timezone.localdate()

    def order(self, stage=GIO_STAGE, **kwargs):
        order=Order.objects.create(quantity=100,creator_user=self.admin,**kwargs)
        event=WorkFlow.objects.create(content_type=self.ct,object_id=order.pk,state=stage,
            current_state_name=stage,wf_status=3,to_user=self.admin)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        order.refresh_from_db()
        return order

    def allocate(self,order,gio=0,packed=0):
        if gio:
            GIOItem.objects.create(order=order,gio=GIO.objects.create(gio_date=date.today()),quantity=gio)
        if packed:
            PackingItem.objects.create(order=order,packing=Packing.objects.create(shipment_type='air'),quantity=packed)

    def forecast(self,order,target,days,status='provisional',observed=False,previous=None):
        policy,_=seed_policy('order',user=self.admin,publish=True)
        when=timezone.now()+timedelta(days=days)
        # The history trigger allows retiring a current revision, never editing
        # its dates. A replacement must carry forward the initial baseline.
        if previous is not None:
            WorkflowForecast.objects.filter(pk=previous.pk).update(is_current=False)
        return WorkflowForecast.objects.create(content_type=self.ct,object_id=order.pk,
            policy=policy,policy_version=policy.version,target_stage=target,target_event='entry',
            source_stage='order.payment_gio',as_of=timezone.now(),forecast_status=status,
            forecast_source='calculated',effective_estimated_at=when,calculated_estimated_at=when,
            revision=previous.revision+1 if previous else 1,
            initial_estimated_at=previous.initial_estimated_at if previous else when,
            context_snapshot={'result':{'ready_now':observed}})

    def test_partial_ready_and_future_balances(self):
        order=self.order()
        self.allocate(order,gio=60,packed=40)
        self.forecast(order,'order.first_packing_readiness',-2,'estimated',True)
        full=self.forecast(order,'order.full_packing_readiness',5)
        row=planning_queryset(self.admin,self.today).get(pk=order.pk)
        self.assertEqual((row.active_gio,row.active_packing,row.packing_ready_quantity,row.future_quantity),(60,40,20,40))
        self.assertEqual(row.planning_at,full.effective_estimated_at)
        self.assertIsNone(row.first_at)
        with transaction.atomic():
            locked=Order.objects.select_for_update().get(pk=order.pk)
            self.assertEqual(validate_new_packing_allocation(locked,self.admin,20),20)
            self.assertTrue(locked.validate_for_packing(20)[0])
            with self.assertRaises(ValueError):
                validate_new_packing_allocation(locked,self.admin,21)
        response=self.client.get(self.url,{'status':'partial'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['stats']['partial'],1)
        self.assertEqual(response.context['rows'][0]['distance'],5)

    def test_future_and_return_never_gain_capacity_from_forecast(self):
        future=self.order('تایید بازرگانی')
        self.allocate(future,gio=60)
        self.forecast(future,'order.first_packing_readiness',-2,'estimated',True)
        row=planning_queryset(self.admin,self.today).get(pk=future.pk)
        self.assertEqual(row.packing_ready_quantity,0)
        self.assertEqual(row.future_quantity,100)
        self.assertIsNone(row.planning_at)
        with transaction.atomic():
            with self.assertRaises(ValueError):
                validate_new_packing_allocation(future,self.admin,1)
        count=Packing.objects.count()
        response=self.client.post(reverse('order:quick_packing'),
            {'shipment_type':'air','form-TOTAL_FORMS':2,'form-1-order':future.pk,'form-1-quantity':1})
        self.assertEqual(response.status_code,400)
        self.assertIn('Order is not currently available for Packing.',str(response.json()['res']))
        self.assertEqual(Packing.objects.count(),count)
        self.assertFalse(PackingItem.objects.filter(order=future).exists())

    def test_ready_waiting_and_fully_packed(self):
        ready=self.order(); self.allocate(ready,gio=100,packed=40)
        waiting=self.order()
        packed=self.order(); self.allocate(packed,gio=100,packed=100)
        response=self.client.get(self.url)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['stats']['ready'],1)
        self.assertEqual(response.context['stats']['waiting'],1)
        self.assertEqual({r['order'].pk for r in response.context['rows']},{ready.pk,waiting.pk})
        row=planning_queryset(self.admin,self.today).get(pk=ready.pk)
        self.assertEqual((row.packing_ready_quantity,row.future_quantity),(60,0))

    def test_deleted_parent_and_excluded_orders(self):
        order=self.order()
        self.allocate(order,gio=60)
        GIO.objects.filter(gioitems__order=order).update(is_deleted=True)
        row=planning_queryset(self.admin,self.today).get(pk=order.pk)
        self.assertEqual(row.packing_ready_quantity,0)
        self.assertTrue(row.packing_problem)
        for kw in ({'cancel':True},{'sales_admin_cancel':True},{'is_bazar':True},{'is_wh':True}):
            excluded=self.order(**kw)
            self.assertFalse(planning_queryset(self.admin,self.today).filter(pk=excluded.pk).exists())

    def test_filters_paging_permissions_and_read_only(self):
        for _ in range(26):
            self.order('تایید بازرگانی',transportation_method='sea')
        self.order('تایید بازرگانی',transportation_method='air')
        counts=(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count(),Packing.objects.count())
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculated')):
            response=self.client.get(self.url,{'transport':'sea','incomplete':'1','page':2})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['page'].paginator.count,26)
        self.assertEqual(len(response.context['rows']),1)
        self.assertEqual(response.context['stats']['attention'],26)
        self.assertEqual(counts,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count(),Packing.objects.count()))
        self.assertEqual(self.client.get(self.url,{'date_from':'2026-12-01','date_to':'2026-11-01'}).status_code,400)
        self.assertEqual(self.client.post(self.url).status_code,405)
        self.client.force_login(get_user_model().objects.create_user(username='no_packing_plan'))
        self.assertEqual(self.client.get(self.url).status_code,403)

    def test_stored_forecast_date_filter_and_delay(self):
        order=self.order('تایید بازرگانی')
        original=self.forecast(order,'order.first_packing_readiness',1)
        first=self.forecast(order,'order.first_packing_readiness',3,previous=original)
        self.forecast(order,'order.full_packing_readiness',7)
        original.refresh_from_db()
        self.assertFalse(original.is_current)
        self.assertEqual(original.effective_estimated_at,original.initial_estimated_at)
        self.assertEqual(first.revision,2)
        self.assertEqual(first.initial_estimated_at,original.initial_estimated_at)
        day=timezone.localdate(first.effective_estimated_at)
        response=self.client.get(self.url,{'date_from':day.isoformat(),'date_to':day.isoformat(),'delayed':'1'})
        self.assertEqual(response.status_code,200)
        self.assertEqual([r['order'].pk for r in response.context['rows']],[order.pk])
        self.assertTrue(response.context['rows'][0]['delayed'])

    def test_original_packing_datatable_post(self):
        ready=self.order(); self.allocate(ready,gio=60,packed=40)
        future=self.order('تایید بازرگانی'); self.allocate(future,gio=60)
        url=reverse('order:quick_packing.datatable')
        # Follow the browser protocol: initialize normalizes id to pk and
        # includes the unnamed row-tools placeholder. Raw column_defs do not.
        init=self.client.get(url,{'action':'initialize'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(init.status_code,200)
        columns=init.json()['columns']
        names=[col['name'] for col in columns]
        self.assertIn('pk',names)
        self.assertIn('',names)
        params={'draw':'1','start':'0','length':'10','search[value]':'','search[regex]':'false',
                'order[0][column]':str(names.index('order_number')),'order[0][dir]':'asc'}
        for index,col in enumerate(columns):
            prefix=f'columns[{index}]'
            name=col['name']
            params.update({f'{prefix}[data]':col.get('data') or '',f'{prefix}[name]':name,
                           f'{prefix}[searchable]':str(col.get('searchable',True)).lower(),
                           f'{prefix}[orderable]':str(col.get('orderable',True)).lower(),
                           f'{prefix}[search][value]':'',f'{prefix}[search][regex]':'false'})
        response=self.client.post(url,params,HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,200)
        rows=response.json()['data']
        self.assertEqual(len(rows),1)
        self.assertEqual(str(rows[0]['order_number']),ready.order_number)
        self.assertEqual(float(rows[0]['available_for_packing']),20)
        self.assertEqual(int(rows[0]['pk']),ready.pk)
        self.assertEqual(response.json()['recordsFiltered'],1)

    def test_query_count_does_not_scale_with_page_size(self):
        self.order()
        with CaptureQueriesContext(connection) as small:
            self.client.get(self.url)
        for _ in range(20):
            self.order()
        with CaptureQueriesContext(connection) as large:
            self.client.get(self.url)
        self.assertLessEqual(len(large),len(small)+2)

    def test_final_item_weight_and_unpacked_weight(self):
        group=PurchaseGroup.objects.create(title='Packing plan test group')
        # bulk_create avoids the external sequence-reset helper in Item.save.
        sale,trade=Item.objects.bulk_create([
            Item(sku='PLAN-SALE',part_number='SALE-PART',purchase_group=group),
            Item(sku='PLAN-TRADE',part_number='TRADE-PART',purchase_group=group),
        ])
        ItemWeight.objects.create(sku=sale,weight=0.1,creator_user=self.admin)
        ItemWeight.objects.create(sku=trade,weight=0.25,creator_user=self.admin)
        order=self.order(item=sale,item_trade=trade)
        self.allocate(order,gio=60,packed=40)
        row=planning_queryset(self.admin,self.today).get(pk=order.pk)
        self.assertEqual(row.final_sku,trade.sku)
        self.assertEqual(row.final_part,trade.part_number)
        self.assertAlmostEqual(row.unit_weight,0.25)
        self.assertAlmostEqual(row.computed_weight,15)

    def test_planning_is_outside_main_flex_layout(self):
        # Check the template boundary, not just the presence of the panel:
        # placing it inside packing-layout makes it a third flex column.
        source=get_template('order/packing/quick_packing_create.html').template.source
        self.assertIn('class="pk-details-content"',source)
        self.assertRegex(source,r'</aside>\s*</div>\s*{% if show_packing_planning %}')
        self.assertIn("include 'order/packing/planning.html'",source)
        self.assertIn('.pk-details-content[hidden]',source)

    def test_interactive_facets_and_exact_counts(self):
        ready=self.order()
        self.allocate(ready,gio=100,packed=20)
        partial=self.order()
        self.allocate(partial,gio=60,packed=40)
        self.forecast(partial,'order.full_packing_readiness',3)
        waiting=self.order()
        future=self.order('تایید بازرگانی')
        self.forecast(future,'order.first_packing_readiness',7)
        self.forecast(future,'order.full_packing_readiness',7)
        expected={'ready':{ready.pk},'partial':{partial.pk},'wait':{waiting.pk},
                  'within3':{partial.pk},'within7':{partial.pk,future.pk},
                  'attention':{waiting.pk},'all':{ready.pk,partial.pk,waiting.pk,future.pk}}
        for facet,ids in expected.items():
            response=self.client.get(self.url,{'facet':facet})
            self.assertEqual(response.status_code,200)
            self.assertEqual({r['order'].pk for r in response.context['rows']},ids)
            self.assertEqual(response.context['stats']['ready'],1)
            self.assertEqual(response.context['stats']['partial'],1)
            self.assertContains(response,'data-planning-facet="'+facet+'" aria-pressed="true"')
        self.assertIn('planning;dur=',response['Server-Timing'])
        self.assertEqual(self.client.get(self.url,{'facet':'invalid'}).status_code,400)
        self.assertEqual(self.client.get(self.url,{'facet':'ready','lang':'fa'}).context['rows'][0]['stage'],GIO_STAGE)
        self.assertEqual(self.client.get(self.url,{'facet':'ready','lang':'en'}).context['rows'][0]['stage'],'Payment / Packing / GIO')

    def test_batch_projection_matches_original_sql(self):
        from .planning_read import load
        from .packing_planning import summary,filter_planning
        partial=self.order()
        self.allocate(partial,gio=60,packed=40)
        self.forecast(partial,'order.first_packing_readiness',-1,'estimated',True)
        self.forecast(partial,'order.full_packing_readiness',3)
        ready=self.order()
        self.allocate(ready,gio=100)
        waiting=self.order()
        self.order(cancel=True)
        for filters in ({},{'status':'partial'},{'incomplete':True},{'search':ready.order_number}):
            original=filter_planning(planning_queryset(self.admin,self.today),filters,self.today)
            rows,stats=load(self.admin,'packing',self.today,{**filters,'facet':'all'})
            self.assertEqual(stats,summary(original,self.today))
            self.assertEqual({r.pk for r in rows},set(original.values_list('pk',flat=True)))
            for row in rows:
                old=original.get(pk=row.pk)
                for field in ('packing_ready_quantity','future_quantity','packing_problem','planning_day','initial_day'):
                    self.assertEqual(getattr(row,field),getattr(old,field),field)
