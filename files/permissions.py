"""Keep Packing comment attachments out of generic file management."""


def is_packing_comment_type(content_type):
    return bool(content_type and content_type.app_label == 'order' and content_type.model == 'packingcomment')


def exclude_packing_comment_files(queryset):
    if queryset.model._meta.label_lower == 'files.file':
        return queryset.exclude(content_type__app_label='order', content_type__model='packingcomment')
    return queryset
