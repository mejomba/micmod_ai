"""Portal permissions, comment history, and operational independence."""

from decimal import Decimal
import json

from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from _keenthemes.libs.theme import KTTheme
from comments.models import Comments
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh

from .models import OrderAllocationEvent, Packing, PackingComment, PackingItem, PackingProposal
from .packing_comments import attach_packing_comment_counts
from .test_packing_proposals import ProposalFixtures


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingCommentsTests(ProposalFixtures, TestCase):
    def setUp(self):
        self.actor = self.actor_with_groups('packing-comment-editor', 'packing_user_p', admin=True)
        self.client.force_login(self.actor)
        self.packing = self.draft()
        self.item = PackingItem.objects.create(packing=self.packing, order=self.order(), quantity=10)
        self.proposal = self.pending(self.packing, self.order(), '12')
        for attribute in ('htmlAttributes', 'htmlClasses', 'javascriptFiles', 'cssFiles',
                          'vendorFiles', 'modeSwitchEnabled', 'modeDefault', 'direction'):
            self.addCleanup(setattr, KTTheme, attribute, getattr(KTTheme, attribute))

    def url(self, kind, target, packing=None):
        return reverse('order:packing_comments', args=[(packing or self.packing).pk, kind, target.pk])

    def post(self, url, data, client=None, **extra):
        return (client or self.client).post(url, data, content_type='application/json', **extra)

    def test_exact_targets_and_independent_comment_writes(self):
        cases = [('packing', self.packing), ('item', self.item), ('proposal', self.proposal)]
        before = (
            list(Packing.objects.values()), list(PackingItem.objects.values()),
            list(PackingProposal.objects.values()), list(OrderAllocationEvent.objects.values()),
            list(WorkFlow.objects.values()), list(Comments.objects.values()),
            list(WorkflowForecast.objects.values()), list(WorkflowForecastRefresh.objects.values()),
        )
        for kind, target in cases:
            url = self.url(kind, target)
            response = self.post(url, {'text': '<script>ordinary text</script> ' + kind})
            self.assertEqual(response.status_code, 201, response.content)
            body = self.client.get(url).json()
            self.assertEqual(body['count'], 1)
            self.assertEqual(body['comments'][0]['text'], '<script>ordinary text</script> ' + kind)
            self.assertEqual(body['comments'][0]['author'], self.actor.username)
            self.assertTrue(body['comments'][0]['datetime'])
            comment = PackingComment.objects.get(**{kind: target})
            self.assertEqual(comment.author, self.actor)
        self.assertEqual(before, (
            list(Packing.objects.values()), list(PackingItem.objects.values()),
            list(PackingProposal.objects.values()), list(OrderAllocationEvent.objects.values()),
            list(WorkFlow.objects.values()), list(Comments.objects.values()),
            list(WorkflowForecast.objects.values()), list(WorkflowForecastRefresh.objects.values()),
        ))
        KTTheme.init()
        page = self.client.get(reverse('order:quick_packing', args=[self.packing.pk]))
        for kind, target in cases:
            self.assertContains(page, f'data-comment-url="{self.url(kind, target)}"', count=1)
        self.assertNotContains(page, 'ordinary text')
        self.assertEqual(PackingComment.objects.count(), 3)

    def test_comment_actions_identify_targets_and_group_proposal_decisions(self):
        page = self.client.get(reverse('order:quick_packing', args=[self.packing.pk]))
        html = page.content.decode()
        for kind, target, color, key in (
            ('packing', self.packing, 'info', 'pk_comment_document'),
            ('item', self.item, 'primary', 'pk_comment_item'),
            ('proposal', self.proposal, 'warning', 'pk_comment_proposal'),
        ):
            button = html.split(f'data-comment-url="{self.url(kind, target)}"', 1)
            self.assertEqual(len(button), 2)
            tag = button[0].rsplit('<button', 1)[1] + button[1].split('</button>', 1)[0]
            self.assertIn(f'btn-light-{color}', tag)
            self.assertIn(f'data-title-key="{key}"', tag)
            self.assertIn(f'data-aria-key="{key}"', tag)
            self.assertIn('data-comment-count>0</span>', tag)
            self.assertEqual('M8 9h8M8 13h5' in tag, kind == 'proposal')
        actions = html.split('class="pk-proposal-actions mt-2"', 1)[1].split('class="pk-proposal-audit"', 1)[0]
        decisions = actions.split('class="pk-proposal-decisions"', 1)[1].split('</div>', 1)[0]
        self.assertIn('data-action="confirm"', decisions)
        self.assertIn('data-action="cancel"', decisions)
        self.assertNotIn('data-comment-url', decisions)
        self.assertIn('data-action="undo"', actions)
        self.assertIn(self.url('proposal', self.proposal), actions)

    def test_legacy_read_compatibility_and_unrelated_comment_delete(self):
        ct = ContentType.objects.get_for_model(PackingItem)
        legacy = Comments.objects.create(content_type=ct, object_id=self.item.pk, comment_content='Earlier item',
                                         creator_user=self.actor)
        Comments.objects.create(content_type=ct, object_id=self.item.pk, comment_content='SKU propagation',
                                for_sku=True, creator_user=self.actor)
        Comments.objects.create(content_type=ct, object_id=self.item.pk, comment_content='Cancellation only',
                                comment_title='C', creator_user=self.actor)
        other = Comments.objects.create(content_type=ContentType.objects.get_for_model(self.item.order),
                                        object_id=self.item.order_id, comment_content='Unrelated',
                                        creator_user=self.actor)
        url = self.url('item', self.item)
        result = self.post(url, {'text': 'New scoped item comment'})
        self.assertEqual(result.status_code, 201, result.content)
        self.assertEqual([entry['text'] for entry in result.json()['comments']],
                         ['New scoped item comment', 'Earlier item'])
        self.assertTrue(result.json()['comments'][1]['legacy'])
        self.assertEqual([entry['attachments'] for entry in result.json()['comments']], [[], []])
        response = self.client.post(reverse('comments:comment_delete'), {'pk': other.pk})
        self.assertEqual(response.status_code, 200)
        other.refresh_from_db()
        legacy.refresh_from_db()
        self.assertTrue(other.is_deleted)
        self.assertFalse(legacy.is_deleted)
        self.assertEqual(legacy.comment_content, 'Earlier item')

    def test_scope_read_only_and_forged_target(self):
        url = self.url('item', self.item)
        self.assertEqual(self.post(url, {'text': 'Scoped'}).status_code, 201)
        other = self.draft()
        for kind, target in [('item', self.item), ('proposal', self.proposal), ('packing', self.packing)]:
            outside = self.url(kind, target, packing=other)
            self.assertEqual(self.client.get(outside).status_code, 404)
            self.assertEqual(self.post(outside, {'text': 'Forbidden'}).status_code, 404)
        self.assertEqual(self.client.get(self.url('order', self.item.order)).status_code, 404)
        self.assertEqual(self.client.get(self.url('item', self.item).replace(
            f'/{self.item.pk}/', '/9223372036854775808/',
        )).status_code, 404)
        viewer = self.actor_with_groups('comment-reader', 'packing_viewer')
        viewer_order = self.order(actor=viewer)
        viewer_item = PackingItem.objects.create(packing=self.packing, order=viewer_order, quantity=5)
        self.client.force_login(viewer)
        self.assertEqual(self.client.get(url).status_code, 404)
        url = self.url('item', viewer_item)
        self.assertFalse(self.client.get(url).json()['can_post'])
        self.assertEqual(self.post(url, {'text': 'Read-only'}).status_code, 403)

        mac = self.actor_with_groups('comment-mac', 'packing_user_p', 'mac', 'order_direct_access')
        mac_packing = self.draft(actor=mac)
        outside = self.pending(mac_packing, self.order(actor=mac, buy_operator='me'))
        scoped = self.pending(mac_packing, self.order(actor=mac, buy_operator='mac'))
        self.client.force_login(mac)
        outside_url = self.url('proposal', outside, mac_packing)
        scoped_url = self.url('proposal', scoped, mac_packing)
        self.assertEqual(self.client.get(outside_url).status_code, 404)
        self.assertEqual(self.post(scoped_url, {'text': 'MAC allowed'}).status_code, 201)
        KTTheme.init()
        page = self.client.get(reverse('order:quick_packing', args=[mac_packing.pk]))
        self.assertNotContains(page, outside_url)
        self.assertContains(page, scoped_url)

    def test_csrf_payload_validation_and_generic_routes(self):
        url = self.url('proposal', self.proposal)
        checked = Client(enforce_csrf_checks=True)
        checked.force_login(self.actor)
        self.assertEqual(self.post(url, {'text': 'missing token'}, checked).status_code, 403)
        KTTheme.init()
        self.assertEqual(checked.get(reverse('order:quick_packing', args=[self.packing.pk])).status_code, 200)
        token = checked.cookies['csrftoken'].value
        for data in ({'text': '', 'comment_title': 'O'}, {'text': '\x00'}, {'text': '\ud800'},
                     {'text': 'x' * 1001}, {'text': ' '}, {'text': 'ok', 'object_id': self.item.pk},
                     {'text': 'ok', 'for_customer': True}, {'text': 'ok', 'creator_user': '99'},
                     {'text': 'ok', 'comment_title': 'C'}, {'text': 'ok', 'for_sku': True}):
            self.assertEqual(self.post(url, data, checked, HTTP_X_CSRFTOKEN=token).status_code, 400)
        self.assertEqual(self.post(url, {'text': 'verified'}, checked, HTTP_X_CSRFTOKEN=token).status_code, 201)
        comment = PackingComment.objects.get()
        self.assertEqual(self.delete(self.client, comment).status_code, 403)
        self.assertEqual(self.client.get(reverse('core:export_excel'), {
            'app_label': 'order', 'model_name': 'packingcomment', 'header': 'text',
        }).status_code, 403)
        self.assertEqual(self.client.get(reverse('core:select2.base.search',
                                                args=['order', 'packingcomment', 'text']),
                                         {'q': comment.pk}).status_code, 403)
        self.assertEqual(self.client.get(reverse('api:ajax_call', args=['order', 'packingcomment'])).status_code, 404)

    def test_confirmation_rejection_and_actual_removal_keep_separate_history(self):
        self.add_gio(self.proposal.order, 40)
        url = self.url('proposal', self.proposal)
        self.assertEqual(self.post(url, {'text': 'Original proposal history'}).status_code, 201)
        confirm = self.action(self.client, self.packing, 'confirm', proposal=self.proposal.pk, revision=1)
        self.assertEqual(confirm.status_code, 200, confirm.content)
        self.proposal.refresh_from_db()
        actual = PackingItem.objects.get(pk=self.proposal.confirmed_item_id)
        actual_url = self.url('item', actual)
        self.assertEqual(self.client.get(actual_url).json()['count'], 0)
        self.assertEqual(self.post(actual_url, {'text': 'Actual row history'}).status_code, 201)
        self.assertEqual(self.client.get(url).json()['count'], 1)
        self.assertEqual(self.post(url, {'text': 'closed'}).status_code, 403)
        KTTheme.init()
        page = self.client.get(reverse('order:quick_packing', args=[self.packing.pk]))
        self.assertContains(page, 'data-comment-title-key="pk_comment_original_proposal"')
        self.assertEqual(self.delete(self.client, actual).status_code, 200)
        self.assertEqual(self.client.get(actual_url).json()['comments'][0]['text'], 'Actual row history')
        self.assertEqual(self.post(actual_url, {'text': 'deleted'}).status_code, 403)
        KTTheme.init()
        page = self.client.get(reverse('order:quick_packing', args=[self.packing.pk]))
        self.assertContains(page, 'data-comment-title-key="pk_comment_removed_item"')
        rejected = self.pending(self.packing, self.order())
        rejected_url = self.url('proposal', rejected)
        self.assertEqual(self.post(rejected_url, {'text': 'Rejected comment'}).status_code, 201)
        self.assertEqual(self.action(self.client, self.packing, 'cancel', proposal=rejected.pk, revision=1).status_code, 200)
        self.assertEqual(self.client.get(rejected_url).json()['comments'][0]['text'], 'Rejected comment')
        KTTheme.init()
        page = self.client.get(reverse('order:quick_packing', args=[self.packing.pk]))
        self.assertContains(page, 'class="pk-rejected-proposals"')
        self.assertContains(page, rejected_url)
        self.assertEqual(PackingComment.objects.count(), 3)

    def test_counts_are_batched_and_skip_comment_contents(self):
        item_order = self.item.order
        items = [self.item]
        proposals = [(self.proposal, {})]
        self.post(self.url('item', self.item), {'text': 'Item count'})
        self.post(self.url('proposal', self.proposal), {'text': 'Proposal count'})
        ContentType.objects.get_for_models(Packing, PackingItem, PackingProposal)
        with self.assertNumQueries(3):
            attach_packing_comment_counts(self.actor, self.packing, items, proposals)
        self.assertEqual((self.item.quick_comment_count, self.proposal.quick_comment_count), (1, 1))
        for _ in range(12):
            items.append(PackingItem.objects.create(packing=self.packing, order=item_order, quantity=1))
            proposals.append((self.pending(self.packing, self.order()), {}))
        with self.assertNumQueries(3):
            attach_packing_comment_counts(self.actor, self.packing, items, proposals)
        self.assertEqual([item.quick_comment_count for item in items[1:]], [0] * 12)
        self.assertEqual([p.quick_comment_count for p, _ in proposals[1:]], [0] * 12)

    def test_large_target_ids_and_database_constraints(self):
        very_large = 9_223_372_036_854_775_807
        # Explicit assigned PKs use bulk fixture insertion so the normal
        # model save hook does not treat them as edits. DB triggers still run.
        packing, = Packing.objects.bulk_create([
            Packing(pk=very_large, shipment_type='air', creator_user=self.actor),
        ])
        item, = PackingItem.objects.bulk_create([
            PackingItem(pk=very_large, packing=packing, order=self.item.order, quantity=4),
        ])
        proposal = PackingProposal.objects.create(pk=very_large, packing=self.packing, order=self.order(),
                                                 quantity=5, created_by=self.actor, updated_by=self.actor)
        for kind, target, parent in [('packing', packing, packing), ('item', item, packing),
                                     ('proposal', proposal, self.packing)]:
            url = self.url(kind, target, parent)
            self.assertEqual(self.post(url, {'text': kind}).status_code, 201)
            self.assertEqual(self.client.get(url).json()['comments'][0]['text'], kind)
        for fields in ({}, {'packing': packing, 'item': item}, {'proposal': proposal},
                       {'proposal': proposal, 'proposal_reference': proposal.pk - 1},
                       {'packing': packing, 'proposal_reference': proposal.pk}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                PackingComment.objects.create(text='invalid', **fields)

        with self.assertRaises(IntegrityError), transaction.atomic():
            PackingComment.objects.create(packing_id=very_large - 1, text='missing target')
            with connection.cursor() as cursor:
                cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')

        # ORM physical deletion mirrors the legacy cascade for PackingItem,
        # while proposal comment history retains the full original identity.
        proposal.delete()
        archived = PackingComment.objects.get(proposal_reference=very_large)
        self.assertIsNone(archived.proposal_id)
        self.assertEqual(archived.text, 'proposal')
        item.delete()
        self.assertFalse(PackingComment.objects.filter(item_id=very_large).exists())
        self.assertTrue(PackingComment.objects.filter(packing_id=very_large).exists())


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingDirectEditTests(ProposalFixtures, TestCase):
    def test_noop_preserves_revision_and_confirmation_uses_edited_values(self):
        self.actor = self.actor_with_groups('direct-edit-editor', 'packing_user_p', admin=True)
        self.client.force_login(self.actor)
        packing = self.draft()
        ready = self.order()
        self.add_gio(ready, 80)
        proposal = self.pending(packing, ready, '25')
        rejected = self.pending(packing, self.order())
        url = reverse('order:quick_packing', args=[packing.pk])
        KTTheme.init()
        response = self.client.get(url)
        self.assertContains(response, 'data-proposal-quantity')
        self.assertNotContains(response, 'data-action="edit" data-key="pk_edit_proposal"')

        def save(commands):
            return self.client.post(url, {'shipment_type': 'air', 'proposal_commands': json.dumps(commands)})

        noop = {'action': 'edit', 'proposal': proposal.pk, 'revision': 1, 'quantity': '25.0000', 'note': ''}
        self.assertEqual(save([noop]).status_code, 200)
        self.assertEqual(PackingProposal.objects.get(pk=proposal.pk).revision, 1)
        confirm = {**noop, 'action': 'confirm', 'quantity': '44.5', 'note': 'Edited directly'}
        reject = {'action': 'cancel', 'proposal': rejected.pk, 'revision': 1}
        self.assertEqual(save([{**confirm, 'quantity': '99'}, reject]).status_code, 409)
        self.assertEqual(PackingProposal.objects.get(pk=rejected.pk).revision, 1)
        self.assertEqual(save([confirm, reject]).status_code, 200)
        proposal.refresh_from_db()
        rejected.refresh_from_db()
        self.assertEqual((proposal.quantity, proposal.note, proposal.revision),
                         (Decimal('44.5'), 'Edited directly', 2))
        self.assertEqual(PackingItem.objects.get(pk=proposal.confirmed_item_id).quantity, 44.5)
        self.assertEqual(rejected.status, PackingProposal.Status.CANCELLED)
