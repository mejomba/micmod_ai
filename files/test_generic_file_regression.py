"""Shared file regressions with ordinary payment files and a colliding Packing comment."""
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework.test import APIRequestFactory

from api.serializers import GeneralSerializer
from api.views import AjaxCall
from core.allocation_access import guard_generic_allocation_form
from micmod_base.models import CustomerRequest
from order.models import Packing, PackingComment
from payment.models import GenericPaymentItem, PaymentDocument, PaymentOrder

from .models import File


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class GenericFileRegressionTests(TestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        self.root = Path(media.name)
        settings_override = self.settings(MEDIA_ROOT=media.name, MEDIA_URL='/media/')
        settings_override.enable()
        self.addCleanup(settings_override.disable)

        self.user = get_user_model().objects.create_user(username='payment-file-editor')
        self.order = PaymentOrder.objects.create(
            request_date=date(2026, 12, 24), behalf='QA', to_account='QA', applicant='QA',
        )
        self.document = PaymentDocument.objects.create(payment_order=self.order, doc_type='A')
        self.ordinary = self.store_file(self.document, 'receipt.txt', b'payment receipt')
        self.sibling = self.store_file(self.document, 'note.txt', b'payment note')
        packing = Packing.objects.create(shipment_type='air', creator_user=self.user)
        comment = PackingComment.objects.create(
            pk=self.document.pk, packing=packing, author=self.user, author_name='QA', text='QA comment',
        )
        self.protected = self.store_file(comment, 'comment.txt', b'packing comment')
        self.assertEqual(self.ordinary.object_id, self.protected.object_id)
        self.assertNotEqual(self.ordinary.content_type_id, self.protected.content_type_id)

    def store_file(self, target, name, data):
        return File.objects.create(content_object=target, group=1, path=SimpleUploadedFile(name, data))

    def assert_file(self, attachment, data):
        saved = File.objects.get(pk=attachment.pk)
        self.assertEqual(saved.content_type_id, attachment.content_type_id)
        self.assertEqual(saved.object_id, attachment.object_id)
        self.assertEqual(saved.group, attachment.group)
        self.assertEqual(saved.upload_type_id, attachment.upload_type_id)
        self.assertEqual(saved.path.name, attachment.path.name)
        path = Path(saved.path.path)
        self.assertIn(self.root, path.parents)
        self.assertEqual(path.read_bytes(), data)

    def assert_original_files(self):
        self.assert_file(self.ordinary, b'payment receipt')
        self.assert_file(self.sibling, b'payment note')
        self.assert_file(self.protected, b'packing comment')

    def login_payment_editor(self):
        self.user.user_permissions.add(*Permission.objects.filter(
            content_type=ContentType.objects.get_for_model(PaymentDocument),
            codename__in=['add_paymentdocument', 'change_paymentdocument'],
        ))
        self.client.force_login(self.user)

    def document_data(self):
        return {
            'payment_order': self.order.pk, 'doc_type': 'A', 'total_amount': '25',
            'description': 'QA document', 'file_1': SimpleUploadedFile('proof.txt', b'new proof'),
        }

    def test_payment_document_create_uploads_ordinary_file(self):
        self.login_payment_editor()
        response = self.client.post(reverse('payment:local.payment.doc.create'), self.document_data())
        self.assertRedirects(response, reverse('payment:local.payment.update', args=[self.order.pk]),
                             fetch_redirect_response=False)
        document = PaymentDocument.objects.exclude(pk=self.document.pk).get(payment_order=self.order)
        attachment = document.files.get()
        self.assertEqual(attachment.content_object, document)
        self.assertEqual(attachment.group, 1)
        self.assert_file(attachment, b'new proof')
        self.assert_original_files()

    def test_payment_document_update_appends_file_and_preserves_existing_attachments(self):
        self.login_payment_editor()
        url = reverse('payment:local.payment.doc.update', args=[self.document.pk])
        response = self.client.post(url, self.document_data())
        self.assertRedirects(response, reverse('payment:local.payment.update', args=[self.order.pk]),
                             fetch_redirect_response=False)
        self.document.refresh_from_db()
        self.assertEqual(self.document.description, 'QA document')
        self.assertEqual(self.document.files.count(), 3)
        attachment = self.document.files.exclude(pk__in=[self.ordinary.pk, self.sibling.pk]).get()
        self.assertEqual(attachment.group, 1)
        self.assert_file(attachment, b'new proof')
        self.assert_original_files()

    def test_payment_document_forms_require_login_and_document_permission(self):
        urls = [
            reverse('payment:local.payment.doc.create'),
            reverse('payment:local.payment.doc.update', args=[self.document.pk]),
        ]
        for url in urls:
            with self.subTest(url=url, actor='anonymous'):
                self.assertRedirects(self.client.post(url, self.document_data()),
                                     f'{reverse(settings.LOGIN_URL)}?next={url}', fetch_redirect_response=False)
        self.client.force_login(self.user)
        for url in urls:
            with self.subTest(url=url, actor='unprivileged'):
                self.assertEqual(self.client.post(url, self.document_data()).status_code, 403)
        self.assertEqual(PaymentDocument.objects.count(), 1)
        self.assertEqual(File.objects.count(), 3)
        self.document.refresh_from_db()
        self.assertIsNone(self.document.description)
        self.assert_original_files()

    def test_form_guard_allows_ordinary_edit_but_refuses_retargeting_to_comment(self):
        edited = File.objects.get(pk=self.ordinary.pk)
        edited.group = 2
        form = SimpleNamespace(instance=edited)
        guard_generic_allocation_form(form)
        edited.content_object = self.protected.content_object
        with self.assertRaises(PermissionDenied):
            guard_generic_allocation_form(form)
        self.assert_original_files()

    def test_single_file_deletion_accepts_post_and_delete_for_logged_in_user(self):
        self.client.force_login(self.user)
        url = reverse('files:delete_single_file', args=[self.ordinary.pk])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'detail': 'ok'})
        self.assertFalse(File.objects.filter(pk=self.ordinary.pk).exists())
        self.assert_file(self.sibling, b'payment note')
        self.assert_file(self.protected, b'packing comment')

        url = reverse('files:delete_single_file', args=[self.sibling.pk])
        self.assertRedirects(self.client.delete(url), '/', fetch_redirect_response=False)
        self.assertFalse(File.objects.filter(pk=self.sibling.pk).exists())
        self.assert_file(self.protected, b'packing comment')

    def test_single_file_deletion_requires_login_and_csrf_for_both_methods(self):
        url = reverse('files:delete_single_file', args=[self.ordinary.pk])
        checked = Client(enforce_csrf_checks=True)
        checked.force_login(self.user)
        for method in ('post', 'delete'):
            with self.subTest(method=method):
                self.assertRedirects(getattr(self.client, method)(url),
                                     f'{reverse(settings.LOGIN_URL)}?next={url}', fetch_redirect_response=False)
                self.assertEqual(getattr(checked, method)(url).status_code, 403)
        self.assert_original_files()

    def test_shared_ajax_view_filters_files_by_content_type_even_with_matching_object_ids(self):
        # The URL uses AjaxInquiryResult. Exercise its shared base with the default field set.
        factory = APIRequestFactory()
        view = AjaxCall.as_view()
        with patch.object(GeneralSerializer.Meta, 'model', File), \
                patch.object(GeneralSerializer.Meta, 'fields', '__all__', create=True):
            request = factory.get('/', {'object_id': self.document.pk})
            response = view(request, app='files', model='file')
            self.assertEqual(response.status_code, 200)
            self.assertCountEqual(
                [(row['id'], row['path']) for row in response.data],
                [(file.pk, file.path.url) for file in (self.ordinary, self.sibling)],
            )
            request = factory.get('/', {'pk': self.protected.pk})
            response = view(request, app='files', model='file')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, [])
        self.assert_original_files()

    def test_customer_request_api_exposes_only_its_payment_attachment(self):
        customer_request = CustomerRequest.objects.create(customer_phone='00000000000', cart_id=1)
        payment = GenericPaymentItem.objects.create(content_object=customer_request, total_amount=25)
        receipt = self.store_file(payment, 'payment.txt', b'customer payment')

        # The payment audit hook expects a new instance to have no PK before insertion.
        # Match the generated ID on the comment side, independently of database sequences.
        colliding = self.protected
        if payment.pk != self.protected.object_id:
            comment = PackingComment.objects.create(
                pk=payment.pk, packing=self.protected.content_object.packing,
                author=self.user, author_name='QA', text='QA comment',
            )
            colliding = self.store_file(comment, 'collision.txt', b'packing comment')
        self.assertEqual(receipt.object_id, colliding.object_id)
        self.assertEqual(receipt.content_type, ContentType.objects.get_for_model(GenericPaymentItem))
        self.assertEqual(colliding.content_type, ContentType.objects.get_for_model(PackingComment))

        response = self.client.get(reverse('micmod_base:customer-request-detail', args=[customer_request.pk]))
        self.assertEqual(response.status_code, 200)
        payments = response.json()['customer_payments']
        self.assertEqual(len(payments), 1)
        self.assertEqual(payments[0]['id'], payment.pk)
        self.assertEqual(payments[0]['attachment'], [{'id': receipt.pk, 'path': receipt.path.url}])
        self.assert_file(receipt, b'customer payment')
        self.assert_file(colliding, b'packing comment')
        self.assert_original_files()

    def test_select2_resolves_ordinary_file_pk_and_hides_protected_pk(self):
        url = reverse('core:select2.base.search', args=['files', 'file', 'object_id'])
        response = self.client.get(url, {'q': self.ordinary.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'total_count': 1, 'items': [{'id': self.ordinary.pk, 'text': self.document.pk}],
        })
        response = self.client.get(url, {'q': self.protected.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'total_count': 0, 'items': []})
        self.assert_original_files()

    def test_generic_excel_exports_ordinary_file_rows_only(self):
        response = self.client.get(reverse('core:export_excel'), {
            'app_label': 'files', 'model_name': 'file', 'header': 'id content_type_id object_id path',
        })
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        self.addCleanup(workbook.close)
        rows = list(workbook.active.values)
        self.assertEqual(rows[0], ('id', 'content_type_id', 'object_id', 'path'))
        self.assertCountEqual(rows[1:], [
            (file.pk, file.content_type_id, file.object_id, file.path.name)
            for file in (self.ordinary, self.sibling)
        ])
        self.assert_original_files()
