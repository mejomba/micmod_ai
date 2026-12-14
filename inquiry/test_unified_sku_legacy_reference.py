"""Test-only frozen product column reference from e7b22278db1e06578f03435b580a184aa4d0b235.
Do not update this reference from a migrated candidate. No runtime imports.
"""
from ajax_datatable import AjaxDatatableView
from translator import get_text as _
from extra_data.models import Item


class LegacySkuColumns(AjaxDatatableView):
    model = Item
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'visible': False, "orderable": True},
        {'name': 'sku_int', 'searchable': True, 'visible': True, 'title': _('sku'), 'className': 'py-1 ',
         'defaultContent': '<a href"#">test</a>'},
        {'name': 'part_number', 'visible': True, 'title': f"<div style='width:90px'>{_('part_number')}</div>", 'className': 'py-1 part_number_search'},
        {'name': 'sepidar_qty', 'visible': True, 'title': "<div style='width:100px'>موجودی سپیدار</div>", 'className': 'py-1', 'orderable': False, 'searchable': False},
        {'name': 'free_qty', 'visible': True, 'title': "<div style='width:100px'>موجودی آزاد</div>", 'className': 'py-1', 'orderable': False, 'searchable': False},
        {'name': 'parent', 'visible': True, 'searchable': True, 'lookup_field': '__sku__icontains'},
        {'name': 'brand', 'visible': True, 'title': _('brand'), 'className': 'py-1 ', 'lookup_field': '__title__icontains'},
        {'name': 'sale_group', 'visible': True, 'title': _('group sell'), 'className': 'py-1 sale_group_search', 'lookup_field': '__title__icontains'},
        {'name': 'purchase_group', 'visible': True, 'title': _('group buy'), 'className': 'py-1 purchase_group_search', 'lookup_field': '__title__icontains'},
        {'name': 'package', 'visible': True, 'title': _('package'), 'className': 'py-1 package_search'},
        {'name': 'package2', 'visible': True, 'title': _('package2'), 'className': 'py-1 package_search', 'lookup_field': '__title__icontains'},
        {'name': 'created_date', 'visible': True, },
        {'name': 'sepidar_id_0', 'visible': True, },
        {'name': 'weight', 'title': 'وزن نهایی', 'visible': True, 'searchable': False, 'orderable': False},
        {'name': 'trade_last_weight', 'title': 'وزن بازرگانی', 'visible': True, 'searchable': False, 'orderable': False},
        {'name': 'wh_last_weight', 'title': 'وزن انبار', 'visible': True, 'searchable': False, 'orderable': False},
        # {'name': 'weight_percentage', 'title': 'اختلاف وزن', 'visible': True, 'searchable': False, 'orderable': True},
        # {'name': 'package_weight_avg', 'visible': True, 'title': '<div style="max-width:50px;max-width: 60px;text-wrap: auto;">میانگین وزن پکیج</div>', 'searchable': False, 'orderable': False},
        # {'name': 'package_weight_diff', 'visible': True, 'title': '<div style="max-width: 70px;text-wrap: auto;">اختلاف میانگین پکیج و وزن نهایی</div>', 'searchable': False, 'orderable': False},
        {'name': 'duplicate_item', 'visible': True, 'searchable': False},
    ]

    def get_column_defs(self, request):
        column = super().get_column_defs(request)
        if request.POST.get('q') == 'package_weight_percentage':
            column.append({'name': 'weight_percentage', 'title': 'اختلاف وزن', 'visible': True, 'searchable': False, 'orderable': True}) if {'name': 'weight_percentage', 'title': 'اختلاف وزن', 'visible': True, 'searchable': False, 'orderable': True} not in column else ''
            column.append({'name': 'package_weight_avg', 'visible': True, 'title': '<div style="max-width:50px;max-width: 60px;text-wrap: auto;">میانگین وزن پکیج</div>', 'searchable': False, 'orderable': False}) if {'name': 'package_weight_avg', 'visible': True, 'title': '<div style="max-width:50px;max-width: 60px;text-wrap: auto;">میانگین وزن پکیج</div>', 'searchable': False, 'orderable': False} not in column else ''
            column.append({'name': 'package_weight_diff', 'visible': True, 'title': '<div style="max-width: 70px;text-wrap: auto;">اختلاف میانگین پکیج و وزن نهایی</div>', 'searchable': False, 'orderable': False}) if {'name': 'package_weight_diff', 'visible': True, 'title': '<div style="max-width: 70px;text-wrap: auto;">اختلاف میانگین پکیج و وزن نهایی</div>', 'searchable': False, 'orderable': False} not in column else ''
        else:
            column = column[:18]
        if (request.user.is_superuser or 'total_admin' in request.user.groups.values_list('name', flat=True)) and ('express_extra_cost_percentage' != column[-1].get('name') or 'package_weight_diff' != column[-1].get('name')):
            column.append({'name': 'extra_cost_percentage', 'visible': True}) if {'name': 'extra_cost_percentage', 'visible': True} not in column else ''
            column.append({'name': 'sea_extra_cost_percentage', 'visible': True}) if {'name': 'sea_extra_cost_percentage', 'visible': True} not in column else ''
            column.append({'name': 'air_extra_cost_percentage', 'visible': True}) if {'name': 'air_extra_cost_percentage', 'visible': True} not in column else ''
            column.append({'name': 'express_extra_cost_percentage', 'visible': True}) if {'name': 'express_extra_cost_percentage', 'visible': True} not in column else ''
        elif request.user.is_superuser or 'total_admin' in request.user.groups.values_list('name', flat=True) and 'express_extra_cost_percentage' == column[-1].get('name'):
            pass
        else:
            column = column[:18]

        if request.user.groups.filter(name='CEO').exists():
            for row in self.column_defs:
                if row.get('name') == 'part_number':
                    row.update({'lookup_field': '__icontains'})
                if row.get('name') == 'purchase_group':
                    row.update({'lookup_field': '__title__iexact'})
                if row.get('name') == 'sale_group':
                    row.update({'lookup_field': '__title__iexact'})
                if row.get('name') == 'package':
                    row.update({'lookup_field': '__iexact'})
        return column
