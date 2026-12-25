"""Verify the isolated 0150 database change against the complete PostgreSQL graph."""

from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings

from comments.models import Comments

from .models import PackingComment
from .test_packing_proposals import ProposalFixtures


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingCommentMigrationTests(ProposalFixtures, TransactionTestCase):
    def test_empty_rollback_and_forward_preserve_previous_tables_and_comments(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.actor = self.actor_with_groups('packing-comment-migration')
        packing = self.draft()
        proposal = self.pending(packing, self.order())
        shared = Comments.objects.create(
            content_type=ContentType.objects.get_for_model(proposal.order),
            object_id=proposal.order_id, comment_content='existing comment',
        )
        with connection.cursor() as cursor:
            shared_schema = connection.introspection.get_table_description(cursor, Comments._meta.db_table)
        self.assertFalse(PackingComment.objects.exists())
        leaves = MigrationExecutor(connection).loader.graph.leaf_nodes()
        try:
            MigrationExecutor(connection).migrate([('order', '0149_packing_proposal')])
            self.assertNotIn(PackingComment._meta.db_table, connection.introspection.table_names())
            proposal.refresh_from_db()
            self.assertEqual(proposal.revision, 1)
            shared.refresh_from_db()
            self.assertEqual(shared.comment_content, 'existing comment')
        finally:
            MigrationExecutor(connection).migrate(leaves)
        with connection.cursor() as cursor:
            self.assertEqual(connection.introspection.get_table_description(cursor, Comments._meta.db_table),
                             shared_schema)
        self.assertEqual(Comments.objects.get(pk=shared.pk).comment_content, 'existing comment')
        PackingComment.objects.create(proposal=proposal, proposal_reference=proposal.pk, text='Scoped comment')
        self.assertEqual(PackingComment.objects.get().proposal_id, proposal.pk)
