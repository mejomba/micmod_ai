"""Phase 11A regression: planning is read-only and never grants selection."""
from datetime import date, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.core.paginator import Paginator
from django.urls import reverse
from django.utils import timezone
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .models import Order, GIO, GIOItem
from .gio_planning import (planning_queryset, ready_orders, validate_new_allocation,
                           page_rows, GIO_STAGE)
from .forms import GIOItemForm
from .packing_planning import packing_capacity_queryset, validate_new_packing_allocation
from .scheduling_rules import GIO_REGISTRATION_STAGES
from .scheduling_seed import seed_policy
from .forecast_service import recalculate
from .scheduling_milestones import GIO_ENTRY


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class GIOPlanningTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='gio_plan_admin',password=None)
        self.viewer = get_user_model().objects.create_user(username='gio_plan_viewer',password=None)
        self.client.force_login(self.admin)
        self.client.cookies['portal_scheduling_language']='en'
        self.url = reverse('order:quick_gio.planning')
        self.ct = ContentType.objects.get_for_model(Order)

    def order(self, stage='تایید بازرگانی', *, owner=None, **kwargs):
        owner = owner or self.admin
        order = Order.objects.create(quantity=100, creator_user=owner, **kwargs)
        event = WorkFlow.objects.create(content_type=self.ct, object_id=order.pk,
            state=stage, current_state_name=stage, wf_status=3, to_user=owner)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        order.refresh_from_db()
        return order

    def test_future_never_selectable_even_with_direct_post(self):
        future = self.order('تایید مدیر فروش')
        self.assertFalse(ready_orders(self.admin).filter(pk=future.pk).exists())
        with self.assertRaises(ValueError):
            validate_new_allocation(future,self.admin,1)
        payload = {'gio_date':date.today().isoformat(),'form-TOTAL_FORMS':2,
                   'form-1-order':future.pk,'form-1-quantity':1}
        before = GIO.objects.count()
        response = self.client.post(reverse('order:quick_gio'),payload,content_type='application/json')
        self.assertEqual(response.status_code,400)
        self.assertEqual(GIO.objects.count(),before)
        self.assertFalse(GIOItem.objects.filter(order=future).exists())

    def test_every_trade_stage_registers_gio_but_only_payment_stage_packs(self):
        for stage in GIO_REGISTRATION_STAGES:
            with self.subTest(stage=stage):
                order = self.order(stage)
                GIOItem.objects.create(order=order, gio=GIO.objects.create(gio_date=date.today()), quantity=40)
                self.assertTrue(ready_orders(self.admin).filter(pk=order.pk).exists())
                self.assertEqual(validate_new_allocation(order, self.admin, 60), 60)
                row = packing_capacity_queryset(Order.objects.filter(pk=order.pk)).get()
                self.assertEqual(row.packing_ready_quantity, 40 if stage == GIO_STAGE else 0)
                if stage != GIO_STAGE:
                    with self.assertRaises(ValueError):
                        validate_new_packing_allocation(order, self.admin, 1)

    def test_closed_unknown_and_sales_stages_do_not_register(self):
        for stage, attrs in [('پیش نویس', {}), ('تایید مدیر فروش', {}),
                             ('مرحله نهایی', {}), ('unknown', {}),
                             ('تایید بازرگانی', {'is_over': True})]:
            with self.subTest(stage=stage, attrs=attrs):
                order = self.order(stage, **attrs)
                self.assertFalse(ready_orders(self.admin).filter(pk=order.pk).exists())
                with self.assertRaises(ValueError):
                    validate_new_allocation(order, self.admin, 1)

    def test_return_preserves_old_gio_and_blocks_new_or_increase(self):
        order = self.order('تایید بازرگانی')
        gio = GIO.objects.create(gio_date=date.today())
        row = GIOItem.objects.create(order=order, gio=gio, quantity=40)
        event = WorkFlow.objects.create(content_type=self.ct, object_id=order.pk,
            state='تایید بازرگانی', current_state_name='تایید مدیر فروش', wf_status=2, to_user=self.admin)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        order.refresh_from_db()
        self.assertFalse(ready_orders(self.admin).filter(pk=order.pk).exists())
        from .gio_planning import validate_gio_item_change
        self.assertEqual(validate_gio_item_change(order, self.admin, 40, gio, row), 40)
        with self.assertRaises(ValueError):
            validate_gio_item_change(order, self.admin, 41, gio, row)
        with self.assertRaises(ValueError):
            validate_new_allocation(order, self.admin, 1)
        row.refresh_from_db()
        self.assertEqual(row.quantity, 40)

    def test_legacy_form_allows_early_trade_registration_and_rejects_over_capacity(self):
        order = self.order('تایید بازرگانی')
        gio = GIO.objects.create(gio_date=date.today())
        form = GIOItemForm(data={'order': order.pk, 'gio': gio.pk, 'quantity': 40})
        self.assertTrue(form.is_valid(), form.errors)
        GIOItem.objects.create(order=order, gio=gio, quantity=40)
        second = GIO.objects.create(gio_date=date.today())
        form = GIOItemForm(data={'order': order.pk, 'gio': second.pk, 'quantity': 61})
        self.assertFalse(form.is_valid())
        self.assertIn('Quantity exceeds live GIO capacity.', form.non_field_errors())

    def test_view_only_user_cannot_create_gio_by_post(self):
        order = self.order('تایید بازرگانی')
        self.client.force_login(self.viewer)
        before = GIO.objects.count()
        response = self.client.post(reverse('order:quick_gio'),
            {'gio_date': date.today().isoformat(), 'form-TOTAL_FORMS': 2,
             'form-1-order': order.pk, 'form-1-quantity': 1}, content_type='application/json')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(GIO.objects.count(), before)

    def test_legacy_gio_picker_hides_payments_and_keeps_quantity(self):
        from django.contrib.auth.models import Group

        order = self.order(GIO_STAGE, owner=self.viewer, price_trade=76543)
        self.client.force_login(self.viewer)
        url = reverse('core:select2.base.search', args=['order', 'order', 'order_title'])
        params = {'view_name': 'order_in_gio_item', 'q': str(order.pk)}
        response = self.client.get(url, params)
        self.assertEqual(response.status_code, 200)
        item = response.json()['items'][0]
        self.assertEqual(item['quantity'], [100])
        self.assertFalse({'total_paid', 'remaining_amount', 'can_gio', 'total_price'} & item.keys())
        forged = reverse('core:select2.base.search', args=['order', 'order', 'total_paid'])
        self.assertEqual(self.client.get(forged, params).status_code, 403)
        self.viewer.groups.add(Group.objects.create(name='trade_user'))
        item = self.client.get(url, params).json()['items'][0]
        self.assertIn('total_paid', item)
        self.assertIn('total_price', item)

    def test_mac_gio_pickers_and_row_dialog_obey_order_scope(self):
        from micmod_base.base import Currency

        self.viewer.groups.add(Group.objects.get_or_create(name='mac')[0])
        self.viewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='order', codename__in=('view_order', 'view_gio', 'view_gioitem'),
        ))
        self.client.force_login(self.viewer)
        currency = Currency.objects.create(title='QA dollar', title_en='USD')
        order = self.order(GIO_STAGE, owner=self.viewer, buy_operator='mac', price_trade=7,
                           price_mac=8, price=9, currency=currency, quantity_mac=5)
        outside = self.order(GIO_STAGE, owner=self.viewer, buy_operator='me', price_trade=123456)
        lookup = reverse('core:select2.base.search', args=['order', 'order', 'order_title'])
        params = {'view_name': 'order_in_gio_item', 'q': str(order.pk)}
        item = self.client.get(lookup, params).json()['items'][0]
        self.assertEqual((item['price_mac'], item['price_trade'], item['final_price'],
                          item['total_price'], item['currency']), (8, 7, 9, [45], 'USD'))
        self.assertFalse({'total_paid', 'remaining_amount', 'can_gio', 'payment_info', 'price'} & item.keys())
        self.assertEqual(self.client.get(lookup, {**params, 'q': str(outside.pk)}).json()['items'], [])
        self.assertEqual(self.client.get(lookup, {**params, 'view_name': 'order_in_paymnet_item'}).status_code, 403)
        picker = reverse('order:quick_gio.datatable')
        columns = self.client.get(picker, {'action': 'initialize'}).json()['columns']
        data = {'draw': 1, 'length': 10, 'start': 0, 'search[value]': '', 'search[regex]': 'false',
                'order[0][column]': 0, 'order[0][dir]': 'desc'}
        for i, col in enumerate(columns):
            for key in ('name', 'data', 'searchable', 'orderable'):
                data[f'columns[{i}][{key}]'] = str(col.get(key, col['name'])).lower()
            data[f'columns[{i}][search][value]'] = ''
            data[f'columns[{i}][search][regex]'] = 'false'
        response = self.client.post(picker, data, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['recordsFiltered'], 1)
        row = response.json()['data'][0]
        self.assertEqual([row[key] for key in ('price_mac', 'price_trade', 'final_price', 'total_price')],
                         [8, 7, 9, 45])
        self.assertIn('USD', row['currency'])
        self.assertNotContains(response, '123456')
        self.assertNotIn('total_paid', row)
        self.assertEqual(self.client.post(picker, {**data, 'columns[0][data]': 'payment_info'}).status_code, 403)
        self.assertEqual(self.client.get(picker, {'action': 'details', 'pk': outside.pk}).status_code, 404)
        gio = GIO.objects.create(gio_date=date.today(), creator_user=self.viewer)
        line = GIOItem.objects.create(order=order, gio=gio, quantity=1)
        hidden = GIOItem.objects.create(order=outside, gio=gio, quantity=1)
        for saved in (line, hidden):
            dialog = self.client.get(reverse('order:gioitem.update', args=[saved.pk]),
                                     HTTP_X_REQUESTED_WITH='XMLHttpRequest')
            self.assertEqual(dialog.status_code, 200)
            html = dialog.json()['res']
            self.assertEqual('class="order-prices' in html, saved == line)
            self.assertNotIn('123456', html)
            self.assertNotIn('total_paid', html)
        self.assertFalse(self.viewer.has_perm('order.change_order'))

    def test_scoped_gio_document_and_body_id_cannot_cross_owners(self):
        self.viewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='order',
            codename__in=('view_gio', 'change_gio', 'add_gioitem', 'delete_gio'),
        ))
        self.client.force_login(self.viewer)
        own = GIO.objects.create(gio_date=date.today(), creator_user=self.viewer)
        other = GIO.objects.create(gio_date=date.today(), creator_user=self.admin, description='private')
        order = self.order(owner=self.viewer)
        create = reverse('order:quick_gio')
        foreign = reverse('order:quick_gio', args=[other.pk])
        own_url = reverse('order:quick_gio', args=[own.pk])
        body = {'gio_id': other.pk, 'gio_date': date.today().isoformat(),
                'description': 'changed', 'form-TOTAL_FORMS': 2,
                'form-1-order': order.pk, 'form-1-quantity': 1}
        self.assertEqual(self.client.get(foreign).status_code, 404)
        for url in (foreign, create):
            response = self.client.post(url, body, content_type='application/json')
            self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.post(own_url, body, content_type='application/json').status_code, 400)
        self.assertEqual(self.client.get(reverse('order:gio.update', args=[other.pk])).status_code, 404)
        item_url = reverse('order:gioitem.view')
        response = self.client.post(item_url, {'gio': other.pk, 'order': order.pk, 'quantity': 1})
        self.assertEqual(response.status_code, 400)
        endpoint = reverse('order:order_and_sepidar')
        with patch('order.views.gio_preview_groups') as preview, patch('order.views.send_gio_groups') as send:
            response = self.client.get(endpoint, {'view_name': 'trade_buy_factor_preview', 'gio_id': other.pk})
            self.assertEqual(response.status_code, 404)
            response = self.client.post(endpoint + '?view_name=trade_buy_factor',
                                        {'gio_id': other.pk}, content_type='application/json')
            self.assertEqual(response.status_code, 404)
            preview.assert_not_called()
            send.assert_not_called()
        response = self.client.post(reverse('core:delete'), {
            'app_label': 'order', 'model': 'gio', 'object_id': other.pk,
        }, content_type='application/json')
        self.assertEqual(response.status_code, 403)
        other.refresh_from_db()
        self.assertEqual(other.description, 'private')
        self.assertEqual(other.creator_user, self.admin)
        self.assertFalse(other.is_deleted)
        self.assertFalse(GIOItem.objects.filter(gio=other).exists())
        body['gio_id'] = own.pk
        self.assertEqual(self.client.post(create, body, content_type='application/json').status_code, 200)
        self.assertTrue(GIOItem.objects.filter(gio=own, order=order, quantity=1).exists())
        own.refresh_from_db()
        self.assertEqual(own.creator_user, self.viewer)
        self.assertEqual(self.client.get(own_url).status_code, 200)
        self.client.force_login(self.admin)
        body['form-TOTAL_FORMS'] = 1
        self.assertEqual(self.client.post(own_url, body, content_type='application/json').status_code, 200)
        own.refresh_from_db()
        self.assertEqual(own.creator_user, self.viewer)
        self.assertEqual(own.editor_user, self.admin)

    def test_capacity_and_partial_allocations(self):
        ready = self.order(GIO_STAGE)
        gio = GIO.objects.create(gio_date=date.today())
        other = GIO.objects.create(gio_date=date.today())
        GIOItem.objects.create(order=ready,gio=gio,quantity=30)
        GIOItem.objects.create(order=ready,gio=other,quantity=20)
        obj = ready_orders(self.admin).get(pk=ready.pk)
        self.assertEqual(obj.remaining_gio,50)
        self.assertEqual(obj.selection_capacity,50)
        self.assertEqual(validate_new_allocation(ready,self.admin,50),50)
        with self.assertRaises(ValueError):
            validate_new_allocation(ready,self.admin,51)

    def test_cancelled_and_external_scope(self):
        for kwargs in ({'cancel':True},{'sales_admin_cancel':True},{'is_bazar':True},{'is_wh':True}):
            obj = self.order(GIO_STAGE,**kwargs)
            self.assertFalse(ready_orders(self.admin).filter(pk=obj.pk).exists())
            self.assertFalse(planning_queryset(self.admin).filter(pk=obj.pk).exists())

    def test_unknown_pagination_and_no_writes(self):
        for _ in range(26):
            self.order()
        self.order(GIO_STAGE)
        forecasts = WorkflowForecast.objects.count()
        queue = WorkflowForecastRefresh.objects.count()
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculated')):
            response = self.client.get(self.url,{'page':2,'incomplete':'1'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['stats']['unknown'],26)
        self.assertEqual(len(response.context['rows']),1)
        self.assertEqual(WorkflowForecast.objects.count(),forecasts)
        self.assertEqual(WorkflowForecastRefresh.objects.count(),queue)
        self.assertNotContains(response,'gio-pick-order')

    def test_permission_and_scope(self):
        foreign = self.order()
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label='order',codename='view_order'),
            Permission.objects.get(content_type__app_label='workflow',codename='view_workflowforecast'))
        response = self.client.get(self.url)
        self.assertEqual(response.status_code,200)
        self.assertFalse(any(r['order'].pk==foreign.pk for r in response.context['rows']))

    def test_reassignment_does_not_reset_age(self):
        order = self.order()
        WorkFlow.objects.filter(pk=order.last_work_flow_id).update(created_date=timezone.now()-timedelta(days=5))
        event = WorkFlow.objects.create(content_type=self.ct,object_id=order.pk,
            state='تایید بازرگانی', current_state_name='تایید بازرگانی',wf_status=4,to_user=self.viewer)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        response = self.client.get(self.url)
        row = response.context['rows'][0]
        self.assertEqual(row['stage_days'],5)
        self.assertEqual(row['assignee'],self.viewer.username)

    def test_combined_filters_and_invalid_range(self):
        sea = self.order(transportation_method='sea')
        self.order(transportation_method='air')
        # Both generated order numbers share the year prefix; transport
        # filtering must distinguish them without relying on fake numbers.
        prefix = sea.order_number.rsplit('-', 1)[0] + '-'
        response=self.client.get(self.url,{'search':prefix,'transport':'sea','incomplete':'1'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['page'].paginator.count,1)
        self.assertEqual([r['order'].pk for r in response.context['rows']], [sea.pk])
        self.assertEqual(self.client.get(self.url,{'date_from':'2026-12-01','date_to':'2026-11-01'}).status_code,400)

    def test_stored_forecast_and_inclusive_date_filter(self):
        seed_policy('order', user=self.admin, publish=True)
        order = self.order(production_lead_time=0, transportation_method='air')
        recalculate('order',order.pk)
        stored = WorkflowForecast.objects.get(content_type=self.ct,object_id=order.pk,
            target_stage=GIO_ENTRY,target_event='entry',is_current=True)
        self.assertIsNotNone(stored.effective_estimated_at)
        row = planning_queryset(self.admin).get(pk=order.pk)
        self.assertEqual(row.planning_at,stored.effective_estimated_at)
        day = timezone.localdate(stored.effective_estimated_at)
        response = self.client.get(self.url,{'date_from':day.isoformat(),'date_to':day.isoformat()})
        self.assertEqual(response.status_code,200)
        self.assertEqual([r['order'].pk for r in response.context['rows']],[order.pk])
        self.assertTrue(ready_orders(self.admin).filter(pk=order.pk).exists())

    def test_old_actual_entry_after_return_is_not_future_forecast(self):
        seed_policy('order', user=self.admin, publish=True)
        order = self.order(GIO_STAGE, production_lead_time=0)
        recalculate('order', order.pk)
        stored = WorkflowForecast.objects.get(content_type=self.ct,object_id=order.pk,
            target_stage=GIO_ENTRY,target_event='entry',is_current=True)
        self.assertEqual(stored.forecast_status,'actual')
        event = WorkFlow.objects.create(content_type=self.ct,object_id=order.pk,
            state=GIO_STAGE,current_state_name='تایید نهایی بازرگانی',wf_status=2,to_user=self.admin)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        obj = planning_queryset(self.admin).get(pk=order.pk)
        self.assertFalse(obj.ready)
        self.assertIsNone(obj.planning_at)

    def test_valid_row_followed_by_future_row_rolls_back_entire_request(self):
        ready, future = self.order('تایید بازرگانی'), self.order('تایید مدیر فروش')
        payload = {'gio_date':date.today().isoformat(),'form-TOTAL_FORMS':3,
                   'form-1-order':ready.pk,'form-1-quantity':20,
                   'form-2-order':future.pk,'form-2-quantity':1}
        before = GIO.objects.count()
        response = self.client.post(reverse('order:quick_gio'),payload,content_type='application/json')
        self.assertEqual(response.status_code,400)
        self.assertEqual(GIO.objects.count(),before)
        self.assertFalse(GIOItem.objects.filter(order__in=[ready,future]).exists())
        payload['form-TOTAL_FORMS']=2
        response = self.client.post(reverse('order:quick_gio'),payload,content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.assertEqual(GIOItem.objects.get(order=ready).quantity,20)

    def test_legacy_form_rejects_new_future_order(self):
        order = self.order('تایید مدیر فروش')
        gio = GIO.objects.create(gio_date=date.today())
        form = GIOItemForm(data={'order':order.pk,'gio':gio.pk,'quantity':1})
        self.assertFalse(form.is_valid())
        self.assertIn('Order is not available for GIO.',form.non_field_errors())

    def test_page_rows_batch_queries(self):
        for _ in range(26):
            self.order()
        def fetch(page_size):
            qs = planning_queryset(self.admin).filter(ready=False).select_related(
                'last_work_flow__to_user','brand').order_by('pk')
            page = Paginator(qs,page_size).page(1)
            with CaptureQueriesContext(connection) as queries:
                rows = list(page_rows(page,timezone.localdate(),False))
            self.assertEqual(len(rows),page_size)
            return len(queries)
        small = fetch(1)
        large = fetch(25)
        self.assertLessEqual(large,small+1)

    def test_original_picker_datatable_post_renders_live_capacity(self):
        # Order.save() assigns the real order number on creation.
        ready = self.order('تایید بازرگانی', owner=self.viewer)
        payment = self.order(GIO_STAGE, owner=self.viewer)
        future = self.order('تایید مدیر فروش', owner=self.viewer)
        outside_scope = self.order('تایید بازرگانی')
        gio = GIO.objects.create(gio_date=date.today())
        GIOItem.objects.create(order=ready, gio=gio, quantity=30)
        self.viewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='order',
            codename__in=('view_order', 'add_gio', 'add_gioitem'),
        ))
        self.client.force_login(self.viewer)
        columns = ('order_number', 'item__part_number', 'quantity',
                   'remaining_quantity', 'currency', 'buy_factor')
        params = {'length': '1',
                  'search[value]': '', 'search[regex]': 'false',
                  'order[0][column]': '0', 'order[0][dir]': 'desc'}
        for index, name in enumerate(columns):
            prefix = f'columns[{index}]'
            enabled = 'true' if index < 2 else 'false'
            params.update({f'{prefix}[data]': name, f'{prefix}[name]': name,
                           f'{prefix}[searchable]': enabled,
                           f'{prefix}[orderable]': enabled,
                           f'{prefix}[search][value]': '',
                           f'{prefix}[search][regex]': 'false'})
        expected = sorted((ready, payment), key=lambda order: order.order_number, reverse=True)
        for offset, order in enumerate(expected):
            with self.subTest(offset=offset):
                response = self.client.post(
                    reverse('order:quick_gio.datatable'),
                    {**params, 'draw': str(offset + 1), 'start': str(offset)},
                    HTTP_X_REQUESTED_WITH='XMLHttpRequest',
                )
                self.assertEqual(response.status_code, 200)
                payload = response.json()
                self.assertEqual(payload['recordsFiltered'], 2)
                self.assertEqual(len(payload['data']), 1)
                row = payload['data'][0]
                self.assertEqual(str(row['order_number']), order.order_number)
                self.assertIn(f'data-order-id="{order.pk}"', row['buy_factor'])
                capacity = 70 if order.pk == ready.pk else 100
                self.assertRegex(row['buy_factor'], rf'data-max-qty="{capacity}(?:\.0+)?"')
                for excluded in (future, outside_scope):
                    self.assertNotEqual(str(row['order_number']), excluded.order_number)
                    self.assertNotIn(f'data-order-id="{excluded.pk}"', row['buy_factor'])
        self.assertFalse(GIOItem.objects.filter(order=future).exists())

    def test_summary_facets_match_live_and_future_rows(self):
        ready=self.order(GIO_STAGE)
        unknown=self.order()
        future=self.order()
        policy,_=seed_policy('order',user=self.admin,publish=True)
        when=timezone.now()+timedelta(days=3)
        WorkflowForecast.objects.create(content_type=self.ct,object_id=future.pk,
            policy=policy,policy_version=policy.version,target_stage=GIO_ENTRY,target_event='entry',
            source_stage='order.trade_approval',as_of=timezone.now(),
            forecast_status='estimated',forecast_source='calculated',
            initial_estimated_at=when,calculated_estimated_at=when,effective_estimated_at=when)
        expected={'ready':{ready.pk},'within3':{future.pk},'within7':{future.pk},
                  'unknown':{unknown.pk},'attention':{unknown.pk},'all':{ready.pk,unknown.pk,future.pk}}
        for facet,ids in expected.items():
            response=self.client.get(self.url,{'facet':facet})
            self.assertEqual(response.status_code,200)
            self.assertEqual({r['order'].pk for r in response.context['rows']},ids)
            self.assertEqual(response.context['stats']['ready_count'],1)
            self.assertContains(response,'data-planning-facet="'+facet+'" aria-pressed="true"')
        self.assertEqual(self.client.get(self.url,{'facet':'invalid'}).status_code,400)
        self.assertIn('planning;dur=',response['Server-Timing'])
        self.assertEqual(self.client.get(self.url,{'facet':'ready','lang':'en'}).context['rows'][0]['stage'],'Payment / Packing / GIO')
        self.assertEqual(self.client.get(self.url,{'facet':'ready','lang':'fa'}).context['rows'][0]['stage'],GIO_STAGE)

    def test_batch_projection_matches_original_sql(self):
        from .planning_read import load
        from .gio_planning import summary,filter_planning
        today=timezone.localdate()
        ready=self.order(GIO_STAGE)
        gio=GIO.objects.create(gio_date=date.today())
        GIOItem.objects.create(order=ready,gio=gio,quantity=35)
        self.order()
        self.order(cancel=True)
        for filters in ({},{'incomplete':True},{'search':ready.order_number}):
            original=filter_planning(planning_queryset(self.admin),filters,today)
            expected=summary(original,today)
            rows,stats=load(self.admin,'gio',today,{**filters,'facet':'all'})
            self.assertEqual(stats,expected)
            self.assertEqual({r.pk for r in rows},set(original.values_list('pk',flat=True)))
            for row in rows:
                old=original.get(pk=row.pk)
                for field in ('ready','remaining_gio','selection_capacity','allocation_problem','planning_day'):
                    self.assertEqual(getattr(row,field),getattr(old,field),field)
