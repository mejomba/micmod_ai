"""Scoped comment history and independent comment creation for Quick Packing."""

import json
import logging

from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.http import require_http_methods

from comments.models import Comments

from .forecast_presentation import display_datetime, is_farsi
from .models import Packing, PackingComment, PackingItem, PackingProposal
from .packing_attachments import (
    ALLOWED, MAX_FILE_BYTES, MAX_FILES, MAX_NAME_LENGTH, MAX_TOTAL_BYTES,
    AttachmentError, PackingFilenameGuard, attachments_for, cleanup_failed_upload,
    save_attachments, validate_attachments,
)
from .packing_proposals import can_edit_proposals, proposal_order_scope


TARGETS = {'packing': Packing, 'item': PackingItem, 'proposal': PackingProposal}
logger = logging.getLogger(__name__)
LEGACY_ID_MAX = 2_147_483_647
ID_MAX = 9_223_372_036_854_775_807


def _legacy_comments():
    return Comments.objects.filter(
        comment_title='O', is_active=True, is_deleted=False,
        for_customer=False, for_sku=False,
    )


def _legacy_types():
    types = ContentType.objects.get_for_models(*TARGETS.values())
    return {kind: types[model].pk for kind, model in TARGETS.items()}


def _target_order_items(packing, scope, ids):
    return PackingItem._base_manager.filter(
        packing=packing, pk__in=ids,
    ).filter(Q(order__in=scope) | Q(order__isnull=True))


def _comment_counts(ids):
    target_fields = tuple(TARGETS)
    filters = Q()
    for kind, keys in ids.items():
        if keys:
            filters |= Q(**{kind + '_id__in': keys})
    counts = dict.fromkeys(((kind, pk) for kind, keys in ids.items() for pk in keys), 0)
    if not counts:
        return counts
    for row in PackingComment.objects.filter(filters).values(*target_fields).annotate(total=Count('pk')):
        for kind in target_fields:
            if row[kind] is not None:
                counts[kind, row[kind]] = row['total']
    legacy_types = _legacy_types()
    legacy_filters = Q()
    for kind, keys in ids.items():
        supported = [key for key in keys if key <= LEGACY_ID_MAX]
        if supported:
            legacy_filters |= Q(content_type_id=legacy_types[kind], object_id__in=supported)
    if legacy_filters:
        kinds = {pk: kind for kind, pk in legacy_types.items()}
        for row in _legacy_comments().filter(legacy_filters).values(
            'content_type_id', 'object_id',
        ).annotate(total=Count('pk')):
            counts[kinds[row['content_type_id']], row['object_id']] += row['total']
    return counts


def attach_packing_comment_counts(user, packing, items, proposal_rows):
    """Expose counts only for visible targets and group both stores in SQL."""
    if not packing or not user.is_active or not packing.user_can_view_workflow(user):
        return
    scope = proposal_order_scope(user)
    proposals = [proposal for proposal, _ in proposal_rows]
    for item in items:
        if proposal := getattr(item, 'quick_confirmed_proposal', None):
            proposals.append(proposal)
    archived_ids = {
        row.confirmed_item_id for row in proposals if row.confirmed_item_id is not None
    } - {item.pk for item in items}
    permitted_items = set(_target_order_items(
        packing, scope, [item.pk for item in items] + list(archived_ids),
    ).values_list('pk', flat=True))
    counts = _comment_counts({
        'packing': [packing.pk],
        'item': permitted_items,
        'proposal': {proposal.pk for proposal in proposals},
    })
    packing.quick_comment_count = counts['packing', packing.pk]
    for item in items:
        item.quick_comment_count = counts.get(('item', item.pk))
    for proposal in proposals:
        proposal.quick_comment_count = counts['proposal', proposal.pk]
        if proposal.confirmed_item_id in archived_ids:
            proposal.quick_archived_item_comment_count = counts.get(('item', proposal.confirmed_item_id))


def _resolve_target(user, packing, kind, target_id):
    if kind == 'packing':
        if packing.pk == target_id:
            return packing
        raise Http404
    scope = proposal_order_scope(user)
    if kind == 'proposal':
        return get_object_or_404(packing.proposals.filter(order__in=scope), pk=target_id)
    return get_object_or_404(
        _target_order_items(packing, scope, [target_id]).filter(
            Q(is_deleted=False) | Q(pk__in=packing.proposals.filter(
                status=PackingProposal.Status.CONFIRMED, order__in=scope,
            ).values('confirmed_item_id')),
        ),
    )


def _author_name(user):
    return user.get_full_name() or user.get_username()


def _history(kind, target_id, fa):
    comments = list(PackingComment.objects.filter(**{kind + '_id': target_id}))
    attachments = attachments_for(comments)
    entries = [
        (comment.created_at, comment.pk, comment.author_name, comment.text, False, attachments.get(comment.pk, []))
        for comment in comments
    ]
    if target_id <= LEGACY_ID_MAX:
        ct = ContentType.objects.get_for_model(TARGETS[kind])
        entries.extend(
            (comment.created_date, comment.pk, _author_name(comment.creator_user)
             if comment.creator_user else '', comment.comment_content or '', True, [])
            for comment in _legacy_comments().filter(
                content_type=ct, object_id=target_id,
            ).select_related('creator_user')
        )
    entries.sort(key=lambda entry: (entry[0], entry[1], entry[4]), reverse=True)
    return [
        {'author': author, 'text': text, 'date': display_datetime(created, fa),
         'datetime': created.isoformat(), 'legacy': legacy, 'attachments': files}
        for created, _, author, text, legacy, files in entries
    ]


def _comment_input(request):
    if request.content_type == 'multipart/form-data':
        # Parsing can be lazy when CSRF was already checked upstream.
        fields = request.POST
        if request.packing_filename_guard.error:
            raise AttachmentError(request.packing_filename_guard.error)
        if (set(fields) - {'text', 'csrfmiddlewaretoken'} or set(request.FILES) - {'attachments'}
                or len(fields.getlist('text')) != 1):
            raise AttachmentError('pk_comment_invalid')
        value = fields['text']
        uploads = request.FILES.getlist('attachments')
    elif request.content_type == 'application/json' and len(request.body) <= 16000:
        try:
            payload = json.loads(request.body)
        except (ValueError, UnicodeError) as exc:
            raise AttachmentError('pk_comment_invalid') from exc
        if not isinstance(payload, dict) or set(payload) != {'text'} or not isinstance(payload['text'], str):
            raise AttachmentError('pk_comment_invalid')
        value = payload['text']
        uploads = []
    else:
        raise AttachmentError('pk_comment_invalid')
    text = value.strip()
    if (not text or len(text) > PackingComment.MAX_LENGTH or '\x00' in text
            or any(0xD800 <= ord(char) <= 0xDFFF for char in text)):
        raise AttachmentError('pk_comment_invalid')
    validate_attachments(uploads)
    return text, uploads


def _packing_comment_response(request, packing_id, kind, target_id, created=None):
    if kind not in TARGETS or not 0 < target_id <= ID_MAX or not 0 < packing_id <= ID_MAX:
        raise Http404
    user = request.user
    parents = Packing.objects.all()
    if request.method == 'POST':
        # Recheck parent permissions and target state under the workflow/row lock.
        parents = parents.select_for_update()
    packing = get_object_or_404(parents, pk=packing_id, is_deleted=False)
    if not user.is_active or not packing.user_can_view_workflow(user):
        raise Http404
    target = _resolve_target(user, packing, kind, target_id)
    can_post = packing.user_has_workflow_access(user)
    if kind == 'proposal':
        can_post = (target.status == PackingProposal.Status.PENDING
                    and can_post and can_edit_proposals(user, packing))
    elif kind == 'item':
        can_post = can_post and not target.is_deleted

    if request.method == 'POST':
        if not can_post:
            return JsonResponse({'error': 'pk_comment_forbidden'}, status=403)
        text, uploads = _comment_input(request)
        comment = PackingComment.objects.create(
            **{kind: target}, proposal_reference=target.pk if kind == 'proposal' else None,
            author=user, author_name=_author_name(user)[:255], text=text,
        )
        if uploads:
            save_attachments(comment, uploads, created)

    history = _history(kind, target_id, is_farsi(request))
    return JsonResponse(
        {'comments': history, 'count': len(history), 'can_post': bool(can_post),
         'limits': {'count': MAX_FILES, 'each': MAX_FILE_BYTES, 'total': MAX_TOTAL_BYTES,
                    'name': MAX_NAME_LENGTH, 'accept': ','.join('.' + ext for ext in sorted(ALLOWED))}},
        status=201 if request.method == 'POST' else 200,
    )


@csrf_exempt
@login_required
@require_http_methods(['GET', 'POST'])
def packing_comment_view(request, pk, kind, target_id):
    # CsrfViewMiddleware reads POST before dispatch. Install the guard first,
    # then enforce CSRF on every request before entering the write handler.
    if request.method == 'POST' and request.content_type == 'multipart/form-data':
        request.packing_filename_guard = PackingFilenameGuard(request)
        request.upload_handlers.insert(0, request.packing_filename_guard)
    return _protected_comment_view(request, pk, kind, target_id)


@csrf_protect
@never_cache
def _protected_comment_view(request, pk, kind, target_id):
    created = []
    try:
        if request.method == 'POST':
            with transaction.atomic():
                return _packing_comment_response(request, pk, kind, target_id, created)
        return _packing_comment_response(request, pk, kind, target_id)
    except Http404:
        return JsonResponse({'error': 'pk_comment_error'}, status=404)
    except AttachmentError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except Exception:
        if request.method != 'POST' or request.content_type != 'multipart/form-data':
            raise
        logger.exception('Packing comment upload failed for packing %s', pk)
        key = 'pk_attachment_failed' if cleanup_failed_upload(created) else 'pk_attachment_cleanup'
        return JsonResponse({'error': key}, status=500)
