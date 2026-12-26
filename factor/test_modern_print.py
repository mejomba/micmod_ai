"""Regression tests for the independent modern invoice and quotation print paths."""
from datetime import date
from itertools import product
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.template.loader import get_template
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import resolve, reverse

from factor.models import Factor, FactorItem
from factor.views import FactorListDatatable, SafeFactorView, factor_bulk_print, invoice_print_queryset, print_view
from tools import const
from workflow.models import WorkFlow
from factor.modern_print import (
    build_document, factor_modern_print, grouped, quotation_modern_print,
)


class ModernPrintContextTests(SimpleTestCase):
    def setUp(self):
        self.currency = SimpleNamespace(title_en="Rial", title="ریال")
        self.buyer = {
            "name": "مشتری نمونه", "phone": "021123456", "address": "تهران",
            "national_number": "-", "postal_code": "-", "is_legal_profile": False,
        }

    def invoice_context(self):
        item = SimpleNamespace(
            goods_code="65817", part_number_show="MCU FMD", price=100000,
            quantity=2, row_price=200000, discount_value=20000, tax=0,
            description="نمونه",
        )
        factor = SimpleNamespace(
            pk=75, q=SimpleNamespace(currency_ref=self.currency, is_official=False),
            currency_ref=self.currency, created_date="1405/08/24-10:30",
            payment=(200000, 10000, 20000, 0, 190000),
            description="ارسال پس از تأیید", is_official=False,
        )
        return {
            "data": factor, "formset": [SimpleNamespace(instance=item)],
            "buyer_info": self.buyer,
            "legal_profile_options": [{"value": "0", "label": "حقوقی", "selected": True}],
            "selected_legal_profile": "0",
        }

    def quotation_context(self):
        item = SimpleNamespace(
            goods_code="44", goods_code_fk=SimpleNamespace(part_number="Resonator"),
            fee_=lambda: 50000, quantity=2, row_price=100000,
            discount_value=0, tax=0, sales_description="ارسال فوری",
            description=None,
        )
        quotation = SimpleNamespace(
            pk=98, currency_ref=self.currency, request_date=date(2026, 11, 15),
            expiration_date=date(2026, 11, 20), payment=(100000, 0, 0, 0, 100000),
            description=None, is_official=False,
        )
        return {"data": quotation, "formset": [SimpleNamespace(instance=item)],
                "buyer_info": self.buyer}

    def test_invoice_uses_legacy_payment_and_converts_rial_to_toman(self):
        with patch("factor.modern_print.qr_image", return_value="data:fake"):
            doc = build_document(self.invoice_context(), True, "https://sample.test/factor", "/legacy")
        self.assertTrue(doc["invoice"])
        self.assertEqual(doc["currency_label"], "تومان")
        self.assertEqual(doc["subtotal"], "20,000")
        self.assertEqual(doc["discount"], "2,000")
        self.assertEqual(doc["additions"], "1,000")
        self.assertEqual(doc["total"], "19,000")
        self.assertEqual(doc["rows"][0]["unit_price"], "10,000")
        self.assertEqual(doc["rows"][0]["before_discount"], "20,000")
        self.assertEqual(doc["rows"][0]["total"], "18,000")
        self.assertEqual(doc["rows"][0]["name"], "MCU FMD")
        self.assertEqual(doc["selected_profile"], "0")
        self.assertEqual(doc["qr_url"], "data:fake")

    def test_quotation_includes_validity_and_its_own_items(self):
        with patch("factor.modern_print.qr_image", return_value=""):
            doc = build_document(self.quotation_context(), False, "https://sample.test/q", "/old")
        self.assertFalse(doc["invoice"])
        self.assertEqual(doc["number"], "P98")
        self.assertEqual(doc["expiry"], date(2026, 11, 20))
        self.assertEqual(doc["rows"][0]["name"], "Resonator")
        self.assertEqual(doc["rows"][0]["total"], "10,000")
        self.assertEqual(doc["rows"][0]["description"], "ارسال فوری")
        self.assertEqual(doc["total"], "10,000")

    def test_non_rial_currency_is_not_divided_by_ten(self):
        ctx = self.quotation_context()
        ctx["data"].currency_ref = SimpleNamespace(title_en="Dollar", title="دلار")
        with patch("factor.modern_print.qr_image", return_value=""):
            doc = build_document(ctx, False, "https://sample.test/q", "/old")
        self.assertEqual(doc["total"], "100,000")
        self.assertEqual(doc["currency_label"], "دلار")

    def test_seller_identity_uses_document_flag_for_both_print_types(self):
        for invoice, ctx in ((True, self.invoice_context()), (False, self.quotation_context())):
            for official in (True, False):
                with self.subTest(invoice=invoice, official=official):
                    ctx['data'].is_official = official
                    if invoice:
                        ctx['data'].q.is_official = not official
                    with patch("factor.modern_print.qr_image", return_value=""):
                        seller = build_document(ctx, invoice, "https://sample.test", "/old")["seller"]
                    if official:
                        self.assertEqual(seller["name"], "رهاورد تجارت آینده")
                        self.assertEqual(seller["economic_number"], "411563971988")
                        self.assertEqual(seller["national_number"], "14006919030")
                        self.assertEqual(seller["postal_code"], "1135716141")
                        self.assertEqual(seller["phone"], "66737320/66730893")
                        self.assertIn("پلاک 596", seller["address"])
                    else:
                        self.assertEqual(seller["name"], "میکرومدرن")
                        self.assertTrue(all(not value for key, value in seller.items() if key != "name"))

    def test_numeric_output_does_not_expose_float_noise(self):
        self.assertEqual(grouped(1234567.500000001), "1,234,567.5")
        self.assertEqual(grouped(None), "0")

    def test_separate_urls_and_original_urls_remain_available(self):
        new_factor = reverse("factor:factor.print.modern", args=[12])
        old_factor = reverse("factor:factor.print", args=[12])
        new_quote = reverse("micmod_base:quotation.print.modern", args=[15])
        old_quote = reverse("micmod_base:print_customer", args=[15])
        self.assertNotEqual(new_factor, old_factor)
        self.assertNotEqual(new_quote, old_quote)
        self.assertEqual(resolve(new_factor).func, factor_modern_print)
        self.assertEqual(resolve(new_quote).func, quotation_modern_print)

    def test_template_is_print_only_and_preserves_legal_profile_form(self):
        template = get_template("factor/modern_print.html").template.source
        for token in (
            "document.rows", "document.total", "document.currency_label",
            "document.qr_url", "document.buyer.name", "document.seller.name",
            "document.expiry", 'name="legal_profile"', "window.print()",
            "document.legacy_url", "factor/css/modern_print.css",
        ):
            self.assertIn(token, template)

    def test_existing_print_template_still_exists(self):
        self.assertIsNotNone(get_template("factor/factor_print.html"))
        self.assertIsNotNone(get_template("micmod-base/quotation/view-print-raw.html"))


class ModernPrintViewTests(ModernPrintContextTests):
    def setUp(self):
        super().setUp()
        self.factory = RequestFactory()
        self.user = SimpleNamespace(is_authenticated=True)

    def test_invoice_print_reuses_existing_context_builder(self):
        url = reverse("factor:factor.print.modern", args=[75])
        req = self.factory.get(url, {"legal_profile": "0"})
        req.user = self.user
        with (
            patch("factor.views.print_view", return_value=self.invoice_context()) as old,
            patch("factor.modern_print.qr_image", return_value=""),
            patch("factor.modern_print.render") as render,
        ):
            factor_modern_print(req, id=75)
            old.assert_called_once_with(req, id=75, context_only=True)
            self.assertEqual(render.call_args.args[1], "factor/modern_print.html")
            doc = render.call_args.args[2]["document"]
            self.assertEqual(doc["buyer"]["name"], "مشتری نمونه")

    def test_quotation_print_reuses_existing_context_builder(self):
        url = reverse("micmod_base:quotation.print.modern", args=[98])
        req = self.factory.get(url)
        req.user = self.user
        with (
            patch("micmod_base.views.print_view", return_value=self.quotation_context()) as old,
            patch("factor.modern_print.qr_image", return_value=""),
            patch("factor.modern_print.render") as render,
        ):
            quotation_modern_print(req, id=98)
            old.assert_called_once_with(req, id=98, context_only=True)
            self.assertFalse(render.call_args.args[2]["document"]["invoice"])

    def test_invalid_legal_profile_error_is_preserved(self):
        req = self.factory.get(reverse("factor:factor.print.modern", args=[75]),
                               {"legal_profile": "55"})
        req.user = self.user
        with patch("factor.views.print_view", return_value=HttpResponseBadRequest("نامعتبر")):
            response = factor_modern_print(req, id=75)
        self.assertEqual(response.status_code, 400)


class DocumentPrintAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from extra_data.models import Customer, Item, PurchaseGroup
        from micmod_base.base import Currency
        from micmod_base.models import Month, Quotation, QuotationItem, SaleType

        cls.owner = cls.actor('print-owner', 'sales_user')
        cls.other = cls.actor('print-other', 'sales_user')
        cls.admin = get_user_model().objects.create_superuser(username='print-admin')
        customer = Customer.objects.create(
            title='Synthetic print customer', sepidar_party_id=90101,
            legal_profiles=[dict(name='Synthetic legal name', national_id='00000000001',
                                 type='سهامی خاص', address='QA', postal_code='0000000001')],
        )
        currency = Currency.objects.create(title='RMB', title_en='RMB')
        sale = SaleType.objects.create(number=1, title='QA', currency=currency,
                                      month=Month.objects.create(title='QA', month=0))
        item = Item.objects.bulk_create([
            Item(part_number='PRINT-1', purchase_group=PurchaseGroup.objects.create(title='QA')),
        ])[0]
        # bulk_create skips Item.save(), which assigns the numeric SKU from the new PK.
        item.sku = str(item.pk)
        updated = Item.objects.filter(pk=item.pk).update(sku=item.sku)
        if updated != 1:
            raise AssertionError("Expected one synthetic print item")
        cls.print_code = item.sku
        attrs = dict(creator_user=cls.owner, customer_party_id=customer, currency_ref=currency, sale_type=sale)
        cls.quote = Quotation.objects.bulk_create([Quotation(request_date=date(2026, 12, 24), **attrs)])[0]
        line = QuotationItem.objects.bulk_create([
            QuotationItem(quotation=cls.quote, goods_code=item.sku, goods_code_fk=item, quantity=2,
                          final_price=50, creator_user=cls.owner),
        ])[0]
        cls.invoice = Factor.objects.create(q=cls.quote, is_safe=True, **attrs)
        FactorItem.objects.bulk_create([
            FactorItem(factor=cls.invoice, qi=line, goods_code=item, quantity=2, price=50, creator_user=cls.owner),
        ])

    @staticmethod
    def actor(name, group):
        user = get_user_model().objects.create_user(username=name)
        user.groups.add(Group.objects.get_or_create(name=group)[0])
        user.user_permissions.add(*Permission.objects.filter(
            content_type__app_label__in=('factor', 'micmod_base'), codename__in=('view_factor', 'view_quotation'),
        ))
        return user

    def routes(self):
        for name in ('factor:factor.print', 'factor:factor.print.modern'):
            yield reverse(name, args=[self.invoice.pk])
        yield reverse('factor:factor.print', args=[self.invoice.pk]) + '?action=wh_exit_permit'
        for name in ('micmod_base:print', 'micmod_base:print_customer',
                     'micmod_base:quotations.print-view', 'micmod_base:quotation.print.modern'):
            yield reverse(name, args=[self.quote.pk])

    def test_inactive_deleted_and_transient_list_filters(self):
        from factor.views import print_view as invoice_print
        from micmod_base.models import Quotation
        from micmod_base.views import print_view as quote_print

        for view, model, document in ((invoice_print, Factor, self.invoice),
                                       (quote_print, Quotation, self.quote)):
            request = RequestFactory().post('/', {'q': 'active'})
            request.user = self.owner
            self.assertEqual(view(request, id=document.pk, context_only=True)['data'].pk, document.pk)
            model.objects.filter(pk=document.pk).update(is_deleted=True)
            with self.assertRaises(Http404):
                view(request, id=document.pk, context_only=True)
            request.user.is_active = False
            with self.assertRaises(PermissionDenied):
                view(request, id=document.pk, context_only=True)
            request.user.is_active = True

    def test_denial_precedes_forms_profiles_and_qr(self):
        for url in self.routes():
            self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.other)
        with (patch('factor.views.inlineformset_factory') as invoice_form,
              patch('micmod_base.views.inlineformset_factory') as quote_form,
              patch('factor.views.customer_print_context') as invoice_profile,
              patch('micmod_base.views.customer_print_context') as quote_profile,
              patch('factor.modern_print.qr_image') as qr):
            for url in self.routes():
                with self.subTest(url=url):
                    response = self.client.get(url + ('&' if '?' in url else '?') + 'legal_profile=999')
                    self.assertEqual(response.status_code, 404)
                    self.assertNotContains(response, 'Synthetic print customer', status_code=404)
            for service in (invoice_form, quote_form, invoice_profile, quote_profile, qr):
                service.assert_not_called()

    def test_legacy_context_and_modern_qr_target_share_scope(self):
        from factor.views import print_view as invoice_print
        from micmod_base.views import print_view as quote_print

        self.client.force_login(self.owner)
        for legacy, modern, doc, view in (
            ('factor:factor.print', 'factor:factor.print.modern', self.invoice, invoice_print),
            ('micmod_base:print_customer', 'micmod_base:quotation.print.modern', self.quote, quote_print),
        ):
            request = RequestFactory().get(reverse(legacy, args=[doc.pk]), {'legal_profile': '0'})
            request.user = self.owner
            context = view(request, id=doc.pk, context_only=True)
            self.assertEqual(context['buyer_info']['name'], 'Synthetic legal name')
            self.assertEqual(context['data'].pk, doc.pk)
            request.user = self.other
            with self.assertRaises(Http404):
                view(request, id=doc.pk, context_only=True)
            url = reverse(modern, args=[doc.pk])
            with patch('factor.modern_print.qr_image', return_value='') as qr:
                page = self.client.get(url, {'legal_profile': '0'})
                self.assertEqual(page.status_code, 200)
                self.assertEqual(page.context['document']['rows'][0]['code'], self.print_code)
                self.assertEqual(page.context['document']['total'], '100')
                self.assertEqual(page.context['document']['currency_label'], 'RMB')
                target = qr.call_args.args[0]
                self.assertEqual(target, 'http://testserver' + url + '?legal_profile=0')
                self.client.force_login(self.other)
                self.assertEqual(self.client.get(target).status_code, 404)
                self.client.force_login(self.owner)
                self.assertEqual(self.client.get(url, {'legal_profile': '9'}).status_code, 400)
                self.assertEqual(self.client.get(reverse(legacy, args=[doc.pk]), {'legal_profile': '9'}).status_code, 400)

    def test_warehouse_assignment_only_changes_operational_scope(self):
        warehouse = self.actor('print-wh', 'wh_user')
        request = RequestFactory().get('/factor/factor/print/1/', {'action': 'wh_exit_permit', 'legal_profile': '9'})
        request.user = warehouse
        self.assertFalse(Factor.get_qs(request, lst=False, q='all').filter(pk=self.invoice.pk).exists())
        self.assertEqual(print_view(request, id=self.invoice.pk, context_only=True)['data'].pk, self.invoice.pk)
        self.invoice.wh_user.add(warehouse)
        self.assertTrue(Factor.get_qs(request, lst=False, q='all').filter(pk=self.invoice.pk).exists())
        context = print_view(request, id=self.invoice.pk, context_only=True)
        self.assertNotIn('buyer_info', context)
        self.client.force_login(warehouse)
        self.assertEqual(self.client.get(reverse('factor:factor.print', args=[self.invoice.pk]),
                                         {'action': 'wh_exit_permit'}).status_code, 200)
        for actor in (self.actor('print-trade', 'trade_user'), self.actor('print-office', 'office'), self.admin):
            request.user = actor
            self.assertEqual(print_view(request, id=self.invoice.pk, context_only=True)['data'].pk, self.invoice.pk)

    print_groups = ('accounting_user', 'accounting_admin', 'wh_user', 'wh_admin')

    def make_invoice(self, stage, *, approval=False, confirmed=False):
        invoice = Factor.objects.create(
            q=self.quote, creator_user=self.owner, editor_user=self.owner, is_safe=True,
            sale_type=self.quote.sale_type, currency_ref=self.quote.currency_ref,
            need_financial_approval=approval, accounting_confirm=confirmed,
        )
        flow = WorkFlow.objects.create(
            content_type=ContentType.objects.get_for_model(Factor), object_id=invoice.pk,
            current_state_name=stage, state=stage, wf_status=3, to_user=self.owner,
        )
        Factor.objects.filter(pk=invoice.pk).update(last_work_flow=flow)
        return invoice

    def test_every_stage_and_approval_combination_without_assignment(self):
        # The operational configuration contains seven stages. The workflow adds its final step.
        from django.conf import settings
        from core.views import Base

        config = Base.get_view_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'Factor')
        stages = [step['state'] for step in config['workflow']['list']] + ['مرحله نهایی']
        self.assertEqual(len(stages), 8)
        cases = {
            (stage, approval, confirmed): self.make_invoice(stage, approval=approval, confirmed=confirmed).pk
            for stage, approval, confirmed in product(stages, (False, True), (False, True))
        }
        ids = set(cases.values())
        self.assertEqual(len(ids), 32)
        self.assertFalse(Factor.objects.filter(pk__in=ids, wh_user__isnull=False).exists())
        self.assertFalse(Factor.objects.filter(pk__in=ids, checker__isnull=False).exists())
        for group in self.print_groups:
            with self.subTest(group=group):
                request = RequestFactory().post('/', {'q': 'without_accounting_confirm'})
                request.user = self.actor('stages-' + group, group)
                request.user.user_permissions.clear()
                for bulk in (False, True):
                    scope = invoice_print_queryset(request, bulk=bulk)
                    self.assertSetEqual(set(scope.filter(pk__in=ids).values_list('pk', flat=True)), ids)
                for stage in stages:
                    pk = cases[stage, False, True]
                    self.assertEqual(print_view(request, id=pk, context_only=True)['data'].pk, pk)
                operational = Factor.get_qs(request, lst=False, q='all')
                expected = {
                    pk for (stage, approval, confirmed), pk in cases.items()
                    if (stage in const.WH_FACTOR_STATES if group.startswith('wh_')
                        else approval and stage in const.ACCOUNTING_FACTOR_STATES)
                }
                self.assertSetEqual(set(operational.filter(pk__in=ids).values_list('pk', flat=True)), expected)
                table = FactorListDatatable()
                table.request = request
                listed = table.get_initial_queryset(request)
                self.assertFalse(listed.filter(pk=cases[stages[0], False, True]).exists())

    def test_approved_groups_print_mixed_stages_and_qr_without_edit_access(self):
        draft = self.make_invoice('پیش‌نویس')
        completed = self.make_invoice('مرحله نهایی', confirmed=True)
        line = self.invoice.factoritem_set.get()
        FactorItem.objects.bulk_create([
            FactorItem(factor=doc, qi=line.qi, goods_code=line.goods_code, creator_user=self.owner,
                       quantity=2, price=50) for doc in (draft, completed)
        ])
        ids = [completed.pk, draft.pk]
        bulk = reverse('factor:factor.bulk_print')
        profile_key = 'legal_profile_' + str(self.quote.customer_party_id.pk)
        for group in self.print_groups:
            with self.subTest(group=group):
                actor = self.actor('print-' + group, group)
                permissions = actor.get_all_permissions()
                self.client.force_login(actor)
                for doc in (draft, completed):
                    legacy = reverse('factor:factor.print', args=[doc.pk])
                    modern = reverse('factor:factor.print.modern', args=[doc.pk])
                    request = RequestFactory().get(legacy, {'action': 'factor_print', 'legal_profile': '0'})
                    request.user = actor
                    context = print_view(request, id=doc.pk, context_only=True)
                    self.assertEqual(context['buyer_info']['name'], 'Synthetic legal name')
                    self.assertEqual(context['data'].payment[4], 100)
                    self.assertContains(self.client.get(legacy, {'action': 'factor_print', 'legal_profile': '0'}),
                                        'Synthetic legal name')
                    permit = self.client.get(legacy, {'action': 'wh_exit_permit'})
                    self.assertTemplateUsed(permit, 'factor/wh_exit_permit.html')
                    self.assertNotContains(permit, 'factor-legal-profile-select')
                    with patch('factor.modern_print.qr_image', return_value='') as qr:
                        page = self.client.get(modern, {'legal_profile': '0'})
                        self.assertEqual(page.status_code, 200)
                        document = page.context['document']
                        self.assertEqual(document['buyer'], context['buyer_info'])
                        self.assertEqual((document['total'], document['currency_label']), ('100', 'RMB'))
                        self.assertEqual(document['rows'][0]['quantity'], '2')
                        self.assertEqual(document['rows'][0]['unit_price'], '50')
                        target = qr.call_args.args[0]
                        self.assertEqual(target, 'http://testserver' + modern + '?legal_profile=0')
                        self.assertEqual(self.client.get(target).status_code, 200)
                    for url in (legacy, modern):
                        self.assertEqual(self.client.get(url, {'legal_profile': '9'}).status_code, 400)
                with patch('factor.views.FactorListDatatable.get_initial_queryset') as listed:
                    response = self.client.post(bulk, {'ids': ids, 'q': 'active', profile_key: '0'})
                    listed.assert_not_called()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context['ids'], ids)
                for document in response.context['documents']:
                    self.assertEqual(document['buyer_info']['name'], 'Synthetic legal name')
                    self.assertEqual(document['data'].payment[4], 100)
                self.assertEqual(self.client.post(bulk, {'ids': ids, profile_key: '9'}).status_code, 400)
                self.assertEqual(self.client.post(bulk + '?legal_profile=9', {'ids': ids}).status_code, 400)
                self.assertEqual(actor.get_all_permissions(), permissions)
                self.assertFalse(actor.has_perm('factor.change_factor'))
                self.assertFalse(actor.has_perm('factor.delete_factor'))
                editor = SafeFactorView()
                editor.request = request
                editor.state_index = 0
                with self.assertRaises(PermissionDenied):
                    editor._get_factor_allowed_fields()
                self.assertEqual(self.client.get(reverse('micmod_base:quotation.print.modern',
                                                         args=[self.quote.pk])).status_code, 404)

    def test_inactive_anonymous_and_deleted_invoices_for_all_print_groups(self):
        deleted = self.make_invoice('تایید تحویل')
        Factor.objects.filter(pk=deleted.pk).update(is_deleted=True)
        legacy = reverse('factor:factor.print', args=[deleted.pk])
        modern = reverse('factor:factor.print.modern', args=[deleted.pk])
        bulk = reverse('factor:factor.bulk_print')
        ids = [self.invoice.pk, deleted.pk]
        for group in self.print_groups:
            with self.subTest(group=group):
                actor = self.actor('denied-' + group, group)
                self.client.force_login(actor)
                with patch('factor.views.print_view') as builder:
                    self.assertEqual(self.client.post(bulk, {'ids': ids}).status_code, 403)
                    builder.assert_not_called()
                for url in (legacy, modern, legacy + '?action=wh_exit_permit'):
                    self.assertEqual(self.client.get(url).status_code, 404)
                self.client.logout()
                self.assertEqual(self.client.post(bulk, {'ids': ids}).status_code, 302)
                for name in ('factor:factor.print', 'factor:factor.print.modern'):
                    url = reverse(name, args=[self.invoice.pk])
                    self.assertEqual(self.client.get(url).status_code, 302)
                self.assertEqual(self.client.get(reverse('factor:factor.print', args=[self.invoice.pk]),
                                                 {'action': 'wh_exit_permit'}).status_code, 302)
                request = RequestFactory().get(legacy)
                request.user = actor
                actor.is_active = False
                with self.assertRaises(PermissionDenied):
                    print_view(request, id=self.invoice.pk, context_only=True)
                with self.assertRaises(PermissionDenied):
                    factor_modern_print(request, id=self.invoice.pk)
                request = RequestFactory().post(bulk, {'ids': [self.invoice.pk]})
                request.user = actor
                with self.assertRaises(PermissionDenied):
                    factor_bulk_print(request)

    def test_group_membership_takes_precedence_over_base_group_only_for_print(self):
        actor = self.other
        actor.groups.add(Group.objects.get_or_create(name='accounting_admin')[0])
        self.assertEqual(actor.base_group, 'sales')
        self.client.force_login(actor)
        url = reverse('factor:factor.print', args=[self.invoice.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        request = RequestFactory().get(url)
        request.user = actor
        self.assertFalse(Factor.get_qs(request, lst=False, q='all').filter(pk=self.invoice.pk).exists())
        self.assertEqual(self.client.get(reverse('micmod_base:print_customer', args=[self.quote.pk])).status_code, 404)
        actor.groups.remove(Group.objects.get(name='accounting_admin'))
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_nonapproved_roles_retain_list_intersection(self):
        bulk = reverse('factor:factor.bulk_print')
        url = reverse('factor:factor.print', args=[self.invoice.pk])
        for actor in (self.owner, self.admin, self.actor('bulk-trade', 'trade_user'),
                      self.actor('bulk-office', 'office'), self.actor('bulk-bazar', 'bazar_user')):
            with self.subTest(role=actor.username):
                self.client.force_login(actor)
                self.assertEqual(self.client.get(url).status_code, 200)
                # The fixture has no bazar lines, so its list excludes the invoice.
                self.assertEqual(self.client.post(bulk, {'ids': [self.invoice.pk],
                                                         'q': 'include_bazar'}).status_code, 403)
        self.client.force_login(self.actor('print-restricted', 'store_user'))
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(bulk, {'ids': [self.invoice.pk], 'q': 'all'}).status_code, 403)

    def test_invalid_invoice_ids_and_batches_fail_before_context(self):
        actor = self.actor('print-validation', 'wh_admin')
        self.client.force_login(actor)
        request = RequestFactory().get('/')
        request.user = actor
        for invalid in (None, True, 'invalid', 0, -1, 2**63):
            with self.subTest(invalid=invalid), self.assertRaises(Http404):
                print_view(request, id=invalid, context_only=True)
        bulk = reverse('factor:factor.bulk_print')
        for ids in ([], ['1', '01'], ['-1'], ['0'], ['abc'], ['۱۲'], [str(2**63)], ['9' * 5000],
                    [self.invoice.pk] * 31):
            with self.subTest(count=len(ids)), patch('factor.views.print_view') as builder:
                self.assertEqual(self.client.post(bulk, {'ids': ids}).status_code, 400)
                builder.assert_not_called()
        missing = 2**63 - 1
        self.assertEqual(self.client.post(bulk, {'ids': [self.invoice.pk, missing]}).status_code, 403)
        for name in ('factor:factor.print', 'factor:factor.print.modern'):
            self.assertEqual(self.client.get(reverse(name, args=[missing])).status_code, 404)

    def test_bulk_intersection_and_direct_quotation(self):
        from micmod_base.models import Quotation

        self.client.force_login(self.owner)
        for route, doc in (('factor:factor.bulk_print', self.invoice),
                           ('micmod_base:quotation.bulk_print', self.quote)):
            url = reverse(route)
            with (patch('factor.views.render', return_value=HttpResponse()),
                  patch('micmod_base.views.render', return_value=HttpResponse())):
                # Real list and model scopes, with the final template isolated.
                response = self.client.post(url, {'ids': [doc.pk], 'q': 'all'})
                self.assertEqual(response.status_code, 200)
            self.client.force_login(self.other)
            self.assertEqual(self.client.post(url, {'ids': [doc.pk], 'q': 'all'}).status_code, 403)
            self.client.force_login(self.owner)
        Quotation.objects.filter(pk=self.quote.pk).update(is_direct=True)
        self.assertEqual(self.client.post(reverse('micmod_base:quotation.bulk_print'),
                                         {'ids': [self.quote.pk], 'q': 'all'}).status_code, 403)
        with patch('micmod_base.views.render') as render:
            render.return_value = HttpResponse()
            for name in ('micmod_base:print', 'micmod_base:quotations.print-view', 'micmod_base:print_customer'):
                self.assertEqual(self.client.get(reverse(name, args=[self.quote.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('micmod_base:quotations.print-view', args=['invalid'])).status_code, 404)

    def test_bulk_rejects_mixed_scope_before_context_is_built(self):
        from micmod_base.models import Quotation

        self.client.force_login(self.owner)
        foreign = Quotation.objects.bulk_create([
            Quotation(creator_user=self.other, request_date=date(2026, 12, 24),
                      currency_ref=self.quote.currency_ref, sale_type=self.quote.sale_type),
        ])[0]
        other_invoice = Factor.objects.create(creator_user=self.other, q=foreign, currency_ref=foreign.currency_ref,
                                              sale_type=foreign.sale_type)
        for route, local, outside, module in (
            ('factor:factor.bulk_print', self.invoice, other_invoice, 'factor'),
            ('micmod_base:quotation.bulk_print', self.quote, foreign, 'micmod_base'),
        ):
            with patch(module + '.views.print_view') as build:
                result = self.client.post(reverse(route), {'ids': [local.pk, outside.pk], 'q': 'all'})
                self.assertEqual(result.status_code, 403)
                build.assert_not_called()
