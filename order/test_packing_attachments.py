"""Synthetic Packing comment uploads. All media is temporary and isolated."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import resolve, reverse
from openpyxl import Workbook
from PIL import Image

from _keenthemes.libs.theme import KTTheme
from core.allocation_access import guard_generic_allocation_form
from files.models import File
from files.views import DeleteSingleFile
from workflow.models import WorkFlow

from .models import OrderAllocationEvent, Packing, PackingComment, PackingItem, PackingProposal
from .packing_attachments import MAX_FILE_BYTES, MAX_NAME_LENGTH, MAX_OBJECT_ID
from .packing_comments import _history
from .test_packing_proposals import ProposalFixtures


def upload(name='qa.txt', data=b'packing QA'):
    return SimpleUploadedFile(name, data, content_type='application/octet-stream')


def office_document(extra=None):
    buffer = BytesIO()
    with ZipFile(buffer, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', '<Types/>')
        archive.writestr('_rels/.rels', '<Relationships/>')
        archive.writestr('word/document.xml',
                         '<document xmlns="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>')
        for name, content in (extra or {}).items():
            archive.writestr(name, content)
    return buffer.getvalue()


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PackingAttachmentTests(ProposalFixtures, TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        media = self.settings(MEDIA_ROOT=temporary.name, MEDIA_URL='/media/')
        media.enable()
        self.addCleanup(media.disable)
        self.actor = self.actor_with_groups('packing-files-editor', 'packing_user_p', admin=True)
        self.client.force_login(self.actor)
        self.packing = self.draft()
        self.item = PackingItem.objects.create(packing=self.packing, order=self.order(), quantity=10)
        self.proposal = self.pending(self.packing, self.order(), '12')
        self.content_type = ContentType.objects.get_for_model(PackingComment)
        for attribute in ('htmlAttributes', 'htmlClasses', 'javascriptFiles', 'cssFiles',
                          'vendorFiles', 'modeSwitchEnabled', 'modeDefault', 'direction'):
            self.addCleanup(setattr, KTTheme, attribute, getattr(KTTheme, attribute))

    def url(self, kind='packing', target=None, packing=None):
        return reverse('order:packing_comments', args=[
            (packing or self.packing).pk, kind, (target or self.packing).pk,
        ])

    def post(self, url, files, text='QA files', **extra):
        return self.client.post(url, {'text': text, 'attachments': files, **extra})

    def media_files(self):
        return {path for path in self.root.rglob('*') if path.is_file()}

    def test_multiple_files_on_each_target_are_independent_and_batched(self):
        before = (list(Packing.objects.values()), list(PackingItem.objects.values()),
                  list(PackingProposal.objects.values()), list(WorkFlow.objects.values()),
                  list(OrderAllocationEvent.objects.values()))
        for kind, target in [('packing', self.packing), ('item', self.item), ('proposal', self.proposal)]:
            url = self.url(kind, target)
            self.assertEqual(self.client.post(url, {'text': 'Earlier'}, content_type='application/json').status_code, 201)
            name = 'گزارش\u200cها QA_01.txt'
            response = self.post(url, [upload(name), upload(name, b'second')], text=kind)
            self.assertEqual(response.status_code, 201, response.content)
            self.assertEqual(response.json()['count'], 2)
            history = self.client.get(url).json()['comments']
            self.assertEqual([entry['text'] for entry in history], [kind, 'Earlier'])
            self.assertEqual(history[1]['attachments'], [])
            comment = PackingComment.objects.get(text=kind)
            files = list(File.objects.filter(content_type=self.content_type, object_id=comment.pk).order_by('pk'))
            self.assertEqual(len(files), 2)
            self.assertEqual([file.content_object for file in files], [comment, comment])
            self.assertEqual([entry['name'] for entry in history[0]['attachments']], [name, name])
            self.assertEqual([entry['size'] for entry in history[0]['attachments']], [10, 6])
            self.assertEqual([entry['url'] for entry in history[0]['attachments']], [f.path.url for f in files])
            self.assertEqual([Path(f.path.path).read_bytes() for f in files], [b'packing QA', b'second'])
        self.assertEqual(len(self.media_files()), 6)
        self.assertEqual(before, (list(Packing.objects.values()), list(PackingItem.objects.values()),
                                  list(PackingProposal.objects.values()), list(WorkFlow.objects.values()),
                                  list(OrderAllocationEvent.objects.values())))
        KTTheme.init()
        page = self.client.get(reverse('order:quick_packing', args=[self.packing.pk]))
        self.assertNotContains(page, 'QA_01.txt')
        self.assertNotContains(page, 'uploads/file/pc_')
        self.assertContains(page, 'id="pk-comment-files"')
        self.assertContains(page, 'multiple aria-describedby="pk-attachment-limits"')
        ContentType.objects.get_for_model(Packing)
        with self.assertNumQueries(3):
            _history('packing', self.packing.pk, False)
        for index in range(10):
            self.assertEqual(self.post(self.url(), [upload()], text=str(index)).status_code, 201)
        with self.assertNumQueries(3):
            history = _history('packing', self.packing.pk, False)
        self.assertEqual(sum(len(entry['attachments']) for entry in history), 12)

    def test_supported_formats_and_exact_limits(self):
        workbook = Workbook()
        workbook.active['A1'] = 'QA'
        spreadsheet = BytesIO()
        workbook.save(spreadsheet)
        files = [upload('qa.xlsx', spreadsheet.getvalue()), upload('qa.docx', office_document()),
                 upload('qa.csv', b'part,quantity\nQA,2\n')]
        for extension, image_format in [('png', 'PNG'), ('jpeg', 'JPEG'), ('jpg', 'JPEG'), ('pdf', 'PDF')]:
            buffer = BytesIO()
            Image.new('RGB', (8, 8), 'white').save(buffer, format=image_format)
            files.append(upload('qa.' + extension, buffer.getvalue()))
        for batch in (files[:5], files[5:]):
            response = self.post(self.url(), batch)
            self.assertEqual(response.status_code, 201, response.content)
            self.assertEqual(len(response.json()['comments'][0]['attachments']), len(batch))
        name = 'ا' * (MAX_NAME_LENGTH - 4) + '.txt'
        response = self.post(self.url(), [upload(name, b'x' * MAX_FILE_BYTES), upload('b.txt', b'y' * MAX_FILE_BYTES)])
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['comments'][0]['attachments'][0]['name'], name)

    def test_rejects_bad_names_types_contents_and_limits_before_writing(self):
        cases = [
            ('pk_attachment_count', [upload() for _ in range(6)]),
            ('pk_attachment_size', [upload(data=b'')]),
            ('pk_attachment_size', [upload(data=b'x' * (MAX_FILE_BYTES + 1))]),
            ('pk_attachment_total', [upload(data=b'x' * MAX_FILE_BYTES) for _ in range(3)]),
        ]
        for name in ('bad?.txt', 'a.exe.txt', 'hidden\u202e.txt', 'a..txt', 'x' * MAX_NAME_LENGTH + '.txt',
                     'a\u202a.txt', 'a\u202d.txt', 'a\u2066.txt', 'a\u200f.txt', 'a\u0001.txt', 'a&#x202e;.txt'):
            cases.append(('pk_attachment_name', [upload(name)]))
        cases.append(('pk_attachment_name', [upload(), upload('second\u202e.txt')]))
        for name in ('a.exe', 'a.js', 'a.html', 'a.svg', 'a.xlsm', 'a.docm', 'a.zip'):
            cases.append(('pk_attachment_type', [upload(name)]))
        for name, content in (
            ('a.jpg', b'plain'), ('a.png', b'\x89PNG\r\n'), ('a.pdf', b'%PDF-1.7\n'),
            ('a.csv', b'=1+1'), ('a.txt', b'<html>text</html>'), ('a.txt', b'\xff'),
            ('a.xlsx', office_document()), ('a.docx', office_document({'word/vbaProject.bin': b'bad'})),
            ('a.docx', office_document({'../bad.xml': b'<bad/>'})),
            ('a.docx', office_document({'word/_rels/document.xml.rels': b'<R><X TargetMode="External"/></R>'})),
            ('a.docx', office_document({'word/huge.xml': b'x' * 1024 * 1024})),
        ):
            cases.append(('pk_attachment_invalid', [upload(), upload(name, content)]))
        for key, files in cases:
            with self.subTest(key=key, name=files[-1].name), transaction.atomic(), \
                    TemporaryDirectory(dir=self.root) as media, self.settings(MEDIA_ROOT=media):
                # Each case has a real pre-existing comment and file, and a
                # separate media root even if an assertion fails mid-request.
                self.assertEqual(self.post(self.url(), [upload('existing.txt')], text='Existing').status_code, 201)
                comments = list(PackingComment.objects.values())
                records = list(File.objects.values())
                stored = {path: path.read_bytes() for path in self.media_files()}
                result = self.post(self.url(), files)
                self.assertEqual(list(PackingComment.objects.values()), comments)
                self.assertEqual(list(File.objects.values()), records)
                self.assertEqual({path: path.read_bytes() for path in self.media_files()}, stored)
                self.assertEqual(result.status_code, 400, result.content)
                self.assertEqual(result.json()['error'], key)
                transaction.set_rollback(True)
        self.assertFalse(PackingComment.objects.exists())
        self.assertFalse(File.objects.exists())
        self.assertFalse(self.media_files())

    def test_upload_scope_csrf_and_forged_fields(self):
        url = self.url('proposal', self.proposal)
        for extra in ({'content_type': self.content_type.pk}, {'object_id': self.item.pk},
                      {'comment_id': 1}, {'other': upload()}, {'target': 'item'}):
            self.assertEqual(self.post(url, [upload()], **extra).status_code, 400)
        self.assertEqual(self.post(url, [upload()], text=' ').status_code, 400)
        self.assertEqual(self.post(url, [upload()], text='x' * 1001).status_code, 400)
        self.assertEqual(self.post(self.url('proposal', self.proposal, self.draft()), [upload()]).status_code, 404)
        self.assertEqual(self.post(self.url('packing', self.draft()), [upload()]).status_code, 404)
        checked = Client(enforce_csrf_checks=True)
        checked.force_login(self.actor)
        self.assertEqual(checked.post(url, {'text': 'QA', 'attachments': [upload()]}).status_code, 403)
        viewer = self.actor_with_groups('attachment-reader', 'packing_viewer')
        viewer_item = PackingItem.objects.create(packing=self.packing, order=self.order(actor=viewer), quantity=5)
        self.client.force_login(viewer)
        self.assertEqual(self.post(self.url('item', viewer_item), [upload()]).status_code, 403)
        mac = self.actor_with_groups('attachment-mac', 'packing_user_p', 'mac', 'order_direct_access')
        draft = self.draft(actor=mac)
        outside = self.pending(draft, self.order(actor=mac, buy_operator='me'))
        self.client.force_login(mac)
        self.assertEqual(self.post(self.url('proposal', outside, draft), [upload()]).status_code, 404)
        self.assertFalse(PackingComment.objects.exists())
        self.assertFalse(self.media_files())
        KTTheme.init()
        self.assertEqual(checked.get(reverse('order:quick_packing', args=[self.packing.pk])).status_code, 200)
        csrf = checked.cookies['csrftoken'].value
        result = checked.post(url, {'text': 'QA', 'attachments': [upload('unsafe\u202e.txt')]},
                              HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(result.status_code, 400)
        self.assertEqual(result.json()['error'], 'pk_attachment_name')
        self.assertFalse(PackingComment.objects.exists())
        self.assertFalse(File.objects.exists())
        self.assertFalse(self.media_files())
        result = checked.post(url, {'text': 'QA', 'attachments': [upload('گزارش\u200cها.txt')]},
                              HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()['comments'][0]['attachments'][0]['name'], 'گزارش\u200cها.txt')

    def test_exact_comment_content_type_and_generic_file_protection(self):
        self.assertEqual(self.post(self.url(), [upload()]).status_code, 201)
        comment = PackingComment.objects.get()
        protected = File.objects.get()
        other = File.objects.create(content_object=self.item, path=upload('ordinary.txt'))
        # A colliding object ID and even a matching media prefix must not leak other types.
        File.objects.filter(pk=other.pk).update(object_id=comment.pk, path=protected.path.name)
        self.assertEqual(len(self.client.get(self.url()).json()['comments'][0]['attachments']), 1)
        File.objects.filter(pk=other.pk).update(path=other.path.name)
        reader = self.actor_with_groups('ordinary-file-reader', 'packing_viewer')
        self.client.force_login(reader)
        url = reverse('files:delete_single_file', args=[protected.pk])
        self.assertEqual(url, f'/files/file/delete/single/{protected.pk}/')
        self.assertIs(resolve(url).func.view_class, DeleteSingleFile)
        original = File.objects.values().get(pk=protected.pk)
        original_bytes = Path(protected.path.path).read_bytes()
        for method in (self.client.post, self.client.delete):
            result = method(url)
            self.assertEqual(result.status_code, 404)
            self.assertEqual(result.json(), {'detail': 'err'})
        self.assertEqual(self.delete(self.client, protected).status_code, 403)
        edit = reverse('core:ajax_object_create', args=['files', 'file']) + f'?pk={protected.pk}'
        result = self.client.post(edit, {
            'this-content_type': other.content_type_id, 'this-object_id': self.item.pk,
        })
        self.assertEqual(result.json(), {'data': None, 'status': 400})
        self.assertEqual(File.objects.values().get(pk=protected.pk), original)
        self.assertEqual(Path(protected.path.path).read_bytes(), original_bytes)
        self.assertTrue(PackingComment.objects.filter(pk=comment.pk).exists())
        result = self.client.post(reverse('files:delete_single_file', args=[other.pk]))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()['detail'], 'ok')
        self.assertFalse(File.objects.filter(pk=other.pk).exists())
        with self.assertRaises(PermissionDenied):
            guard_generic_allocation_form(SimpleNamespace(instance=File(content_object=comment)))
        protected.content_object = self.item
        with self.assertRaises(PermissionDenied):
            guard_generic_allocation_form(SimpleNamespace(instance=protected))
        select = reverse('core:select2.base.search', args=['files', 'file', 'object_id'])
        self.assertEqual(self.client.get(select, {'q': protected.pk}).json()['total_count'], 0)

    def test_proposal_history_survives_confirmation_rejection_and_soft_deletion(self):
        self.add_gio(self.proposal.order, 40)
        rejected = self.pending(self.packing, self.order())
        for proposal, action in [(self.proposal, 'confirm'), (rejected, 'cancel')]:
            url = self.url('proposal', proposal)
            original = self.post(url, [upload(action + '.txt')]).json()['comments'][0]['attachments']
            self.assertEqual(self.action(self.client, self.packing, action, proposal=proposal.pk, revision=1).status_code, 200)
            self.assertEqual(self.client.get(url).json()['comments'][0]['attachments'], original)
            self.assertEqual(self.post(url, [upload()]).status_code, 403)
        self.proposal.refresh_from_db()
        actual = PackingItem.objects.get(pk=self.proposal.confirmed_item_id)
        actual_url = self.url('item', actual)
        self.assertEqual(self.client.get(actual_url).json()['comments'], [])
        self.assertEqual(self.post(actual_url, [upload('actual.txt')]).status_code, 201)
        self.assertEqual(self.delete(self.client, actual).status_code, 200)
        self.assertEqual(self.client.get(actual_url).json()['comments'][0]['attachments'][0]['name'], 'actual.txt')
        self.assertEqual(self.post(actual_url, [upload()]).status_code, 403)
        self.assertEqual(File.objects.count(), 3)

    def test_object_id_boundary_rolls_back_attachments_but_allows_text(self):
        create = PackingComment.objects.create
        for pk, expected in ((MAX_OBJECT_ID, 201), (MAX_OBJECT_ID + 1, 400)):
            with patch.object(PackingComment.objects, 'create', side_effect=lambda **kw: create(pk=pk, **kw)):
                response = self.post(self.url(), [upload()])
            self.assertEqual(response.status_code, expected, response.content)
            if expected == 400:
                self.assertEqual(response.json()['error'], 'pk_attachment_id')
        self.assertEqual(PackingComment.objects.count(), 1)
        self.assertEqual(File.objects.get().object_id, MAX_OBJECT_ID)
        self.assertEqual(len(self.media_files()), 1)
        create(packing=self.packing, author_name='QA', pk=MAX_OBJECT_ID + 1, text='Text only')
        self.assertEqual(self.client.get(self.url()).json()['comments'][0]['attachments'], [])

    def test_partial_storage_and_database_failures_clean_only_new_files(self):
        self.assertEqual(self.post(self.url(), [upload()]).status_code, 201)
        previous = self.media_files()
        storage = File._meta.get_field('path').storage
        save = storage.save

        def partial_write(name, data, **kwargs):
            stored = save(name, data, **kwargs)
            if name.endswith('/2_qa.txt'):
                raise OSError('synthetic write failure')
            return stored

        with patch.object(storage, 'save', side_effect=partial_write):
            result = self.post(self.url(), [upload(), upload()])
        self.assertEqual(result.status_code, 500)
        self.assertEqual(result.json()['error'], 'pk_attachment_failed')
        self.assertEqual(self.media_files(), previous)
        directory = next(iter(previous)).parent.name
        with patch('order.packing_attachments.secrets.token_hex', return_value=directory.removeprefix('pc_')):
            result = self.post(self.url(), [upload()])
        self.assertEqual(result.status_code, 500)
        self.assertEqual(self.media_files(), previous)
        create = File.objects.create

        def fail_second_record(**kwargs):
            if kwargs['path'].endswith('/2_qa.txt'):
                raise IntegrityError('synthetic DB failure')
            return create(**kwargs)

        with patch.object(File.objects, 'create', side_effect=fail_second_record):
            result = self.post(self.url(), [upload(), upload()])
        self.assertEqual(result.status_code, 500)
        self.assertEqual(self.media_files(), previous)
        self.assertEqual(PackingComment.objects.count(), 1)
        self.assertEqual(File.objects.count(), 1)
        self.assertEqual(next(iter(previous)).read_bytes(), b'packing QA')

    def test_cleanup_failure_is_reported_and_physical_delete_waits_for_commit(self):
        self.assertEqual(self.post(self.url(), [upload()]).status_code, 201)
        saved = self.media_files()
        storage = File._meta.get_field('path').storage
        with patch.object(File.objects, 'create', side_effect=IntegrityError('synthetic DB failure')), \
                patch.object(storage, 'delete', side_effect=OSError('synthetic cleanup failure')):
            result = self.post(self.url(), [upload()])
        self.assertEqual(result.status_code, 500)
        self.assertEqual(result.json()['error'], 'pk_attachment_cleanup')
        self.assertEqual(PackingComment.objects.count(), 1)
        self.assertEqual(File.objects.count(), 1)
        self.assertEqual(len(self.media_files() - saved), 1)
        with self.captureOnCommitCallbacks(execute=True):
            with transaction.atomic():
                PackingComment.objects.get().delete()
                self.assertTrue(saved <= self.media_files())
        self.assertFalse(saved & self.media_files())
        self.assertFalse(File.objects.exists())
