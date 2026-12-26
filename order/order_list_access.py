"""Order price and payment visibility for already authorized documents."""

PAYMENT_COLUMNS = {'payment', 'future_payments', 'past_payments'}
ORDER_PRICE_COLUMNS = ('price_mac', 'price_trade', 'final_price', 'currency', 'total_price')
PAYMENT_FILTER_KEYS = {'payment_complete', 'payment_incomplete'}
PRIVATE_ORDER_FIELDS = {
    'price', 'price_inquiry_result', 'static_price_inquiry_result',
    'buy_factors', 'order_report_data', 'brand',
}


MAC_PRIVATE_FIELDS = (PRIVATE_ORDER_FIELDS - {'price', 'brand'}) | {
    '_price_inquiry_result', 'has_customer_prepaid',
}


def can_view_order_payments(user):
    return bool(getattr(user, 'is_superuser', False) or getattr(user, 'base_group', None) == 'trade')


def is_mac_price_viewer(user):
    """Honor membership even when another group takes precedence in base_group."""
    if (not getattr(user, 'is_authenticated', True) or not getattr(user, 'is_active', True)
            or getattr(user, 'is_superuser', False)):
        return False
    if getattr(user, 'base_group', None) == 'mac':
        return True
    groups = getattr(user, 'groups', None)
    return bool(groups and groups.filter(name='mac').exists())


def mac_order_scope(queryset, *, allow_apply=False):
    """The list also admits apply_mac. Document pickers use the operator scope."""
    from django.db.models import Q

    scope = Q(buy_operator='mac') | Q(pay_operator='mac')
    if allow_apply:
        scope |= Q(apply_mac=True)
    return queryset.filter(scope, is_deleted=False)


def can_view_order_prices(user):
    return can_view_order_payments(user) or is_mac_price_viewer(user)


def order_price_values(order):
    """Only call with an authorized Order. Use the model's effective price and quantity."""
    currency = order.currency
    return {
        'price_mac': order.price_mac,
        'price_trade': order.price_trade,
        'final_price': order.final_price,
        'currency': (currency.title_en or currency.title) if currency else '',
        'total_price': order.total_price,
    }


def order_price_text(prices):
    return ' / '.join(
        f'{label} {prices[key] if prices[key] is not None else "—"}'
        for key, label in (('price_mac', 'MAC'), ('price_trade', 'Trade'),
                           ('final_price', 'Final'), ('total_price', 'Order total'))
    ) + ' ' + prices['currency']


def order_price_columns(*, fa, existing=()):
    titles = ('قیمت MAC', 'قیمت بازرگانی', 'قیمت نهایی', 'ارز', 'مبلغ کل سفارش') if fa else (
        'MAC price', 'Trade price', 'Final price', 'Currency', 'Order total',
    )
    return [
        dict(name=name, title=title, visible=True, searchable=False, orderable=False)
        for name, title in zip(ORDER_PRICE_COLUMNS, titles) if name not in existing
    ]


def restricted_payment_request(params, user=None):
    """Reject explicit payment filters and forged DataTable columns before querying."""
    if params.get('q') in PAYMENT_FILTER_KEYS or any(
        params.get(key) for key in ('payment_filter', 'payment_start', 'payment_end')
    ):
        return True
    restricted = PAYMENT_COLUMNS | PRIVATE_ORDER_FIELDS | {
        'order_payment_items', 'total_paid', 'remaining_amount', 'pay_in_percent', 'payment_info',
        'total_payment_db', 'total_price_db', 'list_payment_items', 'list_order_currency_title',
        'order_brand_title', 'total_pay_percent', 'where_is_other_payment', 'can_gio',
        'payment_summary', 'payment_items', 'payments', 'payment_complete', 'payment_incomplete',
        'total_payment', 'total_payment_and_percent', 'payment_item', 'is_pay', 'pay_date', 'payer',
        'pay_receiver', 'payment_item_type', 'total_amount', 'payment_id', 'order_payment_items_id',
        'price_inquiry_result_id', '_price_inquiry_result', 'computed_price',
    }
    if not can_view_order_prices(user):
        restricted.update(set(ORDER_PRICE_COLUMNS) - {'currency'})
    if is_mac_price_viewer(user):
        restricted.add('has_customer_prepaid')
        if params.get('q') == 'has_customer_prepaid':
            return True
    for key, value in params.items():
        if key.startswith(('columns[', 'order[')) and key.endswith(('[name]', '[data]')):
            parts = str(value).split('__')
            if restricted.intersection(parts) or (len(parts) > 1 and set(ORDER_PRICE_COLUMNS).intersection(parts)):
                return True
    return False


# Ordered definitions from the original role-specific toolbar; superusers see their union.
ORDER_FILTER_LABELS = {
    'all': 'همه',
    'active': 'در جریان',
    'cancel_request': 'درخواست کنسلی',
    'gio_complete': 'gio کامل',
    'gio_incomplete': 'gio ناقص',
    'packing_complete': 'packing کامل',
    'packing_incomplete': 'packing ناقص',
    'payment_complete': 'payment کامل',
    'payment_incomplete': 'payment ناقص',
    'quantity_difference': 'تغییرات تعدادی',
    'need_sale_admin_confirmation': 'نیاز به تایید مدیر فروش',
    'has_error': 'خطا دارد',
    'pcb_item': 'pcb',
    'back': 'عودتی‌ها',
    'is_sample': 'نمونه‌ها',
    'is_force_order': 'سفارش فوری',
    'cancel_denied': 'رد کنسلی',
    'cancel': 'کنسل',
    'has_customer_prepaid': 'پیش‌پرداخت',
    'commitment_date_difference': 'اختلاف تاریخ تعهد',
    'duplicated_codes': 'کد مشابه',
    'my_orders': 'سفارشات من',
}
ROLE_FILTER_KEYS = {
    'trade': ('all', 'active', 'is_force_order', 'cancel_request', 'gio_complete', 'gio_incomplete', 'packing_complete', 'packing_incomplete', 'payment_complete', 'payment_incomplete', 'has_customer_prepaid',),
    'sales': ('all', 'quantity_difference', 'need_sale_admin_confirmation', 'has_error', 'pcb_item', 'back', 'is_sample', 'is_force_order', 'cancel_denied', 'cancel', 'has_customer_prepaid', 'duplicated_codes', 'my_orders',),
}


def visible_order_filters(user):
    keys = ORDER_FILTER_LABELS if getattr(user, 'is_superuser', False) else ROLE_FILTER_KEYS.get(getattr(user, 'base_group', None), ())
    if is_mac_price_viewer(user) and not can_view_order_payments(user):
        keys = [key for key in keys if key != 'has_customer_prepaid']
    return [(key, ORDER_FILTER_LABELS[key]) for key in keys]
