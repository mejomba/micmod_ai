import jdatetime
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.core.validators import RegexValidator, MinValueValidator
from django.db.models import Sum, ExpressionWrapper, F, FloatField, Count
from django.utils import timezone
from django.utils.formats import number_format
from django.utils.safestring import mark_safe
import datetime

from accounts.models import User
from django.conf import settings
from micmod_base.base import Currency
from core.models import BaseModel, BaseModeWF, BaseManager, BaseModel2, AbsBaseModel, FiscalYearRef
from extra_data.models import Brand, Item, Customer, WH
from inquiry.models import Supplier, PriceInquiryResult
# from factor.models import FactorItem
from micmod_base.models import QuotationItem, CustomerRequestItem, Quotation
from sepidar.api_call import SepidarApiCall
from translator import get_text as _
from workflow.models import WorkFlow
from tools import const



class SchedulingSavedView(models.Model):
    """Private, versioned filter preferences, never stored report results."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name='scheduling_saved_views')
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=10, choices=[
        ('order', 'Order'), ('packing', 'Packing'), ('invoice', 'Invoice supply')])
    schema_version = models.PositiveSmallIntegerField(default=1)
    filters = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name', 'pk']
        constraints = [
            models.UniqueConstraint(fields=['owner', 'name'], name='ord_saved_view_owner_name'),
        ]


class OrderAllocationEvent(models.Model):
    """Append-only DB evidence for allocation changes, not a forecast.

    IDs are intentionally not foreign keys: deleting an operational row must
    not delete or alter its historical evidence. recorded_at is the database
    write timestamp, not a claimed commit timestamp or a historical date.
    """
    kind = models.CharField(max_length=16, choices=[
        ('order', 'Order'), ('gio', 'GIO'), ('packing', 'Packing'),
        ('gio_item', 'GIO item'), ('packing_item', 'Packing item'),
    ])
    subject_id = models.PositiveBigIntegerField()
    operation = models.CharField(max_length=6, choices=[
        ('INSERT', 'Insert'), ('UPDATE', 'Update'), ('DELETE', 'Delete'),
    ])
    old_order_id = models.PositiveBigIntegerField(null=True, blank=True)
    new_order_id = models.PositiveBigIntegerField(null=True, blank=True)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    recorded_at = models.DateTimeField(default=timezone.now, editable=False)
    transaction_id = models.CharField(max_length=32)

    class Meta:
        indexes = [
            models.Index(fields=['kind', 'subject_id', 'id'], name='ord_alloc_subject_idx'),
            models.Index(fields=['old_order_id', 'id'], name='ord_alloc_old_order_idx'),
            models.Index(fields=['new_order_id', 'id'], name='ord_alloc_new_order_idx'),
        ]
        ordering = ['id']


class SepidarOrderDocument(models.Model):
    """
    << data format >>
    data = {
        "payment": [{
            "id": 111,
            "sepidar": [
                {
                    "credit_debit": {
                        "id": 123541,
                        "number": 44521
                    },
                    "credit_debit_2": {
                        "id": 123541,
                        "number": 44521
                    },
                    "voucher": {
                        "id": 123541,
                        "number": 44521
                    }
                }
            ],
            "general": {"id": 45, "row_id": 2, "quantity": 200, "amount": 200, "currency": "usd"}
        }],
        "gio": [{
            "id": 111,
            "sepidar": [
                {
                    "purchase_invoice": {
                        "number": 13, "id": 1142, "quantity": 400,
                        "price": 0.8, "currency": 'rmb'
                    },
                    "before_central_wh_receipt": {
                        "id": 44123,
                        "number": 123,
                    },
                    "voucher": {
                        "id": 1236652,
                        "number": 12521
                    }
                }
            ],
            "general": {"id": 45, "row_id": 2, "quantity": 200}
        }],
        "packing": [{
            "id": 111,
            "sepidar": [
                {
                    "wh_delivery": {
                        "id": 1,
                        "number": 1,
                        "quantity": 200
                    },
                    "wh_receipt": {
                        "id": 1,
                        "number": 1,
                        "quantity": 200
                    }
                }
            ],
            "general": {"id": 45, "row_id": 2, "quantity": 200}
        }]
    }
    """
    data = models.JSONField(null=True, blank=True)
    order = models.OneToOneField("Order", on_delete=models.DO_NOTHING, related_name='sepidar_document', null=True, blank=True)

    @staticmethod
    def get_format():
        return {
            "payment": {
                "sepidar": [
                    {
                        "credit_debit": {
                            "id": 123541,
                            "number": 44521
                        },
                        "credit_debit_2": {
                            "id": 123541,
                            "number": 44521
                        },
                        "voucher": {
                            "id": 123541,
                            "number": 44521
                        }
                    }
                ],
                "general": {"id": 45, "row_id": 2, "quantity": 200, "amount": 200, "currency": "usd"}
            },
            "gio": {
                "sepidar": [
                    {
                        "purchase_invoice": {
                            "number": 13, "id": 1142, "quantity": 400,
                            "price": 0.8, "currency": 'rmb'
                        },
                        "before_central_wh_receipt": {
                            "id": 44123,
                            "number": 123,
                        },
                        "voucher": {
                            "id": 1236652,
                            "number": 12521
                        }
                    }
                ],
                "general": {"id": 45, "row_id": 2, "quantity": 200}
            },
            "packing": {
                "sepidar": [
                    {
                        "wh_delivery": {
                            "id": 1,
                            "number": 1,
                            "quantity": 200
                        },
                        "wh_receipt": {
                            "id": 1,
                            "number": 1,
                            "quantity": 200
                        }
                    }
                ],
                "general": {"id": 45, "row_id": 2, "quantity": 200}
            }
        }


class Order(BaseModeWF):
    final_quantity_db = models.FloatField(null=True, blank=True)
    version = models.PositiveIntegerField(default=0)
    number = models.PositiveIntegerField(null=True, blank=True)
    year = models.PositiveIntegerField(null=True, blank=True)
    # SALES #######################################
    customer_party_id = models.ForeignKey(Customer, verbose_name=_('party_id'), null=True, blank=True,
                                          to_field='sepidar_party_id', on_delete=models.DO_NOTHING,
                                          db_column='customer_party_id')
    ORDER_STATUS = [('1', _("draft")), ('2', _("started")), ('3', _("co-conf")), ('4', _("supp-sent")), ('5', _("sup-conf")),
                    ('6', _("pre-paid")), ('7', _("gio")), ('8', _("has-packing")), ('9', _("partial-arrived")),
                    ('10', _("total-arrived")), ('11', _("has-error")), ('12', _("completed")), ('13', _("canceled")), ]
    TRANSPORTATION_CHOICE = [("express", "express"), ("air", "air"), ("sea", "sea"), ("road", "road"), ("rail", "rail"), ]
    BUY_OPERATOR_CHOICE = (("me", _("me")), ("mac", _("mac")), ("luise", _("luise")))
    PAY_OPERATOR_CHOICE = (("mac", _("mac")), ("luise", _("luise")), ("iranpaid", _("iranpaid")))

    buy_operator = models.CharField(verbose_name=_('buy_operator'), null=True, blank=True, choices=BUY_OPERATOR_CHOICE)
    buy_operator_date = models.DateTimeField(null=True, blank=True)
    pay_operator = models.CharField(verbose_name=_('pay_operator'), null=True, blank=True, choices=PAY_OPERATOR_CHOICE)
    pay_operator_date = models.DateTimeField(null=True, blank=True)

    is_bazar = models.BooleanField(_('is_bazar'), default=False)
    is_wh = models.BooleanField(_('is_wh'), default=False)
    ORDER_TYPE_CHOICE = [("china", _("china")), ("hong-kong", _("hong-kong")), ]
    order_title = models.CharField(max_length=255, blank=True, null=True)
    order_number = models.CharField(max_length=255, blank=True, null=True)
    item = models.ForeignKey(Item, on_delete=models.DO_NOTHING, null=True)
    # Filled explicitly by Trade; no default or Item.brand backfill.
    brand = models.ForeignKey(
        Brand, on_delete=models.PROTECT, related_name='orders_with_brand',
        null=True, blank=True, verbose_name='Brand',
    )
    sales_admin_cancel = models.BooleanField(_('sales_admin_cancel'), default=False)
    has_customer_prepaid = models.BooleanField(_('has_customer_prepaid'), default=False)
    transportation_method = models.CharField(_('transportation_method'), max_length=64, choices=TRANSPORTATION_CHOICE,
                                             default='air', null=True, blank=True)
    commitment_date_to_customer = models.DateField(_('commitment_date_to_customer'), null=True, blank=True)
    quantity = models.FloatField(_('quantity'), default=0)
    description_sale = models.TextField(_('description_sale'), null=True, blank=True)
    order_type = models.CharField(_('order_type'), max_length=64, choices=ORDER_TYPE_CHOICE, default='china',
                                  null=True, blank=True)
    price = models.FloatField(_("order_final_price"), null=True, blank=True, help_text='قیمت نهایی (در صورت وجود تضاد در قیمت)')

    # TRADE #######################################
    item_trade = models.ForeignKey(Item, on_delete=models.DO_NOTHING, related_name='item_trade', null=True,
                                   blank=True)  # Todo autocomplete with select2 search
    quantity_trade = models.FloatField(_('quantity_trade'), null=True, blank=True)
    po_number_trade = models.CharField(_("po_number_trade"), max_length=255, null=True, blank=True)
    supplier_trade = models.ForeignKey(Supplier, verbose_name=_('supplier'), null=True, blank=True,
                                       on_delete=models.DO_NOTHING, related_name='supplier_trade_set')
    price_trade = models.FloatField(_("price_trade"), null=True, blank=True)
    description_trade = models.TextField(_('description_trade'), null=True, blank=True)
    apply_mac = models.BooleanField(_('apply_mac'), default=False)
    mohandes_confirmation = models.BooleanField(_("mohandes_confirmation"), default=False)
    trade_commitment_date = models.DateField(_('trade_commitment_date'), null=True, blank=True)
    production_lead_time = models.PositiveSmallIntegerField(_('production_lead_time'), null=True, blank=True)
    trade_lock_order = models.BooleanField(_('trade_lock_order'), default=False)

    # MAC #######################################
    supplier_mac = models.ForeignKey(Supplier, verbose_name=_('supplier'), null=True, blank=True,
                                     on_delete=models.DO_NOTHING, related_name='supplier_mac_set')
    price_mac = models.FloatField(_("price_mac"), null=True, blank=True)
    part_number_mac = models.CharField(_("part_number_mac"), null=True, blank=True)
    po_number_mac = models.CharField(_("po_number_mac"), max_length=255, null=True, blank=True)
    quantity_mac = models.FloatField(_('quantity_mac'), default=0, null=True, blank=True)
    description_mac = models.TextField(_('description_trade'), null=True, blank=True)

    sales_admin_confirmation = models.BooleanField(_("sales_admin_confirmation"), default=False)
    cancel = models.BooleanField(_("cancel"), default=False)
    is_over = models.BooleanField(_('is_over'), default=False)
    qi = models.ForeignKey(QuotationItem, on_delete=models.DO_NOTHING, null=True, blank=True)
    currency = models.ForeignKey(Currency, on_delete=models.DO_NOTHING, related_name='currency_ref', null=True, blank=True)
    order_m2m = models.ManyToManyField('self', through='OrderOrder', related_name='order_items',
                                       null=True, blank=True, verbose_name=_('OrderOrder'))
    customer_request_item = models.ForeignKey(CustomerRequestItem, on_delete=models.DO_NOTHING, null=True, blank=True,
                                              related_name='customer_order_items')
    buy_factors = models.JSONField(verbose_name=_("buy_factor"), default=list, null=True, blank=True)
    buy_factor_quantity_in_sepidar = models.FloatField(verbose_name=_('buy_factor_quantity_in_sepidar'), null=True, blank=True)
    order_report_data = models.JSONField(null=True, blank=True)
    sepidar_wh_code = models.IntegerField(null=True, blank=True)
    receipt_in_wh = models.BooleanField(default=False)
    price_inquiry_result = models.ForeignKey(PriceInquiryResult, on_delete=models.DO_NOTHING, related_name='orders', verbose_name='inquiry', null=True, blank=True)
    static_price_inquiry_result = models.FloatField(verbose_name='static_inquiry', null=True, blank=True)
    is_kasri = models.BooleanField(default=False, verbose_name=_('is_kasri'))
    is_sample = models.BooleanField(default=False, verbose_name=_('is_sample'))
    is_force_order = models.BooleanField(default=False, verbose_name=_('is_force_order'))
    trade_user = models.ForeignKey(User, on_delete=models.DO_NOTHING, limit_choices_to={'groups__name': 'trade_user'}, related_name='order_trade_user', null=True, blank=True)
    cancel_check = models.BooleanField(default=False, verbose_name=_('cancel_check'))

    @property
    def trade_work_day(self):
        today_tehran = timezone.localtime(timezone.now()).date()

        # زمان هدف: ساعت 16:00:00 امروز در تهران
        target_time_naive = datetime.datetime.combine(today_tehran, datetime.time(16, 0, 0))
        target_time_aware = timezone.make_aware(target_time_naive, timezone.get_current_timezone())

        last_work_flow = self.last_work_flow
        if last_work_flow and last_work_flow.current_state_name == 'تایید بازرگانی' and last_work_flow.created_date >= target_time_aware:
            return 'فردا'
        else:
            return '-'

    @property
    def commitment_date_difference(self):
        if self.trade_commitment_date and self.commitment_date_to_customer:
            time_difference = self.trade_commitment_date - self.commitment_date_to_customer
        else:
            return None

        diff_in_days = time_difference.days

        if diff_in_days < 0:
            return mark_safe(f'<span class="text-success">{abs(diff_in_days)} روز زودتر </span>')
        elif diff_in_days > 0:
            return f'<span class="text-danger">{diff_in_days} روز دیرتر </span>'

        return diff_in_days

    @property
    def final_purchase_group(self):
        try:
            return self.final_item.purchase_group.title
        except Exception as e:
            return

    @property
    def final_weight(self):
        try:
            return self.final_item.weight
        except Exception as e:
            return 0

    @property
    def final_total_weight(self):
        try:
            return round(self.final_weight * self.final_quantity, 4)
        except Exception as e:
            return 0

    @property
    def _weight(self):
        try:
            weight = self.final_weight
            return mark_safe(f'{weight} - <u>{weight * self.final_quantity}</u>')
        except Exception as e:
            return 'error'

    @property
    def _item(self):
        return f'{self.item.sku}: {self.item.part_number}'

    @property
    def _item_trade(self):
        return f'{self.item_trade.sku}: {self.item_trade.part_number}'

    @property
    def _item_mac(self):
        return f'{self.item_mac.sku}: {self.item_mac.part_number}'

    @property
    def display_name(self):
        return f'{self.creator_user} - ID:{self.pk}'
        if self.final_item:
            return f'{self.pk} -- {self.final_item.part_number}'
        else:
            return f'{self.pk}'
        return Order.sepidar_wh_map.get(self.sepidar_wh_code)

    def __str__(self):
        if self.final_item:
            return f'{self.pk} -- {self.final_item.part_number}'
        else:
            return f'{self.pk}'
        return f'{self.pk} -- {self.last_work_flow.current_state_name} -- {self.quantity} / {self.remaining_quantity}'

    def is_other_orders_available(self):
        illegal_order_ids = [x.order_rel.pk for x in self.order_base_items.all()] if self.pk else []
        illegal_order_ids.append(self.pk)
        return True
        return self.__class__.objects.filter(item=self.item).exclude(pk__in=illegal_order_ids).exists()

    @property
    def sepidar_wh_quantity(self):
        if not hasattr(self, 'oo'):
            return None
        """ WARN__: this function has massive execution time"""
        yaer = 1404
        year = jdatetime.date.today().year
        res = []
        stock_qty_api = SepidarApiCall.get_stock_quantity([self.item.sepidar_id_0], year) if self.is_wh else {}
        api_res = stock_qty_api.get('res')
        if api_res:
            for name_code, stock_qty in api_res.items():
                if stock_qty:
                    sepidar_wh_name = name_code[0]  # re.search(r'(.*)\(code.*\)', code).group(1)
                    sepidar_wh_code = name_code[1]  # re.search(r'(code: (\d+))', code).group(2)
                    # todo get wh__order from db, show reserve and stock_quantity
                    if self.oo.sepidar_wh_code == sepidar_wh_code:
                        quantity_sum = self.item.reserved_count_in_portal(sepidar_wh_code)
                        if stock_qty.is_integer():
                            qty = int(stock_qty)
                            if qty - quantity_sum < 0:
                                res.append(f'☑️ {sepidar_wh_name} (کل:{qty:,}) - (آزاد: منفی{int(abs(qty - quantity_sum)):,})')#, int(qty - quantity_sum))
                            else:
                                res.append(f'☑️ {sepidar_wh_name} (کل:{qty:,}) - (آزاد:{int(qty - quantity_sum):,})')
                        else:
                            qty = stock_qty
                            res.append((f'wh__{sepidar_wh_code}', f'☑️ {sepidar_wh_name} {stock_qty}'))

        for o in self.item.order_set.filter(cancel=False).order_by('-quantity'):
            if o.cancel:
                for oo in o.order_base_items.all():
                    if oo.sepidar_wh_code:
                        res.append(
                            ((f'wh__{oo.sepidar_wh_code}__{o.pk}'), f"رزرو انبار {o.pk} ام ({oo.quantity:0.20g})"))
                    else:
                        remaining_quantity = o.remaining_quantity
                        if remaining_quantity > 0:
                            res.append(f"🧺 {o.last_work_flow.current_state_name} ({o.final_quantity:0.20g} کل) - (آزاد {remaining_quantity:0.20g})")
            else:
                remaining_quantity = o.remaining_quantity
                if remaining_quantity > 0:
                    res.append(f"🧺 {o.last_work_flow.current_state_name} (کل {o.final_quantity:0.20g}) - (آزاد {remaining_quantity:0.20g})  🕘 {o.estimate_arrive_at}")

        if not res:
            return None

        return res[0]

    @property
    def sepidar_wh_item_pair_quantity(self):
        if not hasattr(self, 'oo'):
            return None
        """ WARN__: this function has massive execution time"""
        year = jdatetime.date.today().year
        stock_qty_api = SepidarApiCall.get_stock_item_pair_quantity([self.item.sepidar_id_0], self.oo.sepidar_wh_code, year)
        if stock_qty_api:
            if stock_qty_api.get('results'):
                return stock_qty_api.get('results')[0].get('quantity')

        return None


    @property
    def order_text_in_factor(self):
        text = f'{self.last_work_flow.current_state_name}'
        return text

    @property
    def where_is_other_payment(self):
        return [{'payment': x.payment.pk, 'total_amount': x.total_amount, 'currency': x.payment.currency.title_en if x.payment.currency else None} for x in self.order_payment_items.all() if x.payment]

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):
        self.final_quantity_db = self.final_quantity
        import jdatetime
        if self.pk is None:
            self.version = 1
            year = str(jdatetime.date.today().year - 1400).zfill(2)
            if not self.is_bazar and not self.is_wh:
                try:
                    last_number = self.__class__.objects.exclude(number__isnull=True).latest('number').number or 0
                    self.order_number = f'A{year}-{last_number + 1}'
                    self.number = last_number + 1
                except self.__class__.DoesNotExist:
                    # An empty order table is normal (e.g. the first order).
                    last_number = 0
                    self.order_number = f'A{year}-{last_number + 1}'
                    self.number = last_number + 1
        else:
            try:
                self.version += 1
            except Exception as e:
                pass

        if self.item_trade is None:
            self.item_trade = self.item

        # self.static_price_inquiry_result = getattr(self.price_inquiry_result, 'price', None)
        return super().save(force_insert=False, force_update=False, using=None, update_fields=None)

    @classmethod
    def get_qs(cls, request, lst=False, groups_list=None):
        q = request.POST.get('q')
        qs = cls.objects.get_access_object(request.user, q=q, lst=lst, groups_list=groups_list)
        return qs

    @property
    def total_price(self):
        total_price = self.final_price * self.final_quantity
        return total_price

    @property
    def final_price(self):
        # issues 295
        """ calculate effective price for order"""
        price = self.price or self.price_mac or self.price_trade or 0
        return price

    @property
    def final_discount(self):
        discount = (self.price_mac or self.price_trade or 0) - self.final_price
        if discount > 0:
            return discount
        return 0

    @property
    def final_addition(self):
        return 0

    @property
    def final_quantity(self):
        quantity = self.quantity_mac or self.quantity_trade or self.quantity or 0
        return quantity

    @property
    def _final_quantity(self):
        decimal_pos = 0
        qty = self.final_quantity
        if qty.imag:
            decimal_pos = 2
        return f'{number_format(value=qty, decimal_pos=decimal_pos, use_l10n=True, force_grouping=True)}'

    @property
    def _price_inquiry_result(self):
        try:
            return mark_safe(f'{self.price_inquiry_result.supplier} {self.price_inquiry_result.price} {self.price_inquiry_result.currency_type.title_en}')
        except Exception as e:
            return '---'

    @property
    def _description_sale(self):
        return self.description_sale

    @property
    def total_paid(self):
        s = 0
        for payment in self.order_payment_items.all():
            s += payment.total_amount
        return s

    @property
    def remaining_amount(self):
        return self.total_price - self.total_paid

    @property
    def payment_info(self):
        total_price = self.total_price

        total_pay = self.order_payment_items.aggregate(
            total_pay=Sum("total_amount")
        )["total_pay"]

        pay_in_percent = (
            (total_pay or 0) / total_price * 100
            if total_price != 0
            else 0
        )

        return int(pay_in_percent), total_pay, total_price, False

    @property
    def gio_info(self):
        final_quantity = self.final_quantity
        total_arrived = total_arrived_in_percent = is_complete = None  # Define is_complete
        total_arrived, total_arrived_in_percent = self.gio_items.aggregate(
            total_arrived=Sum("quantity"),
            total_arrived_in_precent=Sum("quantity") / final_quantity * 100
        ).values()

        return int(total_arrived_in_percent or 0), int(total_arrived or 0), final_quantity, is_complete

    def validate_for_gio(self, quantity, gio_obj):
        if self.gio_items.filter(gio=gio_obj, is_deleted=False).exists():
            return False, f'duplicate order {self.order_number} in gio {gio_obj.pk}'

        total_arrived_in_percent, total_arrived, final_quantity, is_complete = self.gio_info
        if is_complete:
            return False, f'order {self.order_number} complete in GIO {list(self.gio_items.values_list("id", flat=True))} {final_quantity - total_arrived} available for GIO'
        if (quantity + total_arrived) > self.final_quantity:
            return False, f'{total_arrived} of order {self.order_number} receipt in GIO {list(self.gio_items.values_list("gio_id", flat=True))} {final_quantity - total_arrived} available for GIO'

        return True, ''

    def packing_available_quantity(self, exclude_packing_item=None):
        """
        Return the maximum quantity that can currently be assigned to Packing.

        When editing an existing PackingItem, exclude that row from the already
        packed quantity so its current allocation becomes available to itself.
        """
        gio_quantity = self.gio_items.filter(
            is_deleted=False
        ).aggregate(total=Sum('quantity'))['total'] or 0

        packed_qs = self.packing_item_order.filter(is_deleted=False)
        if exclude_packing_item is not None:
            exclude_pk = getattr(exclude_packing_item, 'pk', exclude_packing_item)
            if exclude_pk:
                packed_qs = packed_qs.exclude(pk=exclude_pk)

        packed_quantity = packed_qs.aggregate(total=Sum('quantity'))['total'] or 0
        final_quantity = float(self.final_quantity or 0)
        packable_gio = min(final_quantity, float(gio_quantity or 0))

        return max(
            packable_gio - float(packed_quantity or 0),
            0,
        )

    def validate_for_packing(self, quantity, packing_obj=None, packing_item_obj=None):
        """
        Packing can only consume quantities that have already been GIO'd and
        have not been consumed by previous active PackingItems.
        """
        try:
            requested_quantity = float(quantity or 0)
        except (TypeError, ValueError):
            return False, 'تعداد وارد شده برای پکینگ معتبر نیست.'

        if requested_quantity <= 0:
            return False, 'تعداد پکینگ باید بیشتر از صفر باشد.'

        gio_quantity = self.gio_items.filter(
            is_deleted=False
        ).aggregate(total=Sum('quantity'))['total'] or 0

        packed_qs = self.packing_item_order.filter(is_deleted=False)
        if packing_item_obj is not None:
            exclude_pk = getattr(packing_item_obj, 'pk', packing_item_obj)
            if exclude_pk:
                packed_qs = packed_qs.exclude(pk=exclude_pk)

        packed_quantity = packed_qs.aggregate(total=Sum('quantity'))['total'] or 0
        available_for_packing = self.packing_available_quantity(
            exclude_packing_item=packing_item_obj,
        )

        if requested_quantity > available_for_packing + 0.000001:
            return False, (
                f'حداکثر تعداد قابل استفاده از سفارش {self.order_number or self.pk} '
                f'در پکینگ {available_for_packing:0.20g} است. '
                f'(GIO: {float(gio_quantity or 0):0.20g} / '
                f'Packing قبلی: {float(packed_quantity or 0):0.20g})'
            )

        return True, ''


    @property
    def packing_info(self):
        final_quantity = self.final_quantity
        if self.is_bazar:
            return final_quantity, final_quantity, final_quantity
        total_arrived_wh = total_arrived_wh_in_percent = 0
        x = []
        if self.cancel:
            for oo in self.order_base_items.all():
                if oo.sepidar_wh_code:
                    total_arrived_wh += oo.quantity
                else:
                    arrived_wh, arrived_wh_in_percent = oo.order_rel.packing_item_order.filter().aggregate(
                    total_arrived_wh=Sum("wh_receipt_quantity"),
                    total_arrived_wh_in_precent=Sum("wh_receipt_quantity") / self.final_quantity * 100).values()

                    total_arrived_wh += (arrived_wh or 0)
                    total_arrived_wh_in_percent += (arrived_wh_in_percent or 0)
            return int(total_arrived_wh_in_percent or 0), int(total_arrived_wh or 0), final_quantity

        total_arrived_wh, total_arrived_wh_in_percent = self.packing_item_order.filter().aggregate(
            total_arrived_wh=Sum("wh_receipt_quantity"),
            total_arrived_wh_in_precent=Sum("wh_receipt_quantity")/self.final_quantity*100).values()
        return int(total_arrived_wh_in_percent or 0), int(total_arrived_wh or 0), final_quantity

    @property
    def is_all_arrival(self):
        _, in_wh, final_quantity = self.packing_info
        if in_wh == final_quantity:
            return True
        return False

    @property
    def is_partial_arrival(self):
        _, in_wh, final_quantity = self.packing_info
        return 0 < in_wh < final_quantity

    @property
    def final_po_number(self):
        return self.po_number_trade

    @property
    def final_supplier(self):
        if self.supplier_mac:
            return self.supplier_mac
        elif self.supplier_trade:
            return self.supplier_trade

    @property
    def final_item(self):
        if self.item_trade:
            return self.item_trade
        else:
            return self.item

    @property
    def _final_item(self):
        """property for use in template show item and part_number"""
        return f'{self.final_item}: {self.final_item.part_number}'

    @property
    def computed_price(self):
        return self.price_trade

    def total_pay_percent(self):
        x = (self.total_paid / self.total_price) * 100
        return int(x)

    @property
    def needed_qty(self):
        s = self.total_supply_qty - self.quantity
        return abs(s)

    @property
    def total_supply_qty(self):
        s = self.order_base_items.aggregate(total=Sum('quantity'))['total'] or 0
        return s

    def description(self):
        sepidar_wh = None
        order = None
        if self.cancel:
            s = 0
            # supplied_quantity = self.order_base_items.all().annotate(
            #     s=Sum('quantity'), calculated_difference=ExpressionWrapper(F('s') - self.quantity, output_field=FloatField()))
            for oo in self.order_base_items.all():
                s += oo.quantity
                if oo.sepidar_wh_code:
                    sepidar_wh = True
                else:
                    order = True
            x = s - self.quantity
            if x < 0:
                return f'نیاز به {abs(x)} عدد  برای تامین کامل'
            else:
                return ''

        return ''
        return 'تامین کامل'

        # remaining_quantity = self.remaining_quantity
        # if remaining_quantity < 0:
        #     return f'نیاز به {abs(remaining_quantity)} عدد برای تامین کامل'
        # f'ظرفیت سفارش {self.quantity}'
        # return f'{self.pk} -- {self.order_title} -- {self.quantity} / {self.remaining_quantity}'
    
    @classmethod
    def get_qs_count(cls, user):
        return 0

    @classmethod
    def create_with_rel(cls, data_base=None, o2=None, factor_item=None, sepidar_wh_code=None, is_wh=False):
        if not data_base:
            data_base = {
                "order_title": "خودکار توسط سیستم",
                # "status": "1",
                "item": factor_item.goods_code, #qi.goods_code_fk,
                "production_lead_time": 5,  # TODO self.qi.lead_time,
                "quantity": factor_item.quantity,
                "cancel": True if o2 else False,
                "is_over": False,
                "qi": factor_item.qi,
                "creator_user": factor_item.extra_data.request.user,
                "editor_user": factor_item.extra_data.request.user,
                'is_bazar': factor_item.is_bazar,
                'is_wh': is_wh,
                'commitment_date_to_customer': factor_item.qi.supply_date,
                'transportation_method': factor_item.qi.get_price_method_type,
                'sepidar_wh_code': sepidar_wh_code
            }
        o1 = cls.objects.create(**data_base)
        flow_data = {
            "wf_status": 5,  # first draft
            "action": 'ایجاد خودکار',
            "flow_name": 'سفارش',
            "state": const.WF__ORDER__FIRST_STATE,
            "wf_description": const.WF__ORDER__FIRST_WF_DESCRIPTION,
            "belong_to_group": 'sales_user',
            "object_id": o1.pk,
            "content_type": ContentType.objects.get_for_model(o1),
            "creator_user": data_base.get('creator_user'),
            "editor_user": data_base.get('editor_user'),
            "from_user": data_base.get('creator_user'),
            "to_user": data_base.get('creator_user'), # get_user_model().objects.filter(groups__name='order_admin').first(),
            "current_state_name": const.WF__ORDER__FIRST_CURRENT_STATE_NAME,
        }
        wf = WorkFlow.objects.create(**flow_data)

        o1.last_work_flow = wf
        oo = None
        if o2 is not None:
            factor_item.supply_locations = o1
            # o1.cancel = True
            remaining_quantity = o2.remaining_quantity
            oo = OrderOrder.objects.create(order_base=o1, order_rel=o2, quantity=min(factor_item.quantity, o1.quantity, remaining_quantity, factor_item.reserve_count),
                                           sepidar_wh_code=sepidar_wh_code, creator_user=factor_item.creator_user, editor_user=factor_item.creator_user,
                                           item=o1.item)
        o1.extra_data.request = factor_item.extra_data.request
        o1.save()
        return o1, oo

    @property
    def remaining_quantity(self):
        total_consumed_count = 0
        total_count = self.final_quantity
        # if self.cancel:
        #     total_count = 0
        #     for oo in self.order_m2m.all():
        #         total_count += oo.quantity

        for fi in self.factor_items.all():
            total_consumed_count += fi.quantity
        for oo in self.order_rel_items.all():
            total_consumed_count += oo.quantity
        return total_count - total_consumed_count

    @property
    def estimate_arrive_at(self):
        from django.utils import safestring
        return "-"

    @property
    def order_method(self):
        if self.is_wh:
            return 'رزرو انبار'
        if self.is_bazar:
            return 'سفارش بازار'
        if not self.is_bazar and not self.is_wh:
            return 'سفارش خارجی'

    @property
    def select2_placeholder(self):
        return f'{self.pk} - {self.final_item} - {self.final_item.part_number}'

    sepidar_wh_map = {
        2: "انبار مركزي",
        5: "انبار اوليه فروشگاه",
        15: "ويترين",
        19: "انبار فروشگاه",
        22: "انبار توليد",
        23: "انبار موقت",
        24: "انبار سايت",
        25: "shenzen",
        26: "انباري",
        27: "leadtime",
        28: "گمرك",
        29: "انبار 19",
        30: "انبار فني",
        32: "انبار سوختي گمرك",
        33: "hogkog majazi",
        34: "انبار طبقه 3",
        35: "گمرك مجازي",
        37: "انبار اماني",
        40: "انبار 5",
        42: "انبار كالاي معيوب",
        44: "انبار اماني سايت",
        45: "HONGKONG",
        50: "انبار رزرو 2",
        51: "انبار رزرو 1",
        53: "انبار رزرو 3",
        54: "انبار رزرو 4",
        55: "انبار ورامين",
        56: "انبار رزرو ماركت",
        57: "انبار رزرو رايكا",
        58: "انبار رزرو JRC",
        59: "انبار مركزي 2",
        60: "انبار رزرو خانم مرادي",
        61: "انبار نمونه",
        62: "انبار قرنطينه",
        63: "انبار بازار",
        64: "انبار مرجوعي مشتري خاص",
        65: "انبار بازرگاني(غير قابل فروش)",
        69: "انبار رزرو 5",
        70: "انبار اصفهان",
        73: "انبار رسالت",
        74: "انبار رسالت رزرو 1",
        75: "انبار رسالت رزرو 2",
        76: "انبار رسالت رزرو 3",
        77: "انبار رسالت رزرو 4",
        78: "انبار رسالت رزرو 5",
        79: "انبار رسالت معيوب",
        80: "انبار توليد آقاي پاكدل",
        81: "انبار مجازي مرصوص",
        82: "انبار توليد PCB",
        83: "انبار محصول  PCB",
        84: "انبار رزرو 6",
        85: "انبار رسالت رزرو 6",
        87: "انبار آذين",
        88: "انبار مواد اوليه ايروان",
        89: "انبار محصول ايروان",
        90: "انبار کالای بین راهی لوئیز",
        91: "انبار کالای بین راهی ایران",
        92: "انبار آقای هادی رفیع اصفهان",
        93: "انبار توليد E -100 شرکت ارميا",
        96: "تولید main ermiya",
        97: "تولید DEAILER ارمیا",
        98: "انبار پيام پرداز BLUE KEYA 2.5",
        99: "انبار پيام پرداز Silver Oil Keya 2.5",
    }

    @property
    def get_wh_name(self):
        name = self.sepidar_wh_map.get(self.sepidar_wh_code)
        if not name:
            name = 'سفارش'
        return name


class DelayReasonText(models.Model):
    title = models.CharField(max_length=255, unique=True)


class OrderDelayReason(AbsBaseModel):
    order = models.ForeignKey(Order, on_delete=models.DO_NOTHING, related_name='delay_reason', verbose_name=_('order'))
    quantity = models.FloatField(null=True, blank=True, verbose_name=_('quantity'))
    reason = models.ForeignKey(DelayReasonText, on_delete=models.DO_NOTHING, related_name='delays', verbose_name=_('reason'))
    start = models.BooleanField(default=False, verbose_name=_('start'))
    start_date = models.DateTimeField(verbose_name=_('start_date'))
    end = models.BooleanField(default=False, verbose_name=_('end'))
    end_date = models.DateTimeField(null=True, blank=True, verbose_name=_('end_date'))
    actor = models.ForeignKey(get_user_model(), on_delete=models.DO_NOTHING, verbose_name=_('actor'))
    description = models.TextField(max_length=2000, null=True, verbose_name=_('description'))


class OrderBazar(BaseModeWF):
    order_title = models.CharField(max_length=255, blank=True, null=True)
    number = models.IntegerField(blank=True, null=True)
    order_number = models.CharField(max_length=16, blank=True, null=True)
    item = models.ForeignKey(Item, on_delete=models.DO_NOTHING, null=True)
    cancel = models.BooleanField(_('sales_admin_cancel'), default=False)
    quantity = models.FloatField(default=0)  # ⬅ ضروری
    price = models.FloatField(null=True, blank=True)  # اگر قیمت پیشنهادی دارید
    is_over = models.BooleanField(default=False)  # ⬅ lifecycle
    receipt_in_wh = models.BooleanField(default=False)  # ⬅ هنگام تحویل به انبار
    sepidar_wh_code = models.IntegerField(null=True, blank=True)  # ⬅ کد انبار مقصد
    supplier = models.CharField(max_length=255, blank=True, null=True)  # اختیاری
    buy_factors = models.JSONField(verbose_name=_("buy_factor"), default=list, null=True, blank=True)
    buy_factor_quantity_in_sepidar = models.FloatField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):
        import jdatetime
        if self.pk is None:
            self.version = 1
            year = str(jdatetime.date.today().year - 1400).zfill(2)
            try:
                last_number = self.__class__.objects.full_queryset().exclude(number__isnull=True).latest('number').number or 0
                self.order_number = f'B{year}-{last_number + 1}'
                self.number = last_number + 1
            except Exception as e:
                last_number = 0
                self.order_number = f'B{year}-{last_number + 1}'
                self.number = last_number + 1
                print(e)
        else:
            try:
                self.version += 1
            except Exception as e:
                pass

        return super().save(force_insert=False, force_update=False, using=None, update_fields=None)

    @property
    def display_name(self):
        return f'{self.creator_user} - ID:{self.pk}'


class WhReserve(BaseModel2):
    quantity = models.FloatField()
    sepidar_wh_code = models.IntegerField()
    item = models.ForeignKey(Item, on_delete=models.DO_NOTHING)
    cancel = models.BooleanField(default=False)

    @property
    def display_name(self):
        return f'{Order.sepidar_wh_map.get(self.sepidar_wh_code)} - ID: {self.pk}'


class OrderOrder(BaseModel):
    sepidar_wh_map = {
        2: "انبار مركزي",
        5: "انبار اوليه فروشگاه",
        15: "ويترين",
        19: "انبار فروشگاه",
        22: "انبار توليد",
        23: "انبار موقت",
        24: "انبار سايت",
        25: "shenzen",
        26: "انباري",
        27: "leadtime",
        28: "گمرك",
        29: "انبار 19",
        30: "انبار فني",
        32: "انبار سوختي گمرك",
        33: "hogkog majazi",
        34: "انبار طبقه 3",
        35: "گمرك مجازي",
        37: "انبار اماني",
        40: "انبار 5",
        42: "انبار كالاي معيوب",
        44: "انبار اماني سايت",
        45: "HONGKONG",
        50: "انبار رزرو 2",
        51: "انبار رزرو 1",
        53: "انبار رزرو 3",
        54: "انبار رزرو 4",
        55: "انبار ورامين",
        56: "انبار رزرو ماركت",
        57: "انبار رزرو رايكا",
        58: "انبار رزرو JRC",
        59: "انبار مركزي 2",
        60: "انبار رزرو خانم مرادي",
        61: "انبار نمونه",
        62: "انبار قرنطينه",
        63: "انبار بازار",
        64: "انبار مرجوعي مشتري خاص",
        65: "انبار بازرگاني(غير قابل فروش)",
        69: "انبار رزرو 5",
        70: "انبار اصفهان",
        73: "انبار رسالت",
        74: "انبار رسالت رزرو 1",
        75: "انبار رسالت رزرو 2",
        76: "انبار رسالت رزرو 3",
        77: "انبار رسالت رزرو 4",
        78: "انبار رسالت رزرو 5",
        79: "انبار رسالت معيوب",
        80: "انبار توليد آقاي پاكدل",
        81: "انبار مجازي مرصوص",
        82: "انبار توليد PCB",
        83: "انبار محصول  PCB",
        84: "انبار رزرو 6",
        85: "انبار رسالت رزرو 6",
        87: "انبار آذين",
        88: "انبار مواد اوليه ايروان",
        89: "انبار محصول ايروان",
        90: "انبار کالای بین راهی لوئیز",
        91: "انبار کالای بین راهی ایران",
        92: "انبار آقای هادی رفیع اصفهان",
        93: "انبار توليد E -100 شرکت ارميا",
        96: "تولید main ermiya",
        97: "تولید DEAILER ارمیا",
        98: "انبار پيام پرداز BLUE KEYA 2.5",
        99: "انبار پيام پرداز Silver Oil Keya 2.5",
    }

    STATUS_CHOICES = [("-1", _("wh__central__1")), ("-2", _("wh__resalat__1")),
                      ("-3", _("wh__res_chavoshi__1")), ("-4", _("wh__res_chavoshi__2")),
                      ("-5", _("wh__res_moradi__1",)), ]
    order_base = models.ForeignKey(Order, on_delete=models.DO_NOTHING, related_name='order_base_items', null=True, blank=True)
    order_rel = models.ForeignKey(Order, on_delete=models.DO_NOTHING, related_name='order_rel_items', null=True, blank=True)
    quantity = models.FloatField(_('quantity'), null=True, blank=True)
    # local_sepidar_wh = models.ForeignKey(WH, on_delete=models.DO_NOTHING, null=True, blank=True)
    fi = models.ForeignKey("factor.FactorItem", on_delete=models.DO_NOTHING, null=True, blank=True)
    sepidar_wh_code = models.IntegerField(_('sepidar_wh_code'), null=True, blank=True)
    item = models.ForeignKey(Item, on_delete=models.DO_NOTHING, related_name='oo_items', null=True, blank=True)

    @property
    def get_wh_name(self):
        name = self.sepidar_wh_map.get(self.sepidar_wh_code)
        if not name:
            name = 'سفارش'
        return name
        # if self.sepidar_wh_code == 1:
        #     return 'مرکزی'
        # else:
        #     return 'رسالت'


class Packing(BaseModeWF):
    POST_DRAFT_FIELDS = (
        'order_registration_number', 'proforma_pi_number', 'commercial_card',
    )
    COMMERCIAL_CARD_CHOICES = [
        ('rahavard_tejarat_ayande', 'رهاورد تجارت آینده'),
        ('rasoul_rafie', 'رسول رفیع'),
        ('modern_electronic', 'مدرن الکترونیک'),
        ('faraz_fanavaran_faran', 'فراز فن آوران فاران'),
        ('hikar', 'هایکار'),
        ('hibar', 'هایبار'),
    ]

    # Destination warehouses offered by Quick Packing only. Extend this map
    # when another destination is approved; do not change Order.sepidar_wh_map.
    sepidar_wh_map = {
        2: "انبار مرکزی",
        73: "انبار رسالت",
        42: "انبار کالای معیوب",
    }

    SHIPMENT_TYPE = [("express", "express"), ("air", "air"), ("sea", "sea"), ("road", "road"), ("rail", "rail"), ]
    WH_DESTINATION_CHOICE = [(2, _("central")), (3, _("resalat")), ]
    packing_number = models.CharField(_('packing_number'), max_length=255, null=True, blank=True)
    order_registration_number = models.CharField(
        'شماره ثبت سفارش (۸ رقم)', max_length=8, null=True, blank=True,
        validators=[RegexValidator(
            regex=r'^[0-9]{8}$', message='شماره ثبت سفارش باید دقیقاً ۸ رقم باشد.',
        )],
    )
    proforma_pi_number = models.CharField(
        'شماره پرفورما (PI)', max_length=255, null=True, blank=True,
    )
    commercial_card = models.CharField(
        'کارت بازرگانی', max_length=32, choices=COMMERCIAL_CARD_CHOICES,
        null=True, blank=True,
    )
    shipment_type = models.CharField(_('shipment_type'), max_length=255, choices=SHIPMENT_TYPE, null=True, blank=True)
    bl_number = models.CharField(_('bl_number'), max_length=255, null=True, blank=True)
    bl_date = models.DateField(_('bl_date'), null=True, blank=True)
    transportation_company = models.CharField(
        _('transportation_company'),
        max_length=255,
        null=True,
        blank=True,
    )
    origin = models.CharField(_('origin'), max_length=255, null=True, blank=True)
    destination = models.CharField(_('destination'), max_length=255, null=True, blank=True)
    departure_date = models.DateField(_('departure_date'), null=True, blank=True)
    arrival_date = models.DateField(_('arrival_date'), null=True, blank=True)
    sales_manager_needed = models.BooleanField(_('sales_manager_needed'), default=False)
    sales_manager_check_date = models.DateField(_('sales_manager_date'), null=True, blank=True)
    delivery_to_salehi_date = models.DateField(_('delivery_to_salehi_date'), null=True, blank=True)
    cl_90_date = models.DateField(_('cl_90_date'), null=True, blank=True)
    cl_10_date = models.DateField(_('cl_10_date'), null=True, blank=True)
    cl_100_date = models.DateField(_('cl_100_date'), null=True, blank=True)
    arrive_to_wh_date = models.DateField(_('arrive_to_wh_date'), null=True, blank=True)
    estimated_shipping_start_date = models.DateField(_('تاریخ پیش‌بینی شروع حمل بار'), null=True, blank=True)
    estimated_arrive_to_wh_date = models.DateField(_('estimated_arrive_to_wh_date'), null=True, blank=True)
    reserve_bar_date = models.DateField(_('reserve_bar_date'), null=True, blank=True)
    sum_qty = models.FloatField(_('sum_qty'), null=True, blank=True)
    sum_arrived_qty = models.FloatField(_('sum_arrived_qty'), null=True, blank=True)
    description = models.TextField(_('description'), null=True, blank=True)
    wh_destination = models.CharField('wh_destination', choices=WH_DESTINATION_CHOICE, null=True, blank=True)
    sepidar_wh_to_wh = models.JSONField(null=True, blank=True)
    sales_10_darsad = models.TextField('sales_10_darsad', null=True, blank=True, help_text='شماره کارتن هایی که به عنوان 10 درصد هستند. با علامت / جدا کنید')
    currency = models.ForeignKey(Currency, on_delete=models.DO_NOTHING, null=True, blank=True,
                                 related_name='packings')
    # FX configuration only. Converted totals are deliberately calculated
    # in the Quick Packing browser and must never be persisted.
    currency_exchange_rates = models.JSONField(
        'نرخ‌های تبدیل ارز', default=dict, blank=True,
    )

    @staticmethod
    def normalize_workflow_state_name(state_name):
        """Recognize stage labels saved before the nine-stage Packing workflow."""
        old_names = {
            'پیش نویس': 'پیش‌نویس',
            'پیشنویس': 'پیش‌نویس',
            'DEP': 'تحویل شرکت حمل',
            'arrive': 'حمل',
            '10%': 'قبض انبار',
            'اظهار گمرکی': 'اظهار',
            'ترخیص گمرک': 'ترخیص',
        }
        return old_names.get(state_name, state_name)

    def workflow_state_index(self):
        """Return the active stage from the actual workflow destination.

        current_state_name is the destination of next/back actions. Using the
        source state plus/minus one would misplace old Packing workflows when
        the new Guarantee stage is inserted between Declaration and Clearance.
        """
        flow_config = self.get_flow_config(
            settings.BASE_DIR / '_keenthemes/view_config.json',
            'PackingView',
        )
        states = list(flow_config.get('flow_state_list') or [])
        if not states:
            return 0

        from workflow.models import WorkFlow
        from django.contrib.contenttypes.models import ContentType

        flow = WorkFlow.objects.filter(
            object_id=self.pk,
            content_type=ContentType.objects.get_for_model(self.__class__),
        ).order_by('id').last()

        return self._workflow_state_index_for_flow(states, flow)

    @classmethod
    def _workflow_state_index_for_flow(cls, states, flow):
        if not states or not flow:
            return 0

        destination = cls.normalize_workflow_state_name(flow.current_state_name)
        if destination in states:
            return states.index(destination)

        # Compatibility with older records without current_state_name.
        # The old eight-stage process jumped straight from declaration to
        # clearance; those historical transitions must skip the newly inserted
        # guarantee step even if current_state_name was never populated.
        if not flow.current_state_name and flow.state == 'اظهار گمرکی' and flow.wf_status == 3:
            return states.index('ترخیص')
        if not flow.current_state_name and flow.state == 'ترخیص گمرک' and flow.wf_status == 2:
            return states.index('اظهار')

        source = cls.normalize_workflow_state_name(flow.state)
        if source not in states:
            return 0
        base_index = states.index(source)
        if flow.wf_status == 2:
            return max(base_index - 1, 0)
        if flow.wf_status == 3:
            return min(base_index + 1, len(states) - 1)
        if flow.wf_status == 5:
            return 0
        return base_index

    @classmethod
    def workflow_group_for_state(cls, state_name):
        if not state_name:
            return None

        flow_config = cls.get_flow_config(
            settings.BASE_DIR / '_keenthemes/view_config.json',
            'PackingView',
        )
        states = list(flow_config.get('flow_state_list') or [])
        groups = list(flow_config.get('flow_users_groups') or [])

        try:
            index = states.index(cls.normalize_workflow_state_name(state_name))
        except (ValueError, TypeError):
            return None

        if index >= len(groups):
            return None

        group = groups[index]
        if isinstance(group, list):
            group = group[0] if group else None
        return group

    def workflow_assigned_user(self, group_name, fallback_first=True):
        """
        Return the latest assignee remembered for a workflow group.

        Assignment memory is derived from the effective state because
        belong_to_group describes the source step on next/back records while
        to_user is the assignee of the destination step.

        A wf_status=4 change-user record becomes the newest assignment for that
        group and is automatically reused by later next/back transitions.
        """
        if not group_name:
            return None

        users = (
            get_user_model().objects
            .filter(groups__name=group_name)
            .distinct()
            .order_by('id')
        )
        valid_user_ids = set(users.values_list('id', flat=True))

        flows = (
            WorkFlow.objects
            .filter(
                object_id=self.pk,
                content_type=ContentType.objects.get_for_model(self.__class__),
            )
            .select_related('to_user')
            .order_by('-id')
        )

        for flow in flows:
            effective_state = self.normalize_workflow_state_name(
                flow.current_state_name or flow.state
            )
            effective_group = self.workflow_group_for_state(effective_state)
            if (
                effective_group == group_name
                and flow.to_user_id
                and flow.to_user_id in valid_user_ids
            ):
                return flow.to_user

        return users.first() if fallback_first else None

    @classmethod
    def user_can_create_workflow(cls, user):
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if user.is_superuser:
            return True
        # Viewer memberships are additive; they cannot revoke permission to
        # create a Packing granted by the first workflow group or its admins.
        from workflow.models import FlowAdminGroup

        flow_config = cls.get_flow_config(
            settings.BASE_DIR / '_keenthemes/view_config.json',
            'PackingView',
        )
        groups = list(flow_config.get('flow_users_groups') or [])
        if not groups:
            return False

        first_group = groups[0]
        if isinstance(first_group, list):
            first_group = first_group[0] if first_group else None
        if not first_group:
            return False

        return (
            user.groups.filter(name=first_group).exists()
            or FlowAdminGroup.is_admin_of_group(user, first_group, model=cls)
        )

    def user_has_workflow_access(self, user):
        """Server-side edit access for Packing and all Packing child actions."""
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if user.is_superuser:
            return True
        # Only the current-stage assignee or group admin may edit. Viewer
        # groups add read/price access without overriding this permission.
        from workflow.models import WorkFlow, FlowAdminGroup
        from django.contrib.contenttypes.models import ContentType

        flow_config = self.get_flow_config(
            settings.BASE_DIR / '_keenthemes/view_config.json',
            'PackingView',
        )
        groups = list(flow_config.get('flow_users_groups') or [])
        if not groups:
            return False

        state_index = self.workflow_state_index()

        def latest_flow():
            return WorkFlow.objects.filter(
                object_id=self.pk,
                content_type=ContentType.objects.get_for_model(self.__class__),
            ).order_by('id').last()

        return self._stage_access(
            user, groups, state_index, latest_flow,
            lambda group: FlowAdminGroup.is_admin_of_group(user, group, model=self.__class__),
            lambda group: user.groups.filter(name=group).exists(),
        )

    @staticmethod
    def _stage_access(user, groups, state_index, latest_flow, is_admin, is_member):
        current_group = groups[min(state_index, len(groups) - 1)]
        if isinstance(current_group, list):
            current_group = current_group[0] if current_group else None
        if not current_group:
            return False
        if is_admin(current_group):
            return True
        last_flow = latest_flow()
        if last_flow:
            # Being assigned to a workflow record is not sufficient without
            # belonging to that stage's group. Group supervisors were handled
            # by FlowAdminGroup above.
            return (
                last_flow.to_user_id == user.id
                and is_member(current_group)
            )

        return state_index == 0 and is_member(current_group)

    VIEW_ONLY_GROUP = 'packing_viewer'
    FINANCE_VIEW_ONLY_GROUP = 'packing_finance_viewer'
    USER_CHANGER_GROUP_SUFFIX = '_user_changer'

    @classmethod
    def workflow_user_changer_group(cls):
        """Return the model-scoped group allowed to change workflow assignees."""
        return f'{cls._meta.model_name}{cls.USER_CHANGER_GROUP_SUFFIX}'

    @classmethod
    def user_can_change_workflow_user(cls, user):
        """This permission changes only the assignee, not document edit access."""
        return bool(
            user and getattr(user, 'is_authenticated', False)
            and user.groups.filter(name=cls.workflow_user_changer_group()).exists()
        )

    @classmethod
    def user_can_view_prices(cls, user):
        """Prices require superuser or financial-viewer membership."""
        return bool(
            user and getattr(user, 'is_authenticated', False)
            and (user.is_superuser or user.groups.filter(
                name=cls.FINANCE_VIEW_ONLY_GROUP,
            ).exists())
        )

    @classmethod
    def user_has_finance_view_only_access(cls, user):
        """Financial visibility supplements any workflow permissions."""
        return bool(
            user and getattr(user, 'is_authenticated', False)
            and user.groups.filter(name=cls.FINANCE_VIEW_ONLY_GROUP).exists()
        )

    @classmethod
    def user_has_view_only_access(cls, user):
        """Document-wide read permission, without revoking editing rights."""
        return bool(
            user and getattr(user, 'is_authenticated', False)
            and user.groups.filter(name=cls.VIEW_ONLY_GROUP).exists()
        )

    def user_can_view_workflow(self, user):
        """Combine stage-specific editor rights with global viewer grants."""
        return (
            self.user_has_workflow_access(user)
            or self.user_has_view_only_access(user)
            or self.user_has_finance_view_only_access(user)
        )

    @classmethod
    def visible_workflow_ids(cls, user, packing_ids):
        """Apply the document view rule to a batch of active Packing candidates."""
        from functools import lru_cache
        from workflow.models import FlowAdminGroup

        if not packing_ids or not user.is_authenticated or not user.is_active:
            return set()
        if user.is_superuser or cls.user_has_view_only_access(user) or cls.user_has_finance_view_only_access(user):
            return packing_ids
        config = cls.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'PackingView')
        groups = config.get('flow_users_groups') or []
        if not groups:
            return set()
        states = config.get('flow_state_list') or []
        latest = WorkFlow.objects.filter(
            object_id__in=packing_ids, content_type=ContentType.objects.get_for_model(cls),
        ).order_by('object_id', '-pk').distinct('object_id')
        flows = {flow.object_id: flow for flow in latest}
        memberships = set(user.groups.values_list('name', flat=True))

        @lru_cache(maxsize=None)
        def is_admin(group):
            return FlowAdminGroup.is_admin_of_group(user, group, model=cls)

        visible = set()
        for pk in packing_ids:
            flow = flows.get(pk)
            index = cls._workflow_state_index_for_flow(states, flow)
            if cls._stage_access(user, groups, index, lambda: flow, is_admin, memberships.__contains__):
                visible.add(pk)
        return visible

    def __str__(self):
        return f'{self.bl_number} -- {self.created_date}'

    @property
    def proposals(self):
        # Proposal reads belong to the scoped portal views. Do not expose a
        # reverse query path to generic, field-driven exports.
        return PackingProposal.objects.filter(packing=self)

    @property
    def computed_estimated_shipping_start_date(self):
        # Todo: check this
        return self.estimated_shipping_start_date

    @property
    def computed_carton_qty(self):
        # Todo: check this
        return self.packing_item_rel.filter(is_deleted=False).aggregate(
            total=Sum('carton_quantity'),
        )['total']

    @property
    def computed_weight_kg(self):
        # Todo: check this
        return self.packing_item_rel.all().aggregate(Sum('net_weight_kg'))['net_weight_kg__sum']


class PackingProposal(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        CONFIRMED = 'confirmed', 'Confirmed'
        CANCELLED = 'cancelled', 'Cancelled'

    packing = models.ForeignKey(Packing, on_delete=models.PROTECT, related_name='+')
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name='+')
    quantity = models.DecimalField(max_digits=13, decimal_places=4, validators=[
        MinValueValidator(Decimal('0.0001')),
    ])
    note = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.PENDING)
    revision = models.PositiveBigIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+', null=True, blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    # Keep the original result even if the operational row is removed.
    confirmed_item_id = models.PositiveBigIntegerField(null=True, blank=True, unique=True)

    class Meta:
        indexes = [models.Index(fields=['packing', 'status'], name='ord_packing_proposal_state')]
        constraints = [
            models.UniqueConstraint(fields=['packing', 'order'], condition=models.Q(status='pending'),
                                    name='ord_packing_proposal_pending'),
            models.CheckConstraint(
                check=models.Q(quantity__gt=0, quantity__lte=Decimal('999999999.9999'), revision__gte=1),
                name='ord_packing_proposal_quantity',
            ),
            models.CheckConstraint(
                check=(
                    models.Q(status='pending', closed_by__isnull=True, closed_at__isnull=True,
                             confirmed_item_id__isnull=True)
                    | (
                        models.Q(closed_by__isnull=False, closed_at__isnull=False, revision__gte=2)
                        & (
                            models.Q(status='cancelled', confirmed_item_id__isnull=True)
                            | models.Q(status='confirmed', confirmed_item_id__isnull=False,
                                       confirmed_item_id__gt=0)
                        )
                    )
                ),
                name='ord_packing_proposal_result',
            ),
        ]

    def save(self, *args, **kwargs):
        # PostgreSQL numeric columns coerce scale on insert. Validate first.
        self.quantity = self._meta.get_field('quantity').clean(self.quantity, self)
        super().save(*args, **kwargs)


class PackingComment(models.Model):
    """Simple Packing comments with the same target identity as the portal."""
    MAX_LENGTH = 1000

    packing = models.ForeignKey('Packing', on_delete=models.CASCADE, null=True, related_name='+')
    item = models.ForeignKey('PackingItem', on_delete=models.CASCADE, null=True, related_name='+')
    proposal = models.ForeignKey('PackingProposal', on_delete=models.SET_NULL, null=True, related_name='+')
    # Preserve the original target identity even after a physical proposal removal.
    proposal_reference = models.PositiveBigIntegerField(null=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+')
    author_name = models.CharField(max_length=255)
    text = models.TextField(max_length=MAX_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(packing__isnull=False, item__isnull=True,
                             proposal__isnull=True, proposal_reference__isnull=True)
                    | models.Q(packing__isnull=True, item__isnull=False,
                               proposal__isnull=True, proposal_reference__isnull=True)
                    | (models.Q(packing__isnull=True, item__isnull=True,
                                proposal_reference__isnull=False, proposal_reference__gt=0)
                       & (models.Q(proposal__isnull=True) | models.Q(proposal_reference=models.F('proposal'))))
                ),
                name='ord_packing_comment_exact_target',
            ),
        ]


class PackingItem(BaseModeWF):
    order = models.ForeignKey(Order, on_delete=models.DO_NOTHING, related_name='packing_item_order', null=True, blank=True)
    part_number = models.CharField(_('part_number'), max_length=255, null=True, blank=True)
    quantity = models.FloatField(_('quantity'), null=True, blank=True)
    ruined_quantity = models.FloatField(_('ruined_quantity'), null=True, blank=True)
    # Per-row destination: Sepidar warehouse code. A Packing can be split.
    wh_destination = models.CharField('انبار مقصد', max_length=16, null=True, blank=True)
    # arrive_date = models.DateField(_('arrive_date'), null=True, blank=True) Todo: check this
    price = models.FloatField(_('price'), null=True, blank=True)
    packing = models.ForeignKey(Packing, on_delete=models.DO_NOTHING, related_name='packing_item_rel')
    carton_number = models.CharField(_('carton_number'), max_length=100, null=True, blank=True)
    carton_quantity = models.PositiveIntegerField('تعداد کارتن', null=True, blank=True)
    # Independent metadata labels; no Category/Main Category hierarchy.
    category = models.CharField('Category', max_length=150, null=True, blank=True)
    main_category = models.CharField('Main Category', max_length=150, null=True, blank=True)
    net_weight_kg = models.FloatField(_('weight_kg'), null=True, blank=True)
    gross_weight_kg = models.FloatField(_('grows_weight_kg'), null=True, blank=True)
    # User-editable CBM volume; unconfirmed values are recalculated from size.
    volume = models.DecimalField(
        'Volume', max_digits=18, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    size = models.CharField(_('size'), max_length=128, null=True, blank=True)
    # Distinguishes a confirmed manual override from a value calculated from size.
    volume_is_confirmed = models.BooleanField(
        'حجم واقعی تأییدشده', default=False,
    )
    brand = models.CharField(_('brand'), null=True, blank=True)
    description = models.TextField(_('description'), null=True, blank=True)
    sales_conf = models.BooleanField(_('sales_conf'), default=False)
    sales_conf_date = models.DateField(_('sales_conf_date'), null=True, blank=True)
    invoice_conf = models.BooleanField(_('invoice_conf'), default=False)
    invoice_conf_date = models.DateField(_('invoice_conf_date'), null=True, blank=True)
    wh_receipt_quantity = models.FloatField(null=True, blank=True, verbose_name='تعداد در انبار')

    @property
    def computed_price(self):
        # Todo: check this
        return 0

    @property
    def computed_amount(self):
        # Todo check this
        x = self.quantity * self.price
        return x

    @property
    def computed_net_weight_kg(self):
        # Todo check this
        return 0

    @property
    def computed_gross_weight_kg(self):
        # Todo check this
        return 0

    @property
    def computed_volume_cbm(self):
        # Todo check this
        return 0

    @property
    def calculated_volume(self):
        """Return CBM calculated from the saved dimensions."""
        from .packing_volume import calculate_packing_volume
        try:
            return calculate_packing_volume(size=self.size)
        except ValueError:
            return None

    @property
    def effective_volume(self):
        """Return a confirmed manual value or the calculated CBM value."""
        from .packing_volume import resolve_packing_volume
        try:
            return resolve_packing_volume(
                self.volume,
                size=self.size,
                is_confirmed=self.volume_is_confirmed,
            )
        except ValueError:
            return None

    @property
    def computed_status(self):
        # Todo check this
        return 'wh'



class PackingSepidarTransfer(models.Model):
    """One Sepidar warehouse transfer (delivery + receipt) per Packing destination."""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('sending', 'Sending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('unknown', 'Needs reconciliation'),
    )
    TYPE_CHOICES = (('normal', 'Normal'), ('damaged', 'Damaged'))

    packing = models.ForeignKey('Packing', on_delete=models.PROTECT, related_name='sepidar_transfers')
    transfer_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    source_stock_ref = models.PositiveIntegerField()
    destination_stock_ref = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    delivery_id = models.BigIntegerField(null=True, blank=True)
    delivery_number = models.CharField(max_length=64, null=True, blank=True)
    receipt_id = models.BigIntegerField(null=True, blank=True)
    receipt_number = models.CharField(max_length=64, null=True, blank=True)
    request_payload = models.JSONField(default=dict)
    response_payload = models.JSONField(default=dict)
    attempt_count = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True, default='')
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['packing', 'transfer_type', 'destination_stock_ref'],
                name='unique_packing_sepidar_transfer',
            ),
        ]

    def __str__(self):
        return f'Packing {self.packing_id}: {self.transfer_type} -> {self.destination_stock_ref}'


class PackingSepidarTransferItem(models.Model):
    transfer = models.ForeignKey(PackingSepidarTransfer, on_delete=models.CASCADE, related_name='lines')
    packing_item = models.ForeignKey('PackingItem', on_delete=models.PROTECT, related_name='sepidar_transfer_lines')
    item_ref = models.PositiveIntegerField()
    quantity = models.DecimalField(max_digits=18, decimal_places=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['transfer', 'packing_item'],
                name='unique_packing_transfer_item',
            ),
        ]

class GIOSepidarGroup(models.Model):
    """Durable, individually reconciled Sepidar operation per vendor/currency."""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('sending', 'Sending'),
        ('success', 'Success'),
        ('failed', 'Rejected'),
        ('unknown', 'Needs manual reconciliation'),
        ('reviewed', 'Manually reviewed; explicit retry permitted'),
    )

    gio = models.ForeignKey(
        'GIO', on_delete=models.PROTECT, related_name='sepidar_groups',
    )
    group_key = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    invoice_id = models.BigIntegerField(null=True, blank=True)
    invoice_number = models.CharField(max_length=64, null=True, blank=True)
    receipt_id = models.BigIntegerField(null=True, blank=True)
    receipt_number = models.CharField(max_length=64, null=True, blank=True)
    voucher_id = models.BigIntegerField(null=True, blank=True)
    voucher_number = models.CharField(max_length=64, null=True, blank=True)
    items_snapshot = models.JSONField(default=list)
    request_payload = models.JSONField(default=dict)
    response_payload = models.JSONField(default=dict)
    attempt_count = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True, default='')
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['gio', 'group_key'], name='unique_gio_sepidar_group',
            ),
        ]

    def __str__(self):
        return 'GIO %s: %s (%s)' % (self.gio_id, self.group_key, self.status)


class GIOSepidarManualReview(models.Model):
    """Append-only record of a superuser's documented manual reconciliation.

    Approval only means an operator has checked Sepidar; no remote existence
    verification is performed here and a second send can still create duplicates.
    """
    group = models.ForeignKey(
        'GIOSepidarGroup', on_delete=models.PROTECT, related_name='manual_reviews',
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='gio_sepidar_manual_reviews',
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    reason = models.TextField()
    previous_error = models.TextField(blank=True, default='')
    previous_request_payload = models.JSONField(default=dict)
    previous_response_payload = models.JSONField(default=dict)
    previous_attempt_count = models.PositiveIntegerField()
    confirmations = models.JSONField(default=dict)

    class Meta:
        ordering = ['-created_at', '-pk']


class GIOSepidarManualDocumentEntry(models.Model):
    """Immutable audit of a superuser's manual Sepidar document reconciliation."""

    group = models.ForeignKey(
        'GIOSepidarGroup', on_delete=models.PROTECT,
        related_name='manual_document_entries',
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='gio_sepidar_manual_document_entries',
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    reason = models.TextField()
    previous_status = models.CharField(max_length=10, blank=True)
    previous_documents = models.JSONField(default=dict)
    new_documents = models.JSONField(default=dict)

    class Meta:
        ordering = ['-created_at', '-pk']


class GIO(BaseModeWF):
    # NULL means automatic. A manual zero is distinct from NULL.
    manual_weight_kg = models.DecimalField(
        'Manual GIO weight (kg)', max_digits=18, decimal_places=6,
        null=True, blank=True, validators=[MinValueValidator(0)],
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=models.Q(manual_weight_kg__isnull=True) | models.Q(manual_weight_kg__gte=0),
                name='order_gio_manual_weight_nonneg',
            ),
        ]

    def get_weight_summary(self):
        from .gio_weight import summarize_weights
        if not self.pk:
            return summarize_weights([], self.manual_weight_kg)
        rows = self.gioitems.filter(is_deleted=False).select_related(
            'order__item', 'order__item_trade',
        ).order_by('pk')
        cache = {}
        def row_weights():
            for row in rows:
                order = row.order
                item = order.final_item if order and not order.is_deleted else None
                if item is None or item.is_deleted:
                    yield row.pk, row.quantity, None
                    continue
                if item.pk not in cache:
                    cache[item.pk] = item.weight
                yield row.pk, row.quantity, cache[item.pk]
        return summarize_weights(row_weights(), self.manual_weight_kg)

    @property
    def calculated_weight_kg(self):
        return self.get_weight_summary().calculated_weight_kg

    @property
    def total_weight_kg(self):
        return self.get_weight_summary().effective_weight_kg

    @property
    def effective_weight_kg(self):
        return self.total_weight_kg

    @property
    def weight_is_overridden(self):
        return self.manual_weight_kg is not None

    quantity = models.FloatField(_('quantity'), default=0, null=True, blank=True)
    gio_date = models.DateField(_('gio_date'))
    description = models.TextField(_('description'), null=True, blank=True)
    sepidar_buy_factor_response_json = models.JSONField(null=True, blank=True)
    sepidar_inventory_receipt_response_json = models.JSONField(null=True, blank=True)

    def __str__(self):
        return f'ID: {self.pk} ({self.gio_date}) '


class GIOItem(BaseModeWF):
    quantity = models.FloatField(_('quantity'), default=0)
    order = models.ForeignKey(Order, on_delete=models.DO_NOTHING, related_name='gio_items', verbose_name=_('order'), null=True, blank=True)
    gio = models.ForeignKey(GIO, on_delete=models.DO_NOTHING, related_name='gioitems')
    description = models.TextField(_('description'), null=True, blank=True)
    part_number = models.CharField(_('part_number'), max_length=255, null=True, blank=True)

    def is_valid_for_sepidar(self):
        supplier_trade = self.order.supplier_trade
        if supplier_trade and supplier_trade.partyid and supplier_trade.dlref:
            return True

        return self.order.order_payment_items.exists()


class OrderPayment(BaseModeWF):
    from_date = models.DateField(verbose_name=_('form_date'), null=True, blank=True)
    to_date = models.DateField(verbose_name=_('to_date'), null=True, blank=True)
    total_amount = models.FloatField(_('total_amount'))
    description = models.TextField(_('description'), null=True, blank=True)
    currency = models.ForeignKey(Currency, on_delete=models.DO_NOTHING, null=True, blank=True,
                                 related_name='payments')
    exchange_rate = models.FloatField(default=1.0, verbose_name=_('rate'), null=True, blank=True)
    karmozd = models.FloatField(default=0, verbose_name=_('karmozd'))
    karmozd_currency = models.ForeignKey(Currency, on_delete=models.DO_NOTHING, null=True, blank=True,related_name='payments_karmozd')
    bank = models.ForeignKey('ACNT', on_delete=models.DO_NOTHING, verbose_name=_('info_Bank'), null=True, blank=True)
    vendor_party = models.ForeignKey(Supplier, on_delete=models.DO_NOTHING, related_name='vendor_party_payment')
    sepidar_response = models.JSONField(null=True, blank=True)
    sepidar_debit_credit_note_number = models.PositiveIntegerField(null=True, blank=True)
    fiscalyearref = models.ForeignKey(FiscalYearRef, on_delete=models.DO_NOTHING, null=True, blank=True)

    def submit_flow(self, request, is_new):
        self.flow_config = self.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'PaymentView')
        groups = {
            0: {"group": "trade_user", "state_name": "پیش نویس"},
            1: {"group": "order_payment_user", "state_name": "پرداخت"},
            2: {"group": "order_payment_user", "state_name": "مرحله نهایی"},
        }

        last_flow = self.last_work_flow
        current_state_index = self.get_flow_index()

        if 0 < current_state_index < 2:
            next_state_index = current_state_index + 1
            previews_state_index = current_state_index - 1

        if current_state_index == 0:
            next_state_index = 1
            previews_state_index = 0

        if current_state_index == 2:
            next_state_index = 2
            previews_state_index = 1

        current_group_name = groups.get(current_state_index).get('group')
        next_group_name = groups.get(next_state_index).get('group')
        previews_group_name = groups.get(previews_state_index).get('group')

        current_state_name = groups.get(current_state_index).get('state_name')
        next_state_name = groups.get(next_state_index).get('state_name')
        previews_state_name = groups.get(previews_state_index).get('state_name')

        # 3 next
        if 'next' in request.POST or 'next' in getattr(request, 'data', []):
            current_group_last_wf_obj = self.workflows.filter(belong_to_group=next_group_name)
            if current_group_last_wf_obj:
                to_user = current_group_last_wf_obj.latest("pk").from_user
            else:
                next_state_user = get_user_model().objects.filter(groups__name=next_group_name)
                to_user = next_state_user.last()

            wf = WorkFlow.objects.create(action='next', flow_name='quotation', creator_user=request.user,
                                         editor_user=request.user, wf_status=3,
                                         from_user=getattr(last_flow, "to_user", None) or request.user,
                                         to_user=to_user,
                                         content_type=self.__class__.content_type(), object_id=self.pk,
                                         belong_to_group=current_group_name, current_state_name=next_state_name,
                                         wf_description=request.POST.get('wf_description'),
                                         state=current_state_name)
            return wf

        # 5 first draft
        elif ('draft' in request.POST or 'draft' in getattr(request, 'data', [])) and (is_new or not last_flow):
            wf = WorkFlow.objects.create(action='draft', flow_name='quotation', wf_status=5,
                                         creator_user=request.user,
                                         editor_user=request.user,
                                         from_user=request.user,
                                         to_user=request.user,
                                         content_type=self.__class__.content_type(), object_id=self.pk,
                                         belong_to_group=current_group_name, current_state_name=current_state_name,
                                         wf_description=request.POST.get('wf_description'),
                                         state=current_state_name)
            return wf

        # 2 back
        elif 'back' in request.POST or 'back' in getattr(request, 'data', []):
            current_group_last_wf_obj = self.workflows.filter(belong_to_group=previews_group_name).latest("pk")
            if current_group_last_wf_obj:
                to_user = current_group_last_wf_obj.from_user
            else:
                previews_state_user = get_user_model().objects.filter(groups__name=previews_group_name)
                to_user = previews_state_user.first()

            wf = WorkFlow.objects.create(action='back', flow_name='quotation', creator_user=request.user,
                                         editor_user=request.user, wf_status=2,
                                         from_user=last_flow.to_user,
                                         to_user=to_user,
                                         content_type=self.__class__.content_type(), object_id=self.pk,
                                         belong_to_group=current_group_name, current_state_name=previews_state_name,
                                         wf_description=request.POST.get('wf_description'),
                                         state=current_state_name)
            return wf

        # 4 change user
        elif 'change_user' in request.POST or 'change_user' in getattr(request, 'data', []):
            to_user = request.POST.get('to_current_group_user')
            wf = WorkFlow.objects.create(action='change user', flow_name='quotation', creator_user=request.user,
                                         editor_user=request.user, wf_status=4,
                                         from_user=last_flow.to_user,
                                         to_user_id=to_user,
                                         content_type=self.__class__.content_type(), object_id=self.pk,
                                         belong_to_group=current_group_name, current_state_name=current_state_name,
                                         wf_description=request.POST.get('wf_description'),
                                         state=current_state_name)
            return wf

        return last_flow

    @property
    def total_payment(self):
        if self.pk:
            return sum(p.total_amount for p in self.payment_item.all())
        else:
            return 0

    @property
    def total_amount_percent(self):
        return self.total_payment / self.total_amount

    @property
    def total_payment_and_percent(self):
        if self.pk:
            total_payment = self.total_payment
            return total_payment, round((total_payment / self.total_amount) * 100, 2)
        else:
            return 0


class OrderPaymentItemManager(BaseManager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False).order_by('id')


class OrderPaymentItem(BaseModeWF):
    PAYMENT_TYPE_CHOICE = (("pre_payment", _("pre_payment")), ("payment", _("payment")), ("credit_payment", _("credit_payment")), )
    payment_item_type = models.CharField(verbose_name=_('payment_item_type'), choices=PAYMENT_TYPE_CHOICE, null=True, blank=True)
    is_pay = models.BooleanField(default=False)
    payer = models.ForeignKey(Supplier, verbose_name=_("payer"), on_delete=models.DO_NOTHING, related_name='payer_payment_item', null=True, blank=True)
    pay_receiver = models.ForeignKey(Supplier, verbose_name=_("pay_receiver"), on_delete=models.DO_NOTHING, related_name='pay_receiver_payment_item', null=True, blank=True)
    order = models.ForeignKey(Order, on_delete=models.DO_NOTHING, related_name='order_payment_items', verbose_name=_('order'), null=True, blank=True)
    payment = models.ForeignKey(OrderPayment, on_delete=models.DO_NOTHING, related_name='payment_item', null=True, blank=True)
    pay_date = models.DateField(verbose_name=_('pay_date'), null=True, blank=True)
    from_date = models.DateField(verbose_name=_('form_date'), null=True, blank=True)
    to_date = models.DateField(verbose_name=_('to_date'), null=True, blank=True)
    description = models.TextField(_('description'), null=True, blank=True)
    quantity = models.FloatField(verbose_name='payment_quantity', null=True, blank=True)

    bank = models.ForeignKey('ACNT', on_delete=models.DO_NOTHING, verbose_name=_('info_Bank'), null=True, blank=True)
    destination_currency = models.ForeignKey(Currency, on_delete=models.DO_NOTHING, related_name='destination_currency', null=True, blank=True)
    currency = models.ForeignKey(Currency, on_delete=models.DO_NOTHING, null=True, blank=True, related_name='base_currency')
    exchange_rate = models.FloatField(default=1.0, verbose_name=_('rate'), null=True, blank=True)
    total_amount = models.FloatField(_('total_amount'))

    objects = OrderPaymentItemManager()

    class Meta:
        ordering = ['created_date']


class ACNT(BaseModeWF):
    info_bank = models.CharField(_('info_Bank'), max_length=120)
    currency = models.ForeignKey(Currency, on_delete=models.DO_NOTHING)
    first_amount = models.FloatField(default=0.0)
    is_blocked = models.BooleanField(default=False)
    block_date = models.DateField(null=True, blank=True)
    description = models.TextField(_('description'), null=True, blank=True)
    sepidar_code = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return f'{self.info_bank} {self.currency.title_en}'


class InventoryPurchaseInvoice(models.Model):
    vendordlref = models.ForeignKey(Customer, on_delete=models.DO_NOTHING, verbose_name=_("vendordlref"))
    number = models.IntegerField(_("number"), null=True, blank=True)
    invoicenumber = models.IntegerField(_("invoicenumber"), null=True, blank=True)
    date = models.DateTimeField(_("date"), null=True, blank=True)
    currencyref = models.ForeignKey(Currency, on_delete=models.DO_NOTHING, verbose_name=_("currencyref"))
    currencyrate = models.DecimalField(_("currencyrate"), max_digits=19, decimal_places=4)
    totalprice = models.DecimalField(_("totalprice"), max_digits=19, decimal_places=4, null=True, blank=True)
    totalpriceinbasecurrency = models.DecimalField(_("totalpriceinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    totaltax = models.DecimalField(_("totaltax"), max_digits=19, decimal_places=4, null=True, blank=True)
    totalduty = models.DecimalField(_("totalduty"), max_digits=19, decimal_places=4, null=True, blank=True)
    totaltransportprice = models.DecimalField(_("totaltransportprice"), max_digits=19, decimal_places=4, null=True, blank=True)
    totalnetprice = models.DecimalField(_("totalnetprice"), max_digits=19, decimal_places=4, null=True, blank=True)
    totalnetpriceinbasecurrency = models.DecimalField(_("totalnetpriceinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    totalwithholdingtaxamount = models.DecimalField(_("totalwithholdingtaxamount"), max_digits=19, decimal_places=4, null=True, blank=True)
    totalinsuranceamount = models.DecimalField(_("totalinsuranceamount"), max_digits=19, decimal_places=4, null=True, blank=True)
    fiscalyearref = models.IntegerField(_("fiscalyearref"), )
    creator = models.ForeignKey(get_user_model(), on_delete=models.DO_NOTHING, verbose_name=_("creator"), related_name='inventories_creator')
    creationdate = models.DateTimeField(_("creationdate"), auto_now_add=True)
    lastmodifier = models.ForeignKey(get_user_model(), on_delete=models.DO_NOTHING, verbose_name=_("lastmodifier"), related_name='inventories_lastmodifier')
    lastmodificationdate = models.DateTimeField(_("lastmodificationdate"), auto_now=True)
    version = models.IntegerField(_("version"), )
    paymentheaderref = models.IntegerField(_("paymentheaderref"), null=True, blank=True)
    type = models.IntegerField(_("type"), )
    accountingvoucherref = models.IntegerField(_("accountingvoucherref"), null=True, blank=True)
    slaccountref = models.IntegerField(_("slaccountref"), null=True, blank=True)
    costcenterref = models.IntegerField(_("costcenterref"), null=True, blank=True)
    assetacquisitionpurchaseslref = models.IntegerField(_("assetacquisitionpurchaseslref"), null=True, blank=True)
    description = models.TextField(_("description"), max_length=400, null=True, blank=True)
    description_en = models.TextField(_("description_en"), max_length=400, null=True, blank=True)
    partyaddressref = models.IntegerField(_("partyaddressref"), null=True, blank=True)
    purchasingagentpartyref = models.IntegerField(_("purchasingagentpartyref"), null=True, blank=True)
    purchaseorderref = models.IntegerField(_("purchaseorderref"), null=True, blank=True)


class InventoryPurchaseInvoiceItem(models.Model):
    inventorypurchaseinvoiceref = models.ForeignKey(InventoryPurchaseInvoice, on_delete=models.DO_NOTHING, verbose_name=_("inventorypurchaseinvoiceref"))
    rownumber = models.IntegerField(_("rownumber"), )
    itemref = models.ForeignKey(Item, on_delete=models.DO_NOTHING, verbose_name=_("itemref"))
    quantity = models.DecimalField(_("quantity"), max_digits=19, decimal_places=4)
    secondaryquantity = models.DecimalField(_("secondaryquantity"), max_digits=19, decimal_places=4, null=True, blank=True)
    remainingquantity = models.DecimalField(_("remainingquantity"), max_digits=19, decimal_places=4, null=True, blank=True)
    remainingsecondaryquantity = models.DecimalField(_("remainingsecondaryquantity"), max_digits=19, decimal_places=4, null=True, blank=True)
    currencyrate = models.DecimalField(_("currencyrate"), max_digits=19, decimal_places=4)
    fee = models.DecimalField(_("fee"), max_digits=19, decimal_places=4)
    feeinbasecurrency = models.DecimalField(_("feeinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    price = models.DecimalField(_("price"), max_digits=19, decimal_places=4)
    priceinbasecurrency = models.DecimalField(_("priceinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    discount = models.DecimalField(_("discount"), max_digits=19, decimal_places=4, null=True, blank=True)
    discountinbasecurrency = models.DecimalField(_("discountinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    addition = models.DecimalField(_("addition"), max_digits=19, decimal_places=4, null=True, blank=True)
    additioninbasecurrency = models.DecimalField(_("additioninbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    tax = models.DecimalField(_("tax"), max_digits=19, decimal_places=4, null=True, blank=True)
    taxinbasecurrency = models.DecimalField(_("taxinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    duty = models.DecimalField(_("duty"), max_digits=19, decimal_places=4, null=True, blank=True)
    dutyinbasecurrency = models.DecimalField(_("dutyinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    transportprice = models.DecimalField(_("transportprice"), max_digits=19, decimal_places=4, null=True, blank=True)
    transportpriceinbasecurrency = models.DecimalField(_("transportpriceinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    transporttax = models.DecimalField(_("transporttax"), max_digits=19, decimal_places=4, null=True, blank=True)
    transporttaxinbasecurrency = models.DecimalField(_("transporttaxinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    transportduty = models.DecimalField(_("transportduty"), max_digits=19, decimal_places=4, null=True, blank=True)
    transportdutyinbasecurrency = models.DecimalField(_("transportdutyinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    transportdescription = models.CharField(_("transportdescription"), max_length=250, null=True, blank=True)
    netpriceinbasecurrency = models.DecimalField(_("netpriceinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    description = models.TextField(_("description"), max_length=500, null=True, blank=True)
    description_en = models.TextField(_("description_en"), max_length=500, null=True, blank=True)
    version = models.IntegerField(_("version"), )
    costserviceaccountslref = models.IntegerField(_("costserviceaccountslref"), null=True, blank=True)
    insuranceamount = models.DecimalField(_("insuranceamount"), max_digits=19, decimal_places=4, null=True, blank=True)
    insuranceamountinbasecurrency = models.DecimalField(_("insuranceamountinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    withholdingtaxamount = models.DecimalField(_("withholdingtaxamount"), max_digits=19, decimal_places=4, null=True, blank=True)
    withholdingtaxamountinbasecurrency = models.DecimalField(_("withholdingtaxamountinbasecurrency"), max_digits=19, decimal_places=4, null=True, blank=True)
    tracingref = models.IntegerField(_("tracingref"), null=True, blank=True)
    pruchaseorderitemref = models.IntegerField(_("pruchaseorderitemref"), null=True, blank=True)
    netprice = models.DecimalField(_("netprice"), max_digits=19, decimal_places=4, null=True, blank=True)


class MarketPurchaseAttempt(models.Model):
    class State(models.TextChoices):
        SENDING = 'sending'
        SUCCESS = 'success'
        REJECTED = 'rejected'
        UNKNOWN = 'unknown'
        RECONCILED = 'reconciled_success'
        ABSENT = 'confirmed_absent'

    submission_id = models.UUIDField(primary_key=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    fingerprint = models.CharField(max_length=64)
    supplier_ref = models.PositiveBigIntegerField()
    state = models.CharField(max_length=20, choices=State.choices, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    invoice_id = models.PositiveBigIntegerField(unique=True, null=True)
    invoice_number = models.CharField(max_length=64, blank=True)
    outcome = models.JSONField(default=dict)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name='+')
    reviewed_at = models.DateTimeField(null=True)
    evidence = models.JSONField(default=dict)
    justification = models.TextField(blank=True)


class MarketPurchaseAttemptLine(models.Model):
    attempt = models.ForeignKey(MarketPurchaseAttempt, related_name='lines', on_delete=models.PROTECT)
    order = models.ForeignKey(OrderBazar, related_name='purchase_attempt_lines', on_delete=models.PROTECT)
    item_ref = models.PositiveBigIntegerField()
    quantity = models.PositiveBigIntegerField()
    snapshot = models.JSONField()
    invoice_line_id = models.PositiveBigIntegerField(unique=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('attempt', 'order'), name='unique_market_attempt_order'),
        ]
