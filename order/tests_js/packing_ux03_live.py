"""Isolated StaticLiveServerTestCase backing the Quick Packing Chrome tests."""

import json
import os
from datetime import timedelta
from decimal import Decimal
from tempfile import TemporaryDirectory
from threading import Event

os.environ.setdefault('DJANGO_SETTINGS_MODULE', '_keenthemes.settings')

import django

django.setup()

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.db import connection
from django.http import HttpResponse
from django.test import override_settings
from django.test.runner import DiscoverRunner
from django.urls import path, reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from _keenthemes.urls import urlpatterns as portal_routes
from extra_data.models import Item, PurchaseGroup
from files.models import File
from order.allocation_milestones import refresh_allocation_milestones
from order.models import Packing, PackingComment, PackingItem, PackingProposal
from order.scheduling_seed import seed_policy
from order.test_packing_proposals import PROPOSAL_STAGES, ProposalFixtures


finished = Event()


@login_required
@require_POST
def finish(request):
    finished.set()
    return HttpResponse(status=204)


urlpatterns = [path('_packing_ux03_test_done/', finish), *portal_routes]


@override_settings(ROOT_URLCONF=__name__, WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingBrowserTests(ProposalFixtures, StaticLiveServerTestCase):
    host = '0.0.0.0'

    def test_browser_workflows(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        media = self.settings(MEDIA_ROOT=temporary.name, MEDIA_URL='/media/')
        media.enable()
        self.addCleanup(media.disable)
        host = os.environ['PACKING_UX03_SMOKE_HOST']
        host_settings = self.settings(ALLOWED_HOSTS=[*settings.ALLOWED_HOSTS, host])
        host_settings.enable()
        self.addCleanup(host_settings.disable)
        self.actor = self.actor_with_groups('packing-ux03-chrome', 'packing_user_p', admin=True)
        self.client.force_login(self.actor)
        seed_policy('order', user=self.actor, publish=True)
        groups = PurchaseGroup.objects.create(title='QA UX03')
        fixtures = []
        for lang in ('en', 'fa'):
            draft = self.draft()
            standard, long_part = Item.objects.bulk_create([
                Item(sku=f'P05-{lang}', part_number=f'PT-{lang}', purchase_group=groups),
                Item(sku=f'LONG-{lang}', part_number=f'{lang}-' + 'LongPartNumber' * 10, purchase_group=groups),
            ])
            ready = self.order(quantity=30000, item=standard)
            self.add_gio(ready, 22000)
            pending = self.pending(draft, ready, '25')
            unchanged = self.pending(draft, self.order(PROPOSAL_STAGES[0], quantity=4000, item=long_part), '1234.5000')
            rejected = self.pending(draft, self.order(PROPOSAL_STAGES[0]), '5')
            existing_order = self.order()
            self.add_gio(existing_order, 50)
            existing = PackingItem.objects.create(packing=draft, order=existing_order, quantity=3)
            sku, = Item.objects.bulk_create([Item(sku=f'QA-{lang}', part_number=f'UX03-QA-{lang}', purchase_group=groups)])
            actual_order = self.order(quantity=7000, item=sku)
            self.add_gio(actual_order, 5000)
            PackingItem.objects.create(packing=self.draft(), order=actual_order, quantity=1250.25)
            revisions, _ = refresh_allocation_milestones(actual_order)
            cutoff = timezone.localdate(revisions['full_packing_readiness'].effective_estimated_at)
            self.assertGreater(cutoff, timezone.localdate())
            first, second = self.draft(), self.draft()
            Packing.objects.filter(pk=first.pk).update(packing_number='QA-125')
            self.pending(first, ready, '1234.5001')
            self.pending(second, ready, '200.4999')
            self.pending(first, actual_order, '125.25')
            fixtures.append(dict(
                lang=lang, path=reverse('order:quick_packing', args=[draft.pk]),
                packing=draft.pk, pending=pending.pk, unchanged=unchanged.pk,
                rejected=rejected.pk, item=existing.pk, order=actual_order.pk, sku=sku.sku,
                number=ready.order_number, pending_sku=standard.sku, part=standard.part_number,
                fallback=str(second.pk), long_part=long_part.part_number,
                create_path=reverse('order:quick_packing'), today=timezone.localdate().isoformat(),
                past=(timezone.localdate() - timedelta(days=1)).isoformat(), cutoff=cutoff.isoformat(),
            ))

        print('UX03_READY=' + json.dumps(dict(
            origin=f'http://{host}:{self.server_thread.port}',
            cookie_name=settings.SESSION_COOKIE_NAME,
            cookie=self.client.cookies[settings.SESSION_COOKIE_NAME].value,
            fixtures=fixtures,
        )), flush=True)
        self.assertTrue(finished.wait(240), 'Chrome did not complete the Quick Packing workflows')
        for fixture in fixtures:
            lang = fixture['lang']
            pending = PackingProposal.objects.get(pk=fixture['pending'])
            unchanged = PackingProposal.objects.get(pk=fixture['unchanged'])
            rejected = PackingProposal.objects.get(pk=fixture['rejected'])
            actual = PackingItem.objects.get(packing_id=fixture['packing'], order_id=fixture['order'])
            self.assertIsNone(actual.packing.estimated_shipping_start_date)
            self.assertEqual((pending.quantity, pending.note, pending.revision, pending.status),
                             (Decimal('1234.5'), 'Direct edit ' + lang, 2, 'confirmed'))
            self.assertEqual((unchanged.revision, unchanged.quantity), (1, Decimal('1234.5000')))
            self.assertEqual(rejected.status, 'cancelled')
            self.assertEqual(actual.quantity, 2000.25)
            self.assertEqual(PackingComment.objects.get(packing_id=fixture['packing']).text, 'Document ' + lang)
            self.assertEqual(PackingComment.objects.get(item_id=fixture['item']).text, 'Actual ' + lang)
            comment = PackingComment.objects.get(proposal=pending)
            self.assertEqual(comment.text, '<b>Original ' + lang + '</b>')
            attachments = File.objects.filter(
                content_type__app_label='order', content_type__model='packingcomment', object_id=comment.pk,
            ).order_by('pk')
            self.assertEqual(attachments.count(), 2)
            for file in attachments:
                self.assertEqual(file.content_object, comment)
                self.assertTrue(file.path.path.startswith(temporary.name + os.sep))
                with file.path.open('rb') as stream:
                    self.assertEqual(stream.read(), b'QA file')
            self.assertFalse(PackingComment.objects.filter(item_id=pending.confirmed_item_id).exists())


if __name__ == '__main__':
    if (connection.vendor, connection.settings_dict['NAME'], connection.creation._get_test_db_name()) != (
        'postgresql', 'portal_test', 'test_portal_test',
    ):
        raise SystemExit('Live browser tests require dedicated portal-test PostgreSQL.')
    raise SystemExit(bool(DiscoverRunner(verbosity=2, keepdb=True, interactive=False).run_tests(
        ['__main__.PackingBrowserTests']
    )))
