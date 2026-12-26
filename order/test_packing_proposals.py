"""Portal contracts for draft proposals. All data and ERP references are synthetic."""
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
import json
from types import SimpleNamespace
from urllib.parse import urlencode
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from openpyxl import load_workbook

from _keenthemes.libs.theme import KTTheme
from extra_data.models import Brand, Item, ItemWeight, PurchaseGroup
from micmod_base.base import Currency
from workflow.models import WorkFlow
from workflow.scheduling.history_values import json_value
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh

from .allocation_history import registration_evidence
from .allocation_milestones import READINESS_TARGETS, refresh_allocation_milestones
from .forecast_presentation import display_date
from .models import GIO, GIOItem, Order, OrderAllocationEvent, Packing, PackingItem, PackingProposal
from .packing_proposal_views import other_pending_proposals, selected_proposal_rows
from .packing_proposals import DRAFT, PROPOSAL_STAGES, mutate_proposal
from .packing_sepidar import plan_packing_transfers
from .scheduling_milestones import order_allocation_snapshot
from .scheduling_rules import PACKING_ALLOCATION_STAGE
from .scheduling_seed import seed_policy


def set_stage(obj, actor, stage, *, status=3):
    event = WorkFlow.objects.create(
        content_type=ContentType.objects.get_for_model(obj), object_id=obj.pk,
        state=stage, current_state_name=stage, wf_status=status, to_user=actor,
    )
    type(obj).objects.filter(pk=obj.pk).update(last_work_flow=event)
    obj.refresh_from_db()
    return event


class ProposalFixtures:
    def actor_with_groups(self, name, *groups, admin=False):
        manager = get_user_model().objects
        actor = manager.create_superuser(username=name) if admin else manager.create_user(username=name)
        actor.groups.add(*(Group.objects.get_or_create(name=group)[0] for group in groups))
        return actor

    def order(self, stage=PACKING_ALLOCATION_STAGE, actor=None, quantity=100, **fields):
        actor = actor or self.actor
        order = Order.objects.create(creator_user=actor, quantity=quantity, **fields)
        if stage:
            set_stage(order, actor, stage)
        return order

    def draft(self, actor=None, stage=DRAFT):
        actor = actor or self.actor
        document = Packing.objects.create(shipment_type='air', creator_user=actor)
        if stage:
            set_stage(document, actor, stage, status=5)
        return document

    def add_gio(self, order, quantity):
        gio = GIO.objects.create(gio_date=date(2026, 12, 23), creator_user=self.actor)
        return GIOItem.objects.create(gio=gio, order=order, quantity=quantity)

    def pending(self, packing, order, quantity='60', author=None):
        return PackingProposal.objects.create(
            packing=packing, order=order, quantity=Decimal(quantity),
            created_by=author or self.actor, updated_by=author or self.actor,
        )

    @staticmethod
    def action(client, packing, action, **data):
        return client.post(reverse('order:packing_proposal_action', args=[packing.pk]), {'action': action, **data})

    @staticmethod
    def delete(client, obj):
        return client.post(reverse('core:delete'), {
            'app_label': obj._meta.app_label, 'model': obj._meta.model_name, 'object_id': obj.pk,
        }, content_type='application/json')


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingProposalTests(ProposalFixtures, TestCase):
    def setUp(self):
        self.actor = self.actor_with_groups('proposal-editor', 'packing_user_p', admin=True)
        self.client.force_login(self.actor)
        for attribute in ('htmlAttributes', 'htmlClasses', 'javascriptFiles', 'cssFiles',
                          'vendorFiles', 'modeSwitchEnabled', 'modeDefault', 'direction'):
            self.addCleanup(setattr, KTTheme, attribute, getattr(KTTheme, attribute))

    def assert_error(self, response, code, status=409):
        self.assertEqual(response.status_code, status, response.content)
        payload = response.json()
        self.assertEqual(payload['error_code'], 'packing_proposal_' + code)
        self.assertTrue(payload['message_fa'])
        self.assertTrue(payload['message_en'])

    def test_create_proposal_only_and_refresh_without_GIO(self):
        order = self.order(PROPOSAL_STAGES[0])
        response = self.client.post(reverse('order:quick_packing'), {
            'shipment_type': 'air',
            'proposal_commands': json.dumps([{'action': 'add', 'order': order.pk, 'quantity': '60.125', 'note': 'QA proposal'}]),
        })
        self.assertEqual(response.status_code, 200, response.content)
        url = response.json()['res']['url']
        proposal = PackingProposal.objects.get(order=order)
        self.assertEqual(proposal.packing.workflow_state_index(), 0)
        self.assertEqual(proposal.quantity, Decimal('60.125'))
        self.assertEqual(proposal.revision, 1)
        self.assertEqual(proposal.created_by, self.actor)
        self.assertFalse(proposal.packing.packing_item_rel.exists())
        self.assertFalse(order.gio_items.exists())
        self.assertEqual(order_allocation_snapshot(order)['packing_registered_quantity'], 0)
        self.assertFalse(OrderAllocationEvent.objects.filter(kind='packing_item').exists())
        self.assertTrue(OrderAllocationEvent.objects.filter(kind='packing', subject_id=proposal.packing_id).exists())
        for lang in ('fa', 'en'):
            KTTheme.init()
            page = self.client.get(url, {'lang': lang})
            self.assertContains(page, 'id="kt_app_body"', count=1)
            self.assertContains(page, 'data-packing-row="proposal"')
            self.assertContains(page, 'data-key="pk_proposed"')
            self.assertContains(page, 'QA proposal')
            self.assertEqual(page.context['packings'], [])
            self.assertEqual(page.context['proposal_rows'][0][1]['capacity'], '0')
            self.assertEqual(page.context['proposal_rows'][0][1]['total_quantity'], '100')
            self.assertContains(page, 'data-proposal-total data-pk-number>100</strong>')
            self.assertContains(page, 'data-proposal-remaining data-pk-number>100</strong>')
            self.assertContains(page, 'data-key="pk_proposed_by"')
            self.assertNotContains(page, 'class="pk-rejected-proposals"')

    def test_mixed_create_is_atomic_and_uses_separate_rows(self):
        early = self.order(PROPOSAL_STAGES[0])
        ready = self.order()
        self.add_gio(ready, 40)
        url = reverse('order:quick_packing')
        payload = {'shipment_type': 'air', 'form-TOTAL_FORMS': 2,
                   'form-1-order': ready.pk, 'form-1-quantity': '40'}
        rejected = self.client.post(url, {
            **payload, 'initial_proposals': json.dumps([{'order': early.pk, 'quantity': '101'}]),
        })
        self.assert_error(rejected, 'capacity')
        self.assertFalse(Packing.objects.exists())
        self.assertFalse(PackingItem.objects.exists())
        self.assertFalse(OrderAllocationEvent.objects.filter(kind__in=('packing', 'packing_item')).exists())
        created = self.client.post(url, {
            **payload, 'proposal_commands': json.dumps([{'action': 'add', 'order': early.pk, 'quantity': '60'}]),
        })
        self.assertEqual(created.status_code, 200, created.content)
        self.assertEqual(list(PackingItem.objects.values_list('order_id', 'quantity')), [(ready.pk, 40)])
        self.assertEqual(list(PackingProposal.objects.values_list('order_id', 'quantity')), [(early.pk, Decimal(60))])

    def unified_grid(self, draft, *, start=0, size=10, search='', column_filter=None, method='get',
                     sort='available_for_packing', direction='desc', lang='en', extra=None):
        url = reverse('order:quick_packing.datatable') + f'?mode=unified&lang={lang}'
        if draft:
            url += f'&packing={draft.pk}'
        initialized = self.client.get(url + '&action=initialize')
        self.assertEqual(initialized.status_code, 200, initialized.content)
        columns = initialized.json()['columns']
        names = [column['name'] for column in columns]
        for metadata in ('id', 'pk', 'brand_title', 'unit_weight', 'final_price', 'currency_title', 'currency_pk',
                         'show_order_str', 'other_pending'):
            self.assertNotIn(metadata, names)
        self.assertFalse(any('d-none' in (col.get('className') or '').split() for col in columns))
        params = {
            'draw': '1', 'start': start, 'length': size,
            'search[value]': search, 'search[regex]': 'false',
            'order[0][column]': names.index(sort), 'order[0][dir]': direction,
        }
        for index, column in enumerate(columns):
            prefix = f'columns[{index}]'
            params.update({
                f'{prefix}[data]': column.get('data') or '',
                f'{prefix}[name]': column['name'],
                f'{prefix}[searchable]': str(column['searchable']).lower(),
                f'{prefix}[orderable]': str(column['orderable']).lower(),
                f'{prefix}[search][value]': column_filter[1]
                if column_filter and column_filter[0] == column['name'] else '',
                f'{prefix}[search][regex]': 'false',
            })
        params.update(extra or {})
        if method == 'post':
            response = self.client.post(url, params, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        else:
            response = self.client.get(url + '&' + urlencode(params), HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def save_commands(self, draft, commands, **other):
        url = reverse('order:quick_packing', args=[draft.pk] if draft else [])
        return self.client.post(url, {
            'shipment_type': 'air',
            'proposal_commands': json.dumps(commands),
            **other,
        })

    def test_picker_readiness_targets_and_bilingual_dates(self):
        seed_policy('order', user=self.actor, publish=True)
        order = self.order(PROPOSAL_STAGES[-2], production_lead_time=3)
        self.add_gio(order, 40)
        self.pending(self.draft(), order, '60')
        self.pending(self.draft(), order, '70')
        revisions, _ = refresh_allocation_milestones(order)
        first = revisions['first_packing_readiness']
        full = revisions['full_packing_readiness']
        self.assertLess(first.effective_estimated_at, full.effective_estimated_at)
        for revision, event in ((first, 'entry'), (full, 'exit')):
            details = revision.context_snapshot['result']['shipments'][0]['details']
            self.assertEqual((revision.target_event, details['target_stage'], details['target_event']),
                             ('entry', 'order.payment_gio', event))
        for lang in ('en', 'fa'):
            row = self.unified_grid(None, lang=lang, method='post')['data'][0]
            cell = row['packing_readiness']
            self.assertIn(display_date(first.effective_estimated_at, lang == 'fa'), strip_tags(cell))
            self.assertIn(display_date(full.effective_estimated_at, lang == 'fa'), strip_tags(cell))
            self.assertIn('Provisional · stage entry', cell)
            self.assertIn('Conditional · GIO required (stage exit)', cell)
            self.assertEqual((row['available_for_packing'], row['remaining_quantity_in_order']), (0, 100))
            self.assertIn('data-kind="proposal"', row['add_to_packing'])
            self.assertEqual(row['other_pending']['total'], '130.0000')

    def test_picker_readiness_live_partial_full_and_unknown(self):
        seed_policy('order', user=self.actor, publish=True)
        partial, full, unknown = self.order(), self.order(), self.order(PROPOSAL_STAGES[0])
        self.add_gio(partial, 40)
        self.add_gio(full, 100)
        PackingItem.objects.create(packing=self.draft(), order=partial, quantity=10)
        revisions, _ = refresh_allocation_milestones(partial)
        rows = {row['pk']: row for row in self.unified_grid(None)['data']}
        first = rows[str(partial.pk)]
        self.assertEqual(first['available_for_packing'], 30)
        self.assertIn('Available now', first['packing_readiness'])
        self.assertIn(display_date(revisions['full_packing_readiness'].effective_estimated_at, False),
                      first['packing_readiness'])
        self.assertIn('data-kind="actual"', first['add_to_packing'])
        self.assertIn('data-explicit-proposal', first['add_to_packing'])
        self.assertIn('Available now', rows[str(full.pk)]['packing_readiness'])
        self.assertNotIn('Unknown', rows[str(full.pk)]['packing_readiness'])
        self.assertIn('Unknown', rows[str(unknown.pk)]['packing_readiness'])

    def test_picker_readiness_rejects_stale_evidence_without_writes(self):
        seed_policy('order', user=self.actor, publish=True)
        orders = [self.order(PROPOSAL_STAGES[-2], production_lead_time=3) for _ in range(4)]
        for order in orders:
            refresh_allocation_milestones(order)
        self.add_gio(orders[0], 10)
        set_stage(orders[1], self.actor, PROPOSAL_STAGES[0], status=2)
        set_stage(orders[1], self.actor, PROPOSAL_STAGES[-2])
        WorkflowForecastRefresh.objects.create(workflow_key='order', object_id=orders[2].pk)
        PackingItem.objects.create(packing=self.draft(), order=orders[3], quantity=1)
        models = (OrderAllocationEvent, WorkflowForecast, WorkflowForecastRefresh, PackingProposal, PackingItem)
        before = [model.objects.count() for model in models]
        with patch('order.forecast_service.recalculate', side_effect=AssertionError), \
                patch('order.scheduling_queue.enqueue', side_effect=AssertionError):
            rows = {row['pk']: row['packing_readiness'] for row in self.unified_grid(None)['data']}
        self.assertEqual([model.objects.count() for model in models], before)
        for order in orders[:2]:
            self.assertIn('Unknown', rows[str(order.pk)])
        self.assertIn('Refresh pending', rows[str(orders[2].pk)])
        self.assertIn('Allocation discrepancy', rows[str(orders[3].pk)])

    def test_picker_readiness_rejects_malformed_and_conflicting_revisions(self):
        policy, _ = seed_policy('order', user=self.actor, publish=True)
        ct = ContentType.objects.get_for_model(Order)
        for problem in ('reversed', 'invalid quantity', 'wrong route', 'overdue'):
            order = self.order(PROPOSAL_STAGES[-2], production_lead_time=3)
            results, _ = refresh_allocation_milestones(order, dry_run=True)
            now = timezone.now()
            for key, (target, event) in READINESS_TARGETS.items():
                snapshot = json_value(results[key])
                when = now + timedelta(days=5 if key.startswith('first') else 8)
                if problem == 'reversed' and key.startswith('first'):
                    when += timedelta(days=5)
                if problem == 'invalid quantity':
                    snapshot['required_quantity'] = 'bad'
                if problem == 'wrong route':
                    snapshot['shipments'][0]['details']['target_event'] = 'entry'
                if problem == 'overdue':
                    when = now - timedelta(days=1)
                WorkflowForecast.objects.create(
                    content_type=ct, object_id=order.pk, policy=policy, policy_version=policy.version,
                    source_stage=target, target_stage=target, target_event=event, as_of=now,
                    forecast_status='provisional', forecast_source='calculated',
                    effective_estimated_at=when, calculated_estimated_at=when,
                    context_snapshot={'result': snapshot},
                )
        rows = self.unified_grid(None, sort='packing_readiness')['data']
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertIn('Unknown', row['packing_readiness'])
            self.assertNotIn('Conditional', row['packing_readiness'])
            self.assertNotIn('Provisional', row['packing_readiness'])

    def test_picker_readiness_sort_search_paging_and_query_growth(self):
        seed_policy('order', user=self.actor, publish=True)
        unknown = self.order(PROPOSAL_STAGES[0])
        later = self.order(PROPOSAL_STAGES[-2], production_lead_time=10)
        earlier = self.order(PROPOSAL_STAGES[-2], production_lead_time=2)
        live = self.order()
        self.add_gio(live, 100)
        for order in (later, earlier):
            refresh_allocation_milestones(order)
        self.unified_grid(None)
        for direction, expected in (('asc', [live, earlier, later, unknown]),
                                    ('desc', [later, earlier, live, unknown])):
            options = dict(sort='packing_readiness', direction=direction, method='post')
            with CaptureQueriesContext(connection) as small:
                page = self.unified_grid(None, size=2, **options)
            with CaptureQueriesContext(connection) as large:
                all_rows = self.unified_grid(None, size=25, **options)
            self.assertLessEqual(len(large), len(small) + 2)
            self.assertEqual([row['pk'] for row in all_rows['data']], [str(o.pk) for o in expected])
            self.assertEqual(page['data'], all_rows['data'][:2])
            self.assertEqual(self.unified_grid(None, start=2, size=2, **options)['data'], all_rows['data'][2:])
            match = self.unified_grid(None, search=earlier.order_number, **options)
            self.assertEqual((match['recordsTotal'], match['recordsFiltered']), (4, 1))

    def test_picker_readiness_permission_and_mac_scope(self):
        from django.contrib.auth.models import Permission
        editor = self.actor_with_groups('picker-mac', 'packing_user_p', 'mac', 'order_direct_access')
        draft = self.draft(editor)
        visible = self.order(actor=editor, buy_operator='mac')
        self.order(actor=editor, buy_operator='trade')
        self.add_gio(visible, 20)
        self.client.force_login(editor)
        row = self.unified_grid(draft)['data'][0]
        self.assertNotIn('packing_readiness', row)
        self.assertIn('data-kind="actual"', row['add_to_packing'])
        KTTheme.init()
        page = self.client.get(reverse('order:quick_packing', args=[draft.pk]))
        self.assertNotContains(page, 'id="pk-ready-enable"')
        url = reverse('order:quick_packing.datatable') + f'?mode=unified&packing={draft.pk}'
        forged = self.client.post(url, {'columns[0][name]': 'packing_readiness', 'order[0][column]': '0'})
        self.assertEqual(forged.status_code, 403)
        self.assertEqual(self.client.post(url, {'packing_ready_by': timezone.localdate().isoformat()}).status_code, 403)
        for app, code in (('order', 'view_order'), ('workflow', 'view_workflowforecast')):
            editor.user_permissions.add(Permission.objects.get(content_type__app_label=app, codename=code))
        grid = self.unified_grid(draft, sort='packing_readiness', extra={'packing_ready_by': timezone.localdate().isoformat()})
        self.assertEqual((grid['recordsTotal'], grid['recordsFiltered']), (1, 1))
        self.assertEqual(grid['data'][0]['pk'], str(visible.pk))
        self.assertIn('Available now', grid['data'][0]['packing_readiness'])
        legacy = self.client.get(reverse('order:quick_packing.datatable'), {'action': 'initialize'})
        self.assertNotIn('packing_readiness', [col['name'] for col in legacy.json()['columns']])

    def test_picker_filter_cutoff_modes_and_gio_opt_in(self):
        seed_policy('order', user=self.actor, publish=True)
        live, partial = self.order(), self.order()
        self.add_gio(live, 100)
        self.add_gio(partial, 40)
        early = self.order(PROPOSAL_STAGES[-2], production_lead_time=3)
        covered = self.order(PROPOSAL_STAGES[-2], production_lead_time=3)
        unregistered = self.order(PROPOSAL_STAGES[-2], production_lead_time=3)
        self.add_gio(early, 40)
        self.add_gio(covered, 100)
        revisions = [refresh_allocation_milestones(order)[0] for order in (partial, early, covered, unregistered)]
        entry = timezone.localdate(revisions[1]['first_packing_readiness'].effective_estimated_at)
        exit_day = timezone.localdate(revisions[1]['full_packing_readiness'].effective_estimated_at)
        self.assertGreater(exit_day, entry)
        self.assertEqual(revisions[1]['first_packing_readiness'].forecast_status, 'provisional')
        self.assertEqual(timezone.localdate(revisions[2]['full_packing_readiness'].effective_estimated_at), entry)

        def ids(cutoff, mode='partial', include='0'):
            grid = self.unified_grid(None, method='post', sort='packing_readiness', direction='asc', extra={
                'packing_ready_by': cutoff.isoformat(), 'packing_ready_mode': mode, 'packing_include_gio': include,
            })
            self.assertEqual(grid['recordsTotal'], 5)
            self.assertEqual(grid['recordsFiltered'], len(grid['data']))
            return [int(row['pk']) for row in grid['data']]

        self.assertEqual(ids(entry - timedelta(days=1)), [live.pk, partial.pk])
        self.assertEqual(ids(entry), [live.pk, partial.pk, early.pk, covered.pk])
        self.assertEqual(ids(entry, 'full'), [live.pk, covered.pk])
        self.assertEqual(ids(exit_day, 'full'), [live.pk, covered.pk])
        self.assertEqual(ids(exit_day, 'partial', '1'), [live.pk, partial.pk, early.pk, covered.pk, unregistered.pk])
        self.assertEqual(ids(exit_day, 'full', '1'), [live.pk, partial.pk, covered.pk, early.pk, unregistered.pk])

    def test_picker_filter_unsaved_draft_and_departure_independence(self):
        seed_policy('order', user=self.actor, publish=True)
        order = self.order(PROPOSAL_STAGES[-2], production_lead_time=5)
        self.add_gio(order, 100)
        revisions, _ = refresh_allocation_milestones(order)
        cutoff = timezone.localdate(revisions['full_packing_readiness'].effective_estimated_at)
        draft = self.draft()
        draft.estimated_shipping_start_date = cutoff - timedelta(days=1)
        draft.departure_date = cutoff + timedelta(days=5)
        draft.save(update_fields=['estimated_shipping_start_date', 'departure_date'])
        for document in (None, draft):
            for lang in ('en', 'fa'):
                KTTheme.init()
                page = self.client.get(reverse('order:quick_packing', args=[draft.pk] if document else []),
                                       {'lang': lang})
                self.assertContains(page, 'id="id_estimated_shipping_start_date"', count=1)
                self.assertContains(page, 'id="pk-ready-enable"')
                self.assertContains(page, "getElementById('id_estimated_shipping_start_date')")
                self.assertNotContains(page, "getElementById('id_departure_date')")
                params = {'packing_ready_by': cutoff.isoformat(), 'packing_ready_mode': 'full'}
                grid = self.unified_grid(document, method='post', lang=lang, extra=params)
                self.assertEqual(grid['recordsFiltered'], 1)
                self.assertIn(display_date(cutoff, lang == 'fa'), strip_tags(grid['data'][0]['packing_readiness']))
                self.assertIn('data-kind="proposal"', grid['data'][0]['add_to_packing'])
                params['packing_ready_by'] = (cutoff - timedelta(days=1)).isoformat()
                self.assertEqual(self.unified_grid(document, extra=params)['recordsFiltered'], 0)
        draft.refresh_from_db()
        self.assertEqual(draft.estimated_shipping_start_date, cutoff - timedelta(days=1))
        self.assertEqual(draft.departure_date, cutoff + timedelta(days=5))
        self.assertFalse(draft.proposals.exists())
        self.assertFalse(draft.packing_item_rel.exists())

    def test_picker_filter_invalid_dates_and_direct_requests(self):
        endpoint = reverse('order:quick_packing.datatable')
        url = endpoint + '?mode=unified'
        today = timezone.localdate()
        for invalid in ('', '2026-02-30', '1405-01-01', '2101-01-01', '2026/12/24',
                        (today - timedelta(days=1)).isoformat()):
            response = self.client.post(url, {'packing_ready_by': invalid})
            self.assertEqual(response.status_code, 400)
        for field, value in (('packing_ready_mode', 'other'), ('packing_include_gio', 'yes')):
            # Django's GET data replaces the URL query string. Keep mode in the same mapping.
            with self.subTest(field=field, value=value):
                response = self.client.get(endpoint, {
                    'mode': 'unified', 'packing_ready_by': today.isoformat(), field: value,
                })
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.post(url, {'packing_ready_mode': 'full'}).status_code, 400)
        self.assertEqual(self.client.post(endpoint, {'packing_ready_by': today.isoformat()}).status_code, 403)

    def test_picker_filter_global_paging_search_and_stale_exclusion(self):
        seed_policy('order', user=self.actor, publish=True)
        unknown = self.order(PROPOSAL_STAGES[0])
        Order.objects.filter(pk=unknown.pk).update(order_number='QA-UNKNOWN')
        unknown.refresh_from_db()
        stale = self.order(PROPOSAL_STAGES[-2], production_lead_time=2)
        refresh_allocation_milestones(stale)
        set_stage(stale, self.actor, PROPOSAL_STAGES[0], status=2)
        disputed = self.order(PROPOSAL_STAGES[0])
        PackingItem.objects.create(packing=self.draft(), order=disputed, quantity=1)
        live = [self.order() for _ in range(12)]
        for order in live:
            self.add_gio(order, 50)
        self.pending(self.draft(), live[0], '20')
        params = {'packing_ready_by': (timezone.localdate() + timedelta(days=30)).isoformat(),
                  'packing_include_gio': '1'}
        options = dict(method='post', extra=params, sort='packing_readiness', direction='desc')
        with patch('order.forecast_service.recalculate', side_effect=AssertionError), \
                patch('order.scheduling_queue.enqueue', side_effect=AssertionError):
            self.unified_grid(None, size=1, **options)
            with CaptureQueriesContext(connection) as small:
                first = self.unified_grid(None, size=5, **options)
            with CaptureQueriesContext(connection) as large:
                last = self.unified_grid(None, start=5, size=10, **options)
            self.assertLessEqual(len(large), len(small) + 2)
        self.assertEqual((first['recordsTotal'], first['recordsFiltered']), (15, 12))
        self.assertEqual([int(row['pk']) for row in first['data'] + last['data']], [order.pk for order in live])
        self.assertEqual(first['data'][0]['other_pending']['total'], '20.0000')
        self.assertIn('data-kind="actual"', first['data'][0]['add_to_packing'])
        self.assertIn('data-explicit-proposal', first['data'][0]['add_to_packing'])
        self.assertEqual(self.unified_grid(None, search=live[-1].order_number, **options)['recordsFiltered'], 1)
        self.assertEqual(self.unified_grid(None, search=unknown.order_number, **options)['recordsFiltered'], 0)
        self.assertEqual(self.unified_grid(None, size=25)['recordsFiltered'], 15)

    def test_unified_grid_search_scope_quantities_and_pagination(self):
        mac = self.actor_with_groups('packing-grid-mac', 'packing_user_p', 'mac', 'order_direct_access')
        draft = self.draft(actor=mac)
        group = PurchaseGroup.objects.create(title='QA unified SKU group')
        sales, trade = Item.objects.bulk_create([
            Item(sku='UX-SALES', part_number='UX-SALES-PART', purchase_group=group),
            Item(sku='UX-TRADE', part_number='UX-TRADE-PART', purchase_group=group),
        ])
        ready = self.order(actor=mac, pay_operator='mac', item=sales, item_trade=trade, price_trade=7654321)
        self.add_gio(ready, 40)
        early = self.order(PROPOSAL_STAGES[0], actor=mac, buy_operator='mac', item=sales)
        outside = self.order(PROPOSAL_STAGES[0], actor=mac, buy_operator='trade')
        self.order('تایید مدیر فروش', actor=mac, buy_operator='mac')
        for _ in range(10):
            self.order(PROPOSAL_STAGES[0], actor=mac, buy_operator='mac')
        self.client.force_login(mac)
        before = (OrderAllocationEvent.objects.count(), WorkflowForecastRefresh.objects.count())
        with CaptureQueriesContext(connection) as sample:
            first = self.unified_grid(draft, size=1)
        with CaptureQueriesContext(connection) as page:
            second = self.unified_grid(draft, start=1, size=20)
        self.assertLessEqual(len(page), len(sample) + 2)
        self.assertEqual(first['recordsTotal'], 12)
        self.assertEqual(second['recordsFiltered'], 12)
        self.assertEqual(len({row['pk'] for row in first['data'] + second['data']}), 12)
        row = first['data'][0]
        self.assertEqual(int(row['pk']), ready.pk)
        self.assertEqual(row['total_quantity'], 100)
        for metadata in ('unit_weight', 'brand_title', 'currency_pk', 'currency_title'):
            self.assertIn(metadata, row)
        self.assertTrue(row['actual_eligible'])
        self.assertTrue(row['proposal_eligible'])
        self.assertEqual((row['quantity_in_gio'], row['available_for_packing'],
                          row['remaining_quantity_in_order'], row['remaining_gio']), (40, 40, 100, 60))
        proposed = next(row for row in second['data'] if int(row['pk']) == early.pk)
        self.assertFalse(proposed['actual_eligible'])
        self.assertTrue(proposed['proposal_eligible'])
        self.assertEqual(proposed['actual_unavailable_reason'], 'stage')
        self.assertEqual(proposed['available_for_packing'], 0)
        filtered = self.unified_grid(draft, search='UX-TRADE')
        self.assertEqual((filtered['recordsTotal'], filtered['recordsFiltered']), (12, 1))
        self.assertEqual(self.unified_grid(draft, start=30)['data'], [])
        self.assertEqual(self.unified_grid(draft, search='UX-TRADE-PART')['recordsFiltered'], 1)
        matched = self.unified_grid(draft, search=str(ready.order_number), method='post')['data']
        self.assertIn(ready.pk, {int(row['pk']) for row in matched})
        self.assertTrue(all(ready.order_number in row['order_number'] for row in matched))
        self.assertEqual((row['price_trade'], row['final_price'], row['total_price']), (7654321, 7654321, 765432100))
        self.assertEqual(row['currency_pk'], '')
        self.assertNotIn('payment', row)
        details_url = reverse('order:quick_packing.datatable')
        details = {'mode': 'unified', 'packing': draft.pk, 'action': 'details', 'pk': ready.pk}
        self.assertContains(self.client.get(details_url, details), '7654321')
        self.assertNotContains(self.client.get(details_url, details), 'price_inquiry_result')
        self.assertEqual(self.client.get(details_url, {**details, 'pk': outside.pk}).status_code, 404)
        self.assertEqual(self.unified_grid(draft, column_filter=('sku', 'UX-SALES'))['recordsFiltered'], 1)
        self.assertEqual((OrderAllocationEvent.objects.count(), WorkflowForecastRefresh.objects.count()), before)
        self.assertFalse(draft.proposals.exists())
        self.assertEqual(self.client.get(reverse('order:quick_packing.datatable'), {
            'mode': 'unified', 'packing': self.draft().pk,
        }).status_code, 403)

    def test_unified_add_metadata_is_serialized_independently_of_columns(self):
        editor = self.actor_with_groups('qa-picker-editor', 'packing_user_p', 'order_direct_access')
        draft = self.draft(actor=editor)
        group = PurchaseGroup.objects.create(title='QA picker metadata group')
        item, = Item.objects.bulk_create([Item(sku='QA-PICK', part_number='QA-PART', purchase_group=group)])
        ItemWeight.objects.create(sku=item, weight=2.75, creator_user=self.actor)
        brand = Brand.objects.create(title='QA & Picker')
        currency = Currency.objects.create(title='QA picker', title_en='QAP')
        actual = self.order(actor=editor, quantity=2500, item=item, brand=brand, currency=currency, price_trade=41.25)
        self.add_gio(actual, 1200)
        proposed = self.order(PROPOSAL_STAGES[0], actor=editor, quantity=3000)
        self.client.force_login(editor)
        rows = self.unified_grid(draft, sort='total_quantity')['data']
        self.assertEqual([row['pk'] for row in rows], [str(proposed.pk), str(actual.pk)])
        proposal_row, actual_row = rows
        self.assertIn('data-kind="proposal"', proposal_row['add_to_packing'])
        self.assertNotIn('data-kind="actual"', proposal_row['add_to_packing'])
        self.assertIn('data-kind="actual"', actual_row['add_to_packing'])
        self.assertIn('data-explicit-proposal', actual_row['add_to_packing'])
        self.assertEqual(actual_row['order_number'], actual.order_number)
        self.assertEqual((actual_row['sku'], actual_row['part_number']), ('QA-PICK', 'QA-PART'))
        self.assertEqual((actual_row['brand_title'], actual_row['unit_weight'], actual_row['currency_title']),
                         ('QA &amp; Picker', 2.75, 'QAP'))
        self.assertEqual((actual_row['quantity_in_gio'], actual_row['available_for_packing'],
                          actual_row['remaining_quantity_in_order'], actual_row['remaining_gio'],
                          actual_row['total_quantity']), (1200, 1200, 2500, 1300, 2500))
        self.assertEqual((actual_row['final_price'], actual_row['currency_pk']), ('', ''))
        self.assertEqual((proposal_row['available_for_packing'], proposal_row['total_quantity']), (0, 3000))

        self.client.force_login(self.actor)
        row = self.unified_grid(draft, search='QA-PICK', method='post')['data'][0]
        self.assertEqual((row['pk'], row['final_price'], row['currency_pk']),
                         (str(actual.pk), 41.25, str(currency.pk)))

    def test_proposal_total_is_effective_order_quantity_not_remaining_capacity(self):
        order = self.order(quantity=100, quantity_trade=150)
        self.add_gio(order, 80)
        allocated = self.draft()
        response = self.save_commands(allocated, [], **{
            'form-TOTAL_FORMS': 2, 'form-1-order': order.pk, 'form-1-quantity': '20',
        })
        self.assertEqual(response.status_code, 200, response.content)
        draft = self.draft()
        row = next(row for row in self.unified_grid(draft)['data'] if int(row['pk']) == order.pk)
        self.assertEqual((row['total_quantity'], row['remaining_quantity_in_order'],
                          row['available_for_packing']), (150, 130, 60))
        self.pending(draft, order, '75')
        page = self.client.get(reverse('order:quick_packing', args=[draft.pk]))
        self.assertEqual(page.status_code, 200)
        display = page.context['proposal_rows'][0][1]
        self.assertEqual((display['total_quantity'], display['remaining_quantity_in_order'],
                          display['capacity']), ('150', '130', '60'))
        self.assertContains(page, 'data-proposal-remaining data-pk-number>130</strong>')

    def test_overlapping_proposals_refresh_only_after_actual_allocation(self):
        order = self.order(quantity=100, quantity_trade=150.125)
        self.add_gio(order, 80.5)
        allocated, first, second = self.draft(), self.draft(), self.draft()
        PackingItem.objects.create(packing=allocated, order=order, quantity=20.25)
        for draft, quantity in ((first, '75.125'), (second, '30.125')):
            row = self.unified_grid(draft)['data'][0]
            self.assertEqual((row['total_quantity'], row['remaining_quantity_in_order'],
                              row['available_for_packing']), (150.125, 129.875, 60.25))
            response = self.save_commands(draft, [
                {'action': 'add', 'order': order.pk, 'quantity': quantity},
            ])
            self.assertEqual(response.status_code, 200, response.content)

        def balances(draft):
            KTTheme.init()
            page = self.client.get(reverse('order:quick_packing', args=[draft.pk]))
            self.assertEqual(page.status_code, 200)
            proposal, display = page.context['proposal_rows'][0]
            return (display['total_quantity'], display['remaining_quantity_in_order'],
                    display['capacity'], proposal.quantity)

        self.assertEqual(balances(first), ('150.125', '129.875', '60.25', Decimal('75.125')))
        self.assertEqual(balances(second), ('150.125', '129.875', '60.25', Decimal('30.125')))
        self.assertEqual(PackingItem.objects.filter(order=order).count(), 1)
        response = self.action(self.client, second, 'confirm', proposal=second.proposals.get().pk, revision=1)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(balances(first), ('150.125', '99.75', '30.125', Decimal('75.125')))

    def test_other_pending_exact_order_picker_and_saved_breakdown(self):
        group = PurchaseGroup.objects.create(title='QA overlap')
        sku, = Item.objects.bulk_create([Item(sku='QA-05', part_number='SHARED-05', purchase_group=group)])
        order = self.order(quantity=5000, item=sku)
        other_order = self.order(quantity=5000, item=sku)
        self.add_gio(order, 80)
        current, first, second = self.draft(), self.draft(), self.draft()
        Packing.objects.filter(pk=first.pk).update(packing_number='QA-125')
        self.pending(first, order, '1234.5001')
        self.pending(second, order, '200.4999')
        self.pending(first, other_order, '7.1234')
        removed = self.draft()
        self.pending(removed, order, '9')
        Packing.objects.filter(pk=removed.pk).update(is_deleted=True)
        self.pending(self.draft(), order, '10').delete()
        expected = {
            'total': '1435.0000',
            'packings': [{'number': 'QA-125', 'quantity': '1234.5001'},
                         {'number': str(second.pk), 'quantity': '200.4999'}],
        }
        rows = {int(row['pk']): row for row in self.unified_grid(current)['data']}
        self.assertEqual(rows[order.pk]['other_pending'], expected)
        self.assertEqual(rows[other_order.pk]['other_pending']['total'], '7.1234')
        self.assertEqual((rows[order.pk]['remaining_quantity_in_order'], rows[order.pk]['available_for_packing']),
                         (5000, 80))
        search = self.client.get(reverse('order:packing_proposal_search', args=[current.pk])).json()
        self.assertEqual(next(row for row in search['results'] if row['id'] == str(order.pk))['other_pending'],
                         expected)
        response = self.save_commands(current, [{'action': 'add', 'order': order.pk, 'quantity': '75'}])
        self.assertEqual(response.status_code, 200, response.content)
        page = self.client.get(reverse('order:quick_packing', args=[current.pk]))
        self.assertEqual(page.context['proposal_rows'][0][1]['other_pending'], expected)
        self.assertContains(page, 'data-proposal-other-total data-pk-number>1435.0000</strong>')
        self.assertContains(page, '<bdi>QA-125</bdi>')
        self.assertContains(page, 'data-proposal-sku title="QA-05">QA-05</b>')
        self.assertContains(page, 'data-proposal-part title="SHARED-05">SHARED-05</bdi>')
        self.assertFalse(PackingItem.objects.filter(order=order).exists())
        self.assertEqual(order_allocation_snapshot(order)['packing_registered_quantity'], 0)
        self.assertEqual(current.proposals.get().quantity, Decimal('75'))

    def test_other_pending_refresh_after_confirmation_and_rejection(self):
        order = self.order()
        self.add_gio(order, 40)
        current, first, second = self.draft(), self.draft(), self.draft()
        self.pending(current, order, '50')
        confirm = self.pending(first, order, '25.125')
        reject = self.pending(second, order, '8.0001')
        request = SimpleNamespace(user=self.actor)

        def display():
            return selected_proposal_rows(request, current, [])[0][1]

        self.assertEqual(display()['other_pending']['total'], '33.1251')
        result = self.action(self.client, first, 'confirm', proposal=confirm.pk, revision=1)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(display()['other_pending'], {
            'total': '8.0001', 'packings': [{'number': str(second.pk), 'quantity': '8.0001'}],
        })
        self.assertEqual((display()['remaining_quantity_in_order'], display()['capacity']), ('74.875', '14.875'))
        result = self.action(self.client, second, 'cancel', proposal=reject.pk, revision=1)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(display()['other_pending'], {'total': '0', 'packings': []})
        self.assertEqual((display()['remaining_quantity_in_order'], display()['capacity']), ('74.875', '14.875'))
        self.assertEqual(PackingItem.objects.filter(order=order).count(), 1)
        self.assertEqual(current.proposals.get().revision, 1)

    def test_other_pending_respects_document_and_mac_scope(self):
        editor = self.actor_with_groups('overlap-editor', 'packing_user_p', 'mac', 'order_direct_access')
        outside = self.actor_with_groups('overlap-other', 'packing_user_p')
        order = self.order(actor=editor, buy_operator='mac')
        hidden_order = self.order(actor=editor, buy_operator='trade')
        current, visible, hidden = self.draft(editor), self.draft(editor), self.draft(outside)
        # A previous assignee cannot see a document reassigned to another user.
        set_stage(hidden, editor, DRAFT, status=4)
        set_stage(hidden, outside, DRAFT, status=4)
        Packing.objects.filter(pk=hidden.pk).update(packing_number='HIDDEN-DOCUMENT')
        self.pending(visible, order, '10.1234')
        self.pending(visible, hidden_order, '23.1234')
        self.pending(hidden, order, '42.9876')
        self.client.force_login(editor)
        self.assertFalse(hidden.user_can_view_workflow(editor))
        expected = {'total': '10.1234', 'packings': [{'number': str(visible.pk), 'quantity': '10.1234'}]}
        grid = self.unified_grid(current)
        self.assertEqual(len(grid['data']), 1)
        self.assertEqual(grid['data'][0]['other_pending'], expected)
        self.assertNotIn('HIDDEN-DOCUMENT', json.dumps(grid))
        self.assertNotIn('42.9876', json.dumps(grid))
        self.pending(current, order, '5')
        self.pending(current, hidden_order, '3')
        page = self.client.get(reverse('order:quick_packing', args=[current.pk]))
        self.assertEqual(len(page.context['proposal_rows']), 1)
        self.assertEqual(page.context['proposal_rows'][0][1]['other_pending'], expected)
        self.assertNotContains(page, 'HIDDEN-DOCUMENT')
        self.assertNotContains(page, '42.9876')
        # The same document-level rule also grants the configured group supervisor access.
        with patch('workflow.models.FlowAdminGroup.is_admin_of_group', return_value=True):
            self.assertTrue(hidden.user_can_view_workflow(editor))
            self.assertEqual(other_pending_proposals(editor, [order.pk], current)[order.pk]['total'], '53.1110')
        for group in ('packing_viewer', 'packing_finance_viewer'):
            viewer = self.actor_with_groups('overlap-' + group, group, 'mac', 'order_direct_access')
            self.client.force_login(viewer)
            KTTheme.init()
            page = self.client.get(reverse('order:quick_packing', args=[current.pk]))
            self.assertEqual(len(page.context['proposal_rows']), 1)
            self.assertEqual(page.context['proposal_rows'][0][1]['other_pending']['total'], '53.1110')
            self.assertContains(page, 'HIDDEN-DOCUMENT')
            self.assertNotContains(page, 'data-action="confirm"')
            self.assertNotContains(page, '23.1234')

    def test_other_pending_queries_are_bounded_for_editors(self):
        editor = self.actor_with_groups('overlap-batch', 'packing_user_p', 'order_direct_access')
        self.client.force_login(editor)
        current = self.draft(editor)
        order = self.order(actor=editor)
        self.pending(self.draft(editor), order, '1')
        self.unified_grid(current)
        with CaptureQueriesContext(connection) as single:
            self.unified_grid(current)
        for _ in range(10):
            self.pending(self.draft(editor), order, '1')
            self.pending(self.draft(editor), self.order(actor=editor), '2')
        with CaptureQueriesContext(connection) as many:
            grid = self.unified_grid(current, size=20)
        self.assertLessEqual(len(many), len(single) + 2)
        row = next(row for row in grid['data'] if int(row['pk']) == order.pk)
        self.assertEqual(row['other_pending']['total'], '11.0000')
        self.assertEqual(len(row['other_pending']['packings']), 11)
        with CaptureQueriesContext(connection) as first:
            other_pending_proposals(editor, [order.pk], current)
        with CaptureQueriesContext(connection) as expanded:
            other_pending_proposals(editor, [int(row['pk']) for row in grid['data']], current)
        self.assertEqual(len(first), len(expanded))

    def test_proposal_remaining_quantity_queries_are_batched(self):
        draft = self.draft()
        request = SimpleNamespace(user=self.actor)
        order = self.order()
        self.pending(draft, order)
        self.pending(self.draft(), order, '12')
        with CaptureQueriesContext(connection) as single:
            selected_proposal_rows(request, draft, [])
        for _ in range(10):
            order = self.order(quantity=125)
            self.pending(draft, order)
            self.pending(self.draft(), order, '12')
        with CaptureQueriesContext(connection) as many:
            rows = selected_proposal_rows(request, draft, [])
        self.assertEqual(len(many), len(single))
        self.assertEqual([display['remaining_quantity_in_order'] for _, display in rows],
                         ['100'] + ['125'] * 10)
        self.assertEqual([display['other_pending']['total'] for _, display in rows], ['12.0000'] * 11)

    def test_mixed_save_edits_confirms_rejects_and_keeps_history_in_selected_items(self):
        draft = self.draft()
        confirm_order = self.order()
        self.add_gio(confirm_order, 50)
        rejected = self.pending(draft, self.order(PROPOSAL_STAGES[0]))
        proposer = self.actor_with_groups('qa-proposal-origin')
        confirmed = self.pending(draft, confirm_order, author=proposer)
        actual = self.order()
        self.add_gio(actual, 20)
        proposed = self.order(PROPOSAL_STAGES[0])
        decisions = [
            {'action': 'confirm', 'proposal': confirmed.pk, 'revision': 1,
             'quantity': '45.125', 'note': 'QA revised'},
            {'action': 'cancel', 'proposal': rejected.pk, 'revision': 1},
        ]
        response = self.save_commands(draft, decisions + [
            {'action': 'add', 'order': proposed.pk, 'quantity': '75', 'note': 'QA Pending'},
        ], **{'form-TOTAL_FORMS': 2, 'form-1-order': actual.pk, 'form-1-quantity': '15'})
        self.assertEqual(response.status_code, 200, response.content)
        confirmed.refresh_from_db()
        rejected.refresh_from_db()
        self.assertEqual((confirmed.status, confirmed.quantity, confirmed.note, confirmed.revision),
                         ('confirmed', Decimal('45.125'), 'QA revised', 2))
        self.assertEqual((rejected.status, rejected.closed_by_id, rejected.revision), ('cancelled', self.actor.pk, 2))
        self.assertCountEqual(draft.packing_item_rel.values_list('quantity', flat=True), [45.125, 15])
        pending = draft.proposals.get(order=proposed)
        url = response.json()['res']['url']
        page = self.client.get(url)
        selected = page.content.decode().split('class="pk-selected-wrap"', 1)[1].split('class="pk-summary"', 1)[0]
        self.assertIn('data-packing-row="actual"', selected)
        self.assertIn('data-packing-row="proposal"', selected)
        self.assertIn('data-key="pk_confirmed_actual"', selected)
        self.assertNotIn(f'data-proposal="{confirmed.pk}"', selected)
        self.assertLess(selected.index('id="formset-container"'), selected.index(f'data-proposal="{pending.pk}"'))
        self.assertLess(selected.index(f'data-proposal="{pending.pk}"'), selected.index(f'data-proposal="{rejected.pk}"'))
        self.assertIn('<details class="pk-rejected-proposals">', selected)
        self.assertLess(selected.index('<details class="pk-rejected-proposals">'), selected.index(f'data-proposal="{rejected.pk}"'))
        self.assertEqual(page.context['rejected_proposal_quantity'], Decimal('60'))
        self.assertContains(page, 'data-key="pk_confirmed_by"', count=1)
        self.assertIn('qa-proposal-origin', selected)
        self.assertIn('data-workflow-datetime=', selected)
        self.assertContains(page, 'data-key="pk_rejected_by"', count=1)
        self.assertEqual(page.context['rejected_proposal_rows'][0][0].closed_by_id, self.actor.pk)
        self.assertIsNotNone(page.context['rejected_proposal_rows'][0][0].closed_at)
        proposals = selected.split('id="pk-proposal-rows"', 1)[1]
        for field in ('name="form-', 'name="existing-', 'data-packing-volume', 'packing-selected-row'):
            self.assertNotIn(field, proposals)
        for legacy_id in ('pk-proposals', 'pk-proposal-search', 'pk-proposal-add'):
            self.assertNotContains(page, f'id="{legacy_id}"')

        replay = self.save_commands(draft, decisions)
        self.assertEqual(replay.status_code, 200, replay.content)
        self.assertEqual(draft.packing_item_rel.count(), 2)
        PackingItem.objects.filter(pk=confirmed.confirmed_item_id).update(is_deleted=True)
        page = self.client.get(url)
        self.assertContains(page, f'data-proposal="{confirmed.pk}"', count=1)
        self.assertContains(page, 'data-key="pk_confirmed_history"', count=1)
        self.assertNotContains(page, 'data-key="pk_confirmed_actual"')

    def test_changed_capacity_and_stale_proposal_rollback_header_and_all_rows(self):
        draft = self.draft()
        actual, proposed = self.order(), self.order(PROPOSAL_STAGES[0])
        gio = self.add_gio(actual, 40)
        proposal = self.pending(draft, proposed)
        self.assertEqual(self.unified_grid(draft)['data'][0]['available_for_packing'], 40)
        gio.quantity = 15
        gio.save()
        row = {'form-TOTAL_FORMS': 2, 'form-1-order': actual.pk, 'form-1-quantity': '40'}
        edit = {'action': 'edit', 'proposal': proposal.pk, 'revision': 1, 'quantity': '25'}
        response = self.save_commands(draft, [edit], description='QA rollback', **row)
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()['row'], f'actual-{actual.pk}')
        self.assertFalse(draft.packing_item_rel.exists())
        self.assertFalse(draft.proposals.filter(order=actual).exists())
        row['form-1-quantity'] = '15'
        response = self.save_commands(draft, [edit], description='QA saved', **row)
        self.assertEqual(response.status_code, 200, response.content)
        another = self.order()
        self.add_gio(another, 20)
        row['form-1-order'] = another.pk
        response = self.save_commands(draft, [edit], description='QA stale', **row)
        self.assert_error(response, 'stale')
        self.assertEqual(response.json()['row'], f'proposal-{proposal.pk}')
        draft.refresh_from_db()
        proposal.refresh_from_db()
        self.assertEqual(draft.description, 'QA saved')
        self.assertFalse(draft.packing_item_rel.filter(order_id=another.pk).exists())
        self.assertEqual((proposal.quantity, proposal.revision), (Decimal('25'), 2))
        response = self.save_commands(draft, [
            {'action': 'cancel', 'proposal': proposal.pk, 'revision': 2},
        ], workflow_action='next')
        self.assert_error(response, 'unsaved')
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, 'pending')

    def test_eligibility_scope_search_and_pagination(self):
        mac = self.actor_with_groups('proposal-mac', 'packing_user_p', 'mac', 'order_direct_access')
        draft = self.draft(actor=mac)
        allowed = [self.order(stage, actor=mac, buy_operator='mac') for stage in PROPOSAL_STAGES]
        allowed += [self.order(actor=mac, pay_operator='mac') for _ in range(15)]
        prohibited = [
            self.order('تایید مدیر فروش', actor=mac, buy_operator='mac'),
            self.order('مرحله نهایی', actor=mac, buy_operator='mac'),
            self.order('unknown', actor=mac, buy_operator='mac'),
            self.order(None, actor=mac, buy_operator='mac'),
            self.order(actor=mac, buy_operator='mac', is_over=True),
            self.order(actor=mac, buy_operator='mac', cancel=True),
            self.order(actor=mac, buy_operator='mac', sales_admin_cancel=True),
            self.order(actor=mac, buy_operator='mac', is_bazar=True),
            self.order(actor=mac, buy_operator='mac', is_wh=True),
        ]
        deleted = self.order(actor=mac, pay_operator='mac')
        Order.objects.filter(pk=deleted.pk).update(is_deleted=True)
        outside = self.order(actor=mac, buy_operator='trade')
        self.client.force_login(mac)
        search = reverse('order:packing_proposal_search', args=[draft.pk])
        first = self.client.get(search).json()
        second = self.client.get(search, {'page': 2}).json()
        self.assertTrue(first['has_next'])
        self.assertFalse(second['has_next'])
        self.assertEqual(len(first['results']), 20)
        self.assertEqual(first['results'][0]['remaining_quantity_in_order'], '100')
        self.assertIn('order_prices', first['results'][0])
        self.assertNotIn('total_paid', first['results'][0]['order_prices'])
        self.assertCountEqual([row['id'] for row in first['results'] + second['results']], [str(o.pk) for o in allowed])
        for order in prohibited + [deleted, outside]:
            with self.subTest(order=order.pk):
                response = self.action(self.client, draft, 'add', order=order.pk, quantity='1')
                self.assertIn(response.status_code, [403, 409], response.content)
        self.assertFalse(draft.proposals.exists())
        self.assertEqual(self.action(self.client, draft, 'add', order=allowed[0].pk, quantity='1').status_code, 200)
        # An authorized Packing editor without Order direct access still needs its object scope.
        editor = self.actor_with_groups('proposal-scoped', 'packing_user_p')
        scoped_draft = self.draft(actor=editor)
        self.client.force_login(editor)
        self.assert_error(self.action(self.client, scoped_draft, 'add', order=allowed[0].pk, quantity='1'),
                          'forbidden', 403)

    def test_pending_unique_per_draft_and_cancel_keeps_history(self):
        order = self.order()
        first, second = self.draft(), self.draft()
        proposal = self.pending(first, order)
        self.assertEqual(self.action(self.client, second, 'add', order=order.pk, quantity='60').status_code, 200)
        self.assert_error(self.action(self.client, first, 'add', order=order.pk, quantity='60'), 'duplicate')
        self.assert_error(self.action(self.client, first, 'edit', proposal=proposal.pk, revision=1, quantity='101'),
                          'capacity')
        self.assertEqual(self.action(self.client, first, 'edit', proposal=proposal.pk, revision=1,
                                     quantity='40', note='QA revised').status_code, 200)
        self.assert_error(self.action(self.client, first, 'cancel', proposal=proposal.pk, revision=1), 'stale')
        for _ in range(2):
            cancelled = self.action(self.client, first, 'cancel', proposal=proposal.pk, revision=2)
            self.assertEqual(cancelled.status_code, 200, cancelled.content)
            self.assertEqual(cancelled.json()['status'], 'cancelled')
        proposal.refresh_from_db()
        self.assertEqual((proposal.quantity, proposal.note, proposal.revision), (Decimal('40'), 'QA revised', 3))
        self.assertEqual(proposal.closed_by, self.actor)
        self.assertIsNotNone(proposal.closed_at)
        self.assertIsNone(proposal.confirmed_item_id)
        self.assertFalse(PackingItem.objects.exists())
        self.assertEqual(self.action(self.client, first, 'add', order=order.pk, quantity='1').status_code, 200)

    def test_invalid_decimal_and_note_requests_do_not_create_rows(self):
        order = self.order(quantity=1_000_000_000)
        draft = self.draft()
        for value in ('0', '-0.0001', 'NaN', 'Infinity', '0.00001', '1000000000'):
            with self.subTest(quantity=value):
                response = self.action(self.client, draft, 'add', order=order.pk, quantity=value)
                self.assert_error(response, 'quantity', 400)
        self.assert_error(self.action(self.client, draft, 'add', order=order.pk, quantity='1', note='a' * 256),
                          'note', 400)
        self.assertFalse(draft.proposals.exists())
        self.assertEqual(self.action(self.client, draft, 'add', order=order.pk, quantity='0.0001').status_code, 200)
        self.assertEqual(draft.proposals.get().quantity, Decimal('0.0001'))

    def test_csrf_roles_and_invalid_parent(self):
        packing = self.draft()
        order = self.order()
        url = reverse('order:packing_proposal_action', args=[packing.pk])
        page_url = reverse('order:quick_packing', args=[packing.pk])
        search_url = reverse('order:packing_proposal_search', args=[packing.pk])
        row_controls = ('data-action="cancel"', 'data-action="confirm"')
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.actor)
        mixed = {'proposal_commands': json.dumps([{'action': 'add', 'order': order.pk, 'quantity': '1'}])}
        self.assertEqual(csrf_client.post(page_url, mixed).status_code, 403)
        self.assertEqual(csrf_client.post(url, {'action': 'add', 'order': order.pk, 'quantity': '1'}).status_code, 403)
        page = csrf_client.get(page_url)
        self.assertContains(page, 'id="pk-proposal-row-template"', count=1)
        self.assertNotContains(page, 'id="pk-proposal-add"')
        self.assertIs(page.context['can_edit_proposals'], True)
        token = csrf_client.cookies['csrftoken'].value
        self.assertEqual(csrf_client.post(
            url, {'action': 'add', 'order': order.pk, 'quantity': '1'}, HTTP_X_CSRFTOKEN=token,
        ).status_code, 200)
        page = csrf_client.get(page_url)
        for control in row_controls:
            self.assertContains(page, control, count=1)
        self.assertNotContains(page, 'data-action="edit"')
        self.assertContains(page, 'data-proposal-quantity', count=2)
        self.assertContains(page, 'data-proposal-note', count=2)
        self.assertNotContains(page, 'value="1.0000" required readonly')
        for group in ('packing_viewer', 'packing_finance_viewer', 'packing_user_changer'):
            with self.subTest(group=group):
                viewer = self.actor_with_groups('proposal-' + group, group)
                self.client.force_login(viewer)
                self.assert_error(self.action(self.client, packing, 'add', order=order.pk, quantity='1'),
                                  'forbidden', 403)
                self.assertEqual(self.client.get(search_url).status_code, 403)
                self.assertEqual(self.client.post(page_url, mixed).status_code, 403)
                page = self.client.get(page_url)
                self.assertNotContains(page, 'id="pk-proposal-row-template"')
                self.assertNotContains(page, 'id="pk-proposal-add"')
                for control in row_controls:
                    self.assertNotContains(page, control)
                self.assertNotContains(page, 'data-proposal-quantity class=')
                self.assertNotContains(page, 'data-proposal-note class=')
                if group == 'packing_user_changer':
                    self.assertTemplateUsed(page, 'order/packing/quick_packing_change_user.html')
                    self.assertNotIn('can_edit_proposals', page.context)
                else:
                    self.assertIs(page.context['can_edit_proposals'], False)

        self.client.force_login(self.actor)
        for state in (None, '', 'unknown', 'تحویل شرکت حمل'):
            with self.subTest(state=state):
                document = self.draft(stage=state)
                if state == '':
                    set_stage(document, self.actor, '', status=5)
                self.assert_error(self.action(self.client, document, 'add', order=order.pk, quantity='1'), 'locked')
        Packing.objects.filter(pk=packing.pk).update(sepidar_wh_to_wh={'registered': True})
        proposal = packing.proposals.get()
        self.assert_error(self.action(self.client, packing, 'cancel', proposal=proposal.pk, revision=1), 'locked')
        self.assert_error(self.client.post(page_url, mixed), 'locked')

    def test_confirmation_revalidates_current_stage_gio_capacity_and_retries(self):
        group = PurchaseGroup.objects.create(title='QA confirmation group')
        item, = Item.objects.bulk_create([Item(sku='QA-CONFIRM', part_number='QA-CONFIRM', purchase_group=group)])
        ItemWeight.objects.create(sku=item, weight=2.5, creator_user=self.actor)
        brand = Brand.objects.create(title='QA current brand')
        order = self.order(item=item, price_trade=20, brand=brand)
        draft = self.draft()
        proposal = self.pending(draft, order, '60')
        params = {'proposal': proposal.pk, 'revision': 1}
        self.assert_error(self.action(self.client, draft, 'confirm', **params), 'no_gio')
        self.add_gio(order, 40)
        set_stage(order, self.actor, PROPOSAL_STAGES[0])
        self.assert_error(self.action(self.client, draft, 'confirm', **params), 'stage')
        set_stage(order, self.actor, PACKING_ALLOCATION_STAGE)
        self.assert_error(self.action(self.client, draft, 'confirm', **params), 'capacity')
        self.assertFalse(PackingItem.objects.exists())
        self.assertEqual(self.action(self.client, draft, 'edit', **params, quantity='40').status_code, 200)
        params['revision'] = 2
        response = self.action(self.client, draft, 'confirm', **params)
        self.assertEqual(response.status_code, 200, response.content)
        row = PackingItem.objects.get(packing=draft)
        self.assertEqual(row.quantity, 40)
        self.assertEqual((row.part_number, row.price, row.net_weight_kg, row.brand),
                         ('QA-CONFIRM', 20, 100, 'QA current brand'))
        self.assertTrue(all(value is None for value in (row.carton_quantity, row.carton_number,
                                                       row.wh_destination, row.wh_receipt_quantity, row.ruined_quantity)))
        self.assertEqual(response.json()['confirmed_item_id'], row.pk)
        self.assertEqual(self.action(self.client, draft, 'confirm', **params).json(), response.json())
        self.assertEqual(self.delete(self.client, row).status_code, 200)
        self.assertEqual(self.action(self.client, draft, 'confirm', **params).json(), response.json())
        self.assertEqual(PackingItem._base_manager.filter(packing=draft).count(), 1)
        self.assertEqual(OrderAllocationEvent.objects.filter(
            kind='packing_item', subject_id=row.pk, operation='INSERT',
        ).count(), 1)

    def test_confirmation_rejects_same_document_actual_and_rolls_back_on_result_failure(self):
        order = self.order()
        self.add_gio(order, 100)
        draft = self.draft()
        proposal = self.pending(draft, order, '20')
        actual = PackingItem.objects.create(packing=draft, order=order, quantity=10)
        self.assert_error(self.action(self.client, draft, 'confirm', proposal=proposal.pk, revision=1), 'duplicate')
        self.assertEqual(self.delete(self.client, actual).status_code, 200)
        count = OrderAllocationEvent.objects.filter(kind='packing_item').count()
        data = {'proposal': proposal.pk, 'revision': 1}
        with patch.object(PackingProposal, 'save', side_effect=IntegrityError('synthetic result failure')):
            with self.assertRaises(IntegrityError):
                mutate_proposal(SimpleNamespace(user=self.actor), draft.pk, 'confirm', data)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, PackingProposal.Status.PENDING)
        self.assertFalse(draft.packing_item_rel.exists())
        self.assertEqual(OrderAllocationEvent.objects.filter(kind='packing_item').count(), count)

    def test_guards_quick_legacy_deletion_admin_and_return(self):
        next_group = Packing.workflow_group_for_state('تحویل شرکت حمل')
        self.actor_with_groups('proposal-handover', next_group)
        order = self.order()
        self.add_gio(order, 100)
        draft = self.draft()
        proposal = self.pending(draft, order)
        quick = reverse('order:quick_packing', args=[draft.pk])
        legacy = reverse('order:packing.update', args=[draft.pk])
        self.assert_error(self.client.post(quick, {'workflow_action': 'next'}), 'pending')
        self.assertEqual(self.client.post(legacy, {'next': '1'}).status_code, 409)
        self.assert_error(self.delete(self.client, draft), 'pending')
        workflow = draft.last_work_flow
        self.assertEqual(self.delete(self.client, workflow).status_code, 403)
        self.assertEqual(self.client.post(reverse('admin:order_packing_delete', args=[draft.pk]), {'post': 'yes'}).status_code, 403)
        self.assertEqual(self.client.post(reverse('admin:workflow_workflow_change', args=[workflow.pk]), {
            'current_state_name': 'تحویل شرکت حمل',
        }).status_code, 403)
        self.assertEqual(self.client.post(reverse('core:object_update', args=['order', 'packing'])).status_code, 403)
        self.assertEqual(self.client.get(reverse('core:export_excel'), {
            'app_label': 'order', 'model_name': 'packingproposal', 'header': 'id note',
        }).status_code, 403)
        self.assertEqual(self.action(self.client, draft, 'cancel', proposal=proposal.pk, revision=1).status_code, 200)
        self.assert_error(self.client.post(quick, {'workflow_action': 'next'}), 'actual_required')
        self.assertEqual(self.client.post(legacy, {'next': '1'}).status_code, 409)
        saved = self.client.post(quick, {'shipment_type': 'air', 'form-TOTAL_FORMS': 2,
                                         'form-1-order': order.pk, 'form-1-quantity': '40'})
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(self.client.post(quick, {'workflow_action': 'next'}).status_code, 200)
        self.assertEqual(self.client.post(quick, {'workflow_action': 'back'}).status_code, 200)
        self.assertFalse(draft.proposals.filter(status='pending').exists())
        self.assertFalse(admin.site._registry[PackingItem].has_add_permission(SimpleNamespace(user=self.actor)))

    @override_settings(SEPIDAR_CONST_DATA={'before_central_wh_id': 91})
    def test_isolation_for_mixed_document_through_export_preview_and_evidence(self):
        group = PurchaseGroup.objects.create(title='QA proposal SKU group')
        sales, trade, proposed = Item.objects.bulk_create([
            Item(sku='QA-SALES', part_number='QA-SALES-PART', sepidar_id_0=102, purchase_group=group),
            Item(sku='QA-TRADE', part_number='QA-TRADE-PART', sepidar_id_0=105, purchase_group=group),
            Item(sku='QA-PROP', part_number='QA-PROPOSAL-PART', purchase_group=group),
        ])
        ItemWeight.objects.create(sku=trade, weight=2.5, creator_user=self.actor)
        order = self.order(item=sales, item_trade=trade, price_trade=20)
        candidate = self.order(PROPOSAL_STAGES[0], item=proposed)
        self.add_gio(order, 80)
        draft = self.draft()
        PackingItem.objects.create(packing=draft, order=order, quantity=10, carton_number='QA-C-1',
                                   carton_quantity=2, net_weight_kg=25, price=20, wh_destination='2',
                                   wh_receipt_quantity=8, ruined_quantity=0)
        export_url = reverse('order:quick_packing', args=[draft.pk])
        preview_url = reverse('order:packing_sepidar_preview', args=[draft.pk])

        def workbook_values():
            response = self.client.get(export_url, {'export_excel': '1'})
            self.assertEqual(response.status_code, 200)
            book = load_workbook(BytesIO(response.content), read_only=True, data_only=True)
            return {sheet.title: list(sheet.values) for sheet in book}

        with patch('order.packing_sepidar.SepidarApiCall') as api:
            original_book = workbook_values()
            preview = self.client.get(preview_url)
            self.assertEqual(preview.status_code, 200, preview.content)
            plan = plan_packing_transfers(draft)
            balances = (order_allocation_snapshot(order), order_allocation_snapshot(candidate))
            evidence = registration_evidence(candidate, as_of=timezone.now())
            counts = (OrderAllocationEvent.objects.count(), WorkflowForecast.objects.count(),
                      WorkflowForecastRefresh.objects.count())
            added = self.action(self.client, draft, 'add', order=candidate.pk, quantity='60', note='QA proposal')
            self.assertEqual(added.status_code, 200, added.content)
            page = self.client.get(export_url)
            self.assertEqual(len(page.context['packings']), 1)
            self.assertEqual(page.context['packings'][0].wh_receipt_quantity, 8)
            self.assertEqual(draft.computed_carton_qty, 2)
            self.assertEqual(draft.computed_weight_kg, 25)
            self.assertEqual(page.context['packings'][0].computed_amount, 200)
            self.assertEqual(workbook_values(), original_book)
            self.assertEqual(self.client.get(preview_url).json(), preview.json())
            self.assertEqual(plan_packing_transfers(draft), plan)
            self.assertEqual(plan[0]['lines'][0]['itemref'], sales.sepidar_id_0)
            self.assertEqual((order_allocation_snapshot(order), order_allocation_snapshot(candidate)), balances)
            self.assertEqual(registration_evidence(candidate, as_of=timezone.now()), evidence)
            self.assertEqual((OrderAllocationEvent.objects.count(), WorkflowForecast.objects.count(),
                              WorkflowForecastRefresh.objects.count()), counts)
            self.assertFalse(draft.sepidar_transfers.exists())
            self.assertEqual(api.mock_calls, [])

    def test_model_and_database_constraints(self):
        self.assertEqual(connection.vendor, 'postgresql')
        draft = self.draft()
        order = self.order(quantity=1_000_000_000)
        fields = {'packing': draft, 'order': order, 'created_by': self.actor, 'updated_by': self.actor}
        for invalid in ['NaN', 'Infinity', '-Infinity', '0', '-0.001', '0.01234', '1.00000', '1000000000']:
            with self.subTest(quantity=invalid), self.assertRaises(ValidationError):
                PackingProposal.objects.create(quantity=invalid, **fields)
        valid = PackingProposal.objects.create(quantity='999999999.9999', **fields)
        valid.refresh_from_db()
        self.assertEqual(valid.quantity, Decimal('999999999.9999'))
        with self.assertRaises(IntegrityError), transaction.atomic():
            PackingProposal.objects.bulk_create([PackingProposal(quantity='1', **fields)])
        fields['packing'] = self.draft()
        for invalid_row in [
            PackingProposal(quantity='0', **fields),
            PackingProposal(quantity='-1', **fields),
            PackingProposal(quantity='1', status='confirmed', **fields),
            PackingProposal(quantity='1', status='cancelled', confirmed_item_id=42, **fields),
            PackingProposal(quantity='1', status='pending', confirmed_item_id=42, **fields),
        ]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                PackingProposal.objects.bulk_create([invalid_row])

    def test_gio_reduction_and_deletion_protect_actual_rows_only(self):
        order = self.order()
        row = self.add_gio(order, 100)
        draft = self.draft()
        self.pending(draft, order, '60')
        actual = PackingItem.objects.create(packing=draft, order=order, quantity=40)
        self.assertEqual(self.delete(self.client, row).status_code, 409)
        self.assertEqual(self.delete(self.client, row.gio).status_code, 409)
        url = reverse('order:gioitem.update', args=[row.pk])
        response = self.client.post(url, {'order': order.pk, 'gio': row.gio_id, 'quantity': 39}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(self.delete(self.client, actual).status_code, 200)
        self.assertEqual(self.delete(self.client, row.gio).status_code, 200)
        self.assertTrue(draft.proposals.filter(status='pending').exists())
