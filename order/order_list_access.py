"""Shared visibility policy for the order list and its payment tools."""

PAYMENT_COLUMNS = {'payment', 'future_payments', 'past_payments', 'total_price'}
PAYMENT_FILTER_KEYS = {'payment_complete', 'payment_incomplete'}
PRIVATE_ORDER_FIELDS = {
    'price', 'price_trade', 'price_mac', 'price_inquiry_result', 'static_price_inquiry_result',
    'buy_factors', 'order_report_data', 'brand',
}


def can_view_order_payments(user):
    return bool(getattr(user, 'is_superuser', False) or getattr(user, 'base_group', None) == 'trade')


def restricted_payment_request(params):
    """Reject explicit payment filters and forged DataTable columns before querying."""
    if params.get('q') in PAYMENT_FILTER_KEYS or any(
        params.get(key) for key in ('payment_filter', 'payment_start', 'payment_end')
    ):
        return True
    restricted = PAYMENT_COLUMNS | PRIVATE_ORDER_FIELDS | {
        'order_payment_items', 'total_paid', 'remaining_amount', 'pay_in_percent', 'payment_info',
        'total_payment_db', 'total_price_db', 'list_payment_items', 'list_order_currency_title',
        'order_brand_title', 'final_price',
    }
    return any(
        key.startswith(('columns[', 'order[')) and key.endswith(('[name]', '[data]'))
        and str(value).split('__', 1)[0] in restricted
        for key, value in params.items()
    )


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
    return [(key, ORDER_FILTER_LABELS[key]) for key in keys]
