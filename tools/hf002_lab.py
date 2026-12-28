"""Owner-only HOTFIX-002-A laboratory. Never imported by the application."""
import os
from getpass import getpass
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.db import connection, connections, transaction
from requests import Timeout

from extra_data.models import Item
from factor.models import Factor
from order.market_purchase import Attempt, State
from order.models import OrderBazar
from sepidar.api_call import SepidarApiCall


def guard():
    db = connection.settings_dict
    stock = connections['sepidar'].settings_dict
    if (os.getenv('HF002_LAB') != 'hf001fix' or os.getenv('DJANGO_SETTINGS_MODULE') != 'portal_settings'
            or (connection.vendor, db['HOST'], db['NAME']) != ('postgresql', 'db', 'portal_test')
            or connection.creation._get_test_db_name() != 'test_portal_test'
            or os.getenv('SEPIDAR_CUSTOM_API_HOST') != '127.0.0.1'
            or os.getenv('SEPIDAR_CUSTOM_API_PORT') != '9'
            or os.getenv('WORKFLOW_SCHEDULING_AUTO_ENABLED') != '0'
            or db['ATOMIC_REQUESTS'] or not db['TEST'].get('MIGRATE', True)
            or (stock['HOST'], stock['NAME'], stock['ENGINE']) != ('db', 'hf001_stock', db['ENGINE'])):
        raise RuntimeError('Unexpected laboratory settings')
    print('HF002 guarded portal_settings db/portal_test test_portal_test db/hf001_stock')


def prepare():
    guard()
    user = get_user_model()
    if user.objects.filter(username__in=['hf002buyer', 'hf002review']).exists():
        raise RuntimeError('Preserve the previous lab. Inspect its existing fixtures.')
    passwords = [getpass(f'New isolated password for {name}: ') for name in ('hf002buyer', 'hf002review')]
    if min(map(len, passwords)) < 16 or passwords[0] == passwords[1]:
        raise RuntimeError('Use distinct private lab passwords of at least 16 characters')
    with transaction.atomic():
        sales = user.objects.get(username='hf001sales')
        Factor.objects.get(pk=51, q_id=8301, creator_user=sales)
        Factor.objects.get(pk=52, q_id=8302, creator_user=sales)
        buyer = user.objects.create_user(username='hf002buyer', password=passwords[0], sepidar_code=77002)
        buyer.groups.add(Group.objects.get_or_create(name='bazar_user')[0])
        user.objects.create_superuser(username='hf002review', password=passwords[1])
        for part, ref in zip('ABC', (778201, 778202, 778203)):
            item = Item.objects.get(part_number='HF02-' + part, sepidar_id_0=ref)
            title = 'HF002-A-' + part
            if OrderBazar.objects.full_queryset(order_title=title).exists():
                raise RuntimeError('Existing sample order')
            order = OrderBazar.objects.create(item=item, quantity=1000, order_title=title, creator_user=sales)
            print(title, order.pk, order.order_number, item.sku)


def simulate(payload):
    rows = payload['inventorypurchaseinvoice_item']
    if str(payload['vendordlref']) != '81' or len(rows) != 1 or rows[0]['quantity'] != 1000:
        raise RuntimeError('Unexpected lab invoice')
    ref = int(rows[0]['itemref'])
    print('HF002 synthetic call', ref, flush=True)
    if ref == 778202:
        raise Timeout('Synthetic uncertainty')
    if ref != 778201:
        return SimpleNamespace(status_code=403)
    return SimpleNamespace(status_code=201, json=lambda: dict(
        inventorypurchaseinvoiceid=990201, number=99201, vendordlref=81,
        inventorypurchaseinvoice_item=[dict(itemref=ref, quantity=1000, inventorypurchaseinvoiceitemid=9902011)]))


def serve():
    guard()
    with patch('requests.sessions.Session.request', side_effect=RuntimeError('Outbound HTTP disabled')), \
            patch.object(SepidarApiCall, 'get_bazar_supplier', return_value={81: 'HF002 Synthetic'}), \
            patch.object(SepidarApiCall, 'send_market_purchase', side_effect=simulate):
        print('HF002 SIMULATION ONLY', flush=True)
        call_command('runserver', '0.0.0.0:8000', use_reloader=False)


def verify(reviewed=False):
    guard()
    for part, state in [('A', State.SUCCESS), ('B', State.ABSENT if reviewed else State.UNKNOWN),
                        ('C', State.REJECTED)]:
        order = OrderBazar.objects.get(order_title='HF002-A-' + part)
        line = order.purchase_attempt_lines.get()
        attempt = line.attempt
        assert attempt.actor.username == 'hf002buyer' and attempt.state == state
        assert order.quantity == line.quantity == 1000 and not order.receipt_in_wh
        if part == 'A':
            assert order.buy_factor_quantity_in_sepidar == 1000
            assert order.buy_factors == [{'(990201, 99201)': [9902011, 1000]}]
            assert line.invoice_line_id == 9902011 and order.editor_user == attempt.actor
        else:
            assert not order.buy_factors and not order.buy_factor_quantity_in_sepidar
            assert not line.invoice_line_id
        if state == State.ABSENT:
            assert attempt.reviewer.username == 'hf002review' and attempt.reviewed_at
        print('PASS', part, order.pk, attempt.pk, state)
    assert Attempt.objects.filter(actor__username='hf002buyer').count() == 3
