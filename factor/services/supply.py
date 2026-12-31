# services/supply.py
from collections import defaultdict
from contextlib import contextmanager
from math import isfinite

from types import SimpleNamespace

from django.conf import settings
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.db.models import Sum, Value, ExpressionWrapper, FloatField, F, Q
from django.db.models.functions import Coalesce

from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from order.models import MarketPurchaseAttempt, Order, OrderBazar, WhReserve
from sepidar.models import SepidarItemStock  # متصل با using='sepidar'
from notifications.models import SupplyNotification
from extra_data.models import Item, ItemStockSummary
from tools import const
from tools.utils import timer
from workflow.models import WorkFlow


class SupplyLocationService:
    """
    سرویس مرکزی مدیریت محل تامین ردیف‌های فاکتور.
    تمام نوشتن‌ها روی WhReserve / Order / OrderBazar / FactorItemSupplyLocation
    باید از این سرویس عبور کنند تا قواعد سپیدار، رزروها، و نوتیف رعایت شود.
    """

    def _sl_is_warehouse(self, sl):
        return sl.wh_reserve_id is not None

    def _sl_order_obj(self, sl):
        if sl.order_id:
            return sl.order  # سفارش خارجی
        if sl.order_bazar_id:
            return sl.order_bazar  # سفارش داخلی/بازار
        return None

    def _order_lock(self, order_obj):
        # Order → trade_lock_order ؛ OrderBazar → فعلاً قفل ندارد
        return bool(getattr(order_obj, 'trade_lock_order', False))

    def _ensure_item_deletable(self, factor_item):
        """
        ردیف فقط وقتی حذف‌شدنی است که هیچ محل تامین سفارشیِ قفل‌شده نداشته باشد.
        رزرو انبار همیشه آزاد است.
        """
        for sl in factor_item.factoritemsupplylocation_set.filter(is_deleted=False):
            if self._sl_is_warehouse(sl):
                continue
            order_obj = self._sl_order_obj(sl)
            if order_obj is not None and self._order_lock(order_obj):
                raise ValidationError(
                    "این ردیف به سفارش قفل‌شده متصل است و قابل حذف نیست. "
                    "ابتدا قفل سفارش را بردارید."
                )

    # ─── دروازه‌ها ─────────────────────────────────────

    def _ensure_editable(self, factor):
        """قبل از هر نوشتنی روی فاکتور صدا زده شود."""
        if factor.sepidar_id is not None:
            raise ValidationError(
                "این فاکتور به سپیدار ارسال شده و قابل ویرایش نیست"
            )

    def _can_take_from_others(self, user, source_sl):
        """نقطه‌ی توسعه‌ی مجوز در آینده. فعلاً همه مجازند."""
        return True

    # ─── محاسبات و موجودی سپیدار ───────────────────────

    @property
    def fiscalyearref(self):
        return settings.SEPIDAR_CONST_DATA["fiscalyearref"]

    def _refresh_stock(self, item, stockref):
        """
        موجودی item-stockref را از DB سپیدار می‌خواند و
        ItemStockSummary محلی را آپدیت می‌کند. خروجی: موجودی فعلی.
        قبل از محاسبه‌ی free_qty در عملیات نوشتاری فراخوانی شود.
        """
        fy = self.fiscalyearref
        sepidar_id = item.sepidar_id
        quantity = (
            SepidarItemStock.objects.using('sepidar')
            .filter(
                itemref_id=sepidar_id,
                stockref=stockref,
                fiscalyearref=fy,
            )
            .aggregate(total=Sum('quantity'))['total']
            if sepidar_id is not None else None
        )
        if quantity is None:
            ItemStockSummary.objects.filter(
                item=item, stockref=stockref, fiscalyearref=fy
            ).delete()
            return 0
        local, _ = ItemStockSummary.objects.update_or_create(
            item=item, stockref=stockref, fiscalyearref=fy,
            defaults={'quantity': quantity},
        )
        return local.quantity

    def _get_local_stock(self, item, stockref):
        """فقط از جدول محلی می‌خواند (سریع ولی ممکن است منسوخ باشد)."""
        s = ItemStockSummary.objects.filter(
            item=item, stockref=stockref, fiscalyearref=self.fiscalyearref
        ).first()
        return s.quantity if s else 0

    def warehouse_free_qty(self, item, stockref, *, fresh=False):
        """
        موجودی آزاد انبار سپیدار = موجودی فعلی − مجموع رزروهای فعال
        (رزروهای فاکتورهای ارسال‌شده به سپیدار حساب نمی‌شوند چون قبلاً کسر شده‌اند)
        fresh=True: قبل از محاسبه، از سپیدار refresh کن.
        """
        sepidar_qty = (self._refresh_stock(item, stockref)
                       if fresh else self._get_local_stock(item, stockref))
        return float(sepidar_qty) - float(item.reserved_count_in_portal(stockref))

    def order_free_qty(self, order_obj):
        """
        موجودی آزاد یک سفارش = تعداد کل − مجموع رزروهای فعال روی آن.
        برای Order یا OrderBazar قابل استفاده.
        """
        fk = 'order' if isinstance(order_obj, Order) else 'order_bazar'
        active = (
            FactorItemSupplyLocation.objects
            .filter(**{fk: order_obj})
            .filter(fi__factor__sepidar_id__isnull=True)
            .aggregate(total=Sum('quantity'))['total'] or 0
        )
        return order_obj.quantity - active

    def _has_shortage(self, factor_item):
        """آیا مجموع رزروهای فعلی این ردیف کمتر از quantity آن است؟"""
        supplied = (
            FactorItemSupplyLocation.objects
            .filter(fi=factor_item)
            .aggregate(total=Sum('quantity'))['total'] or 0
        )
        return supplied < factor_item.quantity

    # ─── اطلاع‌رسانی ───────────────────────────────────

    def _notify_taken(self, source_sl, taker_user, qty):
        owner = source_sl.fi.factor.creator_user
        if owner == taker_user:
            return
        taker_display = (
            taker_user.get_full_name() if hasattr(taker_user, 'get_full_name')
            else str(taker_user)
        )
        SupplyNotification.objects.create(
            user=owner,
            actor=taker_user,
            kind=SupplyNotification.RESERVE_TAKEN,
            factor_item=source_sl.fi,
            qty=qty,
            message=(
                f"{taker_display} مقدار {qty} از رزرو شما در "
                f"فاکتور شماره {source_sl.fi.factor.id} برداشت کرد"
            ),
        )

    def _notify_returned(self, source_sl, qty):
        SupplyNotification.objects.create(
            user=source_sl.fi.factor.creator_user,
            actor=None,
            kind=SupplyNotification.RESERVE_RETURNED,
            factor_item=source_sl.fi,
            qty=qty,
            message=(
                f"مقدار {qty} رزرو شما در فاکتور "
                f"شماره {source_sl.fi.factor.id} بازگردانده شد"
            ),
        )

    # ─── عملیات‌های اتمی (فاز ۲) ───────────────────────

    # ─── A) رزرو از موجودی آزاد انبار ────────────────────
    def _reserve_from_warehouse_free(self, factor_item, stockref, qty, user):
        """
        یک WhReserve جدید روی انبار سپیدار می‌سازد و یک SupplyLocation به آن متصل.
        verify-on-write: قبل از محاسبه‌ی free_qty، از سپیدار refresh می‌کند.
        """
        if qty <= 0:
            raise ValidationError("تعداد رزرو باید مثبت باشد")

        item = factor_item.goods_code
        free = self.warehouse_free_qty(item, stockref, fresh=True)
        if free < qty:
            raise ValidationError(
                f"موجودی آزاد انبار کافی نیست. آزاد: {free}، درخواست: {qty}"
            )

        wh = WhReserve.objects.create(item=item, sepidar_wh_code=stockref, quantity=qty, creator_user=factor_item.creator_user, editor_user=factor_item.editor_user)
        return FactorItemSupplyLocation.objects.create(
            fi=factor_item, wh_reserve=wh, quantity=qty, creator_user=user, editor_user=user
        )

    # ─── B) رزرو از موجودی آزاد سفارش ────────────────────
    def _reserve_from_order_free(self, factor_item, order_obj, qty):
        """
        یک SupplyLocation روی یک Order/OrderBazar موجود می‌سازد.
        """
        if qty <= 0:
            raise ValidationError("تعداد رزرو باید مثبت باشد")
        if order_obj.cancel:
            raise ValidationError("این سفارش لغو شده است")
        if order_obj.item_id != factor_item.goods_code_id:
            raise ValidationError("کالای سفارش با ردیف فاکتور هم‌خوانی ندارد")

        free = self.order_free_qty(order_obj)
        if free < qty:
            raise ValidationError(
                f"موجودی آزاد سفارش کافی نیست. آزاد: {free}، درخواست: {qty}"
            )

        kwargs = {'fi': factor_item, 'quantity': qty}
        if isinstance(order_obj, Order):
            kwargs['order'] = order_obj
        elif isinstance(order_obj, OrderBazar):
            kwargs['order_bazar'] = order_obj
        else:
            raise ValidationError("نوع سفارش نامعتبر است")
        return FactorItemSupplyLocation.objects.create(creator_user=factor_item.creator_user,
                                                       editor_user=factor_item.editor_user,
                                                       **kwargs)

    def _warehouse_matches(self, factor_item, sl):
        """A reservation is tied to exactly one portal item."""
        return (
            sl.wh_reserve_id is not None
            and sl.wh_reserve.item_id == factor_item.goods_code_id
            and not sl.wh_reserve.cancel
            and not sl.wh_reserve.is_deleted
            and not sl.is_deleted
        )

    def _validate_transfer_source(self, factor_item, source_sl, qty, user,
                                  group, source_id):
        """Reject mismatched sources before any reservation is changed."""
        if not isfinite(qty) or qty <= 0:
            raise ValidationError("تعداد برداشت از رزرو باید مثبت باشد")
        if not self._can_take_from_others(user, source_sl):
            raise PermissionDenied("شما اجازه‌ی برداشت از رزرو دیگران را ندارید")
        if source_sl.is_deleted or not source_sl.fi_id:
            raise ValidationError("رزرو منبع دیگر معتبر نیست")

        src_fi = source_sl.fi
        src_factor = src_fi.factor
        if (src_fi.is_deleted or src_factor.is_deleted or src_factor.cancel
                or src_factor.sepidar_id is not None):
            raise ValidationError("رزرو منبع دیگر فعال نیست")
        if src_factor.pk == factor_item.factor_id:
            raise ValidationError("نمی‌توان از رزرو ردیف دیگری در همین فاکتور برداشت کرد")
        if src_fi.goods_code_id != factor_item.goods_code_id:
            raise ValidationError("رزرو انتخاب‌شده متعلق به کالای دیگری است")

        if group == 'warehouse':
            if (not self._warehouse_matches(factor_item, source_sl)
                    or source_sl.wh_reserve.sepidar_wh_code != source_id):
                raise ValidationError("کالا یا انبار رزرو با محل تامین انتخاب‌شده تطابق ندارد")
            available = min(source_sl.quantity, source_sl.wh_reserve.quantity)
        elif group in ('foreign', 'market'):
            order = self._sl_order_obj(source_sl)
            actual_id = (source_sl.order_id if group == 'foreign'
                         else source_sl.order_bazar_id)
            if (source_sl.wh_reserve_id or actual_id != source_id or order is None
                    or (group == 'market' and source_sl.order_id is not None)
                    or order.cancel or order.is_deleted
                    or order.item_id != factor_item.goods_code_id):
                raise ValidationError("رزرو سفارش با محل تامین یا کالای انتخاب‌شده تطابق ندارد")
            available = source_sl.quantity
        else:
            raise ValidationError("نوع محل تامین نامعتبر است")
        if available < qty:
            raise ValidationError(
                f"رزرو منبع کافی نیست. موجود: {available}، درخواست: {qty}"
            )

    # ─── C) برداشت از رزرو دیگران روی انبار ───────────────
    def _take_from_warehouse_reserve(self, factor_item, source_sl, qty, user):
        """Transfer an existing warehouse allocation without consuming free stock."""
        if source_sl.wh_reserve_id is None:
            raise ValidationError("منبع انتخاب‌شده یک رزرو انبار نیست")
        self._validate_transfer_source(
            factor_item, source_sl, qty, user, 'warehouse',
            source_sl.wh_reserve.sepidar_wh_code,
        )

        # کاهش از منبع
        source_sl.wh_reserve.quantity -= qty
        source_sl.wh_reserve.save(update_fields=['quantity'])
        source_sl.quantity -= qty
        source_sl.save(update_fields=['quantity'])

        # Merge only into this row's reserve for the SAME item and warehouse.
        preview_wh_reserve = (
            factor_item.factoritemsupplylocation_set
            .filter(
                wh_reserve__item_id=factor_item.goods_code_id,
                wh_reserve__sepidar_wh_code=source_sl.wh_reserve.sepidar_wh_code,
                wh_reserve__is_deleted=False,
                wh_reserve__cancel=False,
                taken_from__isnull=True,
                is_deleted=False,
            ).select_related('wh_reserve').order_by('-quantity', 'pk').first()
        )
        if preview_wh_reserve is not None:
            preview_wh_reserve.quantity += qty
            preview_wh_reserve.save(update_fields=['quantity'])
            preview_wh_reserve.wh_reserve.quantity += qty
            preview_wh_reserve.wh_reserve.save(update_fields=['quantity'])
        else:
            # ایجاد رزرو جدید
            new_wh = WhReserve.objects.create(
                item=source_sl.wh_reserve.item,
                sepidar_wh_code=source_sl.wh_reserve.sepidar_wh_code,
                quantity=qty,
                creator_user=user, editor_user=user
            )
            new_sl = FactorItemSupplyLocation.objects.create(
                fi=factor_item,
                wh_reserve=new_wh,
                quantity=qty,
                taken_from=None,  #source_sl, # نیازی نیست بدانیم از چه کسی قرض گرفته ایم
                creator_user=user,
                editor_user=user,
            )

        self._notify_taken(source_sl, user, qty)
        # return new_sl

    # ─── D) برداشت از رزرو دیگران روی سفارش ───────────────
    def _take_from_order_reserve(self, factor_item, source_sl, qty, user):
        """
        از یک SupplyLocation که روی Order یا OrderBazar نشسته، qty واحد برمی‌دارد.
        یک SupplyLocation جدید روی همان سفارش با taken_from می‌سازد.
        """
        group = 'foreign' if source_sl.order_id else 'market'
        source_id = source_sl.order_id or source_sl.order_bazar_id
        self._validate_transfer_source(
            factor_item, source_sl, qty, user, group, source_id
        )

        # کاهش از منبع
        source_sl.quantity -= qty
        source_sl.save(update_fields=['quantity'])

        # ساخت SL جدید روی همان سفارش
        kwargs = {
            'fi': factor_item,
            'quantity': qty,
            'taken_from': None,  #source_sl, # نیازی نیست بدانیم از چه کسی قرض گرفته ایم
            'creator_user': user,
            'editor_user': user
        }
        if source_sl.order_id:
            kwargs['order'] = source_sl.order
        else:
            kwargs['order_bazar'] = source_sl.order_bazar
        new_sl = FactorItemSupplyLocation.objects.create(**kwargs)

        self._notify_taken(source_sl, user, qty)
        return new_sl

    # ─── E) ثبت سفارش جدید (بازار یا خارجی) ───────────────
    def _create_new_order(self, factor_item, group, qty, user, **extras):
        """
        یک Order یا OrderBazar جدید می‌سازد و یک SupplyLocation روی آن.
        extras در صورت لزوم به سازنده‌ی Order/OrderBazar پاس می‌شود
        (مثل order_title، order_number، currency، qi، …).
        """
        if qty <= 0:
            raise ValidationError("تعداد سفارش باید مثبت باشد")

        if group == 'foreign':
            order = Order.objects.create(
                item=factor_item.goods_code, quantity=qty, creator_user=user, editor_user=user,
                customer_party_id=factor_item.factor.customer_party_id, qi=factor_item.qi,
                **extras
            )
            order.last_work_flow = WorkFlow.objects.create(action='draft', flow_name='order', wf_status=5,
                                                           creator_user=order.creator_user,
                                                           editor_user=order.editor_user,
                                                           from_user=order.creator_user,
                                                           to_user=order.creator_user,
                                                           content_type=order.__class__.content_type(), object_id=order.pk,
                                                           belong_to_group='sales_user', current_state_name='پیش نویس',
                                                           wf_description='ایجاد شده از صفحه فاکتور',
                                                           state='پیش نویس')
            order.save(update_fields=['last_work_flow'])
            sl_kwargs = {'order': order}
        elif group == 'market':
            order = OrderBazar.objects.create(
                item=factor_item.goods_code, creator_user=user, editor_user=user, **extras
            )
            # OrderBazar در مدل شما quantity ندارد — اضافه شده در پیشنهاد قبلی
            order.quantity = qty
            order.save(update_fields=['quantity'])
            sl_kwargs = {'order_bazar': order}
        else:
            raise ValidationError(f"گروه نامعتبر برای ثبت سفارش جدید: {group}")

        return FactorItemSupplyLocation.objects.create(
            fi=factor_item, quantity=qty, creator_user=user, editor_user=user, **sl_kwargs
        )

    # ─── F) آزادسازی با حفظ زنجیره ─────────────────────────
    # def _release(self, sl):
    #     """
    #     یک SupplyLocation را آزاد می‌کند:
    #       ۱) فرزندان (SLs که از این برداشته‌اند) → جد این (chain-update)
    #       ۲) qty به منشأ بازگردانده می‌شود اگر منشأ ویرایش‌پذیر است و کمبود دارد
    #       ۳) WhReserve مرتبط (اگر بود) و خود SL حذف می‌شوند
    #     """
    #     qty = sl.quantity
    #     src = sl.taken_from  # ممکن است None باشد
    #
    #     # ۱) فرزندان به جد منتقل می‌شوند
    #     FactorItemSupplyLocation.objects.filter(taken_from=sl).update(
    #         taken_from=src
    #     )
    #
    #     wh_to_delete = sl.wh_reserve if sl.wh_reserve_id else None
    #     sl.delete()
    #     if wh_to_delete:
    #         wh_to_delete.delete()

    def _release(self, sl, released):
        """
        آزادسازی نرم یک SupplyLocation:
          ۱) فرزندان زنجیره‌ی taken_from به جدِ این SL منتقل می‌شوند
          ۲) رزرو انبار: WhReserve حذف می‌شود → موجودی به آزاد برمی‌گردد
          ۳) سفارش: منشأ اصلی ثبت می‌شود؛ بازگشت موجودی از طریق محاسبه‌ی free
             (سفارش قفل‌شده موجودی‌اش آزاد نمی‌شود — به بخش ۶ رجوع کن)
          ۴) خود SL با is_deleted=True باقی می‌ماند و از ردیف جدا می‌شود
        """
        src = sl.taken_from

        # ۱) فرزندان به جد منتقل می‌شوند
        FactorItemSupplyLocation.objects.filter(
            taken_from=sl, is_deleted=False
        ).update(taken_from=src)

        if self._sl_is_warehouse(sl):
            # ۲) انبار: اول FK را null کن تا حذف WhReserve، SL را cascade نکند
            wh = sl.wh_reserve
            sl.wh_reserve = None
            sl.is_deleted = True
            sl.fi = None
            sl.save(update_fields=['wh_reserve', 'is_deleted', 'fi'])
            wh.delete()  # بازگشت موجودی به آزاد
            return

        # ۳) سفارشی: حفظ ردپای منبع برای پیگیری سفارش بی‌فاکتور
        order_obj = self._sl_order_obj(sl)
        if order_obj is not None and not sl.original_source_type:
            sl.original_source_type = 'foreign' if sl.order_id else 'bazar'
            sl.original_source_id = order_obj.pk

        released.add(sl.pk)
        sl.delete()
        # sl.is_deleted = True
        # sl.fi = None
        # sl.save(update_fields=[
        #     'is_deleted', 'fi',
        #     'original_source_type', 'original_source_id',
        # ])

    # ─── سطح بالا (فاز ۳) ──────────────────────────────

    # ─── تنظیم تعداد یک SL موجود ────────────────────────
    def _adjust_quantity(self, sl, new_qty, user, released):
        """
        تعداد یک SL موجود را تنظیم می‌کند بدون حذف‌و‌ساخت مجدد.
        رشد یا کاهش، با حفظ شناسه (و در نتیجه حفظ taken_from فرزندان).
        new_qty=0 معادل _release است.
        """
        if new_qty < 0:
            raise ValidationError("تعداد نمی‌تواند منفی باشد")
        if new_qty == sl.quantity:
            return sl
        if new_qty == 0:
            self._release(sl, released)
            return None

        delta = new_qty - sl.quantity
        if delta > 0:
            self._grow_sl(sl, delta, user)
        elif sl.order_bazar_id and (order := self._market_order_for_reduction(sl, new_qty, user)) is not None:
            order.extra_data.request = sl.extra_data.request = SimpleNamespace(user=user)
            order.quantity = sl.quantity = new_qty
            order.save()
            sl.save(update_fields=['quantity'])
        else:
            self._shrink_sl(sl, -delta)
        return sl

    def _grow_sl(self, sl, delta, user):
        """افزایش تعداد یک SL — نیاز به ظرفیت از منشأ یا free pool دارد."""
        if sl.wh_reserve_id and not self._warehouse_matches(sl.fi, sl):
            raise ValidationError("رزرو موجود با کالای ردیف فاکتور تطابق ندارد")
        if sl.taken_from_id is None:
            # از free pool منبع
            if sl.wh_reserve_id:
                item = sl.wh_reserve.item
                stockref = sl.wh_reserve.sepidar_wh_code
                free = self.warehouse_free_qty(item, stockref, fresh=True)
                if free < delta:
                    raise ValidationError(
                        f"موجودی آزاد انبار برای افزایش کافی نیست. آزاد: {free}، نیاز: {delta}"
                    )
                sl.wh_reserve.quantity += delta
                sl.wh_reserve.save(update_fields=['quantity'])
            else:
                order_obj = sl.order or sl.order_bazar
                free = self.order_free_qty(order_obj)
                if free < delta:
                    raise ValidationError(
                        f"موجودی آزاد سفارش برای افزایش کافی نیست. آزاد: {free}، نیاز: {delta}"
                    )
            sl.quantity += delta
            sl.save(update_fields=['quantity'])
        else:
            # از منشأ taken_from
            src = sl.taken_from
            if sl.wh_reserve_id:
                group, source_id = 'warehouse', sl.wh_reserve.sepidar_wh_code
            else:
                group = 'foreign' if sl.order_id else 'market'
                source_id = sl.order_id or sl.order_bazar_id
            self._validate_transfer_source(
                sl.fi, src, delta, user, group, source_id
            )
            # کاهش از منبع
            src.quantity -= delta
            src.save(update_fields=['quantity'])
            if src.wh_reserve_id:
                src.wh_reserve.quantity -= delta
                src.wh_reserve.save(update_fields=['quantity'])
            # رشد سمت ما
            sl.quantity += delta
            sl.save(update_fields=['quantity'])
            if sl.wh_reserve_id:
                sl.wh_reserve.quantity += delta
                sl.wh_reserve.save(update_fields=['quantity'])
            self._notify_taken(src, user, delta)

    @staticmethod
    def _market_protected(order, allocation_id, *, released=False):
        if (order.is_deleted or order.cancel or order.is_over
                or order.receipt_in_wh or order.sepidar_wh_code is not None
                or order.buy_factors != [] or order.buy_factor_quantity_in_sepidar not in (None, 0)
                or order.supplier or order.last_work_flow_id or order.workflows.exists() or order.payments.exists()):
            return True

        # Include detached, transferred, zero and soft-deleted evidence. An
        # unrecognized original source cannot prove exclusive market ownership.
        history = FactorItemSupplyLocation.objects.full_queryset()
        if not released:
            history = history.exclude(pk=allocation_id)
        if history.filter(
            Q(order_bazar_id=order.pk) | Q(taken_from_id=allocation_id)
            | (Q(original_source_id=order.pk) & ~Q(original_source_type__in=('foreign', 'order', 'warehouse')))
        ).exists():
            return True

        # Only definitive non-purchases can be ignored, even if a local invoice
        # link has gone missing. Never expire sending or unknown by age.
        state = MarketPurchaseAttempt.State
        return order.purchase_attempt_lines.exclude(
            attempt__state__in=(state.REJECTED, state.ABSENT),
            attempt__invoice_id__isnull=True, attempt__invoice_number='', invoice_line_id__isnull=True,
        ).exists()

    def _market_order_for_reduction(self, sl, new_qty, user):
        # Both operations inspect a direct, full allocation under the purchase lock.
        if (sl.order_id or sl.wh_reserve_id or sl.taken_from_id or sl.original_source_type
                or isinstance(new_qty, bool)
                or not 0 <= new_qty < sl.quantity or not isfinite(sl.quantity)
                or not user.has_perm('factor.cp_factor_item_sales')):
            return None

        order = sl.order_bazar
        if order.quantity != sl.quantity or self._market_protected(order, sl.pk):
            return None

        factor = (Factor.objects.get_access_object(user, lst=False)
                  .select_for_update(of=('self',)).filter(pk=sl.fi.factor_id, is_safe=True, cancel=False).first())
        if factor is None:
            return None
        self._ensure_editable(factor)
        allocation = FactorItemSupplyLocation.objects.select_for_update(of=('self',)).filter(
            pk=sl.pk, fi_id=sl.fi_id, fi__factor=factor, fi__is_deleted=False, fi__sepidar_id__isnull=True,
            fi__goods_code_id=order.item_id, fi__goods_code__is_deleted=False,
            order_bazar=order, quantity=order.quantity, order__isnull=True, wh_reserve__isnull=True,
            taken_from__isnull=True, wh_code__isnull=True, wh_receipt_quantity__isnull=True,
            original_source_type=sl.original_source_type, original_source_id__isnull=True,
        ).only('pk').first()
        return order if allocation is not None else None

    def _shrink_sl(self, sl, delta):
        """کاهش تعداد یک SL — مازاد به منشأ بازمی‌گردد یا به free pool می‌رود."""
        if sl.taken_from_id is not None:
            src = sl.taken_from
            src_fi = src.fi
            valid_origin = (
                not src.is_deleted and src_fi is not None and not src_fi.is_deleted
                and not src_fi.factor.is_deleted and not src_fi.factor.cancel
                and src_fi.factor.sepidar_id is None
                and src_fi.goods_code_id == sl.fi.goods_code_id
            )
            if sl.wh_reserve_id:
                valid_origin = (
                    valid_origin and self._warehouse_matches(sl.fi, src)
                    and src.wh_reserve.sepidar_wh_code == sl.wh_reserve.sepidar_wh_code
                )
            elif src.wh_reserve_id or (src.order_id, src.order_bazar_id) != (
                sl.order_id, sl.order_bazar_id
            ):
                valid_origin = False
            if valid_origin and self._has_shortage(src_fi):
                src.quantity += delta
                src.save(update_fields=['quantity'])
                if src.wh_reserve_id:
                    src.wh_reserve.quantity += delta
                    src.wh_reserve.save(update_fields=['quantity'])
                self._notify_returned(src, delta)

        sl.quantity -= delta
        sl.save(update_fields=['quantity'])
        if sl.wh_reserve_id:
            sl.wh_reserve.quantity -= delta
            sl.wh_reserve.save(update_fields=['quantity'])

    # ─── سطح بالا: sync_factor_item ──────────────────────

    @contextmanager
    def save_factor_items(self, factor, deleted, edits, user):
        """Keep old orders live until all surviving rows have synchronized."""
        changes = [(item, None) for item in deleted]
        changes.extend((item, selections) for item, selections, _ in edits)
        if not changes:
            yield
            return
        with self._market_release_batch(factor, changes, user) as (_, released):
            for item in deleted:
                self._delete_factor_item(item, released)
            yield
            for item, selections, item_changed in edits:
                if item.pk:
                    self._sync_factor_item(item, selections, user, item_changed, released)

    @contextmanager
    def _market_release_batch(self, factor, changes, user, *, cancelling=False):
        """One atomic supply pass. A None selection means deletion of the line."""
        with transaction.atomic():
            locked = Factor.objects.select_for_update(of=('self',)).filter(pk=factor.pk).first()
            if locked is None:
                raise ValidationError("Factor unavailable. Reload the Factor.")
            self._ensure_editable(locked)
            rows = FactorItem.objects.filter(factor=locked).order_by('pk').select_for_update(of=('self',))
            if cancelling:
                changes = [(item, None) for item in rows]
            else:
                ids = {item.pk for item, _ in changes if item.pk}
                if set(rows.filter(pk__in=ids).values_list('pk', flat=True)) != ids:
                    raise ValidationError("Factor items changed. Reload the Factor.")

            self._lock_relevant_rows(changes)
            # Snapshot before ANY deletion can erase a competing or zero-quantity claim.
            planned = {}
            for item, selections in changes:
                if selections is not None:
                    self._validate(item, selections)
                if item.pk:
                    planned[item.pk] = None if selections is None else self._index_new(selections)[0]
            candidates = {}
            locations = FactorItemSupplyLocation.objects.filter(
                fi_id__in=planned, order_bazar_id__isnull=False,
            ).select_related('fi', 'order_bazar').order_by('pk')
            for sl in locations:
                keep = planned[sl.fi_id]
                if keep is not None and ('market', sl.order_bazar_id, sl.taken_from_id) in keep:
                    continue
                order = self._market_order_for_reduction(sl, 0, user)
                if order is not None:
                    operation = 'cancel_factor' if cancelling else (
                        'delete_factor_item' if keep is None else 'release_allocation')
                    candidates[sl.pk] = (order.pk, order.item_id, sl.quantity, sl.fi_id, operation)

            if candidates and not self._sales_edit_window(locked):
                candidates.clear()
            released = set()
            yield changes, released

            # Still inside the same transaction, after all replacement allocations.
            for location_id in sorted(released.intersection(candidates)):
                pk, item_id, quantity, line_id, operation = candidates[location_id]
                order = OrderBazar.objects.filter(pk=pk, item_id=item_id, quantity=quantity).first()
                if order is None or self._market_protected(order, location_id, released=True):
                    continue
                previous_log = order.change_logs.order_by('-pk').values_list('pk', flat=True).first()
                order.is_deleted = True
                order.editor_user = user
                # Preserve even a null historical creator. Attribute the newly generated
                # ChangeLog explicitly and add the origin to that single event.
                order.save()
                log = order.change_logs.get(pk__gt=previous_log or 0, action=2)
                if log.diff_json['fields'].get('is_deleted') != [True, False]:
                    raise ValidationError("Missing market release audit entry.")
                log.extra_data.request = SimpleNamespace(user=user)
                log.diff_json['market_release'] = dict(factor=locked.pk, factor_item=line_id,
                                                       allocation=location_id, operation=operation)
                log.save()

    @staticmethod
    def _sales_edit_window(factor):
        # Cancellation and line removal can bypass the view's state_index < 2 loop.
        latest = factor.get_flow().last()
        if latest is None:
            return factor.last_work_flow_id is None
        if (latest.pk != factor.last_work_flow_id or not latest.state
                or latest.wf_status not in (1, 2, 3, 4, 5)):
            return False
        factor.flow_config = factor.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'Factor')
        if latest.state not in factor.flow_config['flow_state_list']:
            return False
        return 0 <= factor.get_flow_index() < 2

    def sync_factor_item(self, factor_item, new_selections, user, *, item_changed=False):
        """
        نقطه‌ی ورودی اصلی برای ذخیره از فرم.
        new_selections: لیست JSON پارس‌شده از فیلد supply_locations.
        """
        self._ensure_editable(factor_item.factor)
        with self._market_release_batch(factor_item.factor, [(factor_item, new_selections)], user) as (_, released):
            self._sync_factor_item(factor_item, new_selections, user, item_changed, released)

    def _sync_factor_item(self, factor_item, new_selections, user, item_changed, released):
        current = self._index_current(factor_item)
        new_index, new_orders = self._index_new(new_selections)
        obsolete = []
        for key, sl in list(current.items()):
            if sl.wh_reserve_id and not self._warehouse_matches(factor_item, sl):
                if not item_changed:
                    raise ValidationError(
                        "رزرو انبار موجود با کالای ردیف تطابق ندارد؛ ابتدا رزرو ناسازگار را بررسی کنید"
                    )
                obsolete.append(('release', sl))
                del current[key]
        plan = obsolete + self._diff(current, new_index)

        self._apply_plan(factor_item, plan, new_orders, user, released)

    def _lock_relevant_rows(self, changes):
        """Acquire each resource class in PK order across the whole formset."""
        synced = {item.pk for item, selections in changes if selections is not None}
        new_selections = [entry for _, selections in changes for entry in (selections or [])]
        wh_stockrefs = set()
        warehouse_item_ids = {item.goods_code_id for item, selections in changes if selections is not None}
        order_ids = set()
        bazar_ids = set()
        src_sl_ids = set()

        # از وضعیت فعلی
        for sl in FactorItemSupplyLocation.objects.filter(
                fi_id__in=[item.pk for item, _ in changes if item.pk]).select_related('wh_reserve'):
            if sl.order_bazar_id:
                bazar_ids.add(sl.order_bazar_id)
            if sl.fi_id not in synced:
                continue
            if sl.wh_reserve_id:
                wh_stockrefs.add(sl.wh_reserve.sepidar_wh_code)
                warehouse_item_ids.add(sl.wh_reserve.item_id)
            if sl.taken_from_id:
                src_sl_ids.add(sl.taken_from_id)
            if sl.order_id:
                order_ids.add(sl.order_id)

        # از انتخاب‌های جدید
        for e in new_selections:
            if e['is_new']:
                continue
            sid = int(e['source_id']) if e['source_id'] else None
            if sid is None:
                continue
            if e['group'] == 'warehouse':
                wh_stockrefs.add(sid)
            elif e['group'] == 'foreign':
                order_ids.add(sid)
            elif e['group'] == 'market':
                bazar_ids.add(sid)
            for r in e.get('from_reserves', []):
                src_sl_ids.add(int(r['reserve_id']))

        # قفل‌ها (eval queryset برای trigger شدن SELECT FOR UPDATE)
        if wh_stockrefs:
            # A product row exists even if the warehouse has no WhReserve yet.
            list(Item.objects.select_for_update(of=('self',))
                 .filter(pk__in=warehouse_item_ids).order_by('pk'))
            list(WhReserve.objects.select_for_update()
                 .filter(item_id__in=warehouse_item_ids, sepidar_wh_code__in=wh_stockrefs)
                 .order_by('pk'))
        if order_ids:
            list(Order.objects.select_for_update().filter(pk__in=order_ids).order_by('pk'))
        if bazar_ids:
            list(OrderBazar.objects.full_queryset().select_for_update(of=('self',))
                 .filter(pk__in=bazar_ids).order_by('pk'))
        if src_sl_ids:
            list(FactorItemSupplyLocation.objects.select_for_update()
                 .filter(pk__in=src_sl_ids).order_by('pk'))

    def _validate(self, factor_item, new_selections):
        """اعتبارسنجی‌های سراسری روی لیست جدید."""
        total = 0
        warehouse_count = 0
        for e in new_selections:
            free = e.get('qty_free', 0) or 0
            reserves = e.get('from_reserves', []) or []
            if (not isinstance(free, (int, float)) or not isfinite(free) or free < 0
                    or any(not isinstance(r.get('qty'), (int, float))
                           or not isfinite(r['qty']) or r['qty'] <= 0 for r in reserves)):
                raise ValidationError("تعداد محل تامین نامعتبر است")
            if e['is_new'] and (e['group'] not in ('foreign', 'market') or reserves):
                raise ValidationError("نوع محل تامین جدید نامعتبر است")
            others = sum(r['qty'] for r in reserves)
            total += free + others
            if e['group'] == 'warehouse' and (free > 0 or others > 0):
                warehouse_count += 1

        if warehouse_count > 1:
            raise ValidationError("فقط یک انبار در هر ردیف فاکتور مجاز است")
        if total > factor_item.quantity:
            raise ValidationError(
                f"مجموع رزروها ({total}) بیشتر از تعداد ردیف ({factor_item.quantity}) است"
            )
        # توضیح: total < quantity مجاز است (کمبود) — کاربر می‌تواند بعداً تکمیل کند

    def _index_current(self, factor_item):
        """SLs موجود را به دیکشنری key→sl نگاشت می‌کند."""
        result = {}
        for sl in factor_item.factoritemsupplylocation_set.select_related(
                'wh_reserve', 'order', 'order_bazar', 'taken_from'
        ).all():
            if sl.wh_reserve_id and sl.quantity <= 0:
                continue
            if sl.wh_reserve_id:
                group = 'warehouse'
                source_id = sl.wh_reserve.sepidar_wh_code
            elif sl.order_id:
                group = 'foreign'
                source_id = sl.order_id
            elif sl.order_bazar_id:
                group = 'market'
                source_id = sl.order_bazar_id
            else:
                continue  # SL خراب
            key = (group, source_id, sl.taken_from_id)
            if key in result and group == 'warehouse':
                raise ValidationError("رزروهای تکراری این انبار باید بررسی شوند")
            result[key] = sl
        return result

    def _index_new(self, new_selections):
        """لیست JSON را به دیکشنری key→qty + لیست سفارش‌های جدید تبدیل می‌کند."""
        index = {}
        new_orders = []  # [(group, qty), ...]
        for e in new_selections:
            if e['is_new']:
                qty = (e.get('qty_free', 0) or 0)
                if qty > 0:
                    new_orders.append((e['group'], qty))
                continue
            sid = int(e['source_id']) if e['source_id'] else None
            qty_free = e.get('qty_free', 0) or 0
            if qty_free > 0:
                index[(e['group'], sid, None)] = qty_free
            for r in e.get('from_reserves', []) or []:
                rid = int(r['reserve_id'])
                index[(e['group'], sid, rid)] = r['qty']
        return index, new_orders

    def _diff(self, current, new_index):
        """
        لیست عملیات لازم برمی‌گرداند:
          [('release', sl), ('shrink', sl, new_qty),
           ('grow', sl, new_qty), ('create', key, qty)]
        """
        plan = []
        for key, sl in current.items():
            if key not in new_index:
                plan.append(('release', sl))
            else:
                new_qty = new_index[key]
                if new_qty < sl.quantity:
                    plan.append(('shrink', sl, new_qty))
                elif new_qty > sl.quantity:
                    plan.append(('grow', sl, new_qty))
                # مساوی → no-op
        for key, qty in new_index.items():
            if key not in current:
                plan.append(('create', key, qty))
        return plan

    def _apply_plan(self, factor_item, plan, new_orders, user, released):
        """اعمال plan در ترتیب: release → shrink → grow → create → new_orders."""
        for op in plan:
            if op[0] == 'release':
                self._release(op[1], released)
        for op in plan:
            if op[0] == 'shrink':
                self._adjust_quantity(op[1], op[2], user, released)
        for op in plan:
            if op[0] == 'grow':
                self._adjust_quantity(op[1], op[2], user, released)
        for op in plan:
            if op[0] == 'create':
                self._create_from_key(factor_item, op[1], op[2], user)
        for group, qty in new_orders:
            self._create_new_order(factor_item, group, qty, user)

    def _create_from_key(self, factor_item, key, qty, user):
        """dispatch به عملیات اتمی مناسب بر اساس key."""
        group, source_id, taken_from_id = key
        if taken_from_id is None:
            if group == 'warehouse':
                return self._reserve_from_warehouse_free(factor_item, source_id, qty, user)
            elif group == 'foreign':
                order = Order.objects.get(pk=source_id)
                return self._reserve_from_order_free(factor_item, order, qty)
            elif group == 'market':
                order = OrderBazar.objects.filter(pk=source_id).first()
                if order is None:
                    raise ValidationError("Market order unavailable. Reload the Factor.")
                return self._reserve_from_order_free(factor_item, order, qty)
        else:
            source_sl = FactorItemSupplyLocation.objects.filter(pk=taken_from_id).first()
            if source_sl is None:
                raise ValidationError("رزرو انتخاب‌شده یافت نشد")
            self._validate_transfer_source(
                factor_item, source_sl, qty, user, group, source_id
            )
            if group == 'warehouse':
                return self._take_from_warehouse_reserve(factor_item, source_sl, qty, user)
            return self._take_from_order_reserve(factor_item, source_sl, qty, user)
        raise ValidationError(f"ترکیب نامعتبر در plan: {key}")

    # ─── رسید سفارش به انبار ─────────────────────────────

    @transaction.atomic
    def receive_order(self, order_obj, stockref, user):
        """
        وقتی سفارش به انبار سپیدار رسید:
          - برای هر SL مرتبط (فقط فاکتورهای ویرایش‌پذیر) یک WhReserve می‌سازد
          - SL ها از order/order_bazar به wh_reserve منتقل می‌شوند
          - original_source_type/id ثبت می‌شود (اگر قبلاً نبوده)
          - خود سفارش با receipt_in_wh=True و sepidar_wh_code=stockref علامت می‌خورد
        """
        if order_obj.cancel:
            raise ValidationError("سفارش لغو شده قابل رسید نیست")

        is_foreign = isinstance(order_obj, Order)
        fk_name = 'order' if is_foreign else 'order_bazar'
        src_label = 'order' if is_foreign else 'order_bazar'

        # قفل و واکشی
        order_obj = order_obj.__class__.objects.select_for_update().get(pk=order_obj.pk)
        sls = list(
            FactorItemSupplyLocation.objects
            .select_for_update()
            .filter(**{fk_name: order_obj})
            .filter(
                fi__isnull=False, fi__is_deleted=False,
                fi__factor__sepidar_id__isnull=True,
                fi__factor__cancel=False, fi__factor__is_deleted=False,
            )
            .order_by('pk')
        )

        for sl in sls:
            if sl.fi.goods_code_id != order_obj.item_id:
                raise ValidationError("کالای سفارش با ردیف فاکتور تطابق ندارد")
            new_wh = WhReserve.objects.create(
                item=order_obj.item,
                sepidar_wh_code=stockref,
                quantity=sl.quantity,
            )
            update_fields = ['wh_reserve', fk_name]
            sl.wh_reserve = new_wh
            setattr(sl, fk_name, None)
            if not sl.original_source_type:
                sl.original_source_type = src_label
                sl.original_source_id = order_obj.pk
                update_fields += ['original_source_type', 'original_source_id']
            sl.save(update_fields=update_fields)

        order_obj.receipt_in_wh = True
        order_obj.sepidar_wh_code = stockref
        upd = ['receipt_in_wh', 'sepidar_wh_code']
        if is_foreign:
            order_obj.is_over = True
            upd.append('is_over')
        order_obj.save(update_fields=upd)

    # ─── لغو فاکتور ──────────────────────────────────────

    @transaction.atomic
    def cancel_factor(self, factor, user):
        """آزادسازی همه‌ی محل تامین‌های فاکتور و علامت‌گذاری به‌عنوان لغوشده."""
        self._ensure_editable(factor)
        with self._market_release_batch(factor, [], user, cancelling=True) as (changes, released):
            for fi, _ in changes:
                for sl in fi.factoritemsupplylocation_set.select_for_update().order_by('pk'):
                    self._release(sl, released)

        factor.cancel = True
        factor.save(update_fields=['cancel'])

    def delete_factor_item(self, factor_item, user):
        self._ensure_editable(factor_item.factor)
        with self._market_release_batch(factor_item.factor, [(factor_item, None)], user) as (_, released):
            self._delete_factor_item(factor_item, released)

    def _delete_factor_item(self, factor_item, released):
        self._ensure_item_deletable(factor_item)

        sls = list(
            factor_item.factoritemsupplylocation_set
            .select_for_update()
            .filter(is_deleted=False)
        )
        for sl in sls:
            self._release(sl, released)  # اول محل تامین‌ها آزاد/جدا می‌شوند

        # factor_item.delete()  # حالا ردیف بدون cascade روی SLها حذف می‌شود
        factor_item.is_deleted = True
        factor_item.save(update_fields=['is_deleted'])

    EPS = 1e-6

    @transaction.atomic
    def migrate_bazar_order_to_warehouse(self, order_bazar, wh_code, received_qty):
        """
        پس از رسید سفارش بازار در انبار:
        همه‌ی SLهای متصل به این سفارش به‌صورت FIFO به رزرو انبار تبدیل می‌شوند.
        - تا جای موجودی رسید: SL با تعداد کامل خودش.
        - SLهای پایانی که موجودی نمی‌رسد: باز هم تبدیل می‌شوند، ولی با تعداد رسیده
          (کمبود) و از سفارش جدا می‌شوند. هیچ SLی روی سفارش باقی نمی‌ماند.
        """
        sls = list(
            FactorItemSupplyLocation.objects
            .select_for_update()
            .filter(order_bazar_id=order_bazar.pk, is_deleted=False)
            .filter(
                fi__isnull=False, fi__is_deleted=False,
                fi__factor__sepidar_id__isnull=True,
                fi__factor__cancel=False, fi__factor__is_deleted=False,
            )  # فقط فاکتورهای فعال و ارسال‌نشده
            .order_by('pk')  # FIFO
        )
        if not sls:
            return

        budget = float(received_qty)

        for sl in sls:
            if sl.fi.goods_code_id != order_bazar.item_id:
                raise ValidationError("کالای سفارش بازار با ردیف فاکتور تطابق ندارد")
            receipt = min(sl.quantity, max(budget, 0.0))
            fi_wh_sl = FactorItemSupplyLocation.objects.filter(
                fi=sl.fi,
                wh_reserve__item_id=order_bazar.item_id,
                wh_reserve__sepidar_wh_code=wh_code,
                wh_reserve__is_deleted=False,
                wh_reserve__cancel=False,
                taken_from__isnull=True,
            ).select_related('wh_reserve').order_by('-quantity', 'pk').first()
            if fi_wh_sl:
                previous_received = (
                    fi_wh_sl.wh_receipt_quantity
                    if fi_wh_sl.wh_receipt_quantity is not None else fi_wh_sl.quantity
                )
                fi_wh_sl.quantity += sl.quantity
                fi_wh_sl.wh_reserve.quantity += sl.quantity
                sl.is_deleted = True
                order_bazar.is_over = True
                sl.save(update_fields=['is_deleted'])
                fi_wh_sl.wh_reserve.save(update_fields=['quantity'])
                fi_wh_sl.wh_receipt_quantity = previous_received + receipt
                fi_wh_sl.save(update_fields=['quantity', 'wh_receipt_quantity'])
                order_bazar.save(update_fields=['is_over'])
            else:
                wh = WhReserve.objects.create(
                    item=order_bazar.item,
                    sepidar_wh_code=wh_code,
                    quantity=sl.quantity,  # رزرو به اندازه‌ی نیاز ردیف
                )

                sl.order_bazar = None  # جدا از سفارش
                sl.wh_reserve = wh
                sl.wh_code = wh_code
                sl.wh_receipt_quantity = receipt  # چقدر واقعاً رسید شد (کمبود اینجا دیده می‌شود)
                if not sl.original_source_type:
                    sl.original_source_type = 'bazar_order'
                    sl.original_source_id = order_bazar.pk
                sl.save(update_fields=[
                    'order_bazar', 'wh_reserve', 'wh_code', 'wh_receipt_quantity',
                    'original_source_type', 'original_source_id',
                ])

            budget = max(budget - receipt, 0.0)

@timer
def _wh_entry(stockref, name, sepidar_qty, fi, others_by_wh,
              own_wh_qty, reserved_by_wh):
    key = (fi.goods_code_id, stockref)
    free_qty = float(sepidar_qty) - float(reserved_by_wh.get(key, 0))
    own_free_qty = own_wh_qty.get((stockref, None), 0)
    other_reserves = []
    displayed_ids = set()
    for loc in others_by_wh.get(key, []):
        if loc.fi_id == fi.pk or loc.fi.factor_id == fi.factor_id:
            continue
        transferable = min(loc.quantity, loc.wh_reserve.quantity)
        if transferable <= 0:
            continue
        preselected = own_wh_qty.get((stockref, loc.pk), 0)
        other_reserves.append({
            'id': loc.pk,
            'qty': transferable,
            'max_qty': transferable + preselected,
            'owner': str(loc.fi.factor.creator_user),
            'factor': loc.fi.factor,
            'preselected_qty': preselected,
        })
        displayed_ids.add(loc.pk)

    # Keep historical taken_from allocations visible, even if their source
    # is exhausted or no longer active. They can be kept/reduced, not grown.
    for (warehouse, source_id), own_qty in own_wh_qty.items():
        if warehouse != stockref or source_id is None or source_id in displayed_ids:
            continue
        other_reserves.append({
            'id': source_id,
            'qty': 0,
            'max_qty': own_qty,
            'owner': 'رزرو قبلی (غیرقابل افزایش)',
            'factor': None,
            'preselected_qty': own_qty,
        })

    return {
        'id': stockref,
        'name': name,
        'sepidar_qty': sepidar_qty,
        'free_qty': free_qty,
        'max_free_qty': max(0, free_qty) + own_free_qty,
        'other_reserves_total': sum(row['qty'] for row in other_reserves),
        'preselected_qty_free': own_free_qty,
        'other_reserves': other_reserves,
    }


@timer
def _order_entry(obj, others_by_id, own_qty_by_key, qty_field):
    others = others_by_id.get(obj.id, [])
    # others_total = sum(loc.quantity for loc in others)
    others_total = (getattr(obj, 'used', 0) or 0) - (getattr(obj, 'used_by_self', 0) or 0)
    total_qty = getattr(obj, qty_field)

    return {
        'id': obj.id,
        'name': obj.order_title or obj.order_number or f"سفارش {obj.id}",
        'total_qty': total_qty,
        'free_qty': total_qty - others_total,
        'other_reserves_total': others_total,
        'preselected_qty_free': own_qty_by_key.get((obj.id, None), 0),
        'final_arrive_date': getattr(obj, 'estimate_arrive_at', None) or '-',
        'other_reserves': [
            {
                'id': loc.id,
                'qty': loc.quantity,
                # 'owner': str(loc.factor_item.factor.creator_user),
                'owner': str(loc.fi.factor.creator_user),
                'preselected_qty': own_qty_by_key.get((obj.id, loc.id), 0),
                'factor': loc.fi.factor
            }
            for loc in [] #others  فعلا نمیخواییم از رزرو سفارش دیگران انتخاب کنیم
        ],
    }


@timer
def attach_supply(factor_items):
    """Attach supply options, sharing the product list's Sepidar snapshot.

    Warehouse quantities are batched by portal item PK and warehouse code;
    reservations on non-warehouse orders retain their existing behavior.
    """
    items = list(factor_items)
    if not items:
        return

    portal_item_ids = {fi.goods_code_id for fi in items if fi.goods_code_id}
    own_item_ids = [fi.pk for fi in items if fi.pk]
    stock_snapshot = Item.stock_quantity_snapshot() if portal_item_ids else {}

    # Aggregate existing warehouses too, but offer them only on their own rows.
    selectable_warehouse_codes = {2, 61, 73}
    own_locs_by_row = {
        fi.pk: list(fi.factoritemsupplylocation_set.all())
        for fi in items if fi.pk
    }
    warehouse_codes = set(selectable_warehouse_codes)
    for locs in own_locs_by_row.values():
        warehouse_codes.update(
            loc.wh_reserve.sepidar_wh_code
            for loc in locs
            if loc.wh_reserve_id
            and not loc.is_deleted
            and loc.quantity > 0
        )

    reserved_by_wh = Item.reserved_quantities_in_portal(
        portal_item_ids,
        warehouse_codes
    )

    bo_qs = OrderBazar.objects.filter(
                item_id__in=portal_item_ids,
                is_over=False,
                receipt_in_wh=False,
            ).annotate(
                used=Coalesce(Sum('order_bazar_fis__quantity'), Value(0.0),),
                used_by_self=Coalesce(
                    Sum(
                        'order_bazar_fis__quantity',
                        filter=Q(order_bazar_fis__fi_id__in=own_item_ids),
                    ),
                    Value(0.0),
                ),
            ).filter(
                Q(used__lt=F('quantity')) | Q(used_by_self__gt=0)
            )

    bo_by_goods = defaultdict(list)
    for o in bo_qs:
        bo_by_goods[o.item].append(o)

    fo_qs = Order.objects.filter(
                item_id__in=portal_item_ids,
                is_over=False,
                is_wh=False
            ).annotate(
                used=Coalesce(Sum('order_fis__quantity'), Value(0.0)),
                used_by_self=Coalesce(
                    Sum(
                        'order_fis__quantity',
                        filter=Q(order_fis__fi_id__in=own_item_ids),
                    ),
                    Value(0.0),
                ),
            ).filter(
                Q(used__lt=F('quantity')) | Q(used_by_self__gt=0)
            )
    fo_by_goods = defaultdict(list)
    for o in fo_qs:
        fo_by_goods[o.final_item].append(o)

    # سفارش‌هایی که تمام ظرفیتشان رزرو شده‌اند
    fully_used_bo = (
        OrderBazar.objects
        .annotate(total_used=Sum('order_bazar_fis__quantity'))
        .filter(total_used__gte=F('quantity'))
        .values('id')
    )
    fully_used_fo = (
        Order.objects
        .annotate(total_used=Sum('order_fis__quantity'))
        .filter(total_used__gte=F('quantity'))
        .values('id')
    )

    others_qs = (
        FactorItemSupplyLocation.objects
        .filter(
            fi__goods_code__in=portal_item_ids,
            wh_reserve__isnull=True,
            quantity__gt=0,
            fi__factor__sepidar_id__isnull=True,
            # fi__factor__last_work_flow__current_state_name__in=const.FACTOR_OPEN_FOR_RESERVE_STATE
        )
        .exclude(fi_id__in=own_item_ids)
        .exclude(order_bazar_id__in=fully_used_bo)  # سفارش‌های بازار پر
        .exclude(order_id__in=fully_used_fo)  # سفارش‌های خارجی پر
        .select_related(
            'fi__factor__creator_user',
            'wh_reserve',
        )
    ).distinct()

    others_by_wh = defaultdict(list)
    others_by_bo = defaultdict(list)
    others_by_fo = defaultdict(list)
    for loc in others_qs:
        if loc.wh_reserve_id:
            continue
        elif loc.order_bazar_id:
            others_by_bo[loc.order_bazar_id].append(loc)
        elif loc.order_id:
            others_by_fo[loc.order_id].append(loc)

    warehouse_reserves = Item.active_warehouse_reservations().filter(
        wh_reserve__item_id__in=portal_item_ids,
        wh_reserve__sepidar_wh_code__in=warehouse_codes,
        fi__goods_code_id=F('wh_reserve__item_id'),
    ).select_related('fi__factor__creator_user', 'wh_reserve')
    for loc in warehouse_reserves:
        key = (loc.wh_reserve.item_id, loc.wh_reserve.sepidar_wh_code)
        others_by_wh[key].append(loc)

    # ─── ۳) ساخت supply برای هر ردیف ───
    for fi in items:
        # انتخاب‌های خود این ردیف (از پری‌فچ، بدون کوئری اضافه)
        own_locs = own_locs_by_row.get(fi.pk, [])
        own_wh_qty = {}
        own_bo_qty = {}
        own_fo_qty = {}
        for loc in own_locs:
            if loc.is_deleted or loc.quantity <= 0:
                continue  # SL خالی‌شده (ghost) را نادیده بگیر
            if loc.wh_reserve_id:
                if (loc.wh_reserve.item_id != fi.goods_code_id
                        or loc.wh_reserve.cancel or loc.wh_reserve.is_deleted):
                    continue
                key = (loc.wh_reserve.sepidar_wh_code, loc.taken_from_id)
                own_wh_qty[key] = own_wh_qty.get(key, 0) + loc.quantity
            elif loc.order_bazar_id:
                key = (loc.order_bazar_id, loc.taken_from_id)
                own_bo_qty[key] = own_bo_qty.get(key, 0) + loc.quantity
            elif loc.order_id:
                key = (loc.order_id, loc.taken_from_id)
                own_fo_qty[key] = own_fo_qty.get(key, 0) + loc.quantity

        # Use the very same stock quantities (keyed by SKU) as Item.qty_str.
        # Keep own reservations selectable even when Sepidar reports zero stock.
        warehouses = []
        if fi.goods_code_id:
            stocks = stock_snapshot.get(str(fi.goods_code.sku), {})
            stocks_by_code = {
                int(code_name.split('__', 1)[0]):
                    (code_name.split('__', 1)[1], qty)
                for code_name, qty in stocks.items()
            }
            own_codes = {code for code, _ in own_wh_qty}
            for stockref in sorted(selectable_warehouse_codes | own_codes):
                name, quantity = stocks_by_code.get(
                    stockref, (Order.sepidar_wh_map.get(stockref, str(stockref)), 0)
                )
                if quantity <= 0 and stockref not in own_codes:
                    continue
                warehouses.append(_wh_entry(
                    stockref, name, quantity, fi, others_by_wh,
                    own_wh_qty, reserved_by_wh,
                ))

        fi.supply = {
            'warehouses': warehouses,
            'market_orders': [
                _order_entry(o, others_by_bo, own_bo_qty, 'quantity')
                for o in bo_by_goods.get(fi.goods_code, [])
            ],
            'foreign_orders': [
                _order_entry(o, others_by_fo, own_fo_qty, 'quantity')
                for o in fo_by_goods.get(fi.goods_code, [])
            ],
        }
