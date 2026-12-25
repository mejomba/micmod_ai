"""Read projection and counting shared by HTML and XLSX, no scope changes."""
from django.core.paginator import Paginator
from django.utils.functional import cached_property


class CountedPaginator(Paginator):
    """Reuse the selected facet count already produced by the card aggregate.

    As with the previous independent queries, concurrent DB changes can
    affect the subsequent page; this is not a transaction-wide snapshot.
    """
    def __init__(self, object_list, per_page, *, total):
        super().__init__(object_list,per_page)
        self.total = total

    @cached_property
    def count(self):
        return self.total


def report_rows(qs,kind):
    """All report values are annotations except workflow and order closure.

    Defer unrelated operational JSON, notes, prices and other large columns.
    Select related objects with just the fields cell_values accesses.
    No extra per-row queries or modifications to the SQL filter.
    """
    fields = ['pk','last_work_flow','last_work_flow__current_state_name',
              'last_work_flow__to_user','last_work_flow__to_user__username']
    if kind=='order':
        fields.append('is_over')
    return qs.select_related('last_work_flow__to_user').only(*fields)
