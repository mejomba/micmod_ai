"""Exercise the additive proposal migration on the real PostgreSQL graph."""
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings

from .models import OrderAllocationEvent, Packing, PackingItem, PackingProposal
from .test_packing_proposals import ProposalFixtures


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingProposalMigrationTests(ProposalFixtures, TransactionTestCase):
    def test_empty_rollback_and_forward_preserve_actual_rows_and_history(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.actor = self.actor_with_groups('proposal-migration')
        order = self.order()
        draft = self.draft()
        self.add_gio(order, 25)
        row = PackingItem.objects.create(packing=draft, order=order, quantity=25)
        self.assertFalse(PackingProposal.objects.exists())
        history = list(OrderAllocationEvent.objects.values())
        before = ('order', '0148_scheduling_saved_view')
        after = ('order', '0149_packing_proposal')
        leaves = MigrationExecutor(connection).loader.graph.leaf_nodes()
        try:
            MigrationExecutor(connection).migrate([before])
            self.assertNotIn(PackingProposal._meta.db_table, connection.introspection.table_names())
            self.assertEqual(PackingItem.objects.get(pk=row.pk).quantity, 25)
            self.assertEqual(list(OrderAllocationEvent.objects.values()), history)
            MigrationExecutor(connection).migrate([after])
        finally:
            MigrationExecutor(connection).migrate(leaves)

        self.assertTrue(Packing.objects.filter(pk=draft.pk).exists())
        self.assertEqual(PackingItem.objects.get(pk=row.pk).quantity, 25)
        self.assertEqual(list(OrderAllocationEvent.objects.values()), history)
        self.assertFalse(PackingProposal.objects.exists())
        self.assertEqual(self.pending(draft, order, '1.0001').revision, 1)
        self.assertEqual(list(OrderAllocationEvent.objects.values()), history)
