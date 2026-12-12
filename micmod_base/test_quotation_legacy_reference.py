"""Frozen main quotation list scope from 3e845028f552c3c58c904d5310fa9b89cd5a3b5c; test-only reference."""
from micmod_base.models import Quotation
from micmod_base.views import annotate_quotation_inquiry_timing


def legacy_initial_queryset(self, request=None):
    if request.user.base_group == 'trade':
        qs = Quotation.objects.filter(cancel=True, is_deleted=False,
                                      quotation__need_foreign_price_inquiry=True,
                                      quotation__foreign_price_inquiry_done=True)
    else:
        qs = Quotation.get_qs(request)
    qs = self.model.objects.filter(pk__in=[i.pk for i in qs])
    return annotate_quotation_inquiry_timing(qs)
