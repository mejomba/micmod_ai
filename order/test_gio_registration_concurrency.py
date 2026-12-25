"""Phase 1A: concurrent allocations serialize on the same Order in PostgreSQL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import connection, connections, transaction, close_old_connections
from django.test import TransactionTestCase, override_settings

from workflow.models import WorkFlow
from .gio_planning import validate_new_allocation
from .models import GIO, GIOItem, Order


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class ConcurrentGIORegistrationTests(TransactionTestCase):
    def test_two_documents_cannot_overallocate_the_same_order(self):
        self.assertEqual(connection.vendor, 'postgresql')
        admin = get_user_model().objects.create_superuser(username='gio_race', password=None)
        order = Order.objects.create(quantity=100, creator_user=admin)
        event = WorkFlow.objects.create(
            content_type=ContentType.objects.get_for_model(Order),
            object_id=order.pk, state='تایید بازرگانی',
            current_state_name='تایید بازرگانی', wf_status=3, to_user=admin)
        Order.objects.filter(pk=order.pk).update(last_work_flow=event)
        document_ids = [GIO.objects.create(gio_date=date.today()).pk for _ in range(2)]
        barrier = Barrier(2)

        def register(gio_id):
            close_old_connections()
            try:
                user = get_user_model().objects.get(pk=admin.pk)
                barrier.wait(timeout=10)
                with transaction.atomic():
                    gio = GIO.objects.select_for_update().get(pk=gio_id)
                    locked = Order.objects.select_for_update().get(pk=order.pk)
                    try:
                        quantity = validate_new_allocation(locked, user, 60, gio)
                    except ValueError:
                        return False
                    GIOItem.objects.create(order=locked, gio=gio, quantity=quantity)
                    return True
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(register, document_ids))
        self.assertCountEqual(results, [True, False])
        self.assertEqual(list(GIOItem.objects.filter(order=order).values_list('quantity', flat=True)), [60])
