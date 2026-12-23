import re
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from _keenthemes.libs.theme import KTTheme
from extra_data.models import Item, ItemWeight, PurchaseGroup
from order.forms import GIOForm
from order.models import GIO, GIOItem, Order


class GioWeightDatabaseTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='gio_weight_admin', password=None)
        self.viewer = get_user_model().objects.create_user(username='gio_weight_viewer', password=None)
        self.gio = GIO.objects.create(gio_date=date(2026, 11, 25))
        self.url = reverse('order:gio.weight', args=[self.gio.pk])

    def test_model_manual_weight_persists_and_zero_is_valid(self):
        GIO.objects.filter(pk=self.gio.pk).update(manual_weight_kg=Decimal('0'))
        self.gio.refresh_from_db()
        self.assertTrue(self.gio.weight_is_overridden)
        self.assertEqual(self.gio.total_weight_kg, Decimal('0'))
        self.assertIsNone(self.gio.calculated_weight_kg)

    def test_missing_order_and_deleted_rows(self):
        row = GIOItem.objects.create(gio=self.gio, quantity=2)
        self.assertEqual(self.gio.get_weight_summary().missing_row_ids, (row.pk,))
        GIOItem.objects.filter(pk=row.pk).update(is_deleted=True)
        self.assertEqual(self.gio.get_weight_summary().row_count, 0)

    def test_manual_override_endpoint_and_reset(self):
        self.client.force_login(self.admin)
        response = self.client.post(self.url, {'action': 'manual', 'weight': '15000.001'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Decimal(response.json()['effective']), Decimal('15000.001'))
        GIOItem.objects.create(gio=self.gio, quantity=2)
        self.gio.refresh_from_db()
        self.assertEqual(self.gio.total_weight_kg, Decimal('15000.001'))
        response = self.client.post(self.url, {'action': 'automatic'})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()['effective'])
        self.gio.refresh_from_db()
        self.assertIsNone(self.gio.manual_weight_kg)

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
    def test_quick_gio_weight_form_for_scoped_editor(self):
        for attribute in ('htmlAttributes', 'htmlClasses', 'javascriptFiles', 'cssFiles',
                          'vendorFiles', 'modeSwitchEnabled', 'modeDefault', 'direction'):
            self.addCleanup(setattr, KTTheme, attribute, getattr(KTTheme, attribute))

        self.viewer.user_permissions.add(Permission.objects.get(
            content_type__app_label='order', codename='change_gio',
        ))
        GIO.objects.filter(pk=self.gio.pk).update(creator_user=self.viewer)
        outside = GIO.objects.create(gio_date=self.gio.gio_date, creator_user=self.admin)
        purchase_group = PurchaseGroup.objects.create(title='QA GIO weight purchase group')
        item, = Item.objects.bulk_create([
            Item(sku='QA-GIO-W', part_number='QA-GIO-WEIGHT', purchase_group=purchase_group),
        ])
        ItemWeight.objects.create(sku=item, weight=2.5, creator_user=self.viewer)
        order = Order.objects.create(item=item, quantity=100, creator_user=self.viewer)
        GIOItem.objects.create(gio=self.gio, order=order, quantity=3)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.viewer)
        document_url = reverse('order:quick_gio', args=[self.gio.pk])
        page = client.get(document_url, {'lang': 'en'})
        self.assertEqual(page.status_code, 200)
        form = re.search(
            r'<form\b[^>]*action="(?P<action>[^"]+)"[^>]*id="gio-weight-form"[^>]*>(?P<body>.*?)</form>',
            page.content.decode(page.charset), re.DOTALL,
        )
        self.assertIsNotNone(form)
        self.assertEqual(form['action'], self.url)
        self.assertIn('name="action" value="manual"', form['body'])
        self.assertIn('name="action" value="automatic"', form['body'])
        self.assertContains(page, "fetch(form.getAttribute('action'),")
        self.assertNotContains(page, 'fetch(form.action,')
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', form['body'])
        self.assertIsNotNone(token)

        def post(data, url=self.url):
            return client.post(url, {'csrfmiddlewaretoken': token[1], **data},
                               HTTP_X_REQUESTED_WITH='XMLHttpRequest')

        self.assertEqual(client.post(self.url, {'action': 'manual', 'weight': '1'}).status_code, 403)
        denied = post({'action': 'manual', 'weight': '1'}, reverse('order:gio.weight', args=[outside.pk]))
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(denied.json()['error'], 'not_found')
        outside.refresh_from_db()
        self.assertIsNone(outside.manual_weight_kg)

        for weight in ('3.125', '0'):
            with self.subTest(weight=weight):
                saved = post({'action': 'manual', 'weight': weight})
                self.assertEqual(saved.status_code, 200)
                self.assertEqual(Decimal(saved.json()['effective']), Decimal(weight))
                self.assertTrue(saved.json()['overridden'])
                self.assertEqual(Decimal(saved.json()['calculated']), Decimal('7.5'))
                self.assertEqual(saved.json()['missing_count'], 0)
                self.gio.refresh_from_db()
                self.assertEqual(self.gio.manual_weight_kg, Decimal(weight))

        invalid = post({'action': 'manual', 'weight': '1.0000001'})
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.json()['error'], 'invalid_weight')
        page = client.get(document_url, {'lang': 'fa'})
        self.assertContains(page, 'data-overridden="true"')
        self.gio.refresh_from_db()
        self.assertEqual(self.gio.manual_weight_kg, Decimal('0'))

        reset = post({'action': 'automatic'})
        self.assertEqual(reset.status_code, 200)
        self.assertEqual(Decimal(reset.json()['effective']), Decimal('7.5'))
        self.assertFalse(reset.json()['overridden'])
        self.gio.refresh_from_db()
        self.assertIsNone(self.gio.manual_weight_kg)

        GIOItem.objects.create(gio=self.gio, quantity=2)
        incomplete = post({'action': 'automatic'})
        self.assertEqual(incomplete.status_code, 200)
        self.assertIsNone(incomplete.json()['effective'])
        self.assertEqual(incomplete.json()['missing_count'], 1)

        GIO.objects.filter(pk=self.gio.pk).update(sepidar_buy_factor_response_json={'registered': True})
        locked = post({'action': 'manual', 'weight': '1'})
        self.assertEqual(locked.status_code, 409)
        self.assertEqual(locked.json()['error'], 'locked')
        self.assertNotContains(client.get(document_url, {'lang': 'fa'}), 'id="gio-weight-form"')
        self.gio.refresh_from_db()
        self.assertIsNone(self.gio.manual_weight_kg)

    def test_invalid_and_forbidden_and_locked(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(self.url, {'action': 'manual', 'weight': '1'}).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(self.url, {'action': 'manual', 'weight': '-1'}).status_code, 400)
        GIO.objects.filter(pk=self.gio.pk).update(sepidar_buy_factor_response_json={'registered': True})
        self.assertEqual(self.client.post(self.url, {'action': 'manual', 'weight': '1'}).status_code, 409)
        self.gio.refresh_from_db()
        self.assertIsNone(self.gio.manual_weight_kg)
        self.assertEqual(self.gio.sepidar_buy_factor_response_json, {'registered': True})

    def test_negative_database_constraint_and_legacy_form(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            GIO.objects.filter(pk=self.gio.pk).update(manual_weight_kg=Decimal('-1'))
        self.assertNotIn('manual_weight_kg', GIOForm(instance=self.gio).fields)
