"""Bounded Quick Packing uploads using the existing files.File media store."""

import csv
import html
import io
import logging
import os
import re
import secrets
import stat
from tempfile import SpooledTemporaryFile
import unicodedata
import zipfile

from defusedxml import ElementTree
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.files.uploadhandler import FileUploadHandler
from django.db import transaction
from django.http import QueryDict
from django.http.multipartparser import FILE, ChunkIter, LazyStream, MultiPartParser, Parser, exhaust
from django.utils.datastructures import MultiValueDict
from PIL import Image

from files.models import File

from .models import PackingComment


logger = logging.getLogger(__name__)
MAX_FILES = 5
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_TOTAL_BYTES = 10 * 1024 * 1024
MAX_MULTIPART_BYTES = MAX_TOTAL_BYTES + 64 * 1024
MAX_OBJECT_ID = 2_147_483_647
MAX_IMAGE_PIXELS = 16_000_000
MAX_OFFICE_PARTS = 256
MAX_OFFICE_BYTES = 20 * 1024 * 1024
MEDIA_PREFIX = 'uploads/file/pc_'
TOKEN_BYTES = 8
PATH_LIMIT = File._meta.get_field('path').max_length
# One directory per submission and a sequence per file.
MAX_NAME_LENGTH = PATH_LIMIT - len(MEDIA_PREFIX) - 2 * TOKEN_BYTES - len(f'/{MAX_FILES}_')
STORED_NAME = re.compile(rf'{MEDIA_PREFIX}[0-9a-f]{{{2 * TOKEN_BYTES}}}/\d+_(.+)')
ALLOWED = {'pdf', 'xlsx', 'docx', 'csv', 'txt', 'png', 'jpg', 'jpeg'}
IMAGE_FORMATS = {'png': 'PNG', 'jpg': 'JPEG', 'jpeg': 'JPEG'}
OFFICE_ROOTS = {
    'xlsx': ('xl/workbook.xml', '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}workbook'),
    'docx': ('word/document.xml', '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}document'),
}
BLOCKED_SUFFIXES = {
    'exe', 'com', 'bat', 'cmd', 'msi', 'dll', 'scr', 'ps1', 'sh', 'js', 'vbs', 'jar',
    'html', 'htm', 'xhtml', 'svg', 'php', 'py', 'xlsm', 'docm', 'zip', 'rar', '7z',
}


class AttachmentError(ValueError):
    """The error message is a localized UI key."""


def _extension(name):
    suffixes = name.lower().split('.')
    if (len(name) > MAX_NAME_LENGTH or name != name.strip() or name.startswith('.')
            or '..' in name or len(suffixes) < 2 or not suffixes[0].strip()
            or any(char in '/\\:*?"<>|%' or (char != '\u200c' and unicodedata.category(char).startswith('C'))
                   for char in name)
            or BLOCKED_SUFFIXES.intersection(suffixes[1:-1])):
        raise AttachmentError('pk_attachment_name')
    if suffixes[-1] not in ALLOWED:
        raise AttachmentError('pk_attachment_type')
    return suffixes[-1]


class PackingFilenameGuard(FileUploadHandler):
    """Inspect original names with Django's part reader before its normalization."""

    error = None

    def handle_raw_input(self, input_data, META, content_length, boundary, encoding=None):
        if content_length > MAX_MULTIPART_BYTES:
            self.error = 'pk_attachment_total'
            return QueryDict(), MultiValueDict()

        # The request stream is one-shot. Replay a bounded copy through the
        # normal Django parser and configured handlers, without this guard.
        with SpooledTemporaryFile(max_size=settings.FILE_UPLOAD_MAX_MEMORY_SIZE) as body:
            remaining = content_length
            while remaining:
                chunk = input_data.read(min(remaining, self.chunk_size))
                if not chunk:
                    break
                body.write(chunk)
                remaining -= len(chunk)
            body.seek(0)
            names = []
            stream = LazyStream(ChunkIter(body, self.chunk_size))
            for kind, headers, part in Parser(stream, boundary):
                if kind == FILE:
                    raw = headers['content-disposition'][1]['filename']
                    try:
                        name = raw.decode(encoding or settings.DEFAULT_CHARSET)
                        _extension(name)
                        # Django also unescapes HTML entities before stripping
                        # paths and controls. Reject ambiguous spellings.
                        if html.unescape(name) != name:
                            raise AttachmentError('pk_attachment_name')
                    except UnicodeError:
                        self.error = 'pk_attachment_name'
                        return QueryDict(), MultiValueDict()
                    except AttachmentError as exc:
                        self.error = str(exc)
                        return QueryDict(), MultiValueDict()
                    names.append(name)
                    if len(names) > MAX_FILES:
                        self.error = 'pk_attachment_count'
                        return QueryDict(), MultiValueDict()
                exhaust(part)

            body.seek(0)
            post, files = MultiPartParser(META, body, self.request.upload_handlers[1:], encoding).parse()
            uploads = files.getlist('attachments')
            if len(uploads) != len(names):
                self.error = 'pk_comment_invalid'
            else:
                for upload, name in zip(uploads, names):
                    # Preserve a legitimate Persian zero-width non-joiner.
                    if upload.name not in (name, name.replace('\u200c', '')):
                        self.error = 'pk_attachment_name'
                    else:
                        upload.name = name
            return post, files


def _check_image(data, extension):
    expected = IMAGE_FORMATS[extension]
    if not data.endswith(b'\x00\x00\x00\x00IEND\xaeB\x60\x82' if expected == 'PNG' else b'\xff\xd9'):
        raise ValueError
    with Image.open(io.BytesIO(data), formats=[expected]) as image:
        if image.width * image.height > MAX_IMAGE_PIXELS or getattr(image, 'is_animated', False):
            raise ValueError
        image.verify()
    with Image.open(io.BytesIO(data), formats=[expected]) as image:
        image.load()


def _check_pdf(data):
    # A structural screen only. Compressed PDF objects are not decoded here.
    if not re.match(rb'%PDF-(?:1\.[0-7]|2\.0)[\r\n]', data) or b'endobj' not in data:
        raise ValueError
    trailer = re.search(rb'startxref\s+(\d{1,10})\s+%%EOF\s*\Z', data[-1024:])
    if not trailer:
        raise ValueError
    offset = int(trailer.group(1))
    if not re.match(rb'(?:xref\s|\d+\s+\d+\s+obj\b)', data[offset:offset + 64]):
        raise ValueError
    decoded = re.sub(rb'#([0-9a-fA-F]{2})', lambda match: bytes([int(match[1], 16)]), data)
    if re.search(rb'/(?:JavaScript|JS|Launch|OpenAction|AA|EmbeddedFile|RichMedia|XFA|Encrypt|SubmitForm)\b',
                 decoded, re.I):
        raise ValueError


def _check_text(data, extension):
    text = data.decode('utf-8-sig')
    if (not text.strip() or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', text)
            or re.search(r'<\s*(?:!doctype|\?|/?[a-z][a-z0-9:-]*\b[^>]*>)', text, re.I)
            or text.lstrip().startswith(('#!', '%PDF-', 'MZ', 'PK\x03\x04'))):
        raise ValueError
    if extension == 'csv':
        for row in csv.reader(io.StringIO(text, newline=''), strict=True):
            if any(cell.lstrip().startswith(('=', '@', '+', '-')) and not re.fullmatch(
                    r'[+-]?\d+(?:\.\d+)?', cell.strip()) for cell in row):
                raise ValueError


def _check_office(data, extension):
    main_part, main_tag = OFFICE_ROOTS[extension]
    # Bound the directory before ZipFile builds its list of entries.
    end = data.rfind(b'PK\x05\x06', -65557)
    if (not data.startswith(b'PK\x03\x04') or end < 0 or end + 22 > len(data)
            or int.from_bytes(data[end + 10:end + 12], 'little') > MAX_OFFICE_PARTS
            or end + 22 + int.from_bytes(data[end + 20:end + 22], 'little') != len(data)):
        raise ValueError
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        parts = archive.infolist()
        names = set(archive.namelist())
        if (len(parts) > MAX_OFFICE_PARTS or len({name.casefold() for name in names}) != len(parts)
                or sum(part.file_size for part in parts) > MAX_OFFICE_BYTES
                or not {'[Content_Types].xml', '_rels/.rels', main_part} <= names):
            raise ValueError
        for part in parts:
            name = part.filename
            lower = name.casefold()
            if (name != part.orig_filename or name.startswith('/') or '\\' in name or ':' in name
                    or '..' in name.split('/')
                    or part.flag_bits & 1 or stat.S_ISLNK(part.external_attr >> 16)
                    or part.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    or part.file_size > 100 * max(1, part.compress_size)
                    or any(key in lower for key in ('vba', 'macrosheet', 'activex', 'embeddings/', 'externallinks/'))):
                raise ValueError
            if part.is_dir():
                continue
            content = archive.read(part)
            if lower.endswith(('.xml', '.rels')):
                root = ElementTree.fromstring(content, forbid_dtd=True)
                if name == main_part and root.tag != main_tag:
                    raise ValueError
                if name == '[Content_Types].xml':
                    types = [entry.get('ContentType', '').lower() for entry in root]
                    if any('macro' in value or 'vba' in value or 'activex' in value for value in types):
                        raise ValueError
                if any(node.tag.rsplit('}', 1)[-1] in ('oleObject', 'control', 'externalLink', 'altChunk')
                       for node in root.iter()):
                    raise ValueError
                if lower.endswith('.rels') and any(
                        entry.get('TargetMode', '').lower() == 'external'
                        or re.match(r'^(?:[a-z]+:|//|\\)', entry.get('Target', ''), re.I)
                        for entry in root):
                    raise ValueError
            elif lower.endswith(('.png', '.jpg', '.jpeg')) and '/media/' in lower:
                _check_image(content, lower.rsplit('.', 1)[-1])
            else:
                raise ValueError


def validate_attachments(uploads):
    if len(uploads) > MAX_FILES:
        raise AttachmentError('pk_attachment_count')
    if any(not 0 < upload.size <= MAX_FILE_BYTES for upload in uploads):
        raise AttachmentError('pk_attachment_size')
    if sum(upload.size for upload in uploads) > MAX_TOTAL_BYTES:
        raise AttachmentError('pk_attachment_total')
    for upload in uploads:
        extension = _extension(upload.name)
        data = upload.read(MAX_FILE_BYTES + 1)
        upload.seek(0)
        if len(data) != upload.size:
            raise AttachmentError('pk_attachment_size')
        try:
            if extension in IMAGE_FORMATS:
                _check_image(data, extension)
            elif extension in OFFICE_ROOTS:
                _check_office(data, extension)
            elif extension == 'pdf':
                _check_pdf(data)
            else:
                _check_text(data, extension)
        except Exception as exc:
            # Pillow, ZIP and XML parsers raise several format-specific errors.
            raise AttachmentError('pk_attachment_invalid') from exc


def _storage():
    return File._meta.get_field('path').storage


def save_attachments(comment, uploads, created):
    if not 0 < comment.pk <= MAX_OBJECT_ID:
        raise AttachmentError('pk_attachment_id')
    storage = _storage()
    # The portal uses FileSystemStorage. Reserve a fresh directory exclusively
    # before the first write, including writes that fail before save() returns.
    directory = MEDIA_PREFIX + secrets.token_hex(TOKEN_BYTES)
    os.makedirs(storage.path('uploads/file'), exist_ok=True)
    os.mkdir(storage.path(directory), mode=0o755)
    created.append(directory)
    for index, upload in enumerate(uploads, 1):
        name = f'{directory}/{index}_{upload.name}'
        stored = storage.save(name, upload, max_length=PATH_LIMIT)
        if stored != name:
            raise OSError('Unexpected Packing attachment storage name')
        File.objects.create(content_object=comment, path=stored)


def cleanup_failed_upload(created):
    """Compensate outside atomic(), including a partially written last file."""
    storage = _storage()
    for directory in created:
        try:
            _, names = storage.listdir(directory)
            for name in names:
                storage.delete(f'{directory}/{name}')
            storage.delete(directory)
        except Exception:
            logger.exception('Packing attachment rollback cleanup failed for %s', directory)
            return False
    return True


def attachments_for(comments):
    result = {comment.pk: [] for comment in comments if comment.pk <= MAX_OBJECT_ID}
    if not result:
        return result
    files = File.objects.filter(
        content_type=ContentType.objects.get_for_model(PackingComment), object_id__in=result,
    ).order_by('pk')
    for file in files:
        match = STORED_NAME.fullmatch(file.path.name)
        if not match:
            continue
        try:
            size = file.path.size
        except OSError:
            size = None
        result[file.object_id].append({'name': match.group(1), 'size': size, 'url': file.path.url})
    return result


def remove_comment_files(comment, using):
    """Only physical comment deletion removes files, after the DB commit."""
    if comment.pk > MAX_OBJECT_ID:
        return
    files = File.objects.using(using).filter(
        content_type=ContentType.objects.db_manager(using).get_for_model(PackingComment),
        object_id=comment.pk,
    )
    paths = list(files.values_list('path', flat=True))
    if not paths:
        return
    files.delete()

    def remove_media():
        storage = _storage()
        directories = set()
        for name in paths:
            if STORED_NAME.fullmatch(name):
                try:
                    storage.delete(name)
                    directories.add(os.path.dirname(name))
                except OSError:
                    logger.exception('Packing attachment removal failed for %s', name)
        for directory in directories:
            try:
                storage.delete(directory)
            except OSError:
                logger.exception('Packing attachment directory removal failed for %s', directory)

    transaction.on_commit(remove_media, using=using)
