"""Restrict generic forms to writes that do not bypass allocation services."""
from django.core.exceptions import PermissionDenied
from files.permissions import is_packing_comment_type


def protected_allocation_workflow(content_type):
    return bool(content_type and content_type.app_label == 'order'
                and content_type.model in ('packing', 'order'))


def proposal_model(model):
    return model._meta.label_lower == 'order.packingproposal'


def portal_allocation_model(model):
    return model._meta.label_lower in {
        'order.packing', 'order.packingitem', 'order.gio', 'order.gioitem', 'order.packingproposal',
    }


def guard_generic_allocation_form(form):
    instance = getattr(form, 'instance', None)
    if instance is None:
        return
    model = type(instance)
    if portal_allocation_model(model):
        raise PermissionDenied('Use the dedicated portal form for allocation documents.')
    if model._meta.label_lower == 'files.file':
        previous = model.objects.filter(pk=instance.pk).select_related('content_type').first() if instance.pk else None
        if is_packing_comment_type(getattr(instance, 'content_type', None)) or (
            previous and is_packing_comment_type(previous.content_type)
        ):
            raise PermissionDenied('Use the dedicated Packing comment endpoint.')
    if model._meta.label_lower == 'workflow.workflow':
        previous = model.objects.filter(pk=instance.pk).select_related('content_type').first() if instance.pk else None
        if protected_allocation_workflow(instance.content_type) or (
            previous and protected_allocation_workflow(previous.content_type)
        ):
            raise PermissionDenied('Use the portal to change Packing or Order workflow.')
    for child in getattr(form, 'forms', ()) or ():
        guard_generic_allocation_form(child)
