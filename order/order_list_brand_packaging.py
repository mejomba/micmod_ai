"""Order-list fields: keep stable client keys and search actual ORM paths."""
from django.db.models import F
from django.utils.html import escape
from translator import get_text


# Existing order-brand editing is reserved for Trade; do not extend visibility
# of this independent field to other roles without an explicit policy.
def can_view_independent_brand(user):
    return bool(user.is_superuser or user.base_group == 'trade')


def annotate_brand_packaging(qs, user):
    fields = {
        'item_brand': F('item__brand__title'),
        'count_in_box': F('item__count_in_box'),
        'count_in_main_box': F('item__count_in_main_box'),
    }
    if user.base_group != 'bazar':
        fields['trade_item_brand'] = F('item_trade__brand__title')
    if can_view_independent_brand(user):
        fields['order_brand_title'] = F('brand__title')
        # The existing dedicated export is also available to bazar superusers.
        fields['trade_item_brand'] = F('item_trade__brand__title')
    return qs.annotate(**fields)


def apply_brand_packaging_cells(row, obj):
    """Normalize only declared cells; don't load related objects or hide zero."""
    brands = ('item_brand', 'trade_item_brand', 'order_brand_title')
    for key in (*brands, 'count_in_box', 'count_in_main_box'):
        if key in row:
            value = getattr(obj, key, None)
            row[key] = '' if value is None else escape(value) if key in brands else value


def add_brand_packaging_columns(columns, user, fa):
    # get_column_defs may be called repeatedly, including on the fallback layout.
    owned = {'order_brand_title', 'count_in_box', 'count_in_main_box'}
    columns = [dict(column) for column in columns if column['name'] not in owned]
    names = {column['name'] for column in columns}
    lang = 'fa' if fa else 'en'

    def brand(name, path, title):
        return dict(name=name, title=title, visible=True, orderable=False,
                    searchable=True, sort_field=path, lookup_field='__icontains')

    def insert_after(anchor, additions):
        index = next((i + 1 for i, c in enumerate(columns) if c['name'] == anchor), len(columns))
        columns[index:index] = additions

    specs = {
        'item_brand': brand('item_brand', 'item__brand__title', get_text('sale_item_brand', lang)),
        'trade_item_brand': brand('trade_item_brand', 'item_trade__brand__title', get_text('trade_item_brand', lang)),
    }
    for key, spec in specs.items():
        if key in names:
            # Preserve the existing column position and visibility.
            for column in columns:
                if column['name'] == key:
                    visible = column['visible']
                    column.update(spec, visible=visible)
        elif key == 'item_brand' and 'item' in names:
            insert_after('item__part_number', [spec])
        elif key == 'trade_item_brand' and ('item_trade' in names or user.is_superuser):
            insert_after('item_trade__part_number' if 'item_trade' in names else 'item_brand', [spec])

    if can_view_independent_brand(user):
        insert_after('item_brand', [
            dict(name='order_brand_title', title=get_text('extra_data.models.Brand__auto__brand', lang),
                 visible=True, orderable=False, searchable=False),
        ])

    if 'item' in names:
        insert_after('item__batch_count' if 'item__batch_count' in names else
                     'order_brand_title' if can_view_independent_brand(user) else 'item_brand', [
            dict(name='count_in_box', title='تعداد در جعبه' if fa else 'Count in box',
                 visible=True, orderable=True, searchable=False, sort_field='item__count_in_box'),
            dict(name='count_in_main_box', title='تعداد در کارتن اصلی' if fa else 'Count in main box',
                 visible=True, orderable=True, searchable=False, sort_field='item__count_in_main_box'),
        ])
    return columns
