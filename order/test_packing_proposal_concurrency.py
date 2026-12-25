"""These races exercise real portal writers using separate PostgreSQL connections."""
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
from unittest.mock import patch

from django.db import close_old_connections, connection, connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse

from .models import GIO, GIOItem, OrderAllocationEvent, Packing, PackingItem
from .test_packing_proposals import ProposalFixtures


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingProposalConcurrencyTests(ProposalFixtures, TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.actor = self.actor_with_groups('proposal-race', 'packing_user_p', admin=True)
        self.handover = self.actor_with_groups(
            'proposal-race-handover', Packing.workflow_group_for_state('تحویل شرکت حمل'),
        )
        self.order_obj = self.order()
        self.gio_row = self.add_gio(self.order_obj, 100)

    def race(self, first, second):
        ready = Barrier(2)

        def run(action):
            close_old_connections()
            try:
                client = Client()
                client.force_login(self.actor)
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '10s'")
                ready.wait(timeout=10)
                response = action(client)
                return response.status_code, response.content
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            left = pool.submit(run, first)
            right = pool.submit(run, second)
            return left.result(timeout=25), right.result(timeout=25)

    def confirm(self, client, draft, proposal):
        return self.action(client, draft, 'confirm', proposal=proposal.pk, revision=1)

    def assert_allocated(self, count, quantity):
        rows = list(PackingItem.objects.filter(order=self.order_obj))
        self.assertEqual(len(rows), count)
        self.assertEqual(sum(row.quantity for row in rows), quantity)
        self.assertEqual(OrderAllocationEvent.objects.filter(
            kind='packing_item', operation='INSERT', new_order_id=self.order_obj.pk,
        ).count(), count)

    def test_concurrent_confirmation_replays_same_result(self):
        draft = self.draft()
        proposal = self.pending(draft, self.order_obj)
        first, second = self.race(
            lambda c: self.confirm(c, draft, proposal), lambda c: self.confirm(c, draft, proposal),
        )
        self.assertEqual(first, second)
        self.assertEqual(first[0], 200, first)
        self.assert_allocated(1, 60)

    def test_concurrent_save_confirmation_replays_edited_quantity(self):
        draft = self.draft()
        proposal = self.pending(draft, self.order_obj)
        url = reverse('order:quick_packing', args=[draft.pk])
        payload = {'shipment_type': 'air', 'proposal_commands': json.dumps([
            {'action': 'confirm', 'proposal': proposal.pk, 'revision': 1, 'quantity': '55.125', 'note': 'QA edited'},
        ])}
        first, second = self.race(lambda c: c.post(url, payload), lambda c: c.post(url, payload))
        self.assertEqual(first, second)
        self.assertEqual(first[0], 200, first)
        self.assert_allocated(1, 55.125)

    def test_cancellation_and_confirmation_on_fresh_proposal(self):
        draft = self.draft()
        proposal = self.pending(draft, self.order_obj)
        confirm, cancel = self.race(
            lambda c: self.confirm(c, draft, proposal),
            lambda c: self.action(c, draft, 'cancel', proposal=proposal.pk, revision=1),
        )
        self.assertCountEqual([confirm[0], cancel[0]], [200, 409], (confirm, cancel))
        proposal.refresh_from_db()
        expected = 'confirmed' if confirm[0] == 200 else 'cancelled'
        self.assertEqual(proposal.status, expected)
        self.assert_allocated(int(expected == 'confirmed'), 60 if expected == 'confirmed' else 0)

    def test_different_drafts_compete_for_capacity(self):
        first, second = self.draft(), self.draft()
        a, b = self.pending(first, self.order_obj), self.pending(second, self.order_obj)
        results = self.race(lambda c: self.confirm(c, first, a), lambda c: self.confirm(c, second, b))
        self.assertCountEqual([result[0] for result in results], [200, 409], results)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertCountEqual([a.status, b.status], ['confirmed', 'pending'])
        self.assert_allocated(1, 60)

    def test_confirm_vs_quick_forward_transition(self):
        draft = self.draft()
        proposal = self.pending(draft, self.order_obj)
        url = reverse('order:quick_packing', args=[draft.pk])
        confirm, transition = self.race(
            lambda c: self.confirm(c, draft, proposal),
            lambda c: c.post(url, {'workflow_action': 'next', 'shipment_type': 'air'}),
        )
        self.assertEqual(confirm[0], 200, confirm)
        self.assertIn(transition[0], (200, 409), transition)
        self.assertEqual(draft.workflow_state_index(), int(transition[0] == 200))
        self.assert_allocated(1, 60)

    def test_confirm_vs_legacy_forward_transition(self):
        draft = self.draft()
        proposal = self.pending(draft, self.order_obj)
        url = reverse('order:packing.update', args=[draft.pk])
        with patch('workflow.models.Messages.send_message'):
            confirm, transition = self.race(
                lambda c: self.confirm(c, draft, proposal),
                lambda c: c.post(url, {
                    'next': '1', 'shipment_type': 'air', 'to_user': self.handover.pk,
                    'state': 'پیش‌نویس', 'belong_to_group': 'packing_user_p',
                }),
            )
        self.assertEqual(confirm[0], 200, confirm)
        self.assertIn(transition[0], (302, 409), transition)
        self.assertEqual(draft.workflow_state_index(), int(transition[0] == 302))
        self.assert_allocated(1, 60)

    def test_actual_quick_writer_and_confirm_cannot_record_same_order_twice(self):
        draft = self.draft()
        proposal = self.pending(draft, self.order_obj, '40')
        url = reverse('order:quick_packing', args=[draft.pk])
        confirm, actual = self.race(
            lambda c: self.confirm(c, draft, proposal),
            lambda c: c.post(url, {'shipment_type': 'air', 'form-TOTAL_FORMS': 2,
                                   'form-1-order': self.order_obj.pk, 'form-1-quantity': '40'}),
        )
        self.assertCountEqual([confirm[0], actual[0]], [200, 409], (confirm, actual))
        self.assert_allocated(1, 40)

    def test_actual_legacy_writer_and_confirm_share_order_capacity(self):
        first, second = self.draft(), self.draft()
        proposal = self.pending(first, self.order_obj)
        url = reverse('order:packingitem.view')
        confirm, actual = self.race(
            lambda c: self.confirm(c, first, proposal),
            lambda c: c.post(url, {'order': self.order_obj.pk, 'packing': second.pk, 'quantity': '60'},
                             HTTP_X_REQUESTED_WITH='XMLHttpRequest'),
        )
        self.assertEqual(int(confirm[0] == 200) + int(actual[0] == 200), 1, (confirm, actual))
        self.assert_allocated(1, 60)

    def test_confirm_vs_gio_delete(self):
        draft = self.draft()
        proposal = self.pending(draft, self.order_obj)
        confirm, deleted = self.race(
            lambda c: self.confirm(c, draft, proposal), lambda c: self.delete(c, self.gio_row.gio),
        )
        self.assertCountEqual([confirm[0], deleted[0]], [200, 409], (confirm, deleted))
        self.assertEqual(GIO.objects.filter(pk=self.gio_row.gio_id).exists(), confirm[0] == 200)
        self.assert_allocated(int(confirm[0] == 200), 60 if confirm[0] == 200 else 0)

    def test_confirm_vs_legacy_gio_reduction(self):
        draft = self.draft()
        proposal = self.pending(draft, self.order_obj)
        url = reverse('order:gioitem.update', args=[self.gio_row.pk])
        confirm, reduced = self.race(
            lambda c: self.confirm(c, draft, proposal),
            lambda c: c.post(url, {'order': self.order_obj.pk, 'gio': self.gio_row.gio_id, 'quantity': '20'},
                             HTTP_X_REQUESTED_WITH='XMLHttpRequest'),
        )
        self.assertEqual(int(confirm[0] == 200) + int(reduced[0] == 200), 1, (confirm, reduced))
        quantity = GIOItem.objects.get(pk=self.gio_row.pk).quantity
        self.assertEqual(quantity, 100 if confirm[0] == 200 else 20)
        self.assert_allocated(int(confirm[0] == 200), 60 if confirm[0] == 200 else 0)
