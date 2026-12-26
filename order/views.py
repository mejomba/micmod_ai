from datetime import timedelta, datetime
from math import isfinite
from urllib.parse import quote

from files.models import File
from tools.utils import to_jalali_date
import jdatetime
from ajax_datatable import AjaxDatatableView
from django.conf import settings
from django.contrib.humanize.templatetags.humanize import intcomma
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.contenttypes.models import ContentType
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Sum, F, ExpressionWrapper, FloatField, Q, BooleanField, Value, Func, IntegerField, Count, \
    DurationField
from django.db.models import Prefetch, prefetch_related_objects
from django.db.models.expressions import RawSQL
from django.db.models.functions import Coalesce, Now
from django.forms import modelformset_factory
from django.db.models import Sum, F, ExpressionWrapper, FloatField, Q, Value, Case, When, IntegerField, Subquery, \
    OuterRef, CharField
from django.db.models.functions import Coalesce, NullIf
from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, Http404, JsonResponse, HttpResponseNotAllowed, HttpResponseForbidden, HttpResponseBadRequest
from django.template.loader import render_to_string
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.safestring import mark_safe
from django.utils.html import escape, format_html
from django.views import View
from django.views.generic import ListView
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from _keenthemes import KTLayout
from comments.forms import CommentsForm
from core.permissions import HasShopPermission
from core.views import BaseView, Base
from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from extra_data.models import ItemWeight
from factor.services.supply import SupplyLocationService
from inquiry.models import Supplier
from micmod_base.models import QuotationItem, SupplyStatus
from micmod_base.base import Currency
from payment.models import PaymentOrder, Payment
from sepidar.api_call import SepidarApiCall
from sepidar.models import Dl
from tools.utils import is_ajax, parse_number
from workflow.models import WorkFlow, FlowAdminGroup
from changelog.models import ChangeLog
from .trade_payment_schedule import render_payment_links, render_payment_schedule
from .trade_payment_filters import apply_payment_filter, payment_totals, PAYMENT_FILTERS
from .trade_order_excel import EXPORT_FIELDS, PAYMENT_KEYS, selected_fields, build_order_export
from .order_list_access import (
    MAC_PRIVATE_FIELDS, PRIVATE_ORDER_FIELDS, can_view_order_payments, can_view_order_prices,
    is_mac_price_viewer, mac_order_scope, order_price_columns, order_price_text, order_price_values,
    restricted_payment_request, visible_order_filters,
)
from .order_list_brand_packaging import (
    add_brand_packaging_columns, annotate_brand_packaging, apply_brand_packaging_cells,
)
from .packing_error_messages import packing_error_payload
from .packing_change_history import build_packing_change_history
from .packing_workflow_timeline import build_packing_workflow_timeline
from .packing_volume import calculate_packing_volume, parse_packing_size, parse_packing_volume, resolve_packing_volume
from .packing_excel import build_packing_workbook, XLSX_CONTENT_TYPE
from .packing_inline_labels import normalize_packing_label, packing_label_suggestions
from .packing_carton_size import reconcile_carton_sizes
from .gio_planning_views import gio_planning
from .packing_planning_views import packing_planning
from .consolidation_views import consolidation
from .packing_planning import packing_capacity_queryset, validate_new_packing_allocation
from .packing_picker_forecast import ReadinessFilter, readiness_cell, readiness_page, with_readiness_day
from .packing_allocations import create_packing_item, lock_orders, validate_new_row
from .packing_proposals import (
    ERRORS as PROPOSAL_ERRORS, ProposalError, actual_unavailable_reason, apply_proposal_command, can_edit_proposals,
    guard_actual_row_add, guard_packing_exit,
    lock_proposal_commands, parse_proposal_commands, positive_id, proposal_eligibility_filter,
    proposal_error_payload, require_proposal_editor,
)
from .packing_comments import attach_packing_comment_counts
from .packing_proposal_views import other_pending_proposals, selected_proposal_rows
from .gio_planning import order_access_scope, scoped_orders
from .gio_planning import (can_plan, ready_orders, validate_new_allocation,
                           validate_gio_item_change)
from .scheduling_rules import PACKING_ALLOCATION_STAGE
from .forecast_presentation import is_farsi, stage_label
from .gio_sepidar import (
    GIOSepidarError, gio_documents_for, gio_is_locked, gio_document_display, group_states,
    plan_gio_groups, send_gio_groups, user_can_send_gio, gio_preview_groups,
    approve_unknown_gio_retry, gio_header_status, gio_registered_group_count,
    manual_save_gio_sepidar_documents,
)
from .form_perm import ORDER_FIELDS_BY_PERMISSION
from .forms import OrderForm, PackingForm, PackingItemForm, GIOForm, GIOItemForm, OrderPaymentForm, \
    OrderPaymentItemForm, OrderPaymentItemFormSet, BazarBuyFactorForm, \
    TradeBuyFactorForm, TradePurchaseItemFormSet, BazarPurchaseItemFormSet, ACNTForm, GIOItemFormSet, BazarOrderForm, \
    OrderSafeForm, OrderDelayReasonModelForm, PackingItemFormSet, PackingSafeForm
from .models import Order, OrderOrder, Packing, PackingItem, GIO, GIOItem, OrderPayment, OrderPaymentItem, ACNT, \
    SepidarOrderDocument, OrderBazar, WhReserve
from translator import get_text as _
from .serializers import OrderSerializer, visible_api_orders
import json
from collections import OrderedDict
import re
from django.db.models import TextField
from django.db.models.functions import Cast

# def factor_order_item(request, sku, quantity):
#     items = get_object_or_404(QuotationItem, goods_code=sku)
#
#     for item in items.goods_code:
#         order_item = OrderItem.objects.create(order__title=item)


def attach_order_prices(user, rows):
    """Document access alone does not grant access to every linked Order."""
    if not is_mac_price_viewer(user):
        return
    ids = {row.order_id for row in rows if row.order_id}
    orders = order_access_scope(user).filter(pk__in=ids, is_deleted=False).select_related('currency')
    prices = {order.pk: order_price_values(order) for order in orders}
    for row in rows:
        row.order_prices = prices.get(row.order_id)


class OrderDetailAccessMixin:
    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_authenticated and user.base_group == 'mac' and not user.is_superuser:
            return qs.filter(self.mac_scope, is_deleted=False)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['can_view_order_payments'] = can_view_order_payments(self.request.user)
        if self.object and is_mac_price_viewer(self.request.user):
            context['order_prices'] = order_price_values(self.object)
        return context


class SafeOrderView(OrderDetailAccessMixin, LoginRequiredMixin, BaseView):
    mac_scope = Q(buy_operator='mac') | Q(pay_operator='mac')
    safe_methods = set()
    template_name = 'order/safe_order.html'
    form_class = OrderSafeForm
    model = Order
    form_struct = {
        'form': OrderSafeForm,
        'childes': [{},]
    }
    flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'OrderView')
    has_flow = True
    wf_last_step_is_open = True
    formset_model = FactorItem

    def check_version(self, *args, **kwargs):
        last_version = self.request.POST.get('last_version')
        current_version = getattr(self.object, 'version', None)
        if int(last_version) != int(current_version):
            link = f"""<a class="btn btn-warning" href='{reverse_lazy("order:order.view.safe", kwargs={"pk": self.object.pk})}'>این دکمه</a>"""
            msg = mark_safe(f"""<span class="text-danger">سفارش ذخیره نشد</span> این سفارش توسط فرد دیگری تغییر یافته است. از طریق {link} صفحه را مجدد لود کنید.""")
            messages.warning(self.request, msg)
            return self.get(self.request, *args, **kwargs)


    def dispatch(self, request, *args, **kwargs):
        view_name = self.request.GET.get('view_name', None)
        if view_name in self.__class__.safe_methods and hasattr(self, view_name):
            method = getattr(self, view_name)
            return method(request, *args, **kwargs)

        return super().dispatch(request, *args, **kwargs)

    def get_form(self, form_class=None):
        return self._build_order_form(**self.get_form_kwargs())

    def _build_order_form(self, data=None, instance=None, initial=None, **kwargs):
        allowed, hidden, show = self._get_order_allowed_fields()
        return OrderSafeForm(allowed_fields=allowed, allowed_hidden=hidden, only_show=show, data=data,
                             instance=instance, initial=initial, **kwargs)

    def _get_order_allowed_fields(self):
        # permissions = self.request.user.get_all_permissions()
        permissions = {
                f"{perm.content_type.app_label}.{perm.codename}"
                for perm in self.request.user.user_permissions.all()
            }
        user_exist_perm = []
        allowed_hidden = []
        allowed_edit = []
        allowed_show = []
        for p in permissions:
            exist_perm = ORDER_FIELDS_BY_PERMISSION.get(p, None)
            if exist_perm:
                user_exist_perm.append(exist_perm)

        for perm in user_exist_perm:
            if perm:
                data = perm.get(self.state_index or 0)
                if data:
                    allowed_hidden += data['hidden']
                    allowed_edit += data['edit']
                    allowed_show += data['show']

        if not allowed_edit and not allowed_show:
            raise PermissionDenied("شما دسترسی لازم برای ویرایش این سفارش را ندارید.")
        hidden = []
        edit = []
        show = []
        for h in allowed_hidden:
            if h not in hidden:
                hidden.append(h)

        for e in allowed_edit:
            if e not in edit:
                edit.append(e)

        for s in allowed_show:
            if s not in show:
                show.append(s)
        if (
            (self.state_index or 0) < 2
            or getattr(self.request.user, 'base_group', None) != 'trade'
        ):
            edit = [field for field in edit if field != 'brand']
        if is_mac_price_viewer(self.request.user):
            edit = [field for field in edit if field not in MAC_PRIVATE_FIELDS]
            hidden = [field for field in hidden if field not in MAC_PRIVATE_FIELDS]
            show = [field for field in show if field not in MAC_PRIVATE_FIELDS]
        return edit, hidden, show

    def get_success_url(self):
        return reverse_lazy('order:order.view.safe', kwargs={'pk': self.object.pk})

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        if self.object:
            # Confirmation reads the committed Order stage and quantity under
            # this same lock, including when a draft saves an existing event.
            self.object = get_object_or_404(Order.objects.select_for_update(), pk=self.object.pk)
        try:
            self.auto_complete()
            if not self.object or not self.object.pk:
                is_new = True
            else:
                is_new = False
                self.check_version()

            self.get_form_kwargs()

            # self.object = self.get_object()
            self.form = self.get_form()
            if not self.form.is_valid():
                return self.render_to_response(self.get_context_data(form=self.form))
            self.form.instance.extra_data.request = self.request
            self.object = self.form.save()
            if not self.object:
                self.object = self.get_object()

            """ set pay_operator_date and buy_operator_date """
            if self.object.pay_operator and not self.object.pay_operator_date:
                self.object.pay_operator_date = timezone.now()
            if self.object.buy_operator and not self.object.buy_operator_date:
                self.object.buy_operator_date = timezone.now()

            if self.form.file_model and self.form.file_groups_2:
                self.object.save_file(request=self.request,
                                      file_groups=self.form.file_groups_2,
                                      file_model=self.form.file_model,
                                      obj=self.object,
                                      input_prefix='file'
                                      )
            saved_comment = self.object.save_comment(self.request, CommentsForm)
            # Cancellation approval is an event, not a condition on comment history.
            # Only a newly persisted approval for this order may activate the flag.
            if (
                saved_comment is not None
                and saved_comment.pk is not None
                and saved_comment.comment_title == 'T'
                and not saved_comment.is_deleted
                and saved_comment.object_id == self.object.pk
                and saved_comment.content_type_id == ContentType.objects.get_for_model(Order).pk
            ):
                self.object.sales_admin_cancel = True
                self.object.extra_data.request = self.request
                self.object.save()

            wf_obj = self.submit_flow(is_new=is_new)
            self.object.last_work_flow = wf_obj
            self.object.extra_data.request = self.request
            self.object.save()

        except Exception as e:
            self.form._non_form_errors = self.form.error_class([str(e)])
            return self.render_to_response(self.get_context_data(form=self.form))

        return redirect(self.get_success_url())

    def submit_flow(self, is_new):
        groups = {
                    0: {"group": "sales_user", "state_name": "پیش نویس"},
                    1: {"group": "sales_admin", "state_name": "تایید مدیر فروش"},
                    2: {"group": "trade_order", "state_name": "تایید بازرگانی"},
                    3: {"group": "trade_order", "state_name": "تایید مهندس"},
                    4: {"group": "trade_order", "state_name": "ارسال به تامین کننده"},
                    5: {"group": "trade_order", "state_name": "تایید تامین کننده"},
                    6: {"group": "trade_order", "state_name": "تایید نهایی بازرگانی"},
                    7: {"group": "trade_order", "state_name": "پرداخت / PACKING / GIO"},
                    8: {"group": "trade_order", "state_name": "مرحله نهایی"},
                }

        last_flow = self.object.last_work_flow
        current_state_index = self.state_index
        if 0 < current_state_index < 8:
            next_state_index = getattr(self, 'state_index') + 1
            previews_state_index = getattr(self, 'state_index') - 1

        if current_state_index == 0:
            next_state_index = getattr(self, 'state_index') + 1
            previews_state_index = 0

        if current_state_index == 8:
            next_state_index = 8
            previews_state_index = getattr(self, 'state_index') - 1

        current_group_name = groups.get(current_state_index).get('group')
        next_group_name = groups.get(next_state_index).get('group')
        previews_group_name = groups.get(previews_state_index).get('group')

        current_state_name = groups.get(current_state_index).get('state_name')
        next_state_name = groups.get(next_state_index).get('state_name')
        previews_state_name = groups.get(previews_state_index).get('state_name')

        if 'next' in self.request.POST:  # 3 next
            current_group_last_wf_obj = self.object.workflows.filter(belong_to_group=next_group_name)
            if current_group_last_wf_obj:
                to_user = current_group_last_wf_obj.latest("pk").from_user
            else:
                next_state_user = get_user_model().objects.filter(groups__name=next_group_name)
                to_user = next_state_user.last()

            wf = WorkFlow.objects.create(action='next', flow_name='order',creator_user=self.request.user,
                                         editor_user=self.request.user, wf_status=3, from_user=getattr(last_flow, "to_user", None) or self.request.user,
                                         to_user=to_user,
                                         content_type=self.model.content_type(), object_id=self.object.pk,
                                         belong_to_group=current_group_name, current_state_name=next_state_name,
                                         wf_description=self.request.POST.get('wf_description'),
                                         state=current_state_name)
            return wf
        elif 'draft' in self.request.POST and (is_new or not last_flow):  # 5 first draft
            wf = WorkFlow.objects.create(action='draft', flow_name='order', wf_status=5,
                                         creator_user=self.request.user,
                                         editor_user=self.request.user,
                                         from_user=self.request.user,
                                         to_user=self.request.user,
                                         content_type=self.model.content_type(), object_id=self.object.pk,
                                         belong_to_group=current_group_name, current_state_name=current_state_name,
                                         wf_description=self.request.POST.get('wf_description'),
                                         state=current_state_name)
            return wf

        elif 'back' in self.request.POST:  # 2 back
            current_group_last_wf_obj = self.object.workflows.filter(belong_to_group=previews_group_name).latest("pk")
            if current_group_last_wf_obj:
                to_user = current_group_last_wf_obj.from_user
            else:
                previews_state_user = get_user_model().objects.filter(groups__name=previews_group_name)
                to_user = previews_state_user.first()

            wf = WorkFlow.objects.create(action='back', flow_name='order',creator_user=self.request.user,
                                         editor_user=self.request.user, wf_status=2,
                                         from_user=last_flow.to_user,
                                         to_user=to_user,
                                         content_type=self.model.content_type(), object_id=self.object.pk,
                                         belong_to_group=current_group_name, current_state_name=previews_state_name,
                                         wf_description=self.request.POST.get('wf_description'),
                                         state=current_state_name)
            return wf

        elif 'change_user' in self.request.POST:  # 4 change user
            to_user = self.request.POST.get('to_current_group_user')
            wf = WorkFlow.objects.create(action='change user', flow_name='order', creator_user=self.request.user,
                                         editor_user=self.request.user, wf_status=4,
                                         from_user=last_flow.to_user,
                                         to_user_id=to_user,
                                         content_type=self.model.content_type(), object_id=self.object.pk,
                                         belong_to_group=current_group_name, current_state_name=current_state_name,
                                         wf_description=self.request.POST.get('wf_description'),
                                         state=current_state_name)
            return wf

        return last_flow

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['o_warning'] = []
        context['app_name'] = self.request.resolver_match.app_name
        if self.object and context['can_view_order_payments'] and self.object.final_item:
            context['trade_price_list'] = self.object.final_item.items.filter(active=True, is_deleted=False)
            context['trade_parent_price_list'] = self.object.final_item.parent.items.filter(~Q(creator_user__groups__name__in=['bazar_user']), active=True, is_deleted=False) if self.object.final_item.parent else self.object.final_item.items.none()
            order_dates = self.object.workflows.filter(state='تایید مدیر فروش', wf_status=3
                                                      ).values_list('created_date', flat=True)
            inquiry_date = context['trade_price_list'].order_by('-created_date').values_list('created_date', flat=True).first()
            diffs = [
                (order_date - inquiry_date)
                for order_date in order_dates
                if inquiry_date and order_date
            ]
            context['inquiry_order_time_difference'] = [
                {
                    "days": d.days,
                    "seconds": d.seconds,
                    "hours": d.seconds // 3600,
                    "total_days": d.total_seconds() / 86400,
                }
                for d in diffs
            ]

        context['section_id'] = 'order'

        if self.request.user.is_superuser:
            context['allow_next'] = True  # context.get('allow_next')
            context['allow_back'] = True  # context.get('allow_back')
        elif self.state_index > 1 and self.request.user.base_group == 'sales':
            """اگر در مراحل بازرگانی بودم کاربر فروش نمیتواند سند را به مرحله بعد و قبل ببرد"""
            context['allow_next'] = False
            context['allow_back'] = False
        elif self.state_index < 2 and not self.request.user.base_group == 'sales':
            """فقط کاربران فروش میتوانند در مراحل اولیه سفارش را جلو عقب بفرستن"""
            context['allow_next'] = False
            context['allow_back'] = False
        elif self.state_index == 1 and not self.request.user.groups.filter(name='sales_admin').exists():
            """در مرحله تایید مدیر فروش کاربر فروش میتواند سفارش را به عقب برگزداند اما نمیتواند جلو ببرد"""
            context['allow_next'] = False
            context['allow_back'] = True
        else:
            context['allow_next'] = True  # context.get('allow_next')
            context['allow_back'] = True  # context.get('allow_back')

        if self.object and self.object.sales_admin_cancel:
            context['allow_next'] = False

        if self.request.method == "POST":
            context["form"] = self._build_order_form(
                data=self.request.POST,
                instance=self.object,
            )
        else:
            if self.object and context['can_view_order_payments']:
                context['payment_items'] = OrderPaymentItem.objects.filter(order=self.object).annotate(
                    for_plan=RawSQL(
                        'pay_date > NOW()',
                        [],
                        output_field=BooleanField()
                    ),
                    diff_plan=RawSQL(
                        'EXTRACT(DAY FROM (pay_date - NOW()))',
                        [],
                        output_field=IntegerField()
                    )
                ).order_by('-id')

        if self.state_index == 7:
            context['packing_items'] = PackingItem.objects.filter(order=self.object).order_by('-id')
            context['gio_items'] = GIOItem.objects.filter(order=self.object).order_by('-id')

        # context['delay_reason_form'] = OrderDelayReasonModelForm(initial={'order': self.object},
        #                                                          order_instance=self.object,
        #                                                          prefix='delay')
        context['last_version'] = getattr(self.object, 'version', None) or 0
        # if not self.model.objects.get_access_object(self.request.user, lst=False).filter(pk=self.object.pk).exists() and not self.request.user.base_group in ['trade', 'mac']:
        #     context['o_warning'].append(f'شما دسترسی ویرایش این سفارش را ندارید')
        #     context['allow_draft'] = False
        return context

    def form_valid(self, form):
        from tools import const
        res = super().form_valid(form)
        if 'back' in self.request.POST and self.state_index == 4 and not self.object.mohandes_confirmation:
            flow_data = {
                "wf_status": 2,  # back
                "action": 'ایجاد خودکار',
                "flow_name": 'سفارش',
                "state": const.WF__ORDER__4_STATE,
                "wf_description": "بدون نیاز به تایید مهندس",
                "belong_to_group": 'trade_order',
                "object_id": self.object.pk,
                "content_type": ContentType.objects.get_for_model(self.object),
                "creator_user": self.request.user,
                "editor_user": self.request.user,
                "from_user": self.request.user,
                "to_user": self.request.user,  # get_user_model().objects.filter(groups__name='order_admin').first(),
                "current_state_name": const.WF__ORDER__5_CURRENT_STATE_NAME,
            }

            wf = WorkFlow.objects.create(**flow_data)
            self.object.last_work_flow = wf
            self.object.extra_data.request = self.request
            self.object.save()
        if 'mohandes_confirmation' not in self.request.POST and self.state_index == 2 and 'change_user' not in self.request.POST and 'back' not in self.request.POST and 'next' in self.request.POST:
            flow_data = {
                "wf_status": 3,  # next
                "action": 'ایجاد خودکار',
                "flow_name": 'سفارش',
                "state": const.WF__ORDER__4_STATE,
                "wf_description": "بدون نیاز به تایید مهندس",
                "belong_to_group": 'trade_order',
                "object_id": self.object.pk,
                "content_type": ContentType.objects.get_for_model(self.object),
                "creator_user": self.request.user,
                "editor_user": self.request.user,
                "from_user": self.request.user,
                "to_user": self.request.user,  # get_user_model().objects.filter(groups__name='order_admin').first(),
                "current_state_name": const.WF__ORDER__5_CURRENT_STATE_NAME,
            }

            wf = WorkFlow.objects.create(**flow_data)
            self.object.last_work_flow = wf
            self.object.extra_data.request = self.request
            self.object.save()
        return res


class OrderView(OrderDetailAccessMixin, LoginRequiredMixin, BaseView):
    mac_scope = Q(apply_mac=True)
    template_name = 'order/view.html'
    form_class = OrderForm
    model = Order
    wf_last_step_is_open = True
    has_flow = True
    form_struct = {
        'form': OrderForm,
        'childes': [
            {},
        ]
    }
    flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'OrderView')

    def get_success_url(self):
        return reverse_lazy('order:order.view', kwargs={'pk': self.object.pk})

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        if self.object:
            self.object = get_object_or_404(Order.objects.select_for_update(), pk=self.object.pk)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        from tools import const
        res = super().form_valid(form)
        if 'back' in self.request.POST and self.state_index == 4 and not self.object.mohandes_confirmation:
            flow_data = {
                "wf_status": 2,  # back
                "action": 'ایجاد خودکار',
                "flow_name": 'سفارش',
                "state": const.WF__ORDER__4_STATE,
                "wf_description": "بدون نیاز به تایید مهندس",
                "belong_to_group": 'trade_order',
                "object_id": self.object.pk,
                "content_type": ContentType.objects.get_for_model(self.object),
                "creator_user": self.request.user,
                "editor_user": self.request.user,
                "from_user": self.request.user,
                "to_user": self.request.user,  # get_user_model().objects.filter(groups__name='order_admin').first(),
                "current_state_name": const.WF__ORDER__5_CURRENT_STATE_NAME,
            }

            wf = WorkFlow.objects.create(**flow_data)
            self.object.last_work_flow = wf
            self.object.extra_data.request = self.request
            self.object.save()
        if 'mohandes_confirmation' not in self.request.POST and self.state_index == 2 and 'change_user' not in self.request.POST and 'back' not in self.request.POST and 'next' in self.request.POST:
            flow_data = {
                "wf_status": 3,  # next
                "action": 'ایجاد خودکار',
                "flow_name": 'سفارش',
                "state": const.WF__ORDER__4_STATE,
                "wf_description": "بدون نیاز به تایید مهندس",
                "belong_to_group": 'trade_order',
                "object_id": self.object.pk,
                "content_type": ContentType.objects.get_for_model(self.object),
                "creator_user": self.request.user,
                "editor_user": self.request.user,
                "from_user": self.request.user,
                "to_user": self.request.user,  # get_user_model().objects.filter(groups__name='order_admin').first(),
                "current_state_name": const.WF__ORDER__5_CURRENT_STATE_NAME,
            }

            wf = WorkFlow.objects.create(**flow_data)
            self.object.last_work_flow = wf
            self.object.extra_data.request = self.request
            self.object.save()
        return res

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        if self.object and context['can_view_order_payments'] and self.object.item:
            context['trade_price_list'] = self.object.item.items.filter(active=True)
        context['section_id'] = 'order'
        if self.state_index == 7:
            context['packing_items'] = PackingItem.objects.filter(order=self.object).order_by('-id')
            context['gio_items'] = GIOItem.objects.filter(order=self.object).order_by('-id')
            if context['can_view_order_payments']:
                context['payment_items'] = OrderPaymentItem.objects.filter(order=self.object).order_by('-id')
        return context


class BazarBuyFactorView(LoginRequiredMixin, View):
    template_name = 'order/bazar_view.html'
    form_class = OrderForm
    model = Order
    # wf_last_step_is_open = True
    has_flow = False
    form_struct = {
        'form': OrderForm,
        'childes': [
            {},
        ]
    }
    # flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'OrderView')

    def get_success_url(self):
        return reverse_lazy('order:bazar_buyfactor.view', kwargs={'pk': self.object.pk})

    def post(self, request, *args, **kwargs):
        invoice_form = BazarBuyFactorForm(request.POST)
        item_formset = BazarPurchaseItemFormSet(request.POST)

        if invoice_form.is_valid() and item_formset.is_valid():
            invoice_data = invoice_form.cleaned_data
            items_data = [f.cleaned_data for f in item_formset if f.cleaned_data]
            print(invoice_data, items_data)
            # اینجا می‌تونی پردازش دلخواه رو انجام بدی
            return self.get_success_url()
        return super().post(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        invoice_form = BazarBuyFactorForm()
        item_formset = BazarPurchaseItemFormSet()

        context = {
            'form': invoice_form,
            'formset': item_formset,
            'new_count': OrderBazar.objects.filter(is_deleted=False, cancel=False, is_over=False).filter(
            Q(buy_factor_quantity_in_sepidar__lt=F('quantity')) | Q(buy_factor_quantity_in_sepidar__isnull=True)
        ).count()
        }
        return render(request, self.template_name, context)

    def form_valid(self, form):
        res = super().form_valid(form)
        return res

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        return context


class TradeBuyFactorView(LoginRequiredMixin, View):
    template_name = 'order/trade_buy_factor_view.html'
    form_class = OrderForm
    model = Order
    # wf_last_step_is_open = True
    has_flow = False
    form_struct = {
        'form': OrderForm,
        'childes': [
            {},
        ]
    }
    # flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'OrderView')

    def get_success_url(self):
        return reverse_lazy('order:bazar_order.view', kwargs={'pk': self.object.pk})

    def post(self, request, *args, **kwargs):
        invoice_form = TradeBuyFactorForm(request.POST)
        item_formset = TradePurchaseItemFormSet(request.POST)

        if invoice_form.is_valid() and item_formset.is_valid():
            invoice_data = invoice_form.cleaned_data
            items_data = [f.cleaned_data for f in item_formset if f.cleaned_data]
            print(invoice_data, items_data)
            # اینجا می‌تونی پردازش دلخواه رو انجام بدی
            return self.get_success_url()
        return super().post(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        invoice_form = TradeBuyFactorForm()
        item_formset = TradePurchaseItemFormSet()

        context = {
            'form': invoice_form,
            'formset': item_formset,
        }
        return render(request, self.template_name, context)

    def form_valid(self, form):
        res = super().form_valid(form)
        return res

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        return context


class OrderListView(LoginRequiredMixin, ListView):
    model = Order
    template_name = 'order/list.html'

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.base_group == 'mac' and not self.request.user.is_superuser:
            return mac_order_scope(qs, allow_apply=True)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['order_list_filters'] = visible_order_filters(self.request.user)
        context['can_view_order_payments'] = can_view_order_payments(self.request.user)
        if context['can_view_order_payments']:
            context['trade_export_fields'] = EXPORT_FIELDS
        return context


class OrderPriceColumnsMixin:
    @cached_property
    def show_mac_prices(self):
        request = getattr(self, 'request', None)
        return bool(request and is_mac_price_viewer(request.user))


class OrderDataTableListView(OrderPriceColumnsMixin, AjaxDatatableView):
    model = Order
    title = 'order_list'
    initial_order = [["created_date", "des"], ]
    length_menu = [[10, 20, 50, -1], [10, 20, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'
    show_column_filters = True
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, },
        {'name': 'order_number', 'orderable': True, 'title': 'Order No', 'visible': True},
        {'name': 'order_title', 'orderable': True, 'visible': True, },
        {'name': 'order_method', 'orderable': False, 'visible': True, 'searchable': False},
        {'name': 'last_work_flow', 'title': 'status', 'visible': True, 'orderable': True,
         'lookup_field': '__current_state_name__icontains'},
        {'name': 'estimated_arrive_date', 'orderable': False, 'searchable': False, 'title': 'Estimated Arrive Date', 'visible': True},
        {'name': 'creator_user', 'title': 'creator_user', 'visible': True, 'orderable': True, 'lookup_field': '__username__icontains'},
        {'name': 'trade_user', 'title': 'trade_user', 'visible': True, 'orderable': True, 'lookup_field': '__username__icontains'},
        {'name': 'item', 'orderable': True, 'title': '<span data-key="sku">SKU</span>', 'visible': True, 'lookup_field': '__sku__icontains'},
        {'name': 'item__part_number', 'orderable': True, 'title': 'Part Number(S)', 'visible': True, 'lookup_field': '__icontains'},
        {'name': 'customer_party_id', 'orderable': True, 'title': 'Customer', 'visible': True, 'lookup_field': '__title__icontains'},
        {'name': 'item_trade', 'orderable': True, 'title': 'SKU (T)', 'visible': True, 'lookup_field': '__sku__icontains'},
        {'name': 'item_trade__part_number', 'orderable': True, 'title': 'part number(T)', 'visible': True, 'lookup_field': '__icontains'},
        {'name': 'qi__quotation__id', 'orderable': True, 'title': 'Pre Invoice No', 'visible': True, 'lookup_field': '__icontains'},
        {'name': 'created_date', 'orderable': True, 'visible': True, },
        {'name': 'transportation_method', 'orderable': True, 'visible': True, 'title': 'Transportation Method'},
        {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'Request Qty', },
        {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'Sales Description'},
        # {'name': 'xxx', 'orderable': True, 'visible': True, 'title': 'دلیل تاخیر'},
        {'name': 'quantity_trade', 'orderable': True, 'visible': True, 'title': 'Order Qty (T)', },
        {'name': 'co_conf', 'searchable': False, 'orderable': False, 'visible': True, 'title': 'زمان تایید مهندس', },
        {'name': 'commitment_date_difference', 'searchable': False, 'orderable': False, 'visible': True, 'title': 'اختلاف تاریخ تعهد', },
    ]

    def dispatch(self, request, *args, **kwargs):
        params = request.POST if request.method == 'POST' else request.GET
        if not can_view_order_payments(request.user) and restricted_payment_request(params, request.user):
            raise PermissionDenied('Order payment access denied.')
        return super().dispatch(request, *args, **kwargs)

    def render_row_details(self, pk, request=None):
        request = request or self.request
        order = get_object_or_404(self.get_initial_queryset(request), pk=pk)
        if can_view_order_payments(request.user):
            return super().render_row_details(order.pk, request)
        private = PRIVATE_ORDER_FIELDS | {'price_mac', 'price_trade'}
        if is_mac_price_viewer(request.user):
            private.update(MAC_PRIVATE_FIELDS)
        data = {
            _(field.name): getattr(order, field.name)
            for field in Order._meta.concrete_fields if field.name not in private
        }
        if is_mac_price_viewer(request.user):
            data.update(order_price_values(order))
        return render_to_string('dw/partial/show_order_list_detail.html', {'data': data}, request=request)

    def get_initial_order(self, request):
        if request.user.base_group == 'mac':
            initial_order = [["pay_operator_date", "dsc"], ["buy_operator_date", "dsc"], ]
        else:
            initial_order = [["created_date", "des"], ]

        return initial_order

    def get_gio_annotated_qs(self, qs):
        return qs.annotate(
            final_quantity_db_annotate=Coalesce(
                NullIf(F('quantity_mac'), Value(0.0)),
                NullIf(F('quantity_trade'), Value(0.0)),
                F('quantity'),
                Value(0.0),
                output_field=FloatField()
            ),
            total_arrived_db=Coalesce(
                Sum('gio_items__quantity', filter=Q(gio_items__is_deleted=False)),
                Value(0.0),
                output_field=FloatField()
            ),
        )

    def _get_expressions(self):
        final_qty = Coalesce(
            NullIf(F('quantity_mac'), Value(0.0)),
            NullIf(F('quantity_trade'), Value(0.0)),
            NullIf(F('quantity'), Value(0.0)),
            Value(0.0),
            output_field=FloatField()
        )
        final_price = Coalesce(
            NullIf(F('price'), Value(0.0)),
            NullIf(F('price_mac'), Value(0.0)),
            NullIf(F('price_trade'), Value(0.0)),
            Value(0.0),
            output_field=FloatField()
        )
        payment_subquery = Subquery(
            OrderPaymentItem.objects.filter(
                order=OuterRef('pk'),
                is_deleted=False
            ).values('order').annotate(
                total=Sum('total_amount')
            ).values('total')[:1],
            output_field=FloatField()
        )
        packing_subquery = Subquery(
            PackingItem.objects.filter(
                order=OuterRef('pk'),
                is_deleted=False
            ).values('order').annotate(
                total=Sum('wh_receipt_quantity')
            ).values('total')[:1],
            output_field=FloatField()
        )
        return final_qty, final_price, payment_subquery, packing_subquery

    def get_packing_payment_annotated_qs(self, qs):
        final_qty, final_price, payment_subquery, packing_subquery = self._get_expressions()
        return qs.annotate(
            final_quantity_db_annotate=final_qty,
            total_price_db=ExpressionWrapper(final_price * final_qty, output_field=FloatField()),
            total_payment_db=Coalesce(payment_subquery, Value(0.0), output_field=FloatField()),
            total_packing_db=Coalesce(packing_subquery, Value(0.0), output_field=FloatField()),
        )

    def get_initial_queryset(self, request=None):
        OrderDataTableListView.initial_order = [["created_date", "des"], ]

        duplicate_codes = Order.objects.values(
            'item'
        ).annotate(
            cnt=Count('id')
        ).filter(
            cnt__gt=1
        ).values_list('item', flat=True)

        q = request.POST.get('q')
        filter_value = request.POST.get('filter_value')
        filter_type = request.POST.get('filter_type')
        filter_stage = request.POST.get('filter_stage')
        user_group = request.user.base_group

        if self.request.user.is_superuser:
            qs = self.model.objects.all()
        elif user_group == 'sales':
            qs = self.model.objects.filter(is_deleted=False, cancel=False, is_bazar=False).filter(~Q(order_title__icontains='خودکار'))

        elif user_group == 'mac':
            qs = mac_order_scope(self.model.objects.all(), allow_apply=True).distinct()

        elif user_group == 'trade':
            qs = self.model.objects.filter(is_deleted=False, cancel=False, is_bazar=False).filter(
                ~Q(order_title__icontains='خودکار')).filter(~Q(last_work_flow__current_state_name="پیش نویس"))

        elif user_group == 'bazar':
            qs = self.model.objects.filter(is_bazar=True)

        else:
            qs = self.model.objects.all()

        if q == 'all':
            pass
            # qs = qs.filter(sales_admin_cancel=False)
        elif q == 'active':
            qs = qs.filter(cancel=False, is_deleted=False, sales_admin_cancel=False)

        elif q == 'dependent':
            qs = qs.filter(
                cancel=True,
                last_work_flow__current_state_name='تایید مدیر فروش', sales_admin_cancel=False
            )

        elif q == 'need_sale_admin_confirmation':
            qs = qs.filter(
                cancel=False,
                last_work_flow__current_state_name='تایید مدیر فروش', sales_admin_cancel=False
            )

        elif q == 'bazar_user':
            qs = qs.filter(is_bazar=True)

        elif q == 'not_complete':

            not_complete_order = Q()

            orders = qs.filter(cancel=True, sales_admin_cancel=False)

            for order in orders:
                not_complete = 0

                for item in order.order_base_items.all():
                    not_complete += item.quantity

                res = not_complete - order.quantity

                if res < 0:
                    not_complete_order |= Q(id=order.id)

            if not_complete_order:
                qs = qs.filter(not_complete_order)
            else:
                qs = qs.none()

        elif q == 'is_wh':
            qs = qs.filter(is_wh=True, sales_admin_cancel=False)

        elif q == 'is_trade':
            qs = qs.filter(
                is_wh=False,
                is_bazar=False, sales_admin_cancel=False
            )

        elif q == 'quantity_difference':
            has_mac_diff = Q(quantity_mac__isnull=False) & ~Q(quantity_mac=F('quantity')) & ~Q(quantity_mac=0.0)
            has_trade_diff = Q(quantity_trade__isnull=False) & ~Q(quantity_trade=F('quantity')) & ~Q(quantity_trade=0.0)
            qs = qs.filter(has_mac_diff | has_trade_diff, is_deleted=False, sales_admin_cancel=False).distinct()

        # elif q == 'need_sale_admin_confirmation':
        #     qs = qs.filter(sales_admin_confirmation=False, is_deleted=False, sales_admin_cancel=False)

        elif q == 'has_delay':
            qs = qs.filter(delay_reason__isnull=False, is_deleted=False, sales_admin_cancel=False)

        elif q == 'has_error':
            if request.user.is_superuser or request.user.groups.filter(name='sales_user'):
                qs = qs.filter(
                    comments__comment_title='R', last_work_flow__current_state_name__in=['پیش نویس', 'تایید مدیر فروش']
                    , is_deleted=False, sales_admin_cancel=False
                ).distinct()

        elif q == 'pcb_item':
            qs = qs.filter(item__purchase_group__title='PCB', is_deleted=False, sales_admin_cancel=False).distinct()

        elif q == 'back':
            qs = qs.filter(
                last_work_flow__wf_status=2, is_deleted=False, sales_admin_cancel=False, last_work_flow__current_state_name__in=['تایید مدیر فروش']
            )

        elif q == 'is_sample':
            qs = qs.filter(
                is_sample=True, is_deleted=False, sales_admin_cancel=False
            )
        elif q == 'is_force_order':
            qs = qs.filter(
                is_force_order=True, is_deleted=False, sales_admin_cancel=False
            )
        elif q == 'cancel_request':
            qs = qs.filter(
                comments__comment_title='U', last_work_flow__current_state_name__in=['تایید بازرگانی', 'تایید مهندس', 'ارسال به تامین کننده']
                , sales_admin_cancel=False, is_deleted=False
            ).distinct()
        elif q == 'cancel':
            qs = qs.filter(sales_admin_cancel=True, cancel_check=False)
        elif q == 'cancel_denied':
            qs = qs.filter(
                comments__comment_title='V'
                , sales_admin_cancel=False, is_deleted=False
            ).distinct()
        elif q == 'gio_complete':
            qs = self.get_gio_annotated_qs(qs)
            qs = qs.filter(
                total_arrived_db__gte=F('final_quantity_db_annotate'),
                final_quantity_db_annotate__gt=0, last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'],
                is_deleted=False, sales_admin_cancel=False
            ).distinct()
        elif q == 'gio_incomplete':
            qs = self.get_gio_annotated_qs(qs)
            qs = qs.filter(
                final_quantity_db_annotate__gt=0,
                total_arrived_db__lt=F('final_quantity_db_annotate'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], is_deleted=False, sales_admin_cancel=False
            ).distinct()
        elif q == 'payment_complete' and can_view_order_payments(request.user):
            qs = self.get_packing_payment_annotated_qs(qs).filter(
                total_price_db__gt=0,
                total_payment_db__gte=F('total_price_db'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], sales_admin_cancel=False
            ).distinct()

        elif q == 'payment_incomplete' and can_view_order_payments(request.user):
            qs = self.get_packing_payment_annotated_qs(qs).filter(
                total_price_db__gt=0,
                total_payment_db__lt=F('total_price_db'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], sales_admin_cancel=False
            ).distinct()

        elif q == 'packing_complete':
            qs = self.get_packing_payment_annotated_qs(qs).filter(
                final_quantity_db_annotate__gt=0,
                total_packing_db__gte=F('final_quantity_db_annotate'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], sales_admin_cancel=False
            ).distinct()

        elif q == 'packing_incomplete':
            qs = self.get_packing_payment_annotated_qs(qs).filter(
                final_quantity_db_annotate__gt=0,
                total_packing_db__lt=F('final_quantity_db_annotate'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], sales_admin_cancel=False
            ).distinct()
        elif q == 'has_customer_prepaid':
            qs = qs.filter(has_customer_prepaid=True)
        elif q == 'duplicated_codes':
            qs = qs.filter(last_work_flow__current_state_name__in=['پیش نویس', 'تایید مدیر فروش'],
                           item__in=duplicate_codes).order_by('item_id')

        elif q == 'commitment_date_difference':
            qs = qs.annotate(commitment_date_differences=ExpressionWrapper(
                F('trade_commitment_date') - F('commitment_date_to_customer'),
                output_field=DurationField()))
        elif q == 'my_orders':
            qs = qs.filter(creator_user=request.user)

        if filter_type == 'my_orders':
            qs = qs.filter(trade_user=request.user)
        if filter_type == 'specific_expert':
            if filter_stage:
                qs = qs.filter(trade_user_id=filter_value, last_work_flow__current_state_name=filter_stage)
            qs = qs.filter(trade_user_id=filter_value)


        # if user_group == 'trade':
        #     qs = qs.filter(is_bazar=False, sales_admin_cancel=False)
        #
        # elif user_group == 'sales':
        #     qs = qs.filter(
        #         is_deleted=False,
        #         cancel=False,
        #         is_bazar=False, sales_admin_cancel=False
        #     ).filter(
        #         ~Q(order_title__icontains='خودکار')
        #     )
        #
        # if request.user.groups.filter(name='mac').exists():
        #
        #     qs = qs.filter(
        #         is_deleted=False,
        #         apply_mac=True, sales_admin_cancel=False
        #     )
        #
        # elif request.user.groups.filter(name='trade_user').exists():
        #
        #     qs = qs.filter(
        #         is_deleted=False,
        #         cancel=False,
        #         is_bazar=False, sales_admin_cancel=False
        #     ).filter(
        #         ~Q(order_title__icontains='خودکار')
        #     ).filter(
        #         ~Q(last_work_flow__current_state_name='پیش نویس')
        #     )

        if can_view_order_payments(request.user):
            self.payment_filter_mode = request.POST.get('payment_filter', '')
            self.payment_filter_error = ''
            self.payment_summary_date = timezone.localdate()
            try:
                qs = apply_payment_filter(
                    qs, self.payment_filter_mode,
                    request.POST.get('payment_start'), request.POST.get('payment_end'),
                    self.payment_summary_date,
                )
            except ValueError as exc:
                self.payment_filter_error = str(exc)
                qs = qs.none()
            # AjaxDatatable may defer non-column fields via only(); an annotation
            # avoids a select_related/deferred-field conflict or extra currency queries.
            if not getattr(self, '_export_skip_payment_rows', False):
                qs = qs.annotate(list_order_currency_title=F('currency__title_en')).prefetch_related(
                    Prefetch(
                        'order_payment_items',
                        queryset=OrderPaymentItem.objects.filter(is_deleted=False).select_related(
                            'payment__currency', 'currency'
                        ).order_by('pay_date', 'pk'),
                        to_attr='list_payment_items',
                    )
                )
        qs = qs.distinct()
        if not getattr(self, '_export_skip_forecasts', False):
            from .forecast_presentation import annotate_order_forecasts, filter_order_forecasts
            qs = filter_order_forecasts(annotate_order_forecasts(qs), request.POST)
        if user_group == 'trade':
            # The existing work_day column participates in global search, but its
            # display property is not an ORM field. Mirror that property in SQL
            # so it cannot break the new brand (or any existing global) search.
            today = timezone.localtime(timezone.now()).date()
            cutoff = timezone.make_aware(datetime.combine(today, datetime.min.time()).replace(hour=16),
                                         timezone.get_current_timezone())
            qs = qs.annotate(work_day=Case(
                When(last_work_flow__current_state_name='تایید بازرگانی',
                     last_work_flow__created_date__gte=cutoff, then=Value('فردا')),
                default=Value('-'), output_field=CharField(),
            ))
        if is_mac_price_viewer(request.user):
            qs = qs.select_related('currency')
        return annotate_brand_packaging(qs, request.user)

    def prepare_results(self, request, page):
        # Resolve document access once per page or export batch. Reuse the export prefetch.
        if any(col['name'] == 'packing' for col in self.column_specs):
            page = list(page)
            prefetch_related_objects(page, Prefetch(
                'packing_item_order', queryset=PackingItem.objects.select_related('packing'),
                to_attr='_export_packing',
            ))
            ids = {item.packing_id for order in page for item in order._export_packing
                   if item.packing and not item.packing.is_deleted}
            self._visible_packing_ids = Packing.visible_workflow_ids(request.user, ids)
        return super().prepare_results(request, page)

    def get_response_dict(self, request, paginator, draw_idx, start_pos):
        response = super().get_response_dict(request, paginator, draw_idx, start_pos)
        if can_view_order_payments(request.user):
            # The library's paginator.object_list is the fully filtered, unsliced queryset
            # (including global and column searches).
            if self.payment_filter_error:
                response['payment_summary'] = {'error': self.payment_filter_error}
            else:
                summary = payment_totals(paginator.object_list, self.payment_summary_date)
                summary['filter_label'] = PAYMENT_FILTERS.get(self.payment_filter_mode, 'همه وضعیت‌های پرداخت')
                if self.payment_filter_mode == 'date_range':
                    summary['filter_label'] += ' | ' + request.POST['payment_start'] + ' تا ' + request.POST['payment_end']
                elif self.payment_filter_mode == 'due_until':
                    summary['filter_label'] += ' | تا ' + request.POST['payment_end']
                response['payment_summary'] = summary
        return response

    def customize_row(self, row, obj):
        direct_row = not row
        # row['order_method'] = f'<span>{obj.order_method}</span>'
        row['item__part_number'] = f'<span>{obj.item.part_number}</span>' if obj.item else ""
        quotation = customer = None
        try:
            quotation = obj.qi.quotation if obj.qi else None
            customer = quotation.customer_party_id if quotation else obj.customer_party_id
            row['customer_party_id'] = f'<span>{escape(customer.title)}</span>' if customer else ''
        except Exception as e:
            row['customer_party_id'] = ''
        row['qi__quotation__id'] = f'<span>{quotation.id}</span>' if quotation else ""
        row['item_trade__part_number'] = f'<span>{obj.item_trade.part_number}</span>' if obj.item_trade else ""
        o = obj.workflows.filter(current_state_name='تایید مهندس').first()
        row['co_conf'] = f'<span>{o.created_date.strftime("%Y-%b-%d %H:%m")}</span>' if o else ""

        if obj.cancel or obj.sales_admin_cancel:
            row['order_number'] = '<a class="fw-bold text-danger" target=_blank href="%s">%s</a>' % (
                reverse('order:order.view.safe', args=(obj.id,)),
                obj.order_number if obj.order_number else 'بدون عنوان'
            )
        else:
            row['order_number'] = '<a class="fw-bold" target=_blank href="%s">%s</a>' % (
                reverse('order:order.view.safe', args=(obj.id,)),
                obj.order_number if obj.order_number else 'بدون عنوان'
            )
        row['qi'] = f'<span>{escape(customer.title)}</span>' if quotation and customer else ''
        self.customize_price_columns(row, obj)
        row['is_kasri'] = f'<span class="badge badge-success">بله</span>' if obj.is_kasri else f'<span class="badge badge-danger">خیر</span>'
        row['is_force_order'] = f'<span class="badge badge-success">بله</span>' if obj.is_force_order else f'<span class="badge badge-danger">خیر</span>'
        row['qi__quotation'] = f'<span>{quotation.id}</span>' if quotation else ""
        from .forecast_presentation import order_forecast_cells, is_farsi
        row.update(order_forecast_cells(obj, is_farsi(self.request)))
        row['comments'] = '<hr>'.join([f"{x.comment_content} <br> ({x.elapsed_time})" for x in obj.comments.filter(comment_title='R')])  # "R" is order error from trade user
        row['weight'] = f'{parse_number(obj.final_total_weight):,}'
        row['item__purchase_group'] = obj.final_purchase_group
        row['work_day'] = obj.work_day if hasattr(obj, 'work_day') else obj.trade_work_day

        if direct_row and not hasattr(obj, 'item_brand'):
            # Direct callers supply an unannotated Order and an empty row.
            row['item_brand'] = escape(obj.item.brand.title) if obj.item and obj.item.brand else ''
            if self.request.user.base_group != 'bazar' or getattr(self.request.user, 'is_superuser', False):
                row['trade_item_brand'] = escape(obj.item_trade.brand.title) if obj.item_trade and obj.item_trade.brand else ''
        else:
            apply_brand_packaging_cells(row, obj)
        row['commitment_date_difference'] = obj.commitment_date_difference if obj.commitment_date_difference else '-'

        try:
            status_rules = [
                (obj.sales_admin_cancel, '❌'),
                (obj.last_work_flow.current_state_name == 'مرحله نهایی' if obj.last_work_flow else '-', '✅'),
                (obj.comments.filter(comment_title='R').exists(), '🚨'),
                (obj.is_all_arrival is True, '🟥'),
                (obj.is_partial_arrival, '🟧'),
                (obj.packing_item_order.exists(), '🚢'),
                (obj.gio_items.exists(), '🀄'),
                (obj.has_customer_prepaid and not self.show_mac_prices, '💴'),
                (obj.last_work_flow.current_state_name == 'تایید نهایی بازرگانی' if obj.last_work_flow else '-', '🟩'),
                (obj.last_work_flow.current_state_name == 'تایید تامین کننده' if obj.last_work_flow else '-',  '🟦'),
                (obj.last_work_flow.current_state_name == 'ارسال به تامین کننده' if obj.last_work_flow else '-', '🤵'),
                (obj.last_work_flow.current_state_name == 'پیش‌نویس' if obj.last_work_flow else '-', '😁'),
            ]
        except Exception as e:
            status_rules = []



        row['order_status_icon'] = next(
            (f"<div class='font-size-20'>{icon}</div>" for condition, icon in status_rules if condition),
            ''
        )

        base_group = self.request.user.base_group
        if base_group == 'trade':
            self.customize_row_trade(row, obj)
        elif base_group == 'sales':
            self.customize_row_sales(row, obj)
        elif base_group == 'mac':
            self.customize_row_mac(row, obj)
        if base_group != 'trade' and can_view_order_payments(self.request.user):
            self.customize_payment_columns(row, obj)

        # row['edit'] = mark_safe(f"""
        # <a href="#" target="_blank" class="me-3 edit-packing-item tooltip_" data-url="/order/packingitem/update/1/" data-bs-toggle="modal" data-bs-target="#id_kt_empty_modal_lg">
        #     <i class="ki-duotone ki-pencil fs-2 text-info">
        #         <span class="path1"></span>
        #         <span class="path2"></span>
        #     </i>
        # </a>
        # """)

    def customize_price_columns(self, row, obj):
        if self.show_mac_prices:
            for name, value in order_price_values(obj).items():
                if name in row:
                    row[name] = escape(value) if name == 'currency' else value
        elif 'total_price' in row and can_view_order_prices(self.request.user):
            row['total_price'] = f'<span>{parse_number(obj.total_price):,}</span>'

    def customize_payment_columns(self, row, obj):
        items = obj.list_payment_items
        row['payment'] = render_payment_links(
            items, obj.list_order_currency_title,
            lambda pk: reverse('order:order.payment.update', kwargs={'pk': pk}),
        )
        row['future_payments'], row['past_payments'] = render_payment_schedule(items, obj.list_order_currency_title, timezone.localdate())

    def customize_row_trade(self, row, obj):
        if hasattr(obj, 'list_payment_items') and can_view_order_payments(self.request.user):
            self.customize_payment_columns(row, obj)
        row['delay_reason__description'] = [d.description for d in obj.delay_reason.all()]
        # Preserve the existing final-item batch count, including zero.
        batch_count = getattr(getattr(obj, 'final_item', None), 'batch_count', None)
        row['item__batch_count'] = '' if batch_count is None else batch_count
        try:
            t = getattr(obj.workflows.filter(state='تایید مدیر فروش', wf_status=3).order_by('id').first(), 'created_date', None)
            row['trade_state_time'] = timezone.localtime(t).strftime('%m/%d/%Y \n%H:%M') if t else '-'
            row['gio'] = '<hr>'.join([
                f"<a target=_blank href='{reverse_lazy('''order:quick_gio''', kwargs={'''pk''': x.gio.pk})}'>{x.quantity} in {x.gio.pk}</a>"
                for x in obj.gio_items.select_related('gio').all()])

            row['packing'] = self._order_packing_links(obj)
        except Exception as e:
            pass

    def customize_row_sales(self, row, obj):
        quantity = obj.quantity
        total_gio = sum([x.sum_gio for x in obj.gio_items.annotate(sum_gio=Sum('quantity'))])
        total_packing = sum([x.sum_packing for x in obj.packing_item_order.annotate(sum_packing=Sum('quantity'))])
        row['gio'] = f'{round((total_gio / quantity) * 100, 1)}%' if quantity else '-' #f'{(total_gio/obj.quantity)}'
        row['packing'] = f'{round((total_packing / quantity) * 100, 1)}%' if quantity else '-'
        if obj.trade_commitment_date:
            row['trade_commitment_date'] = jdatetime.date.fromgregorian(
                date=obj.trade_commitment_date
            ).strftime('%Y/%m/%d')
        else:
            row['trade_commitment_date'] = '-'
        if obj.commitment_date_to_customer:
            row['commitment_date_to_customer'] = jdatetime.date.fromgregorian(
                date=obj.commitment_date_to_customer
            ).strftime('%Y/%m/%d')
        else:
            row['commitment_date_to_customer'] = '-'
        # The sales table shows packing numbers rather than packing completion percentage.
        row['packing'] = self._sales_order_packing_numbers(obj)
        # SALES ORDER COLUMN QUANTITIES: LOCAL PATCH v3
        row['gio_quantity'] = total_gio
        row['packing_quantity'] = total_packing


    def customize_row_mac(self, row, obj):
        order_wf_map = {
            'پیش نویس': 'draft',
            'تایید مدیر فروش': 'sale admin confirm',
            'تایید بازرگانی': 'trade confirm',
            'تایید مهندس': 'CEO conf',
            'ارسال به تامین کننده': 'send to supplier',
            'تایید تامین کننده': 'supplier confirm',
            'تایید نهایی بازرگانی': 'trade final confirm',
            'پرداخت / PACKING / GIO': 'pay/gio/pac',
            'مرحله نهایی': 'finish',
        }
        try:
            state_name = getattr(obj.last_work_flow, 'current_state_name', None)
            row['last_work_flow'] = order_wf_map.get(state_name) if state_name else '-'
            row['gio'] = '<hr>'.join([
                f"<a target=_blank href='{reverse_lazy('''order:quick_gio''', kwargs={'''pk''': x.gio.pk})}'>{x.quantity} in {x.gio.pk}</a>"
                for x in obj.gio_items.select_related('gio').all()])

            row['packing'] = self._order_packing_links(obj)
        except Exception as e:
            print(e)

    def _order_packing_links(self, obj, *, sales=False):
        from django.utils.html import format_html_join
        items = getattr(obj, '_export_packing', None)
        if items is None:
            items = obj.packing_item_order.select_related('packing').all()
        visible = getattr(self, '_visible_packing_ids', None)
        links = []
        seen = set()
        for item in items:
            packing = item.packing
            if not packing or (visible is not None and packing.pk not in visible):
                continue
            if sales and packing.pk in seen:
                continue
            seen.add(packing.pk)
            label = (packing.packing_number or packing.pk) if sales else f'{item.quantity} in {packing.pk}'
            links.append((reverse('order:quick_packing', kwargs={'pk': packing.pk}), label))
        if not links:
            return '-' if sales else ''
        return format_html_join(
            '، ' if sales else mark_safe('<hr>'),
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>', links,
        )

    def _sales_order_packing_numbers(self, obj):
        return self._order_packing_links(obj, sales=True)

    def get_column_defs(self, request):
        if self.request.user.base_group == 'bazar':
            self.column_defs = [
                AjaxDatatableView.render_row_tools_column_def(),
                {'name': 'id', 'title': "شناسه", 'orderable': True, 'visible': True, },
                {'name': 'order_number', 'orderable': True, 'title': 'Order No', 'visible': True},
                {'name': 'order_title', 'orderable': True, 'visible': True, 'title': "عنوان سفارش"},
                {'name': 'last_work_flow', 'title': 'وضعیت', 'visible': True, 'orderable': True, 'lookup_field': '__current_state_name__icontains'},
                {'name': 'item', 'orderable': True, 'title': 'کد کالا', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item__part_number', 'orderable': True, 'title': 'پارت نامبر', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'qi__quotation__id', 'orderable': True, 'title': 'پیش فاکتور', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'created_date', 'orderable': True, 'visible': True, },
                {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد', },
                {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'توضیحات فروش'},
                {'name': 'trade_user', 'title': 'trade_user', 'visible': True, 'orderable': True,
                 'lookup_field': '__username__icontains'},
            ]
        elif self.request.user.base_group == 'sales':
            self.column_defs = [
                AjaxDatatableView.render_row_tools_column_def(),
                {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, },
                {'name': 'order_status_icon', 'title': 'ایکون سفارش', 'visible': True, 'orderable': False,
                 'searchable': False},
                {'name': 'last_work_flow', 'title': '<div class="px-4">وضعیت</div>', 'visible': True, 'orderable': True,
                 'lookup_field': '__current_state_name__icontains'},
                {'name': 'order_number', 'orderable': True, 'title': 'شماره سفارش', 'visible': True},
                {'name': 'order_title', 'orderable': False, 'visible': True, },
                {'name': 'title', 'orderable': False, 'visible': True, },
                {'name': 'comments', 'orderable': True, 'title': '<div>خطای بازرگانی</div>', 'visible': True, 'lookup_field': '__comment_content__icontains'},
                {'name': 'item', 'orderable': True, 'title': 'کالا (فروش)', 'visible': True,
                 'lookup_field': '__sku__icontains'},
                {'name': 'item__part_number', 'orderable': True, 'title': 'پارت نامبر (فروش)', 'visible': True,
                 'lookup_field': '__icontains'},
                {'name': 'item_trade', 'orderable': True, 'title': 'کالا (بازرگانی)', 'visible': True,
                 'lookup_field': '__sku__icontains'},
                {'name': 'item_trade__part_number', 'orderable': True, 'title': 'پارت نامبر (بازرگانی)',
                 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'customer_party_id', 'orderable': True, 'title': '<div class="px-5">مشتری</div>',
                 'visible': True, 'lookup_field': '__title__icontains'},
                {'name': 'jalali_created_date', 'title': '<div class="px-2">تاریخ ایجاد</div>', 'orderable': False,
                 'visible': True, 'searchable': False},
                {'name': 'trade_commitment_date', 'title': 'تاریخ تعهد بازرگانی', 'visible': True, 'searchable': False, 'orderable': True, },
                {'name': 'commitment_date_to_customer', 'title': 'تاریخ تعهد به مشتری', 'orderable': True,
                 'visible': True, 'searchable': False,},
                {'name': 'commitment_date_difference', 'searchable': False, 'orderable': False, 'visible': True,
                 'title': 'اختلاف تاریخ تعهد', },
                {'name': 'estimated_arrive_date', 'title': 'تخمین زمان رسیدن', 'visible': True, 'searchable': False, 'orderable': False, },
                {'name': 'creator_user', 'title': 'ایجاد کننده', 'visible': True, 'orderable': True, 'lookup_field': '__username__icontains'},
                # {'name': 'qi__quotation__customer_party_id', 'orderable': True, 'title': '<div class="px-5">مشتری</div>', 'visible': True, 'lookup_field': '__title__icontains'},
                {'name': 'qi__quotation__id', 'orderable': True, 'title': 'پیش فاکتور', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'created_date', 'orderable': True, 'visible': False, },
                {'name': 'transportation_method', 'orderable': True, 'visible': True, 'title': 'روش حمل'},
                {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد (فروش)', },
                {'name': 'quantity_trade', 'orderable': True, 'visible': True, 'title': 'تعداد (بازرگانی)', },
                {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'توضیحات (فروش)'},
                {'name': 'packing', 'searchable': False, 'orderable': False, 'visible': True,
                 'title': '<div class="px4">پکینگ</div>', },
                {'name': 'trade_user', 'title': 'کارشناس بازرگانی', 'visible': True, 'orderable': True,
                 'lookup_field': '__username__icontains'},
                {'name': 'co_conf', 'searchable': False, 'orderable': False, 'visible': True, 'title': 'زمان تایید مهندس', },
                {'name': 'gio', 'searchable': False, 'orderable': False, 'visible': True, 'title': '<div class"px-4">GIO</div>', },

            ]
            # SALES ORDER COLUMN ORDER: LOCAL PATCH v3
            # Apply only to the original sales elif; details (+) ALWAYS precedes ID.
            _sales_priority = [
                ('order_status_icon', 'آیکون'),
                ('last_work_flow', 'وضعیت'),
                ('order_number', 'شماره سفارش'),
                ('item', 'کد کالا'),
                ('item__part_number', 'عنوان کالا'),
                ('customer_party_id', 'مشتری'),
                ('jalali_created_date', 'تاریخ درخواست'),
                ('commitment_date_to_customer', 'تاریخ تعهد'),
                ('estimated_arrive_date', 'تاریخ رسیدن بار'),
                ('qi__quotation__id', 'شماره پیش\u200cفاکتور'),
                ('transportation_method', 'روش حمل'),
                ('quantity', 'تعداد درخواست'),
                ('quantity_trade', 'تعداد خرید شده'),
                ('description_sale', 'توضیحات'),
                ('trade_user', 'کارشناس بازرگانی'),
            ]
            _sales_existing = self.column_defs
            _sales_details = _sales_existing[0]
            _sales_named = {col.get("name"): col for col in _sales_existing[1:]}
            for _sales_name, _sales_title in _sales_priority:
                _sales_named[_sales_name]["title"] = _sales_title
                _sales_named[_sales_name]["visible"] = True
            _sales_named["packing"]["title"] = "پکینگ"
            _sales_named["packing"]["visible"] = True
            _sales_selected = {"id", "packing"} | {name for name, _ in _sales_priority}
            self.column_defs = (
                [_sales_details, _sales_named["id"]]
                + [_sales_named[name] for name, _ in _sales_priority]
                + [col for col in _sales_existing[1:]
                   if col.get("name") not in _sales_selected]
                + [
                    {"name": "gio_quantity", "title": "تعداد GIO", "visible": True,
                     "orderable": False, "searchable": False},
                    {"name": "packing_quantity", "title": "تعداد پکینگ", "visible": True,
                     "orderable": False, "searchable": False},
                    _sales_named["packing"],
                ]
            )
        elif self.request.user.base_group == 'trade':
            self.column_defs = [
                AjaxDatatableView.render_row_tools_column_def(),
                {'name': 'id', 'title': "id", 'orderable': True, 'visible': False, },
                {'name': 'order_number', 'orderable': True, 'title': 'Order No', 'visible': True},
                {'name': 'order_title', 'orderable': False, 'visible': True, },
                {'name': 'po_number_trade', 'orderable': False, 'visible': True, },
                {'name': 'po_number_mac', 'orderable': False, 'visible': True, },
                {'name': 'comments', 'orderable': True, 'title': '<div>خطای بازرگانی</div>', 'visible': True, 'lookup_field': '__comment_content__icontains'},
                {'name': 'order_status_icon', 'title': 'ایکون سفارش', 'visible': True, 'orderable': False,
                 'searchable': False},
                {'name': 'last_work_flow', 'title': 'status', 'visible': True, 'orderable': True,
                 'lookup_field': '__current_state_name__icontains'},
                {'name': 'order_type', 'title': 'Order Type', 'visible': True, 'searchable': True, 'orderable': True,},
                {'name': 'estimated_arrive_date', 'title': 'Estimated Arrive Date', 'visible': True, 'searchable': False, 'orderable': False,},
                {'name': 'commitment_date_to_customer', 'title': 'Commitment Date To Customer', 'visible': True, 'searchable': False, 'orderable': False,},
                {'name': 'creator_user', 'title': 'creator_user', 'visible': True, 'orderable': True, 'lookup_field': '__username__icontains'},
                {'name': 'item', 'orderable': True, 'title': 'SKU', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item__part_number', 'orderable': True, 'title': 'Part Number(S)', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'item_brand', 'title': 'sale_item_brand', 'visible': True, 'orderable': False, 'searchable': False,
                 'lookup_field': '__title__icontains'},
                {'name': 'trade_item_brand', 'title': 'trade_item_brand', 'visible': True, 'orderable': False,
                 'searchable': False,
                 'lookup_field': '__title__icontains'},
                {'name': 'item_trade', 'orderable': True, 'title': 'SKU (T)', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item_trade__part_number', 'orderable': True, 'title': 'part number(T)', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'trade_state_time', 'title': 'مرحله بازرگانی', 'orderable': True, 'searchable': False, 'visible': True, },
                {'name': 'created_date', 'orderable': True, 'visible': True, },
                {'name': 'transportation_method', 'orderable': True, 'visible': True, 'title': 'Transport'},
                {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'Request Qty', },
                {'name': 'weight', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'weight total', },
                {'name': 'item__batch_count', 'orderable': True, 'searchable': True, 'visible': True, 'title': 'تعداد در بسته', },
                {'name': 'item__purchase_group', 'orderable': False, 'visible': True, 'title': 'purchase group', 'lookup_field': '__title__icontains' },
                {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'Sales Description'},
                {'name': 'quantity_trade', 'orderable': True, 'visible': True, 'title': 'Order Qty (T)', },
                {'name': 'trade_user', 'title': 'trade_user', 'visible': True, 'orderable': True,
                 'lookup_field': '__username__icontains'},
                {'name': 'payment', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'پرداخت', },
                {'name': 'future_payments', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'پرداخت‌های آینده', },
                {'name': 'past_payments', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'پرداخت‌های گذشته', },
                {'name': 'gio', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'GIO', },
                {'name': 'packing', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'پکینگ', },
                {'name': 'total_price', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'مبلغ کل', },
                {'name': 'is_kasri', 'orderable': True, 'searchable': True, 'visible': True, 'title': 'کسری انبار', },
                {'name': 'is_force_order', 'orderable': True, 'searchable': True, 'visible': True, 'title': 'force', },
                {'name': 'work_day', 'visible': True, 'title': 'روز کاری', },
                {'name': 'delay_reason__description', 'visible': True, 'title': 'دلیل تاخیر', 'lookup_field': '__icontains' },
            ]
        elif self.request.user.base_group == 'mac':
            self.column_defs = [
                AjaxDatatableView.render_row_tools_column_def(),
                {'name': 'id', 'title': _("id"), 'orderable': True, 'visible': True, },
                {'name': 'order_number', 'orderable': True, 'title': 'Order No', 'visible': True},
                {'name': 'transportation_method', 'orderable': True, 'visible': True, 'title': 'Transport'},
                {'name': 'order_title', 'orderable': True, 'visible': True, 'title': "title"},
                {'name': 'last_work_flow', 'title': 'status', 'visible': True, 'orderable': True, 'lookup_field': '__current_state_name__icontains'},
                {'name': 'order_status_icon', 'title': 'status icon', 'visible': True, 'orderable': False, 'searchable': False},
                {'name': 'item', 'orderable': True, 'title': 'SKU', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item__part_number', 'orderable': True, 'title': 'Part Number(S)', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'item_brand', 'title': 'sale_item_brand', 'visible': True, 'orderable': False, 'searchable': False, 'lookup_field': '__title__icontains'},
                {'name': 'item_trade', 'orderable': True, 'title': 'SKU (T)', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item_trade__part_number', 'orderable': True, 'title': 'part number(T)', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'quantity', },
                {'name': 'trade_item_brand', 'title': 'trade_item_brand', 'visible': True, 'orderable': False, 'searchable': False, 'lookup_field': '__title__icontains'},
                {'name': 'quantity_trade', 'orderable': True, 'visible': True, 'title': 'quantity', },
                # {'name': 'payment', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'payment', },
                {'name': 'gio', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'GIO', },
                {'name': 'packing', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'packing', },
                {'name': 'created_date', 'title': 'created date', 'orderable': True, 'visible': True, },
                {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'sales description'},
                {'name': 'pay_operator_date', 'orderable': True, 'visible': False, 'title': 'pay_operator_date'},
                {'name': 'buy_operator_date', 'orderable': True, 'visible': False, 'title': 'buy_operator_date'},
            ]


        # Keep the existing role-specific ordering and extend only lists that
        # expose the foreign-order arrival column. Copy to avoid shared mutation.
        from .forecast_presentation import is_farsi
        fa = is_farsi(request)
        columns = []
        for column in self.column_defs:
            column = dict(column)
            if column.get('name') in ('forecast_source_code','forecast_status_code','forecast_delay'):
                continue
            if column.get('name') == 'estimated_arrive_date':
                column.update(title='پیش‌بینی رسید کامل' if fa else 'Complete arrival', orderable=True, searchable=False)
                columns.append(column)
                columns.extend([
                    {'name':'forecast_source_code','title':'منبع پیش‌بینی' if fa else 'Forecast source','visible':True,'orderable':True,'searchable':False},
                    {'name':'forecast_status_code','title':'وضعیت پیش‌بینی' if fa else 'Forecast status','visible':True,'orderable':True,'searchable':False},
                    {'name':'forecast_delay','title':'انحراف (روز)' if fa else 'Variance (days)','visible':True,'orderable':True,'searchable':False},
                ])
            else:
                columns.append(column)
        if request.user.base_group != 'bazar' and not any(c.get('name')=='estimated_arrive_date' for c in columns):
            columns.extend([
                {'name':'estimated_arrive_date','title':'پیش‌بینی رسید کامل' if fa else 'Complete arrival','visible':True,'orderable':True,'searchable':False},
                {'name':'forecast_source_code','title':'منبع پیش‌بینی' if fa else 'Forecast source','visible':True,'orderable':True,'searchable':False},
                {'name':'forecast_status_code','title':'وضعیت پیش‌بینی' if fa else 'Forecast status','visible':True,'orderable':True,'searchable':False},
                {'name':'forecast_delay','title':'انحراف (روز)' if fa else 'Variance (days)','visible':True,'orderable':True,'searchable':False},
            ])
        if is_mac_price_viewer(request.user):
            existing = {column['name'] for column in columns}
            columns.extend(order_price_columns(fa=fa, existing=existing))
            # Effective price and total need the underlying price and quantity fields.
            self.disable_queryset_optimization_only = True
        self.column_defs = add_brand_packaging_columns(columns, request.user, fa)
        # Keep the base group's layout; add financial columns once for non-trade superusers.
        if can_view_order_payments(request.user) and request.user.base_group != 'trade':
            existing_names = {column['name'] for column in self.column_defs}
            payment_columns = [
                dict(name='payment', orderable=False, searchable=False, visible=True, title='پرداخت'),
                dict(name='future_payments', orderable=False, searchable=False, visible=True, title='پرداخت‌های آینده'),
                dict(name='past_payments', orderable=False, searchable=False, visible=True, title='پرداخت‌های گذشته'),
            ]
            self.column_defs = list(self.column_defs) + [
                column for column in payment_columns if column['name'] not in existing_names
            ]

        return super().get_column_defs(request)



@require_POST
@csrf_protect
def trade_order_excel(request):
    """Reuse the table's server-side filters; do not export its current page."""
    if not request.user.is_authenticated or not can_view_order_payments(request.user):
        return JsonResponse({'error': 'دسترسی به خروجی اختصاصی بازرگانی مجاز نیست.'}, status=403)
    try:
        keys = request.POST.getlist('export_fields[]')
        selected_fields(keys)
        details = request.POST.get('export_payment_details') == '1'
        view = OrderDataTableListView()
        view.setup(request)
        view.initialize(request)
        params = view.read_parameters(request.POST)
        qs = view.get_initial_queryset(request)
        if view.payment_filter_error:
            raise ValueError(view.payment_filter_error)
        qs = view.prepare_queryset(params, qs)
        # No datatable only() optimization: properties need complete order/item fields.
        qs = qs.prefetch_related(None)
        related = []
        if {'sku', 'part_number', 'total_weight'}.intersection(keys):
            related.extend(['item', 'item_trade'])
        if 'status' in keys:
            related.append('last_work_flow')
        if 'creator_user' in keys:
            related.append('creator_user')
        if related:
            qs = qs.select_related(*related)
        if PAYMENT_KEYS.intersection(keys) or details:
            qs = qs.prefetch_related(Prefetch(
                'order_payment_items',
                queryset=OrderPaymentItem.objects.filter(is_deleted=False).select_related(
                    'payment__currency', 'currency'
                ).order_by('pay_date', 'pk'),
                to_attr='list_payment_items',
            ))
        if 'gio' in keys:
            qs = qs.prefetch_related(Prefetch(
                'gio_items', queryset=GIOItem.objects.filter(is_deleted=False).order_by('pk'),
                to_attr='export_gio_items',
            ))
        if 'packing' in keys:
            qs = qs.prefetch_related(Prefetch(
                'packing_item_order', queryset=PackingItem.objects.filter(is_deleted=False).order_by('pk'),
                to_attr='export_packing_items',
            ))
        output = build_order_export(qs.iterator(chunk_size=500), keys, view.payment_summary_date, details)
    except (ValueError, KeyError, AssertionError) as exc:
        return JsonResponse({'error': str(exc) if isinstance(exc, ValueError) else 'پارامترهای فیلتر یا ستون‌ها معتبر نیستند.'}, status=400)
    response = HttpResponse(output.getvalue(), content_type=XLSX_CONTENT_TYPE)
    response['Content-Disposition'] = 'attachment; filename="trade-orders-' + view.payment_summary_date.isoformat() + '.xlsx"'
    response['Cache-Control'] = 'private, no-store'
    return response


class BazarOrderForBuyFactorDataTableListView(AjaxDatatableView):
    model = Order
    title = 'order_list'
    initial_order = [["id", "des"], ]
    length_menu = [[10, 25, 50, -1], [10, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'
    show_column_filters = True
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, "className": 'id'},
        {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد', 'className': 'quantity'},
        {'name': 'buy_factor_quantity_in_sepidar', 'orderable': True, 'visible': True, 'title': '<div class="px-0">تعداد در<br>فاکتور خرید</div>', 'className': 'buy_factor_quantity_in_sepidar'},
        {'name': 'item', 'orderable': True, 'title': 'کد کالا', 'visible': True, 'lookup_field': '__sku__icontains', 'className': 'item'},
        {'name': 'item__sepidar_id_0', 'visible': True, 'className': 'itemref d-none'},
        {'name': 'item__part_number', 'orderable': True, 'title': 'نام کالا', 'visible': True,
         'lookup_field': '__icontains', 'className': 'partnumber'},
        {'name': 'qi__quotation__id', 'orderable': True, 'title': 'پیش فاکتور', 'visible': True,
         'lookup_field': '__icontains'},
        {'name': 'creator_user', 'title': 'ایجاد کننده', 'visible': True, 'orderable': True,
         'lookup_field': '__username__icontains'},
        {'name': 'created_date', 'orderable': True, 'visible': True, 'searchable': False},
        {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'توضیحات'},
        {'name': 'buy_factor', 'orderable': False, 'visible': True, 'title': '<div class="px-0">فاکتور خرید</div>', },
    ]

    def get_initial_queryset(self, request=None):
        qs = self.model.objects.filter(is_bazar=True, is_deleted=False, is_wh=False).filter(
            Q(buy_factor_quantity_in_sepidar__lt=F('quantity')) | Q(buy_factor_quantity_in_sepidar__isnull=True)
        )
        return qs

    def customize_row(self, row, obj):
        row['created_date'] = to_jalali_date(obj.created_date)
        row['item__sepidar_id_0'] = obj.item.sepidar_id_0
        row['order_method'] = f'<span>{obj.order_method}</span>'
        row['item__part_number'] = f'<span>{obj.item.part_number}</span>' if obj.item else ""
        row['qi__quotation__customer_party_id'] = f'<span>{obj.qi.quotation.customer_party_id.title}</span>' if obj.qi else ""
        row['qi__quotation__id'] = f'<span>{obj.qi.quotation.id}</span>' if obj.qi and obj.qi.quotation else ""
        row['estimated_arrive_date'] = obj.estimate_arrive_at
        row['buy_factor'] = '<span class="fw-bold p-3 cursor-pointer font-size-20 action" onclick="bazar_buy_factor(event);calculate_price()" >➕</span>'


class BazarOrderDataTableListView(AjaxDatatableView):
    model = OrderBazar
    title = 'order_list'
    initial_order = [["id", "des"], ]
    length_menu = [[10, 25, 50, -1], [10, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'
    show_column_filters = True
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, "className": 'id'},
        {'name': 'item', 'orderable': True, 'title': 'کد کالا', 'visible': True, 'lookup_field': '__sku__icontains',
         'className': 'item'},
        {'name': 'item__sepidar_id_0', 'visible': True, 'className': 'itemref d-none'},
        {'name': 'item__part_number', 'orderable': True, 'title': 'نام کالا', 'visible': True,
         'lookup_field': '__icontains', 'className': 'partnumber'},
        {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد', 'className': 'quantity'},
        {'name': 'buy_factor_quantity_in_sepidar', 'orderable': True, 'visible': True, 'title': '<div class="px-0">تعداد در<br>فاکتور خرید</div>', 'className': 'buy_factor_quantity_in_sepidar'},
        {'name': 'order_bazar_fis__fi__factor__id', 'orderable': True, 'title': 'فاکتور', 'visible': True,
         'lookup_field': '__icontains'},
        {'name': 'creator_user', 'title': 'ایجاد کننده', 'visible': True, 'orderable': True,
         'lookup_field': '__username__icontains'},
        {'name': 'created_date', 'orderable': True, 'visible': True, 'searchable': False},
        {'name': 'description', 'orderable': True, 'visible': True, 'title': 'توضیحات'},
        {'name': 'is_over', 'orderable': True, 'visible': True, 'title': 'خاتمه یافته'},
    ]

    def get_initial_queryset(self, request=None):
        qs = self.model.objects.all()
        return qs

    def customize_row(self, row, obj):
        from tools.utils import to_jalali_date
        row['pk'] = '<a class="fw-bold" target=_blank href="%s">%s</a>' % (
            reverse('order:bazar.order.view', args=(obj.id,)),
            obj.id if obj.id else '-')
        row['quantity'] = parse_number(obj.quantity)
        row['buy_factor_quantity_in_sepidar'] = parse_number(obj.buy_factor_quantity_in_sepidar)
        row['created_date'] = to_jalali_date(obj.created_date)
        row['item__sepidar_id_0'] = obj.item.sepidar_id_0
        row['order_bazar_fis__fi__factor__id'] = f'<span>{", ".join([str(x.fi.factor.pk) for x in obj.order_bazar_fis.all()])}</span>'
        row['item__part_number'] = f'<span>{obj.item.part_number}</span>' if obj.item else ""


class NewBazarBuyFactorView(LoginRequiredMixin, View):
    template_name = 'order/new_bazar_view.html'
    form_class = OrderForm
    model = Order
    # wf_last_step_is_open = True
    has_flow = False
    form_struct = {
        'form': OrderForm,
        'childes': [
            {},
        ]
    }
    # flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'OrderView')

    def get_success_url(self):
        return reverse_lazy('order:bazar_order.view', kwargs={'pk': self.object.pk})

    def post(self, request, *args, **kwargs):
        invoice_form = BazarBuyFactorForm(request.POST)
        item_formset = BazarPurchaseItemFormSet(request.POST)

        if invoice_form.is_valid() and item_formset.is_valid():
            invoice_data = invoice_form.cleaned_data
            items_data = [f.cleaned_data for f in item_formset if f.cleaned_data]
            print(invoice_data, items_data)
            # اینجا می‌تونی پردازش دلخواه رو انجام بدی
            return self.get_success_url()
        return super().post(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        invoice_form = BazarBuyFactorForm()
        item_formset = BazarPurchaseItemFormSet()

        context = {
            'form': invoice_form,
            'formset': item_formset,
            'old_count': Order.objects.filter(is_bazar=True, is_deleted=False, is_wh=False).filter(
            Q(buy_factor_quantity_in_sepidar__lt=F('quantity')) | Q(buy_factor_quantity_in_sepidar__isnull=True)
        ).count()
        }
        return render(request, self.template_name, context)

    def form_valid(self, form):
        res = super().form_valid(form)
        return res

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        return context


class NewBazarOrderDataTableListView(AjaxDatatableView):
    model = OrderBazar
    title = 'order_list'
    initial_order = [["id", "des"], ]
    length_menu = [[10, 25, 50, -1], [10, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'
    show_column_filters = True
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, "className": 'id'},
        {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد', 'className': 'quantity'},
        {'name': 'buy_factor_quantity_in_sepidar', 'orderable': True, 'visible': True, 'title': '<div class="px-0">تعداد در<br>فاکتور خرید</div>', 'className': 'buy_factor_quantity_in_sepidar'},
        {'name': 'item', 'orderable': True, 'title': 'کد کالا', 'visible': True, 'lookup_field': '__sku__icontains', 'className': 'item'},
        {'name': 'item__sepidar_id_0', 'visible': True, 'className': 'itemref d-none'},
        {'name': 'item__part_number', 'orderable': True, 'title': 'نام کالا', 'visible': True,
         'lookup_field': '__icontains', 'className': 'partnumber'},
        {'name': 'order_bazar_fis__fi__factor__id', 'orderable': True, 'title': 'فاکتور', 'visible': True,
         'lookup_field': '__icontains'},
        {'name': 'creator_user', 'title': 'ایجاد کننده', 'visible': True, 'orderable': True,
         'lookup_field': '__username__icontains'},
        {'name': 'created_date', 'orderable': True, 'visible': True, 'searchable': False},
        {'name': 'description', 'orderable': True, 'visible': True, 'title': 'توضیحات'},
        {'name': 'buy_factor', 'orderable': False, 'visible': True, 'title': '<div class="px-0">فاکتور خرید</div>', },
    ]

    def get_initial_queryset(self, request=None):
        qs = self.model.objects.filter(is_deleted=False, cancel=False, is_over=False).filter(
            Q(buy_factor_quantity_in_sepidar__lt=F('quantity')) | Q(buy_factor_quantity_in_sepidar__isnull=True)
        )
        return qs

    def customize_row(self, row, obj):
        if obj.pk == 7:
            pass
        from tools.utils import to_jalali_date
        row['quantity'] = parse_number(obj.quantity)
        row['created_date'] = to_jalali_date(obj.created_date)
        row['item__sepidar_id_0'] = obj.item.sepidar_id_0
        row['item__part_number'] = f'<span>{obj.item.part_number}</span>' if obj.item else ""
        row['order_bazar_fis__fi__factor__id'] = f'<span>{", ".join([str(x.fi.factor.pk) for x in obj.order_bazar_fis.all()])}</span>'
        row['buy_factor'] = '<span class="fw-bold p-3 cursor-pointer font-size-20 action" onclick="bazar_buy_factor(event);calculate_price()" >➕</span>'


class TradeOrderDataTableListView(AjaxDatatableView):
    model = Order
    title = 'order_list'
    initial_order = [["id", "des"], ]
    length_menu = [[10, 25, 50, -1], [10, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'
    show_column_filters = True
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, "className": 'id'},
        {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد', 'className': 'quantity'},
        {'name': 'buy_factor_quantity_in_sepidar', 'orderable': True, 'visible': True, 'title': '<div class="px-0">تعداد در<br>فاکتور خرید</div>', 'className': 'buy_factor_quantity_in_sepidar'},
        {'name': 'item', 'orderable': True, 'title': 'کد کالا', 'visible': True, 'lookup_field': '__sku__icontains', 'className': 'item'},
        {'name': 'item__sepidar_id_0', 'visible': True, 'className': 'itemref d-none'},
        {'name': 'item__part_number', 'orderable': True, 'title': 'نام کالا', 'visible': True,
         'lookup_field': '__icontains', 'className': 'partnumber'},
        {'name': 'qi__quotation__id', 'orderable': True, 'title': 'پیش فاکتور', 'visible': True,
         'lookup_field': '__icontains'},
        {'name': 'creator_user', 'title': 'ایجاد کننده', 'visible': True, 'orderable': True,
         'lookup_field': '__username__icontains'},
        {'name': 'created_date', 'orderable': True, 'visible': True, 'searchable': False},
        {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'توضیحات'},
        {'name': 'buy_factor', 'orderable': False, 'visible': True, 'title': '<div class="px-0">فاکتور خرید</div>', },
    ]

    def get_initial_queryset(self, request=None):
        qs = self.model.objects.filter(is_bazar=False, is_deleted=False, is_wh=False).filter(
            Q(buy_factor_quantity_in_sepidar__lt=F('quantity')) | Q(buy_factor_quantity_in_sepidar__isnull=True)
        )
        return qs

    def customize_row(self, row, obj):
        from tools.utils import to_jalali_date
        row['created_date'] = to_jalali_date(obj.created_date)
        row['item__sepidar_id_0'] = obj.item.sepidar_id_0
        row['order_method'] = f'<span>{obj.order_method}</span>'
        row['item__part_number'] = f'<span>{obj.item.part_number}</span>' if obj.item else ""
        row['qi__quotation__customer_party_id'] = f'<span>{obj.qi.quotation.customer_party_id.title}</span>' if obj.qi else ""
        row['qi__quotation__id'] = f'<span>{obj.qi.quotation.id}</span>' if obj.qi and obj.qi.quotation else ""
        row['estimated_arrive_date'] = obj.estimate_arrive_at
        row['buy_factor'] = '<span class="fw-bold p-3 cursor-pointer font-size-20 action" onclick="bazar_buy_factor(event);calculate_price()" >➕</span>'


class BazarOrderView(LoginRequiredMixin, BaseView):
    template_name = 'order/bazar_create_update_view.html'
    form_class = BazarOrderForm
    model = OrderBazar
    form_struct = {
        'form': BazarOrderForm,
        'childes': [
            {},
        ]
    }
    # flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'OrderView')

    def get_success_url(self):
        return reverse_lazy('order:bazar.order.view', kwargs={'pk': self.object.pk})

    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        res = super().form_valid(form)
        return res

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        return context


class BazarOrderListView(LoginRequiredMixin, ListView):
    model = Order
    template_name = 'order/bazar_list.html'


class OrderAction(ListView):
    model = Order
    template_name = 'order/order_action.html'
    paginate_by = 50

    def get_queryset(self):
        x = Order.objects.filter(order_base_items__isnull=False).distinct()
        return x

    def get_context_data(self, *, object_list=None, **kwargs):
        context = super().get_context_data(**kwargs)
        context['forms'] = []
        for o in context['object_list']:
            f = OrderForm(instance=o)
            context['forms'].append(f)
        context['form'] = True
        return context


def ajax_order_order_add(request):
    import json
    data = json.loads(request.body)
    data['creator_user'] = request.user
    data['editor_user'] = request.user
    quantity = data.get('quantity')
    obj, created = OrderOrder.objects.get_or_create(defaults=data, order_base_id=data.get('order_base_id'), order_rel_id=data.get('order_rel_id'))
    if quantity and not created:
        obj.quantity += quantity
        obj.save()
    form = OrderForm(instance=obj.order_base)
    html = render_to_string('order/partial/order_order_report.html', context={'form': form})
    return JsonResponse({'res': html})


class PackingView(LoginRequiredMixin, BaseView):
    template_name = 'order/packing_view.html'
    form_class = PackingSafeForm
    model = Packing
    wf_last_step_is_open = True
    has_flow = True
    success_message = 'با موفقیت ذخیره شد'
    form_struct = {
        'form': PackingSafeForm,
        'childes': [
            {
                'form': PackingItemForm,
                'childes': [{}]
            },
        ]
    }
    flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'PackingView')

    def get_success_url(self):
        return reverse_lazy('order:packing.update', kwargs={'pk': self.object.pk})

    def dispatch(self, request, *args, **kwargs):
        if not getattr(request.user, 'is_authenticated', False):
            return super().dispatch(request, *args, **kwargs)
        pk = kwargs.get('pk')
        if pk:
            packing_obj = get_object_or_404(Packing, pk=pk)
            if not packing_obj.user_can_view_workflow(request.user):
                raise PermissionDenied('Packing document view access denied.')
            if not packing_obj.user_has_workflow_access(request.user):
                if request.method in ('GET', 'HEAD'):
                    return redirect('order:quick_packing', pk=packing_obj.pk)
                raise PermissionDenied('Packing workflow access denied.')
        elif not Packing.user_can_create_workflow(request.user):
            raise PermissionDenied('Packing workflow access denied.')
        return super().dispatch(request, *args, **kwargs)

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        if self.object:
            self.object = get_object_or_404(Packing.objects.select_for_update(), pk=self.object.pk)
            if not self.object.user_has_workflow_access(request.user):
                raise PermissionDenied('Packing workflow access denied.')
            forward = {'next', 'submit', 'submit/copy', 'submit/copy_q'}.intersection(request.POST)
            if forward or 'back' in request.POST:
                try:
                    guard_packing_exit(self.object, forward=bool(forward))
                except ProposalError as exc:
                    return HttpResponse(str(exc), status=exc.status)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        res = super().form_valid(form)
        return res

    def get_queryset(self):
        x = super().get_queryset().annotate(
                total_quantity=Sum('packing_item_rel__quantity'),
                total_arrive_to_wh=Sum('packing_item_rel__wh_receipt_quantity'),
                total_ruined_quantity=Sum('packing_item_rel__ruined_quantity')
            )
        return x

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        context['wf_access'] = self.wf_access
        context['packing_items'] = self.object.packing_item_rel.all().order_by('id') if self.object else []
        attach_order_prices(self.request.user, context['packing_items'])
        context['state_index'] = self.state_index
        return context


def user_has_packing_workflow_access(request, packing):
    return bool(packing and packing.user_has_workflow_access(request.user))


class packing_list_form(LoginRequiredMixin, BaseView):
    template_name = 'order/packing_item_form.html'
    form_class = PackingItemForm
    model = PackingItem
    # wf_last_step_is_open = True
    # has_flow = False
    form_struct = {
        'form': PackingItemForm,
        'childes': [
            {},
        ]
    }
    # flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'PackingView')

    def get_success_url(self):
        return reverse_lazy('order:packingitem.update', kwargs={'pk': self.object.packing.pk})

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        packing_id = request.POST.get('packing') or request.GET.get('pk')
        if self.object:
            if packing_id and str(packing_id) != str(self.object.packing_id):
                return JsonResponse({'res': 'fail', 'error': 'Packing document cannot be changed.'}, status=400)
            packing_id = self.object.packing_id
        try:
            packing_id = int(packing_id)
        except (TypeError, ValueError):
            return JsonResponse({'res': 'fail', 'error': 'Packing is required.'}, status=400)
        packing = Packing.objects.select_for_update().filter(pk=packing_id, is_deleted=False).first()
        if not user_has_packing_workflow_access(request, packing):
            raise PermissionDenied('Packing workflow access denied.')
        if not self.object and packing.workflow_state_index() != 0:
            raise PermissionDenied('Packing items can only be added in the first workflow state.')
        if self.object:
            current = PackingItem._base_manager.select_for_update().get(pk=self.object.pk)
            if current.is_deleted or current.packing_id != packing.pk:
                return JsonResponse({'res': 'fail', 'error': 'Packing row changed; reload.'}, status=409)
            self.object = current
        order_id = request.POST.get('order') or getattr(self.object, 'order_id', None)
        if self.object and str(order_id) != str(self.object.order_id):
            return JsonResponse({'res': 'fail', 'error': 'Packing order cannot be changed.'}, status=400)
        try:
            order_id = int(order_id)
        except (TypeError, ValueError):
            return JsonResponse({'res': 'fail', 'error': 'Order is required.'}, status=400)
        order = Order.objects.select_for_update().filter(pk=order_id).first()
        if not order:
            return JsonResponse({'res': 'fail', 'error': 'Order is not available.'}, status=400)
        try:
            previous_qty = float(getattr(self.object, 'quantity', 0) or 0)
            requested_qty = float(request.POST.get('quantity', previous_qty))
            if not isfinite(requested_qty) or requested_qty <= 0:
                raise ValueError('Invalid Packing quantity.')
            if not self.object:
                guard_actual_row_add(packing, order.pk)
            if not self.object or requested_qty > previous_qty:
                validate_new_packing_allocation(order, request.user, requested_qty - previous_qty)
        except (TypeError, ValueError) as exc:
            return JsonResponse({'res': 'fail', 'error': str(exc)}, status=400)

        response = super().post(request, *args, **kwargs)
        if getattr(self, 'form', None) is not None and self.form.errors:
            return JsonResponse({'res': 'fail', 'error': self.form.errors.get_json_data()}, status=400)
        if is_ajax(request):
            return JsonResponse({'res': 'success'})
        return response

    def form_valid(self, form):
        x = super().form_valid(form)
        return JsonResponse({'res': True})

    def get(self, request, pk=None, *args, **kwargs):
        if is_ajax(request):
            # packing = Packing.objects.filter(pk=self.request.GET.get('pk')).first()
            # form = PackingItemForm(initial={'packing': packing or self.object.packing}, instance=self.object)
            # context = self.get_context_data()
            # context = {}
            # context['form'] = form
            res = render_to_string(self.template_name, context=self.get_context_data())
            return JsonResponse({'res': res})
        return JsonResponse({'res': 'only ajax request'})

    def get_context_data(self, **kwargs):
        context = {'request': self.request}
        # context = super().get_context_data(**kwargs)
        packing = self.object.packing if self.object else Packing.objects.filter(pk=self.request.GET.get('pk')).first()

        if not user_has_packing_workflow_access(self.request, packing):
            raise PermissionDenied('Packing workflow access denied.')
        if self.object:
            attach_order_prices(self.request.user, [self.object])

        flow_config = Base.get_flow_config(
            settings.BASE_DIR / '_keenthemes/view_config.json',
            'PackingView',
        )
        form = PackingItemForm(
            initial={
                'packing': packing,
                'request': self.request,
                'workflow_constraint': {
                    'form_state': packing.workflow_state_index(),
                    'formset_constraint': flow_config.get('flow_formset_constraint'),
                },
            },
            instance=self.object,
        )
        context['app_name'] = self.request.resolver_match.app_name
        if self.object and is_mac_price_viewer(self.request.user) and not self.object.order_prices:
            form.fields.pop('price', None)
        context['form'] = form
        return context


class PackingListView(LoginRequiredMixin, ListView):
    """
    sku list view
    """
    model = Packing
    template_name = 'order/packing_list.html'
    context_object_name = 'items'


class PackingDataTableListView(AjaxDatatableView):
    model = Packing
    title = 'packing'
    initial_order = [["created_date", "des"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'

    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'visible': False, 'title': "packing_id", 'className': 'py-1', },
        {'name': 'pk', 'visible': True, 'title': _('id'), 'className': 'py-1', },
        # {'name': 'packing', 'visible': True, 'title': 'packing_id', 'className': 'py-1', },
        {'name': 'carton_qty', 'visible': True, 'title': "Carton Qty", 'className': 'py-1', },
        {'name': 'weight', 'visible': True, 'title': "weight(KG)", 'className': 'py-1', },
        {'name': 'packing_number', 'visible': True, 'title': "packing_no", 'className': 'py-1', },
        {'name': 'created_date', 'visible': True, 'title': "pack_date", 'className': 'py-1', },
        {'name': 'shipment_type', 'visible': True, 'title': "shipment type", 'className': 'py-1', },
        {'name': 'bl_number', 'title': "BL Number", 'className': 'py-1', },
        {'name': 'departure_date', 'title': "<div style='width:100px:'>Departure from origin port Date</div>", 'className': 'py-1', },
        {'name': 'arrival_date', 'title': "Arrival to destination port Date", 'className': 'py-1', },
        {'name': 'sales_manager_needed', 'title': "Sales manager Needed", 'className': 'py-1', },
        {'name': 'sales_manager_check_date', 'title': "Sales manager check Date", 'className': 'py-1', },
        {'name': 'delivery_to_salehi_date', 'title': "Delivered to Mr Salehi Date", 'className': 'py-1', },
        {'name': 'cl_90_date', 'title': "Clearance Date 90%", 'className': 'py-1', },
        {'name': 'cl_10_date', 'title': "Clearance Date 10%", 'className': 'py-1', },
        {'name': 'cl_100_date', 'title': "Clearance Date 100%", 'className': 'py-1', },
        {'name': 'arrive_to_wh_date', 'title': "Arrive to wherehouse Date", 'className': 'py-1', },
        {'name': 'estimated_shipping_start_date', 'title': "تاریخ پیش‌بینی شروع حمل بار", 'className': 'py-1', },
        {'name': 'creator_user', 'title': _('creator_user'), 'className': 'py-1', },
    ]

    def customize_row(self, row, obj):
        row['pk'] = '<a class="fw-bold" target=_blank href="%s">%s</a>' % (
            reverse('order:quick_packing', args=(obj.id,)),
            obj.id if obj.id else 'بدون عنوان'
        )
        carton_count = obj.computed_carton_qty
        row['carton_qty'] = str(carton_count) if carton_count is not None else '-'
        row['weight'] = f'{obj.computed_weight_kg}' if obj.computed_weight_kg else '-'


class GIOView(LoginRequiredMixin, BaseView):
    template_name = 'order/gio_view.html'
    form_class = GIOForm
    model = GIO
    # wf_last_step_is_open = True
    # has_flow = True
    success_message = 'با موفقیت ذخیره شد'
    form_struct = {
        'form': GIOForm,
        'childes': [
            {
                'form': GIOItemForm
            },
        ]
    }
    # flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'GIOView')

    def get_queryset(self):
        return gio_documents_for(self.request.user)

    def get_success_url(self):
        return reverse_lazy('order:gio.update', kwargs={'pk': self.object.pk})

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        if self.object:
            locked_gio = get_object_or_404(GIO.objects.select_for_update(), pk=self.object.pk)
            if gio_is_locked(locked_gio):
                return JsonResponse({'res': {'error': 'GIO is locked after Sepidar sending.'}}, status=409)
            # The legacy ModelForm saves all columns, including excluded fields.
            # Preserve an override saved concurrently before obtaining this lock.
            self.object = locked_gio
        # if is_ajax(self.request):
        #     res = json.loads(self.request.body)
        #     # kwargs['quantity'] = res['quantity']
        #     # kwargs['gio_date'] = res['gio_date']
        #     # kwargs['description'] = res['description']
        #     self.request.POST._mutable = False
        #     request.POST = res
        #     self.request.POST._mutable = True
        #     return super().post(request, *args, **kwargs)

        permission = 'order.change_gio' if self.object else 'order.add_gio'
        if not request.user.is_active or not request.user.has_perm(permission):
            return JsonResponse({'res': {'error': 'GIO write access denied.'}}, status=403)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        res = super().form_valid(form)
        return res

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        if self.object:
            context['gio_weight_summary'] = self.object.get_weight_summary()
            context['gios'] = self.object.gioitems.all()
            attach_order_prices(self.request.user, context['gios'])
        return context


class GIOItemView(LoginRequiredMixin, BaseView):
    template_name = 'order/gio_item.html'
    form_class = GIOItemForm
    model = GIOItem
    form_struct = {
        'form': GIOItemForm,
        'childes': [
            {},
        ]
    }

    def get_queryset(self):
        return GIOItem.objects.filter(gio__in=gio_documents_for(self.request.user))

    def get_success_url(self):
        return reverse_lazy('order:gio.update', kwargs={'pk': self.object.gio.pk})

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        previous = self.object
        order_id = request.POST.get('order') or getattr(previous, 'order_id', None)
        gio_id = request.POST.get('gio') or getattr(previous, 'gio_id', None)
        try:
            order_id, gio_id = int(order_id), int(gio_id)
        except (TypeError, ValueError):
            return JsonResponse({'res': 'fail', 'error': 'Order and GIO are required.'}, status=400)
        parent_ids = {gio_id}
        if previous:
            parent_ids.add(previous.gio_id)
        parents = {obj.pk: obj for obj in gio_documents_for(request.user).select_for_update().filter(
            pk__in=parent_ids).order_by('pk')}
        if len(parents) != len(parent_ids) or any(p.is_deleted for p in parents.values()):
            return JsonResponse({'res': 'fail', 'error': 'GIO is not available.'}, status=400)
        if any(gio_is_locked(parent) for parent in parents.values()):
            return JsonResponse({'res': {'error': 'GIO is locked after Sepidar sending.'}}, status=409)
        item_perm = 'order.change_gioitem' if previous else 'order.add_gioitem'
        if (not request.user.is_active or not request.user.has_perm(item_perm)
                or not request.user.has_perm('order.change_gio')):
            return JsonResponse({'res': 'fail', 'error': 'GIO write access denied.'}, status=403)
        if previous:
            current = GIOItem._base_manager.select_for_update().get(pk=previous.pk)
            if current.is_deleted or current.gio_id != previous.gio_id or current.order_id != previous.order_id:
                return JsonResponse({'res': 'fail', 'error': 'GIO row changed; reload.'}, status=409)
            previous = current
            self.object = current
        order_ids = {order_id}
        if previous and previous.order_id:
            order_ids.add(previous.order_id)
        locked = lock_orders(order_ids)
        if len(locked) != len(order_ids):
            return JsonResponse({'res': 'fail', 'error': 'Order is not available.'}, status=400)
        try:
            validate_gio_item_change(locked[order_id], request.user,
                request.POST.get('quantity', getattr(previous, 'quantity', None)),
                parents[gio_id], previous)
        except ValueError as exc:
            messages.error(request, str(exc))
            return JsonResponse({'res': 'fail', 'error': str(exc)}, status=400)
        response = super().post(request, *args, **kwargs)
        if getattr(self, 'form', None) is not None and self.form.errors:
            return JsonResponse({'res': 'fail', 'error': self.form.errors.get_json_data()}, status=400)
        if is_ajax(request):
            return JsonResponse({'res': 'success'})
        return response

    def form_valid(self, form):
        x = super().form_valid(form)
        return JsonResponse({'res': True})

    def get(self, request, pk=None, *args, **kwargs):
        if is_ajax(request):
            context = self.get_context_data()
            res = render_to_string(self.template_name, context=context)
            return JsonResponse({'res': res})
        return JsonResponse({'res': 'only ajax request'})

    def get_context_data(self, **kwargs):
        context = {}
        parent_id = self.object.gio_id if self.object else self.request.GET.get('pk')
        gio = get_object_or_404(gio_documents_for(self.request.user), pk=parent_id)
        if self.object:
            attach_order_prices(self.request.user, [self.object])
        context['can_view_order_payments'] = can_view_order_payments(self.request.user)
        form = self.form_class(initial={'gio': gio}, instance=self.object)
        context['app_name'] = self.request.resolver_match.app_name
        context['form'] = form
        return context


class GIOListView(LoginRequiredMixin, View):
    """
    sku list view
    """
    # model = Packing
    template_name = 'order/gio_list.html'
    context_object_name = 'items'

    def get(self, request, *args, **kwargs):
        context = {}
        return render(request, self.template_name, context)


class GIODataTableListView(AjaxDatatableView):
    model = GIO
    title = 'GIO'
    initial_order = [["created_date", "des"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'

    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'visible': False, 'title': _('id'), 'className': 'py-1',},
        {'name': 'pk', 'visible': True, 'title': _('id'), 'className': 'py-1',},
        {'name': 'gio_date', 'visible': True, 'title': _('gio_date'), 'className': 'py-1',},
        {'name': 'gioitems__order', 'visible': True, 'title': _('Order'), 'className': 'py-1'},
        {'name': 'total_weight', 'visible': True, 'title': _('total weight'), 'orderable': False, 'searchable': False, 'className': 'py-1'},
        {'name': 'creator_user', 'title': _('creator_user'), 'className': 'py-1', },
        {'name': 'created_date', 'orderable': True, 'visible': True, },
    ]

    def get_initial_queryset(self, request=None):
        qs = gio_documents_for(self.request.user)
        q = self.request.POST.get('q')
        if q == 'all':
            return qs
        elif q == 'need_sku_approval':
            qs = qs.filter(gioitems__order__isnull=True, gioitems__part_number__isnull=False)
            return qs
        else:
            return qs


    def customize_row(self, row, obj):
        row['pk'] = '<a class="fw-bold" target=_blank href="%s">%s</a>' % (
            reverse('order:quick_gio', args=(obj.id,)),
            obj.id if obj.id else 'بدون عنوان'
        )
        order_ids = list(
                        obj.gioitems.filter(
                            order__isnull=False
                        ).values_list(
                            'order_id',
                            'order__order_number'
                        ).order_by().distinct()
                    )

        order_links = [
            f'<a class="hover-link" target=_blank href="{reverse("order:order.view.safe", args=(order_id,))}">{order_number}</a>'
            for order_id, order_number in order_ids
        ]
        row['gioitems__order'] = ", ".join(order_links)
        total_weight = sum(
            row.quantity * (row.order.final_weight or 0)
            for row in obj.gioitems.filter(
                is_deleted=False,
                order__isnull=False
            ).select_related(
                'order__item',
                'order__item_trade'
            )
        )

        total_weight = round(total_weight, 1)
        row['total_weight'] = total_weight


class OrderPaymentAccessMixin:
    def dispatch(self, request, *args, **kwargs):
        if is_mac_price_viewer(request.user) and not can_view_order_payments(request.user):
            raise PermissionDenied('Order payment access denied.')
        return super().dispatch(request, *args, **kwargs)


class PaymentView(OrderPaymentAccessMixin, LoginRequiredMixin, BaseView):
    template_name = 'order/payment_view.html'
    form_class = OrderPaymentForm
    model = OrderPayment
    wf_last_step_is_open = True
    has_flow = True
    has_formset = True
    formset_form = OrderPaymentItemFormSet
    formset_model = OrderPaymentItem
    formset_fk_field = 'payment'
    related_name_fk = 'payment_item'
    success_message = 'با موفقیت ذخیره شد'
    form_struct = {
        'form': OrderPaymentForm,
        'childes': [
            {
                'form': OrderPaymentItemFormSet,
                'childes': [{}]
            },
        ]
    }
    flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'PaymentView')

    def get_success_url(self):
        return reverse_lazy('order:order.payment.update', kwargs={'pk': self.object.pk})

    def get_formset_queryset(self):
        try:
            total_forms = int(self.request.POST.get('payment_item-TOTAL_FORMS'))
            pks = list()
            for i in range(total_forms):
                pks.append(self.request.POST.get(f'payment_item-{i}-id') or 0)
            return OrderPaymentItem.objects.filter(pk__in=pks)
        except Exception as e:
            pass

    def post(self, request, *args, **kwargs):
        is_new = False if self.object else True
        last_work_flow = self.object.last_work_flow if self.object else None
        from tools.form_tools import get_function
        self.request.POST._mutable = True
        for key, value in list(self.request.POST.items()):
            if key.__contains__("__auto__"):
                model_str, key = key.split("__auto__")
                model = get_function(model_str)  # self.form_class.base_fields[key].queryset.model
                value = value.strip()
                if value:
                    obj = model.objects.filter(**{f'{model.auto_complete}__iexact': value}).first()
                    if not obj and model.insert_new:
                        if model.__name__.lower() == 'creditcard':
                            obj = model.objects.create(**{model.auto_complete: value,
                                                          'credit_card_number': self.request.POST.get('to_account'),
                                                          'creator_user': self.request.user,
                                                          'editor_user': self.request.user})
                        else:
                            obj = model.objects.create(**{model.auto_complete: value, 'creator_user': self.request.user,
                                                          'editor_user': self.request.user})
                        obj.extra_data.request = self.request
                        obj.save()
                        obj.auto_complete_func()

                    value = getattr(obj, 'pk', -1)
                self.request.POST[key] = value
        self.request.POST._mutable = False
        self.form = self.form_class(self.request.POST, self.request.FILES, instance=self.object, initial={
            "constraint": {
                "wf_access": True,
                'form_state': self.state_index,
                'request': self.request,
                'form_constraint': self.flow_config.get('flow_form_constraint'),
                'formset_constraint': self.flow_config.get('flow_formset_constraint')
            }
        })

        OrderPaymentItemFormSet = modelformset_factory(
            OrderPaymentItem,
            form=OrderPaymentItemForm,
            extra=0,
            can_delete=True
        )

        payer = self.get_formset_queryset()
        formset = OrderPaymentItemFormSet(
            request.POST,
            request.FILES,
            queryset=payer,
            prefix='payment_item'
        )

        # بررسی و تنظیم دستی instance
        for i, form in enumerate(formset.forms):
            if i < len(payer):
                # اگر instance.pk None است، از queryset استفاده کن
                if not form.instance.pk:
                    form.instance = payer[i]  # تنظیم دستی instance
                    print(f"Form {i}: Set instance to payer[{i}] with pk={payer[i].pk}")
                else:
                    print(f"Form {i}: Instance already has pk={form.instance.pk}")

        if self.form.is_valid() and formset.is_valid():
            self.form.instance.extra_data.request = self.request
            self.object = self.form.save()
            if last_work_flow:
                self.object.last_work_flow = last_work_flow
            wf = self.object.submit_flow(self.request, is_new)
            self.object.last_work_flow = wf
            self.object.extra_data.reqeust = self.request
            self.object.save()

            instances = formset.save(commit=False)
            for instance in instances:
                instance.payment = self.object  # تنظیم رابطه
                instance.save()  # ذخیره با order_id جدید

            # حذف آیتم‌های علامت‌گذاری شده
            for form in formset.deleted_forms:
                if form.instance.pk:
                    form.instance.is_deleted = True
                    form.instance.extra_data.request = self.request
                    form.instance.save()

            for idx, form in enumerate(formset.forms):
                if self.request.POST.get(f'payment_item-{idx}-delete_from_this_payment'):
                    form.instance.payment = None
                    form.instance.extra_data.request = self.request
                    form.instance.save()

            return redirect(reverse_lazy('order:order.payment.update', kwargs={'pk': self.object.pk}))
        else:
            formset_errors = ""
            for idx, fe in enumerate(formset.errors):
                formset_errors += f"<div class='d-flex'><span>{idx+1}</span>: <span>{fe}</span></div>"
            msg = mark_safe(f'<div>{self.form.errors}</div> <br><hr><br> <div>{formset_errors}</div>')
            messages.error(request, msg)
            return self.render_to_response(self.get_context_data())
            return self.get_context_data(form=self.form, formset=formset)

        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        res = super().form_valid(form)
        return res

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        if self.object and self.object.sepidar_response:
            context['save_not_allowed'] = True
            context['not_allow_message'] = 'امکان ویرایش سندی که به سپیدار ارسال شده وجود ندارد'
        return context


class PaymentItemView(OrderPaymentAccessMixin, LoginRequiredMixin, BaseView):
    template_name = 'order/payment_item_view.html'
    form_class = OrderPaymentItemForm
    model = OrderPaymentItem
    form_struct = {
        'form': OrderPaymentItemForm,
        'childes': [
            {},
        ]
    }

    def get_success_url(self):
        if self.object.payment:
            return reverse_lazy('order:order.paymentitem.update', kwargs={'pk': self.object.payment.pk})
        else:
            return reverse_lazy('order:order.view', kwargs={'pk': self.object.pk})

    def post(self, request, *args, **kwargs):
        x = super().post(request, *args, **kwargs)
        if is_ajax(request):
            return JsonResponse({'res': 'success'})
        else:
            return x

    def form_valid(self, form):
        x = super().form_valid(form)
        return JsonResponse({'res': True})

    def get(self, request, pk=None, *args, **kwargs):
        if is_ajax(request):
            context = self.get_context_data()
            res = render_to_string(self.template_name, context=context)
            return JsonResponse({'res': res})
        return JsonResponse({'res': 'only ajax request'})

    def get_context_data(self, **kwargs):
        context = {}
        payment = OrderPayment.objects.filter(pk=self.request.GET.get('pk')).first()
        order = Order.objects.filter(pk=self.request.GET.get('rel_pk')).first() or None
        initial = {'payment': payment or getattr(self.object, 'payment', None), 'order': order}
        form = self.form_class(initial=initial, instance=self.object)
        context['app_name'] = self.request.resolver_match.app_name
        context['form'] = form
        return context


class PaymentListView(OrderPaymentAccessMixin, LoginRequiredMixin, View):
    """
    sku list view
    """
    model = OrderPayment
    template_name = 'order/payment_list.html'
    context_object_name = 'items'

    def get(self, request, *args, **kwargs):
        context = {}
        return render(request, self.template_name, context)


class PaymentDataTableListView(OrderPaymentAccessMixin, AjaxDatatableView):
    model = OrderPayment
    title = 'Payment'
    initial_order = [["created_date", "des"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'order_payment_list_detail.html'

    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'visible': False, 'title': _('id'), 'className': 'py-1',},
        {'name': 'pk', 'visible': True, 'title': _('id'), 'className': 'py-1',},
        # {'name': 'action', 'visible': True, 'title': _('action'), 'className': 'py-1', 'searchable': False},
        {'name': 'last_work_flow', 'visible': True, 'title': _('status'), 'className': 'py-1', 'lookup_field': '__current_state_name__icontains',},
        {'name': 'bank', 'visible': True, 'title': _('ACNT'), 'className': 'py-1', 'lookup_field': '__info_bank__icontains',},
        {'name': 'total_amount', 'title': _('total_amount'), 'className': 'py-1', },
        {'name': 'currency', 'visible': True, 'title': _('currency'), 'className': 'py-1', },
        # {'name': 'exchange_rate', 'title': _('exchange_rate'), 'className': 'py-1', },
        {'name': 'description', 'orderable': True, 'visible': True, },
        {'name': 'orders', 'orderable': False, 'searchable': False, 'visible': True, 'title': "<div style=width:550px;>orders</div>", },
        {'name': 'creator_user', 'orderable': True, 'visible': True, 'title': _('creator_user'), 'lookup_field': '__profile__first_name__icontains'},
        {'name': 'editor_user', 'orderable': True, 'visible': True, 'title': _('editor_user'), 'lookup_field': '__profile__first_name__icontains'},
        {'name': 'created_date', 'orderable': True, 'visible': True, },
    ]

    def customize_row(self, row, obj):
        row['pk'] = '<a class="fw-bold" target=_blank href="%s">%s</a>' % (
            reverse('order:order.payment.update', args=(obj.id,)),
            obj.id if obj.id else 'بدون عنوان'
        )

        try:
            orders = []
            for pi in obj.payment_item.all():
                row_str = f'''<div class="d-flex flex-column LTR-RTL gap-1 my-1">
                                <div class="d-flex LTR-RTL gap-4 my-1">
                                    <span>
                                        <a href={reverse_lazy("order:order.view.safe", kwargs={"pk": pi.order.pk})}> {pi.order.order_number} </a>
                                    </span> 
                                    <span>sku: {pi.order.final_item.sku}</span>
                                    <span>qty: {parse_number(pi.order.final_quantity_db)}</span>
                                    <span>price: {pi.order.final_price} {pi.order.currency.title_en}</span>
                                    <span>supplier: {pi.order.final_supplier}</span> 
                                </div>
                                <div class="d-flex LTR-RTL gap-4 my-1"> 
                                    <span>pay from: {pi.payer or pi.vendor_party}</span> 
                                    <span>pay to: {pi.pay_receiver or pi.order.final_supplier}</span> 
                                </div>
                              </div>'''
                orders.append(row_str)

            row['orders'] = '<div class="border border-black pe-1">'
            row['orders'] += '<hr> '.join(orders)
            row['orders'] += '</div>'
        except Exception as e:
            row['orders'] = '-'


class PaymentItemListView(OrderPaymentAccessMixin, LoginRequiredMixin, View):
    """
    sku list view
    """
    model = OrderPaymentItem
    template_name = 'order/payment_item_list.html'
    context_object_name = 'items'

    def get(self, request, *args, **kwargs):
        context = {}
        return render(request, self.template_name, context)


class PaymentItemDataTableListView(OrderPaymentAccessMixin, AjaxDatatableView):
    model = OrderPaymentItem
    title = 'PaymentItem'
    initial_order = [["created_date", "des"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'

    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'visible': False, 'title': _('id'), 'className': '', },
        {'name': 'pk', 'visible': True, 'title': _('id'), 'className': '', },
        {'name': 'order__order_number', 'visible': True, 'title': 'Order-NO', 'className': '', },
        {'name': 'created_date', 'visible': True, 'title': 'Date', 'className': '', },
        {'name': 'order__supplier_trade', 'visible': True, 'title': 'Supplier', 'className': '', 'lookup_field': '__title__icontains', },
        {'name': 'order__po_number_trade', 'visible': True, 'title': 'PO NO.', 'lookup_field': '__icontains', 'searchable': True},
        {'name': 'order__transportation_method', 'visible': True, 'title': 'EXP', },
        {'name': 'order__item', 'visible': True, 'title': 'Part NO.', 'lookup_field': '__part_number__icontains'},
        {'name': 'order__quantity_trade', 'visible': True, 'title': 'QTY', 'className': '', },
        {'name': 'order__price_trade', 'visible': True, 'title': 'Price', 'className': '', },
        {'name': 'order_total_price', 'visible': True, 'title': 'Total', 'className': '', },

        # {'name': 'destination_currency', 'visible': True, 'title': 'Destination Currency', 'className': '', },
        {'name': 'payment__currency', 'visible': True, 'title': 'Destination Currency', 'className': '', 'lookup_field': '__title__icontains',  },
        {'name': 'order__currency', 'visible': True, 'title': 'Currency', 'className': '', 'lookup_field': '__title__icontains', },
        {'name': 'exchange_rate', 'visible': True, 'title': 'Rate', 'className': '', },
        {'name': 'total_amount', 'visible': True, 'title': 'Amount', 'className': '', },
        {'name': 'from_date', 'visible': True, 'title': 'Pay Date', 'className': '', },
        {'name': 'bank', 'visible': True, 'title': 'Bank Info', 'className': '', },
        {'name': 'paid_amount', 'visible': True, 'title': '<div class="px-8">Paid Amount</div>', 'className': '', },
        {'name': 'reference', 'visible': True, 'title': 'Reference', 'className': '', },
        {'name': 'attachment', 'visible': True, 'title': '<div class="px-6">Files</div>', 'className': '', },
        {'name': 'action', 'visible': True, 'title': '<div class="px-8">Action</div>', 'className': '', },
    ]

    def get_initial_queryset(self, request=None):
        payment_pk: str = self.request.POST.get('q')
        if payment_pk.isdigit():
            qs = self.model.objects.filter(payment=payment_pk)
        else:
            qs = self.model.objects.all()
        return qs

    def customize_row(self, row, obj):
        row['order__order_number'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('order:order.paymentitem.update', args=(obj.id,)),
            obj.order.order_number if obj.order else '_'
        )
        row['payment__currency'] = f'{obj.payment.currency}' if obj.payment else '_'
        row['order__supplier_trade'] = f'{obj.order.supplier_trade}' if obj.order.supplier_trade else '_'

        row['order__po_number_trade'] = f'{obj.order.po_number_trade}' if obj.order.po_number_trade else '_'

        row['order__transportation_method'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('order:order.paymentitem.update', args=(obj.id,)),
            obj.order.transportation_method if obj.order else '_'
        )

        row['order__item'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('order:order.paymentitem.update', args=(obj.id,)),
            obj.order.item.part_number if obj.order.item else '_'
        )

        row['order__quantity_trade'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('order:order.paymentitem.update', args=(obj.id,)),
            obj.order.quantity_trade if obj.order else '_'
        )

        row['order__price_trade'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('order:order.paymentitem.update', args=(obj.id,)),
            obj.order.price_trade if obj.order else '_'
        )

        row['order_total_price'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('order:order.paymentitem.update', args=(obj.id,)),
            round(obj.order.total_price, 4) if obj.order else '_'
        )

        row['order__currency'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('order:order.paymentitem.update', args=(obj.id,)),
            obj.order.currency if obj.order else '_'
        )

        row['paid_amount'] = f'{obj.total_amount/obj.exchange_rate:0.5f}'
        row['reference'] = '111'

        row['attachment'] = ""
        for file in obj.files.all():
            row['attachment'] += f"""<a href="{file.path.url}" class="me-2" target="_blank"><i class="fas fa-file-upload icon-lg fs-4"></i></a>"""

        row['action'] = f"""
            <span>
                <a href="#" target="_blank" class="edit-payment-item tooltip_" onclick="edit_with_modal(this)" data-url="{ reverse('order:order.paymentitem.update', kwargs={'pk': obj.pk})}" data-bs-toggle="modal" data-bs-target="#id_kt_empty_modal_lg">
                    <span class="tooltiptext">ویرایش</span>
                    <i class="ki-duotone ki-pencil fs-3 text-info">
                        <span class="path1"></span>
                        <span class="path2"></span>
                    </i>
                </a>
                <a class="tooltip_ cursor-pointer" onclick="change_log_with_modal(this)"
                    data-bs-toggle="modal"
                    data-bs-target="#id_kt_empty_modal_lg"
                    data-model_name="{self.model.__name__}"
                    data-object_id="{obj.pk}"
                    data-app_name="{self.request.resolver_match.app_name}"
                    name="name_change_log">
                    <span class="tooltiptext">تاریخچه تغییرات</span>
                    <i class="ki-duotone ki-book-open fs-3 text-primary">
                     <span class="path1"></span>
                     <span class="path2"></span>
                     <span class="path3"></span>
                     <span class="path4"></span>
                    </i>
                </a>
                <a href="#" target="_blank" class="me-3 delete-payment-item text-danger tooltip_" onclick="delete_with_modal(this)" data-url="{reverse('core:delete.confirm')}?model={self.model.__name__}&object_id={obj.pk}&app_label={self.request.resolver_match.app_name}" data-bs-toggle="modal" data-bs-target="#id_kt_empty_modal_sm">
                    <span class="tooltiptext">حذف</span>
                    <i class="ki-duotone ki-trash fs-3 text-danger">
                        <span class="path1"></span>
                        <span class="path2"></span>
                        <span class="path3"></span>
                        <span class="path4"></span>
                        <span class="path5"></span>
                    </i>
                </a>
            </span>
        """


def payment_item_from_load(request, vendor, *args, **kwargs):
    if is_mac_price_viewer(request.user) and not can_view_order_payments(request.user):
        raise PermissionDenied('Order payment access denied.')
    try:
        s = Supplier.objects.get(title=vendor)
        payer = s.payer_payment_item.filter(payment__isnull=True)
        l = []
        html = ''
        OrderPaymentItemFormSet = modelformset_factory(
            OrderPaymentItem,
            form=OrderPaymentItemForm,
            extra=0,  # بدون فرم خالی اضافی
            can_delete=True
        )
        l = OrderPaymentItemFormSet(queryset=payer, prefix='payment_item')
        html = render_to_string('order/payment/payment_from_load_history.html', context={'formset': l})
    except Exception as e:
        html = 'اطلاعات تامین کننده یا پرداخت یافت نشد.'

    return JsonResponse({'res': html})

class CustomerRequestOrderViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, HasShopPermission]
    queryset = Order.objects.all().order_by('-created_date')
    serializer_class = OrderSerializer
    http_method_names = ['get']

    def get_queryset(self):
        return visible_api_orders(super().get_queryset(), self.request.user)

    @action(detail=False, methods=['get'], url_path='by-request/(?P<customer_request_id>[^/.]+)')
    def list_by_request(self, request, customer_request_id=None):
        queryset = self.get_queryset().filter(customer_request_item_id=customer_request_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def list(self, request, *args, **kwargs):
        return JsonResponse({'detail': 'url with "pk" required'})


class OrderAndSepidar(View):
    valid_view = ('trade_buy_factor', 'trade_buy_factor_reconcile', 'trade_buy_factor_manual_save', 'new_bazar_buy_factor', 'bazar_buy_factor', 'payment_for_order_to_sepidar', 'wh_to_wh_preview', 'wh_to_wh_execute')
    valid_for_get = ('trade_buy_factor_preview', 'payment_for_order_to_sepidar_preview', 'wh_to_wh_preview')

    def dispatch(self, request, *args, **kwargs):
        view_name = self.request.GET.get('view_name')
        if view_name in ('payment_for_order_to_sepidar', 'payment_for_order_to_sepidar_preview'):
            if is_mac_price_viewer(request.user) and not can_view_order_payments(request.user):
                raise PermissionDenied('Order payment access denied.')
        if self.request.method != 'POST' and view_name not in self.valid_for_get:
            return HttpResponseNotAllowed(["POST"])

        if view_name and (view_name in self.valid_view or view_name in self.valid_for_get):
            return getattr(self, view_name)(request, *args, **kwargs)
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        from tools import utils
        try:
            body = self.request.body or '{}'
            data = json.loads(body)
            grouped = utils.grouped_value(data, target_suffixes=('portal_order_id', '-quantity', '-itemref'))
            res = SepidarApiCall.buy_factor_to_sepidar(obj=data, request=self.request)
            if hasattr(res, 'errors'):
                # messages.error(self.request, res.get('errors'))
                return JsonResponse({'res': 'fail'})

            elif res and res.get('valid'):
                buy_factor_number = res.get('number')
                buy_factor_id = res.get('buy_factor_id')
                lookup = {(x[1].get('itemref'), x[1].get('quantity')): x[1] for x in grouped.items() if x[0] != '0'}
                """
                lookup output like this:
                lookup = {
                    (itemref, quantity): {itemref:'x', 'portal_order_id': 'y', 'quantity': 'z'}
                }
                """
                buy_factor_items = {key: value for x in res.get('buy_factor_items') for key, value in x.items()}
                for key, value in lookup.items():
                    buy_factor_item = buy_factor_items.get(key)
                    inventory_purchase_invoice_item_id = buy_factor_item.get('inventory_purchase_invoice_item_id')
                    order_pk = value.get('portal_order_id')
                    o = Order.objects.filter(pk=order_pk).first()
                    o.buy_factors.append({str((buy_factor_id, buy_factor_number)): (inventory_purchase_invoice_item_id, key[1])})
                    o.buy_factor_quantity_in_sepidar = (o.buy_factor_quantity_in_sepidar or 0) + int(key[1])
                    o.editor_user = self.request.user
                    # Persist the acting user in the order ChangeLog for reporting.
                    o.extra_data.request = self.request
                    o.save()
                new_btn = """
                <button 
                    type="button" 
                    id="submit-buy-factor" 
                    class="btn btn-secondary mt-5 me-5"
                    onclick="window.location.href = window.location.href">
                    جدید
                </button>
                """
                return JsonResponse({'res': f'<span class="ms-3"><span class="bg-success text-white rounded p-2">فاکتور خرید به سپیدار ارسال شد، کد: {buy_factor_number}</span></span> <a href="/order/bazar/buy_factor/view/?" class="btn btn-sm btn-primary">جدید</a>'}, status=201)
            else:
                return JsonResponse({'res': res}, status=400)
        except Exception as e:
            return JsonResponse({'res': {"error": e.args[0]}}, status=400)

    def trade_buy_factor_preview(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'error': 'Authentication is required.'}, status=403)
        try:
            gio_id = int(request.GET.get('gio_id'))
        except (ValueError, TypeError):
            return JsonResponse({'error': 'Invalid GIO ID.'}, status=400)
        gio = gio_documents_for(request.user).filter(pk=gio_id).first()
        if not gio:
            return JsonResponse({'error': 'GIO not found.'}, status=404)
        try:
            groups = gio_preview_groups(gio)
        except GIOSepidarError as exc:
            return JsonResponse({'error': str(exc)}, status=400)
        html = render_to_string(
            'order/partial/sepidar/trade_buy_factor_preview.html',
            context={
                'gio': gio, 'groups': groups,
                'gio_sepidar_can_send': user_can_send_gio(request.user),
                'gio_reconcile_can_review': bool(getattr(request.user, 'is_superuser', False) and getattr(request.user, 'is_active', False)),
                'gio_can_manual_save_sepidar': bool(getattr(request.user, 'is_superuser', False) and getattr(request.user, 'is_active', False)),
            },
            request=request,
        )
        return JsonResponse({'res': html, 'groups': groups})

    def trade_buy_factor_reconcile(self, request, *args, **kwargs):
        """Superuser-only, audited approval of one uncertain GIO group."""
        user = request.user
        if not (user.is_authenticated and user.is_active and user.is_superuser):
            return JsonResponse({'error': 'فقط مدیر کل مجاز به تأیید بررسی دستی است.'}, status=403)
        try:
            payload = json.loads(request.body or b'{}')
            if not isinstance(payload, dict):
                raise ValueError('Invalid reconciliation payload.')
            gio = GIO.objects.filter(
                pk=int(payload.get('gio_id')), is_deleted=False,
            ).first()
            if gio is None:
                return JsonResponse({'error': 'GIO not found.'}, status=404)
            group = approve_unknown_gio_retry(
                gio, user,
                group_key=payload.get('group_key'),
                confirmed_group=payload.get('confirmed_group'),
                reason=payload.get('reason'),
                invoice_checked=payload.get('invoice_checked'),
                receipt_checked=payload.get('receipt_checked'),
                voucher_checked=payload.get('voucher_checked'),
            )
        except GIOSepidarError as exc:
            return JsonResponse({'error': str(exc)}, status=409)
        except (ValueError, TypeError) as exc:
            return JsonResponse({'error': str(exc)}, status=400)
        return JsonResponse({'res': 'reviewed', 'group_key': group.group_key}, status=200)

    def trade_buy_factor_manual_save(self, request, *args, **kwargs):
        """Local manual registration of confirmed Sepidar document references."""
        user = request.user
        if not (user.is_authenticated and user.is_active and user.is_superuser):
            return JsonResponse({'error': 'فقط مدیر کل مجاز به ثبت دستی اطلاعات سپیدار است.'}, status=403)
        try:
            payload = json.loads(request.body or b'{}')
            if not isinstance(payload, dict):
                raise ValueError('Invalid manual document payload.')
            gio = GIO.objects.filter(
                pk=int(payload.get('gio_id')), is_deleted=False,
            ).first()
            if gio is None:
                return JsonResponse({'error': 'GIO not found.'}, status=404)
            record = manual_save_gio_sepidar_documents(
                gio, user,
                group_key=payload.get('group_key'),
                confirmed_group=payload.get('confirmed_group'),
                reason=payload.get('reason'),
                documents=payload.get('documents'),
                verified=payload.get('verified'),
                overwrite_confirmed=payload.get('overwrite_confirmed', False),
            )
        except GIOSepidarError as exc:
            return JsonResponse({'error': str(exc)}, status=409)
        except (ValueError, TypeError) as exc:
            return JsonResponse({'error': str(exc)}, status=400)
        return JsonResponse({
            'res': 'success', 'group_key': record.group_key, 'status': record.status,
        })

    def trade_buy_factor(self, request, *args, **kwargs):
        """Send and record GIO's three Sepidar documents per vendor/currency."""
        if not user_can_send_gio(request.user):
            return JsonResponse({'error': 'GIO Sepidar access denied.'}, status=403)
        try:
            payload = json.loads(request.body or b'{}')
            if not isinstance(payload, dict):
                raise ValueError('Invalid GIO request.')
            gio_id = int(payload.get('gio_id'))
            gio = gio_documents_for(request.user).filter(pk=gio_id).first()
            if not gio:
                return JsonResponse({'error': 'GIO not found.'}, status=404)
            states = send_gio_groups(
                gio, request, group_key=payload.get('group_key'),
            )
        except (ValueError, TypeError, GIOSepidarError) as exc:
            return JsonResponse({'error': str(exc)}, status=400)
        except Exception as exc:
            # Never automatically repeat an uncertain remote operation.
            return JsonResponse({'error': str(exc)}, status=500)
        # A selected group's result must not be masked by the state of OTHER
        # supplier/currency groups (which may be pending, rejected or unknown).
        selected_key = payload.get('group_key')
        relevant = [group for group in states if group['key'] == selected_key] if selected_key else states
        if not relevant:
            return JsonResponse({
                'error': 'Selected GIO group was not found in the Sepidar result.',
                'groups': states,
            }, status=409)
        if any(group['status'] != 'success' for group in relevant):
            status = 409 if any(
                group['status'] in ('unknown', 'sending') for group in relevant
            ) else 502
            return JsonResponse({
                'error': 'This GIO group needs retry or manual reconciliation.',
                'groups': states,
                'group_key': selected_key,
            }, status=status)
        return JsonResponse({
            'res': 'success', 'group_key': selected_key, 'groups': states,
        })

    def bazar_buy_factor(self, request, *args, **kwargs):
        from tools import utils
        try:
            body = self.request.body or '{}'
            data = json.loads(body)
            grouped = utils.grouped_value(data, target_suffixes=('portal_order_id', '-quantity', '-itemref'))
            res = SepidarApiCall.buy_factor_to_sepidar(obj=data, request=self.request)
            if hasattr(res, 'errors'):
                # messages.error(self.request, res.get('errors'))
                return JsonResponse({'res': 'fail'})

            elif res and res.get('valid'):
                buy_factor_number = res.get('number')
                buy_factor_id = res.get('buy_factor_id')
                lookup = {(x[1].get('itemref'), x[1].get('quantity')): x[1] for x in grouped.items() if x[0] != '0'}
                """
                lookup output like this:
                lookup = {
                    (itemref, quantity): {itemref:'x', 'portal_order_id': 'y', 'quantity': 'z'}
                }
                """
                buy_factor_items = {key: value for x in res.get('buy_factor_items') for key, value in x.items()}
                for key, value in lookup.items():
                    buy_factor_item = buy_factor_items.get(key)
                    inventory_purchase_invoice_item_id = buy_factor_item.get('inventory_purchase_invoice_item_id')
                    order_pk = value.get('portal_order_id')
                    o = OrderBazar.objects.filter(pk=order_pk).first()
                    o.buy_factors.append(
                        {str((buy_factor_id, buy_factor_number)): (inventory_purchase_invoice_item_id, key[1])})
                    o.buy_factor_quantity_in_sepidar = (o.buy_factor_quantity_in_sepidar or 0) + int(key[1])
                    o.editor_user = self.request.user
                    # Persist the acting user in the order ChangeLog for reporting.
                    o.extra_data.request = self.request
                    o.save()

                return JsonResponse({
                                        'res': f'<span class="ms-3"><span class="bg-success text-white rounded p-2">فاکتور خرید به سپیدار ارسال شد، کد: {buy_factor_number}</span></span> <a href="/order/bazar/buy_factor/view/?" class="btn btn-sm">جدید</a>'},
                                    status=201)
            else:
                return JsonResponse({'res': res}, status=400)
        except Exception as e:
            return JsonResponse({'res': {"error": e.args[0]}}, status=400)

    def new_bazar_buy_factor(self, request, *args, **kwargs):
        from tools import utils
        try:
            body = self.request.body or '{}'
            data = json.loads(body)
            grouped = utils.grouped_value(data, target_suffixes=('portal_order_id', '-quantity', '-itemref'))
            res = SepidarApiCall.buy_factor_to_sepidar(obj=data, request=self.request)
            if hasattr(res, 'errors'):
                # messages.error(self.request, res.get('errors'))
                return JsonResponse({'res': 'fail'})

            elif res and res.get('valid'):
                buy_factor_number = res.get('number')
                buy_factor_id = res.get('buy_factor_id')
                lookup = {(x[1].get('itemref'), x[1].get('quantity')): x[1] for x in grouped.items() if x[0] != '0'}
                """
                lookup output like this:
                lookup = {
                    (itemref, quantity): {itemref:'x', 'portal_order_id': 'y', 'quantity': 'z'}
                }
                """
                buy_factor_items = {key: value for x in res.get('buy_factor_items') for key, value in x.items()}
                for key, value in lookup.items():
                    buy_factor_item = buy_factor_items.get(key)
                    inventory_purchase_invoice_item_id = buy_factor_item.get('inventory_purchase_invoice_item_id')
                    order_pk = value.get('portal_order_id')
                    o = OrderBazar.objects.filter(pk=order_pk).first()
                    o.buy_factors.append(
                        {str((buy_factor_id, buy_factor_number)): (inventory_purchase_invoice_item_id, key[1])})
                    o.buy_factor_quantity_in_sepidar = (o.buy_factor_quantity_in_sepidar or 0) + int(key[1])
                    o.editor_user = self.request.user
                    # Persist the acting user in the order ChangeLog for reporting.
                    o.extra_data.request = self.request
                    o.save()

                return JsonResponse({
                                        'res': f'<span class="ms-3"><span class="bg-success text-white rounded p-2">فاکتور خرید به سپیدار ارسال شد، کد: {buy_factor_number}</span></span> <a href="/order/bazar/buy_factor/view/?" class="btn btn-sm btn-primary">جدید</a>'},
                                    status=201)
            else:
                return JsonResponse({'res': res}, status=400)
        except Exception as e:
            return JsonResponse({'res': {"error": e.args[0]}}, status=400)

    def payment_for_order_to_sepidar_preview(self, request, *args, **kwargs):
        context = dict()

        payment_id = self.request.GET.get('payment_id')
        payment = OrderPayment.objects.get(pk=payment_id)
        currency_for_orders = [x.order.currency for x in payment.payment_item.all()]

        groups = OrderedDict()
        for item in payment.payment_item.all():
            item.rate = Dl.account_currency_rate(item.order.final_supplier.dlref,
                                                 settings.SEPIDAR_CONST_DATA.get('fiscalyearref'),
                                                 settings.SEPIDAR_CONST_DATA.get('hesab_pardakhtani'),
                                                 payment.currency.sepidar_id
                                                 )
            groups.setdefault(item.order.currency, []).append(item)

        context['groups'] = list()
        if len(groups.values()) != 1:
            return JsonResponse({'res': 'نوع ارز انتخابی در سفارش ها متفاوت است'})

        for g in groups.values():
            print(g)
            context['groups'].append(g)

        context['payment'] = payment

        html = render_to_string('order/partial/sepidar/payment_for_order_to_sepidar_preview.html', context=context)

        return JsonResponse({'res': html})

    def payment_for_order_to_sepidar(self, request, *args, **kwargs):
        from tools import utils
        payment_id = self.request.GET.get('payment_id')
        payment = OrderPayment.objects.get(pk=payment_id)
        context = dict()

        groups = OrderedDict()
        for item in payment.payment_item.all():
            groups.setdefault(item.order.currency, []).append(item)

        context['groups'] = list()
        for g in groups.values():
            print(g)
            context['groups'].append(g)
            res = SepidarApiCall.payment_to_sepidar(g, self.request)
            if res[0]:
                payment.sepidar_response = res[1]
                payment.save()
            else:
                context['payment'] = payment
                context['errors'] = res[1]

                html = render_to_string('order/partial/sepidar/payment_for_order_to_sepidar_response.html',
                                        context=context)

                return JsonResponse({'res': html})


        context['payment'] = payment

        html = render_to_string('order/partial/sepidar/payment_for_order_to_sepidar_response.html', context=context)

        return JsonResponse({'res': html})

    def wh_to_wh_preview(self, request, *args, **kwargs):
        context = dict()

        packing_id = self.request.GET.get('packing_id')
        context['packing'] = Packing.objects.get(pk=packing_id)
        context['packing_items'] = PackingItem.objects.filter(packing_id=packing_id)
        html = render_to_string('order/partial/sepidar/wh_to_wh_preview.html', context=context)

        return JsonResponse({'res': html})

    def wh_to_wh_execute(self, request, *args, **kwargs):
        # The old endpoint assumed one central-warehouse document and could
        # create duplicates. Only the new Quick Packing POST endpoint may send.
        return JsonResponse({
            'res': 'Warehouse transfers must be sent from Quick Packing.'
        }, status=409)


class OrderOfFactor(BaseView):
    template = 'order/order_of_factors.html'
    model = Order

    def setup(self, request, *args, **kwargs):
        """Initialize attributes shared by all view methods."""
        if hasattr(self, "get") and not hasattr(self, "head"):
            self.head = self.get
        self.request = request
        self.args = args
        self.kwargs = kwargs
        self.flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'OrderView')
        if self.request.method == 'POST':
            try:
                self.object = Order.objects.get(pk=kwargs.get('pk'))
                self.state_index = self.get_flow_index(self.object)
            except Exception as e:
                print(e, e.__traceback__.tb_lineno)

    def dispatch(self, request, *args, **kwargs):
        if kwargs.get('pk') == '0':
            return self.list(request, *args, **kwargs)
        return super().dispatch(request, *args, **kwargs)
    
    def list(self, request, *args, **kwargs):
        orders = self.model.objects.filter(pk__gt=100)
        forms = []
        for order in orders:
            form = dict()
            self.flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'OrderView')
            self.state_index = self.get_flow_index(order)
            if order.cancel:
                form[order] = []
                m2m = order.order_m2m.distinct()
                for x in m2m:
                    oo = OrderOrder.objects.filter(order_base=order, order_rel=x,
                                                   is_deleted=False).first()
                    if not oo:
                        continue
                    x.oo = oo
                    x.flow_config = self.flow_config
                    x.state_pair = x.state(self.flow_config, self.get_flow_index(x), self.request, x)
                    form[order].append((OrderForm(instance=x), oo))
            else:
                order.state_pair = order.state(self.flow_config,
                                               self.get_flow_index(order),
                                               self.request, order)
                form = OrderForm(instance=order)

            forms.append(form)

        context = dict()
        context['factor_items'] = orders
        context['forms'] = forms
        context['access'] = True

        # if self.request.user == factor_items.first().creator_user or factor_items.first().creator_user in self.request.user.team.all():
        #     context['access'] = True

        return render(request, self.template, context)

        factor_items = (
            FactorItem.objects
            .select_related('supply_locations')
        )

        forms = []
        for fi in factor_items:
            form = dict()
            oo_list = list()
            if fi.supply_locations.cancel:
                form[fi.supply_locations] = []
                m2m = fi.supply_locations.order_m2m.distinct()
                for x in m2m:
                    oo = OrderOrder.objects.filter(order_base=fi.supply_locations, order_rel=x,
                                                   is_deleted=False).first()
                    if not oo:
                        continue
                    x.oo = oo
                    x.flow_config = self.flow_config
                    x.state_pair = x.state(self.flow_config, self.get_flow_index(x), self.request, x)
                    form[fi.supply_locations].append((OrderForm(instance=x), oo))
            else:
                fi.supply_locations.state_pair = fi.supply_locations.state(self.flow_config,
                                                                           self.get_flow_index(fi.supply_locations),
                                                                           self.request, fi.supply_locations)
                form = OrderForm(instance=fi.supply_locations)
            forms.append(form)

        context = dict()
        context['factor_items'] = factor_items
        context['forms'] = forms

        if self.request.user == factor_items.first().creator_user or factor_items.first().creator_user in self.request.user.team.all():
            context['access'] = True


        return render(request, self.template, context)

    def get(self, request, pk, *args, **kwargs):
        self.flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'OrderView')
        if '__' in pk:
            pk = pk.split('__')[1]
        else:
            pk = int(pk)
        factor_items = (
            FactorItem.objects
            .select_related('supply_locations')  # join با جدول Order
            .filter(factor_id=pk)
        )

        forms = []
        for fi in factor_items:
            form = dict()
            oo_list = list()
            if fi.supply_locations.cancel:
                form[fi.supply_locations] = []
                m2m = fi.supply_locations.order_m2m.distinct()
                for x in m2m:
                    oo = OrderOrder.objects.filter(order_base=fi.supply_locations, order_rel=x, is_deleted=False).first()
                    if not oo:
                        continue
                    x.oo = oo
                    x.flow_config = self.flow_config
                    x.state_pair = x.state(self.flow_config, self.get_flow_index(x), self.request, x)
                    form[fi.supply_locations].append((OrderForm(instance=x), oo))
            else:
                fi.supply_locations.state_pair = fi.supply_locations.state(self.flow_config, self.get_flow_index(fi.supply_locations), self.request, fi.supply_locations)
                form = OrderForm(instance=fi.supply_locations)
            forms.append(form)

        context = dict()
        context['factor_items'] = factor_items
        context['forms'] = forms

        if self.request.user == factor_items.first().creator_user or factor_items.first().creator_user in self.request.user.team.all():
            context['access'] = True

        return render(request, self.template, context)

    def delete_order_order(self):
        pair_quantity = int(float((self.data.get('pair_quantity', 0))))
        main_order_pk = int(float((self.data.get('main_order_pk', 0))))
        main_order = Order.objects.filter(pk=main_order_pk).first()
        order = Order.objects.filter(pk=self.pk).first()

        if order.is_wh and main_order.order_m2m.exists():

            oo = OrderOrder.objects.filter(order_base_id=main_order_pk, order_rel_id=self.pk).first()
            oo.is_deleted = True
            oo.extra_data.request = self.request
            oo.save()
            order.is_deleted = True
            order.extra_data.request = self.request
            order.save()
        else:
            oo = OrderOrder.objects.filter(order_base_id=main_order_pk, order_rel_id=self.pk).first()
            oo.is_deleted = True
            oo.extra_data.request = self.request
            oo.save()

        # form = OrderForm(instance=order_rel)
        # html = render_to_string('order/partial/order_of_factors_row.html', context={})

        return JsonResponse({'res': ""})

    def _go_next(self, obj):
        self.state_index = self.get_flow_index(obj)
        group_name = self.flow_config.get('flow_users_groups')[self.state_index]
        next_group_name = self.flow_config.get('flow_users_groups')[self.state_index + 1]
        flow_data = {
            "wf_status": 3,  # next
            "action": 'ایجاد',
            "flow_name": 'سفارش',
            "state": self.flow_config.get('flow_state_list')[self.state_index],
            "wf_description": 'ارسال به مرحله بعد از لیست محل تامین های فاکتور',
            "belong_to_group": group_name,
            "object_id": obj.pk,
            "content_type": ContentType.objects.get_for_model(obj),
            "creator_user": self.request.user,
            "editor_user": self.request.user,
            "from_user": obj.last_work_flow.to_user,
            "to_user": self.get_flow_user(next_group_name),
            "current_state_name": obj.current_state_name(self.flow_config, self.state_index + 1),
            "deadline": timezone.now() + timedelta(days=1)
        }
        wf = WorkFlow.objects.create(**flow_data)
        obj.last_work_flow = wf
        obj.save()
        pass

    def _go_back(self, obj):
        self.state_index = self.get_flow_index(obj)
        group_name = self.flow_config.get('flow_users_groups')[self.state_index]
        back_group_name = self.flow_config.get('flow_users_groups')[self.state_index - 1]
        flow_data = {
            "wf_status": 2,  # back
            "action": 'ایجاد',
            "flow_name": 'سفارش',
            "state": self.flow_config.get('flow_state_list')[self.state_index],
            "wf_description": 'عودت از لیست محل تامین های فاکتور',
            "belong_to_group": group_name,
            "object_id": obj.pk,
            "content_type": ContentType.objects.get_for_model(obj),
            "creator_user": self.request.user,
            "editor_user": self.request.user,
            "from_user": obj.last_work_flow.to_user,
            "to_user": self.get_flow_user(back_group_name),
            "current_state_name": obj.current_state_name(self.flow_config, self.state_index - 1),
            "deadline": timezone.now() + timedelta(days=1)
        }
        wf = WorkFlow.objects.create(**flow_data)
        obj.last_work_flow = wf
        obj.save()
        pass

    def wf_action(self, obj):
        if self.submit_action == 'next':
            return self._go_next(obj)
        elif self.submit_action == 'back':
            return self._go_back(obj)

    def post(self, request, pk, *args, **kwargs):
        self.flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'OrderView')
        self.state_index = self.get_flow_index(self.object)
        self.wh_code = None
        data = json.loads(self.request.body or {})
        self.data = data
        self.submit_action = self.data.get('submit_action')

        if '__' in pk:
            self.wh_code = int(pk.split('__')[1])
        else:
            self.pk = int(pk)

        if self.wh_code:
            """process wh oo"""
            pair_quantity = int(float((self.data.get('pair_quantity', 0))))
            main_order_pk = int(float((self.data.get('main_order_pk', 0))))
            main_order_obj = Order.objects.get(pk=main_order_pk)
            Order.objects.create({
                'item': main_order_obj.item
            })
            self.save_order_order()
        else:
            pair_quantity = int(float((self.data.get('pair_quantity', 0))))
            main_order_pk = int(float((self.data.get('main_order_pk', 0))))

            if self.data.get('submit_action', '') == 'delete':
                res = self.delete_order_order()
                return res

            if 'order_order' in self.data:
                res = self.save_order_order()
                main_order = res.get('main_order')
                oo = res.get('oo')
                order_rel = res.get('order_rel')
                self.wf_action(order_rel)
                order_rel.state_pair = order_rel.state(self.flow_config, self.get_flow_index(order_rel), self.request, order_rel)

                form = OrderForm(instance=order_rel)
                html = render_to_string('order/partial/order_of_factors_row.html',
                                        {'order_form': form, 'order_pair': oo, 'main_order': main_order}
                                        )

                return JsonResponse(
                    {'res': html, 'need_supply': main_order.needed_qty, 'supplied': main_order.total_supply_qty})

            if (pair_quantity or pair_quantity == 0) and main_order_pk:
                """update pair order"""
                data.pop('quantity')
                main_order = Order.objects.filter(pk=main_order_pk).first()
                order = Order.objects.filter(pk=pk).first()
                main_order_qty = main_order.quantity if main_order else 0
                total_supply_qty = main_order.total_supply_qty
                needed_qty = main_order_qty - total_supply_qty

                oo = OrderOrder.objects.filter(order_base_id=main_order_pk, order_rel_id=pk).first()
                if oo:
                    max_needed_qty = oo.quantity + needed_qty

                    order.oo = oo
                    if oo.sepidar_wh_code:
                        real_sepidar_wh_quantity = order.sepidar_wh_item_pair_quantity  # if order.is_wh else order.quantity
                        free_sepidar_wh_quantity = real_sepidar_wh_quantity - order.item.reserved_count_in_portal(wh_code=oo.sepidar_wh_code) + oo.quantity

                        oo.quantity = min(pair_quantity, free_sepidar_wh_quantity, max_needed_qty)
                        order.quantity = min(pair_quantity, max_needed_qty, free_sepidar_wh_quantity)
                    else:
                        related_order_remaining_quantity = order.remaining_quantity  # if order.is_wh else order.quantity
                        free_related_order_quantity = related_order_remaining_quantity + oo.quantity

                        oo.quantity = min(pair_quantity, free_related_order_quantity, max_needed_qty)
                        # order.quantity = min(pair_quantity, max_needed_qty, free_related_order_quantity)

                    oo.extra_data.request = self.request
                    order.extra_data.request = self.request
                    order.save()
                    oo.save()

                    form = OrderForm(data=data, instance=order)
                    form_fields = set(form.fields.keys())
                    provided_fields = set(data.keys())
                    missing_fields = form_fields - provided_fields

                    # مقدار None برای فیلدهای غایب نمی‌ذاریم (برخلاف رفتار پیش‌فرض فرم)
                    for field in missing_fields:
                        form.fields.pop(field)

                    if form.is_valid():
                        form.instance.extra_data.request = self.request
                        obj = form.save()
                        self.wf_action(obj)
                        form.instance.state_pair = form.instance.state(self.flow_config, self.get_flow_index(form.instance), self.request, form.instance)
                        form = OrderForm(instance=obj)

                    html = render_to_string('order/partial/order_of_factors_row.html', {'order_form': form, 'order_pair': oo, 'main_order': main_order})
                    return JsonResponse({'res': html, 'need_supply': main_order.needed_qty, 'supplied': main_order.total_supply_qty})
            else:
                """update independent order"""
                order = Order.objects.get(pk=pk)
                form = OrderForm(data=data, instance=order)
                form_fields = set(form.fields.keys())
                provided_fields = set(data.keys())
                missing_fields = form_fields - provided_fields

                # مقدار None برای فیلدهای غایب نمی‌ذاریم (برخلاف رفتار پیش‌فرض فرم)
                for field in missing_fields:
                    form.fields.pop(field)

                if form.is_valid():
                    form.instance.extra_data.request = self.request
                    obj = form.save()
                    self.wf_action(obj)
                    obj.state_pair = obj.state(self.flow_config, self.get_flow_index(obj), self.request, obj)
                    form = OrderForm(instance=obj)
                html = render_to_string('order/partial/order_of_factors_row.html', {'order_form': form})
                return JsonResponse({'res': html})

    def save_order_order(self):
        main_order_pk = self.data.get('main_order_pk')
        order_rel_pk = self.data.get('order_rel_pk')
        main_order = Order.objects.filter(pk=main_order_pk).first()
        order_rel = Order.objects.filter(pk=order_rel_pk).first()
        pair_quantity = float(self.data.get('pair_quantity'))

        total_supply_qty = main_order.total_supply_qty
        main_order_qty = main_order.quantity if main_order else 0
        needed_qty = main_order_qty - total_supply_qty
        from django.db.models import Sum

        order_rel_used_quantity = order_rel.order_rel_items.aggregate(total=Sum('quantity'))['total'] or 0

        order_rel_max_available_qty = order_rel.quantity - order_rel_used_quantity

        oo = OrderOrder.objects.filter(order_base=main_order, order_rel=order_rel)
        oo_quantity = 0
        if oo:
            oo_quantity = oo.first().quantity

        order_order_data = {
            'order_base': main_order,
            'order_rel': order_rel,
            'creator_user': self.request.user,
            'editor_user': self.request.user,
            'quantity': min((pair_quantity + oo_quantity), order_rel_max_available_qty, needed_qty),
            'fi': main_order.factor_items.first()
        }


        if oo:
            oo = oo.update(**order_order_data)
        else:
            oo = OrderOrder.objects.create(**order_order_data)
        return {'oo': oo, 'main_order': main_order, 'order_rel': order_rel}

    def save_order_as_wh(self):
        pair_quantity = self.data.get('pair_quantity')
        Order.objects.create()


def other_available_orders(request, main_order_pk, *args, **kwargs):
    main_order = Order.objects.get(pk=main_order_pk)
    item = main_order.item
    illegal_order_ids = [x.order_rel.pk for x in main_order.order_base_items.all()] if main_order.pk else []
    illegal_order_ids.append(main_order.pk)
    other_orders = main_order.__class__.objects.filter(item=item).exclude(pk__in=illegal_order_ids)
    stock_qty_api = SepidarApiCall.get_stock_quantity([item.sepidar_id_0]) if item else {}
    api_res = stock_qty_api.get('res')
    res = []
    if api_res:
        for name_code, stock_qty in api_res.items():
            if stock_qty:
                sepidar_wh_name = name_code[0]
                sepidar_wh_code = name_code[1]
                quantity_sum = item.reserved_count_in_portal(sepidar_wh_code)
                if stock_qty.is_integer():
                    qty = int(stock_qty)
                    if qty - quantity_sum < 0:
                        res.append(
                            {sepidar_wh_code: f'☑️ {sepidar_wh_name} (کل:{qty:,}) - (آزاد: منفی{int(abs(qty - quantity_sum)):,})'})
                    else:
                        res.append({sepidar_wh_code: f'☑️ {sepidar_wh_name} (کل:{qty:,}) - (آزاد:{int(qty - quantity_sum):,})'})
                else:
                    res.append({sepidar_wh_code: (f'wh__{sepidar_wh_code}', f'☑️ {sepidar_wh_name} {stock_qty}')})


    context = dict({'other_wh': res})
    context['other_orders'] = other_orders

    html = render_to_string('order/partial/other_available_orders.html', context)
    return JsonResponse({'res': html})


def get_order_order(request, order_pk, *args, **kwargs):
    from types import SimpleNamespace
    wh_code = None
    main_order_pk = int(request.GET.get('main_order', 0))
    main_order_obj = Order.objects.get(pk=main_order_pk)
    context = dict()

    if "__" in order_pk:
        wh_code = int(order_pk.split('__')[1])
        # res = SepidarApiCall.get_stock_item_pair_quantity([main_order_obj.item.sepidar_id_0], wh_code)
        # if res:
        #     res = res.get('results')[0].get('quantity')

    if wh_code:
        """process wh reservation"""
        initial_data = {
            "item": main_order_obj.item,
            "quantity": 5,
            "transportation_method": None,
            "order_type": None
        }
        x = OrderForm(initial=initial_data, data=initial_data)
        x = OrderForm(data=initial_data)


        x = SimpleNamespace()
        x.instance = SimpleNamespace()
        x.instance.final_item = main_order_obj.final_item
        x.instance.item = main_order_obj.item
        x.instance.sepidar_wh_quantity = '-'
        x.instance.final_item.part_number = main_order_obj.item.part_number
        x.instance.quantity = 10

        context['order_form'] = x

        html = render_to_string('order/partial/selected_other_order.html', context)
        return JsonResponse({'res': html})
    else:
        """process order reservation"""
        order = Order.objects.get(pk=order_pk)
        item = order.item

        form = OrderForm(instance=order)
        context['order_form'] = form

        html = render_to_string('order/partial/selected_other_order.html', context)
        return JsonResponse({'res': html})


class ACNTView(LoginRequiredMixin, BaseView):
    template_name = 'order/acnt_list.html'
    form_class = ACNTForm
    model = ACNT
    form_struct = {
        'form': ACNTForm,
        'childes': [
            {},
        ]
    }

    def get_success_url(self):
        return reverse_lazy('order:acnt.update', kwargs={'pk': self.object.pk})

    def post(self, request, *args, **kwargs):
        x = super().post(request, *args, **kwargs)
        if is_ajax(request):
            return JsonResponse({'res': 'success'})
        else:
            return x

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs)


class ACNTListView(LoginRequiredMixin, View):
    """
    sku list view
    """
    model = ACNT
    template_name = 'order/acnt_list.html'
    context_object_name = 'items'

    def get(self, request, *args, **kwargs):
        context = {}
        return render(request, self.template_name, context)


class ACNTDataTableListView(AjaxDatatableView):
    model = ACNT
    title = 'ACNT'
    initial_order = [["created_date", "des"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'

    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'visible': False, 'title': _('id'), 'className': 'py-1',},
        {'name': 'pk', 'visible': True, 'title': _('id'), 'className': 'py-1',},
        {'name': 'info_bank', 'visible': True, 'title': _('info_bank'), 'className': 'py-1',},
        {'name': 'currency', 'visible': True, 'title': _('currency'), 'className': 'py-1', },
        {'name': 'first_amount', 'title': _('first_amount'), 'className': 'py-1', },
        {'name': 'is_blocked', 'orderable': True, 'visible': True, },
        {'name': 'description', 'orderable': True, 'visible': True, },
        {'name': 'creator_user', 'orderable': True, 'visible': True, 'title': _('creator_user')},
        {'name': 'editor_user', 'orderable': True, 'visible': True, 'title': _('editor_user')},
        {'name': 'created_date', 'orderable': True, 'visible': True, },
    ]

    def customize_row(self, row, obj):
        row['pk'] = '<a class="fw-bold" target=_blank href="%s">%s</a>' % (
            reverse('order:acnt.update', args=(obj.id,)),
            obj.id if obj.id else 'بدون عنوان'
        )


def get_wh_reserve_order(request, *args, **kwargs):
    wh_code = request.GET.get('wh_code')
    sku = request.GET.get('sku')
    res = dict()
    order_state_name = ['پیش نویس', 'تایید مدیر فروش']
    if wh_code:
        oo = OrderOrder.objects.filter(sepidar_wh_code=wh_code, order_base__item__sku=sku, order_base__last_work_flow__current_state_name__in=order_state_name)
        for item in oo:
            if item.quantity:
                res[item.pk] = f'{item.order_base.pk}: {item.quantity} -- {item.order_base.creator_user}'

        return JsonResponse(res)


def find_by_first_component(x: int):
    # الگو: کلیدهایی که با "(x, " شروع می‌شوند
    pattern = r'"\(' + re.escape(str(x)) + r',\s*[0-9]+\)"'

    return Order.objects.annotate(
        json_text=Cast('buy_factors', output_field=TextField())
    ).filter(json_text__regex=pattern)

def wh_packing_view(request, sepidar_buy_factor_id=-1, *args, **kwargs):
    template_name = 'order/wh_packing_list.html'

    if request.method == 'POST':
        try:
            order_ids = request.GET.get('order_ids', '').split(',')
            receipt_quantity = json.loads(request.body)
            obj = {'receipt_quantity': receipt_quantity, "sepidar_buy_factor_id": sepidar_buy_factor_id, 'user': request.user.sepidar_code}
            res = SepidarApiCall.wh_receipt_from_bazar(obj, request)
            if "errors" in res:
                return JsonResponse({'res': res['errors']}, status=500)
            else:
                for order_id in order_ids:
                    Order.objects.filter(pk=order_id).update(is_wh=True, receipt_in_wh=True,
                                                             sepidar_wh_code=settings.SEPIDAR_CONST_DATA.get(
                                                                 'central_wh_id'))
                    if SepidarOrderDocument.objects.filter(order_id=order_id).exists():
                        order_document_obj = SepidarOrderDocument.objects.get(order=order_id)
                        data = order_document_obj.data
                        if data.get('bazar'):
                            data['bazar']['sepidar'].append(res['bazar']['sepidar'])
                        else:
                            data['bazar'] = {'sepidar': [res['bazar']['sepidar']]}
                        order_document_obj.data = data
                        order_document_obj.save()
                    else:
                        SepidarOrderDocument.objects.create(order_id=order_id, data=res)

                # تبدیل محل تامین به رسید شده در انبار

                # service = SupplyLocationService()
                # wh_code = settings.SEPIDAR_CONST_DATA.get('central_wh_id')
                #
                # with transaction.atomic():
                #     for order_id in order_ids:
                #         # Order.objects.filter(pk=order_id).update(is_wh=True, receipt_in_wh=True, sepidar_wh_code=settings.SEPIDAR_CONST_DATA.get('central_wh_id'))
                #         if not order_id:
                #             continue
                #         order = (
                #             OrderBazar.objects
                #             .select_for_update()
                #             .get(pk=order_id)
                #         )
                #         order.receipt_in_wh = True
                #         order.sepidar_wh_code = wh_code
                #         order.save(update_fields=['receipt_in_wh', 'sepidar_wh_code'])
                #
                #         # تعداد رسیده‌ی این سفارش از همان payload
                #         qty = float(receipt_quantity.get(str(order_id), 0) or 0)
                #
                #         service.migrate_bazar_order_to_warehouse(
                #             order, wh_code, received_qty=order.quantity
                #         )

                # if SepidarOrderDocument.objects.filter(order_id=order_id).exists():
                #     order_document_obj = SepidarOrderDocument.objects.get(order=order_id)
                #     data = order_document_obj.data
                #     if data.get('bazar'):
                #         data['bazar']['sepidar'].append(res['bazar']['sepidar'])
                #     else:
                #         data['bazar'] = {'sepidar': [res['bazar']['sepidar']]}
                #     order_document_obj.data = data
                #     order_document_obj.save()
                # else:
                #     SepidarOrderDocument.objects.create(order_id=order_id, data=res)

                return JsonResponse({'res': f'{res}'})
        except Exception as e:
            return JsonResponse({'res': str(e)}, status=500)
    else:
        if sepidar_buy_factor_id < 0:
            import ast
            orders = Order.objects.filter(buy_factors__isnull=False, is_deleted=False, is_bazar=True, receipt_in_wh=False).exclude(buy_factors=[])
            bazar_orders = OrderBazar.objects.filter(buy_factors__isnull=False, is_deleted=False, receipt_in_wh=False).exclude(buy_factors=[])
            trade_orders = PackingItem.objects.filter(packing__last_work_flow__current_state_name='انبار').select_related('order', 'packing__last_work_flow').distinct()
            for item in trade_orders:
                print(item.order)

            buy_factor_id_dict = dict()
            for order in bazar_orders:
                for buy_factor in order.buy_factors:
                    for key, value in buy_factor.items():
                        key_tuple = ast.literal_eval(key)
                        # key_tuple = key_tuple[0]
                        if key_tuple in buy_factor_id_dict:
                            buy_factor_id_dict[key_tuple].append(order.pk)
                        else:
                            buy_factor_id_dict[key_tuple] = [order.pk]

                        if 1 in buy_factor_id_dict[key_tuple]:
                            buy_factor_id_dict[key_tuple].remove(1)
                            buy_factor_id_dict[key_tuple].append(1)
                        else:
                            buy_factor_id_dict[key_tuple].append(1)

            for order in orders:
                for buy_factor in order.buy_factors:
                    for key, value in buy_factor.items():
                        key_tuple = ast.literal_eval(key)
                        # key_tuple = key_tuple[0]
                        if key_tuple in buy_factor_id_dict:
                            buy_factor_id_dict[key_tuple].append(order.pk)
                        else:
                            buy_factor_id_dict[key_tuple] = [order.pk]

                        if 0 in buy_factor_id_dict[key_tuple]:
                            buy_factor_id_dict[key_tuple].remove(0)
                            buy_factor_id_dict[key_tuple].append(0)
                        else:
                            buy_factor_id_dict[key_tuple].append(0)

            context = {"buy_factor_id_dict": buy_factor_id_dict}
            return render(request, template_name, context=context)

        res = SepidarApiCall.get(
            'inventorypurchaseinvoice',
            sepidar_buy_factor_id
        )

        if res.ok:
            import ast
            from collections import defaultdict

            data = res.json()

            # Sepidar item ID -> (order type, order ID)
            item_orders = defaultdict(set)

            orders = Order.objects.filter(
                buy_factors__isnull=False,
                is_deleted=False,
                is_bazar=True,
                receipt_in_wh=False
            ).exclude(
                buy_factors=[]
            ).values_list('pk', 'buy_factors')

            bazar_orders = OrderBazar.objects.filter(
                buy_factors__isnull=False,
                is_deleted=False,
                receipt_in_wh=False
            ).exclude(
                buy_factors=[]
            ).values_list('pk', 'buy_factors')

            # Find orders related to the current purchase invoice
            for order_type, queryset in (
                    ('order', orders),
                    ('bazar', bazar_orders)
            ):
                for order_id, buy_factors in queryset:
                    for buy_factor in buy_factors or []:
                        if not isinstance(buy_factor, dict):
                            continue

                        for key, value in buy_factor.items():
                            try:
                                factor_id, _ = ast.literal_eval(key)

                                if int(factor_id) != int(sepidar_buy_factor_id):
                                    continue

                                item_id = int(value[0])

                            except (
                                    ValueError, SyntaxError,
                                    TypeError, IndexError, KeyError
                            ):
                                continue

                            item_orders[item_id].add(
                                (order_type, order_id)
                            )

            # Separate legacy Order and new OrderBazar IDs
            matched_order_ids = set()
            matched_bazar_ids = set()

            for order_refs in item_orders.values():
                for order_type, order_id in order_refs:
                    if order_type == 'order':
                        matched_order_ids.add(order_id)
                    elif order_type == 'bazar':
                        matched_bazar_ids.add(order_id)

            order_factors = defaultdict(set)
            order_customers = defaultdict(set)
            factor_versions = {}

            # ==========================================
            # Legacy Order relations
            # ==========================================

            order_relations = defaultdict(set)

            for order_id in matched_order_ids:
                order_relations[order_id].add(order_id)

            related_orders = OrderOrder.objects.filter(
                order_rel_id__in=matched_order_ids,
                order_base__is_deleted=False,
                is_deleted=False,
                quantity__gt=0
            ).values_list(
                'order_rel_id',
                'order_base_id'
            )

            for source_id, base_id in related_orders:
                order_relations[base_id].add(source_id)

            legacy_factor_items = FactorItem.objects.filter(
                supply_locations_id__in=list(order_relations),
                is_deleted=False,
                factor__is_deleted=False,
                factor__cancel=False
            ).values_list(
                'supply_locations_id',
                'factor_id',
                'factor__customer_party_id__title',
                'factor__is_safe'
            )

            for order_id, factor_id, customer_title, is_safe in legacy_factor_items:
                factor_versions[factor_id] = bool(is_safe)

                for source_id in order_relations[order_id]:
                    order_key = ('order', source_id)

                    order_factors[order_key].add(factor_id)

                    if customer_title:
                        order_customers[order_key].add(customer_title)

            # ==========================================
            # New OrderBazar relations
            # ==========================================

            bazar_factor_items = FactorItemSupplyLocation.objects.filter(
                order_bazar_id__in=matched_bazar_ids,
                is_deleted=False,
                quantity__gt=0,
                fi__is_deleted=False,
                fi__factor__is_deleted=False,
                fi__factor__cancel=False
            ).values_list(
                'order_bazar_id',
                'fi__factor_id',
                'fi__factor__customer_party_id__title',
                'fi__factor__is_safe'
            )

            for order_id, factor_id, customer_title, is_safe in bazar_factor_items:
                order_key = ('bazar', order_id)

                factor_versions[factor_id] = bool(is_safe)

                order_factors[order_key].add(factor_id)

                if customer_title:
                    order_customers[order_key].add(customer_title)

            # ==========================================
            # Build response for both order types
            # ==========================================

            items = []

            for row in data['inventorypurchaseinvoice_item']:
                item_id = row['inventorypurchaseinvoiceitemid']

                factors = set()
                customers = set()

                for order_key in item_orders.get(int(item_id), []):
                    factors.update(order_factors[order_key])
                    customers.update(order_customers[order_key])

                items.append({
                    'sku': row['sku'],
                    'partnumber': row['fk_strs']['itemref'],
                    'quantity': row['quantity'],
                    'remaining_quantity': row['remainingquantity'],
                    'id': item_id,
                    'factors': sorted(factors),
                    'customers': sorted(customers),
                    'factor_links': [
                        {
                            'id': factor_id,
                            'is_safe': factor_versions[factor_id],
                            'url': reverse(
                                'factor:safe.factor.view'
                                if factor_versions[factor_id]
                                else 'factor:factor.view',
                                args=(factor_id,)
                            )
                        }
                        for factor_id in sorted(factors)
                    ]
                })

            data_ = {
                'vendor': data['fk_strs']['vendordlref'],
                'items': items
            }

            return JsonResponse({'res': data_})
        else:
            return JsonResponse({'res': res.json()})

def wh_packing_view2(request, sepidar_buy_factor_id=-1, *args, **kwargs):
# این نسخه ای هست که با سفارش های جدید کار میکنه
    template_name = 'order/wh_packing_list.html'

    if request.method == 'POST':
        try:
            order_ids = request.GET.get('order_ids', '').split(',')
            receipt_quantity = json.loads(request.body)
            obj = {'receipt_quantity': receipt_quantity, "sepidar_buy_factor_id": sepidar_buy_factor_id, 'user': request.user.sepidar_code}
            res = SepidarApiCall.wh_receipt_from_bazar(obj, request)
            if "errors" in res:
                return JsonResponse({'res': res['errors']}, status=500)
            else:
                # تبدیل محل تامین به رسید شده در انبار

                service = SupplyLocationService()
                wh_code = settings.SEPIDAR_CONST_DATA.get('central_wh_id')

                with transaction.atomic():
                    for order_id in order_ids:
                        # Order.objects.filter(pk=order_id).update(is_wh=True, receipt_in_wh=True, sepidar_wh_code=settings.SEPIDAR_CONST_DATA.get('central_wh_id'))
                        if not order_id:
                            continue
                        order = (
                            OrderBazar.objects
                            .select_for_update()
                            .get(pk=order_id)
                        )
                        order.receipt_in_wh = True
                        order.sepidar_wh_code = wh_code
                        # Record who received this order for the operational report.
                        order.extra_data.request = request
                        order.save(update_fields=['receipt_in_wh', 'sepidar_wh_code'])

                        # تعداد رسیده‌ی این سفارش از همان payload
                        qty = float(receipt_quantity.get(str(order_id), 0) or 0)

                        service.migrate_bazar_order_to_warehouse(
                            order, wh_code, received_qty=order.quantity
                        )

                # if SepidarOrderDocument.objects.filter(order_id=order_id).exists():
                #     order_document_obj = SepidarOrderDocument.objects.get(order=order_id)
                #     data = order_document_obj.data
                #     if data.get('bazar'):
                #         data['bazar']['sepidar'].append(res['bazar']['sepidar'])
                #     else:
                #         data['bazar'] = {'sepidar': [res['bazar']['sepidar']]}
                #     order_document_obj.data = data
                #     order_document_obj.save()
                # else:
                #     SepidarOrderDocument.objects.create(order_id=order_id, data=res)

                return JsonResponse({'res': f'{res}'})
        except Exception as e:
            return JsonResponse({'res': str(e)}, status=500)
    else:
        if sepidar_buy_factor_id < 0:
            import ast
            orders = Order.objects.filter(buy_factors__isnull=False, is_deleted=False, is_bazar=True, receipt_in_wh=False).exclude(buy_factors=[])
            bazar_orders = OrderBazar.objects.filter(buy_factors__isnull=False, is_deleted=False, receipt_in_wh=False).exclude(buy_factors=[])
            trade_orders = PackingItem.objects.filter(packing__last_work_flow__current_state_name='انبار').select_related('order', 'packing__last_work_flow').distinct()
            for item in trade_orders:
                print(item.order)

            buy_factor_id_dict = dict()
            for order in bazar_orders:
                for buy_factor in order.buy_factors:
                    for key, value in buy_factor.items():
                        key_tuple = ast.literal_eval(key)
                        # key_tuple = key_tuple[0]
                        if key_tuple in buy_factor_id_dict:
                            buy_factor_id_dict[key_tuple].append(order.pk)
                        else:
                            buy_factor_id_dict[key_tuple] = [order.pk]
                    else:
                        buy_factor_id_dict[key_tuple].append(1)

            for order in orders:
                for buy_factor in order.buy_factors:
                    for key, value in buy_factor.items():
                        key_tuple = ast.literal_eval(key)
                        # key_tuple = key_tuple[0]
                        if key_tuple in buy_factor_id_dict:
                            buy_factor_id_dict[key_tuple].append(order.pk)
                        else:
                            buy_factor_id_dict[key_tuple] = [order.pk]
                    else:
                        buy_factor_id_dict[key_tuple].append(0)

            context = {"buy_factor_id_dict": buy_factor_id_dict}
            return render(request, template_name, context=context)

        res = SepidarApiCall.get('inventorypurchaseinvoice', sepidar_buy_factor_id)

        if res.ok:
            data = res.json()
            data_ = {
                'vendor': data['fk_strs']['vendordlref'],
                'items': [
                    {
                        'sku': row['sku'],
                        'partnumber': row['fk_strs']['itemref'],
                        'quantity': row['quantity'],
                        'remaining_quantity': row['remainingquantity'],
                        'id': row['inventorypurchaseinvoiceitemid']
                    } for row in data['inventorypurchaseinvoice_item']
                ]
            }
            return JsonResponse({'res': data_})
        else:
            return JsonResponse({'res': res.json()})


def portal_reserve_(request, sku, *args, **kwargs):
    if sku:
        oos = OrderOrder.objects.filter(item_id=sku,
                                        fi__factor__sepidar_id__isnull=True,
                                        is_deleted=False,
                                        order_base__sepidar_wh_code__isnull=False) #.select_related('fi__creator_user', 'fi__index', 'fi__factor')
        order_receipt_in_wh = Order.objects.filter(item_id=sku, is_wh=True, receipt_in_wh=True,
                                                   is_deleted=False, factor_items__factor__sepidar_id__isnull=True,
                                                   cancel=False, is_kasri=False)
        out = list()
        for oo in oos:
            creator_user = oo.fi.creator_user
            quantity = oo.quantity
            factor_id = oo.fi.factor.pk
            row = oo.fi.index
            if row:
                row += 1
            else:
                row = '-'

            out.append({'creator_user': creator_user, 'quantity': parse_number(quantity), 'factor': factor_id, 'row_index': row})

        for o in order_receipt_in_wh:
            creator_user = o.creator_user
            quantity = o.quantity
            factor_id = o.factor_items.all().values_list('factor_id', flat=True)
            row = 0  # 'o.fi.index'
            if row:
                row += 1
            else:
                row = '-'

            out.append({'creator_user': creator_user, 'quantity': parse_number(quantity), 'factor': factor_id, 'row_index': row})

        whs = WhReserve.objects.filter(item_id=sku, is_deleted=False)
        for wh in whs:
            for sl in wh.wh_reserve_fis.all():
                if not sl.fi.factor.sepidar_id:
                    creator_user = sl.fi.factor.creator_user
                    quantity = sl.quantity
                    factor_id = sl.fi.factor.pk
                    row = sl.fi.index or '-'
                    out.append({'creator_user': creator_user, 'quantity': parse_number(quantity), 'factor': factor_id, 'row_index': row, 'is_reserve': sl.fi.factor.is_reserve})

        context = {'data': out, 'sku': sku}
        html = render_to_string('order/partial/portal_reserve.html', context=context)
        return JsonResponse({'res': html})

    else:
        return JsonResponse({'res': ' خطا در دریافت کد کالا'})


class QuickGIOView(LoginRequiredMixin, View):
    template_name = 'order/gio/quick_gio_update.html'
    form_class = GIOForm
    model = GIO
    # wf_last_step_is_open = True
    has_flow = False
    form_struct = {
        'form': GIOForm,
        'childes': [
            {},
        ]
    }
    # flow_config = Base.get_flow_config(settings.BASE_DIR/'_keenthemes/view_config.json', 'OrderView')
    
    # def get_success_url(self):
    #     return reverse_lazy('order:quick_gio', kwargs={'pk': self.object.pk})

    def post(self, request, pk=None, *args, **kwargs):
        """
        1: create gio with gio-items for first time
        2: update gio and create new gio-items in update
        3: update single gio-item handel in GIOItemView
        """
        try:
            data = json.loads(request.body) or {}
            if not isinstance(data, dict):
                raise ValueError('Invalid GIO request.')
            data = {k: v for k, v in data.items() if 'form-0-' not in k}
            total_forms = int(data.get('form-TOTAL_FORMS', 1))
            gio_id = int(data.pop('gio_id', pk or 0) or 0)
            if total_forms < 1 or gio_id < 0 or (pk is not None and (not gio_id or gio_id != int(pk))):
                raise ValueError('Invalid GIO form count or document ID.')
        except (TypeError, ValueError):
            return JsonResponse({'res': {'error': 'Invalid GIO request.'}}, status=400)
        gio_data = {
            "gio_date": data.pop('gio_date', None),
            'description': data.pop('description', None),
            'editor_user': self.request.user,
        }

        try:
            with transaction.atomic():
                if gio_id:
                    gio_for_update = gio_documents_for(request.user).filter(pk=gio_id)
                    gio_obj = gio_for_update.select_for_update().first()
                    if not gio_obj:
                        return JsonResponse({'res': {'error': 'GIO is not available.'}}, status=404)
                    if gio_obj.is_deleted or gio_is_locked(gio_obj):
                        return JsonResponse({
                            'res': {'error': 'GIO is locked after Sepidar sending.'},
                        }, status=409)
                    if not request.user.is_active or not request.user.has_perm('order.change_gio'):
                        return JsonResponse({'res': {'error': 'GIO write access denied.'}}, status=403)
                    if total_forms > 1 and not request.user.has_perm('order.add_gioitem'):
                        return JsonResponse({'res': {'error': 'GIO item add access denied.'}}, status=403)
                    gio_for_update.update(**gio_data)
                else:
                    if not request.user.is_active or not request.user.has_perm('order.add_gio'):
                        return JsonResponse({'res': {'error': 'GIO write access denied.'}}, status=403)
                    if total_forms > 1 and not request.user.has_perm('order.add_gioitem'):
                        return JsonResponse({'res': {'error': 'GIO item add access denied.'}}, status=403)
                    gio_obj = GIO(creator_user=request.user, **gio_data)
                    gio_obj.extra_data.request = self.request
                    gio_obj.save()

                gio_items_data = {k: v for k, v in data.items() if 'form-' in k}  # remove form-0- from data
                # Lock all affected orders in stable order before checking capacity.
                ids = sorted({int(gio_items_data.get(f'form-{row}-order')) for row in range(1, total_forms)})
                list(Order.objects.select_for_update().filter(pk__in=ids).order_by('pk').values_list('pk', flat=True))
                for row in range(1, total_forms):
                    quantity = gio_items_data.get(f'form-{row}-quantity')
                    order_id = gio_items_data.get(f'form-{row}-order')
                    o = Order.objects.select_for_update().get(pk=order_id)
                    quantity = validate_new_allocation(o, request.user, quantity, gio_obj)

                    gio_item_data = {
                        'quantity': quantity,
                        'description': gio_items_data.get(f'form-{row}-description'),
                        'order_id': order_id,
                        'gio': gio_obj
                    }

                    try:
                        gio_item_obj = GIOItem(**gio_item_data)
                        gio_item_obj.extra_data.request = self.request
                        gio_item_obj.save()
                    except Exception as e:
                        raise e
        except Exception as e:
            res = {'res': {'ERROR: ': str(e)}}
            return JsonResponse(res, status=400)

        messages.success(request, f'success')
        return JsonResponse({'res': {'url': reverse_lazy('order:quick_gio', kwargs={'pk': gio_obj.pk})}}, status=200) # redirect(reverse_lazy('order:quick_gio', kwargs={'pk': gio_obj.pk}))

    def get(self, request, pk=None, *args, **kwargs):
        gio_object = self.get_object(pk)

        gio_form = GIOForm(instance=gio_object)
        gio_item_formset = GIOItemFormSet()

        sepidar_groups = []
        sepidar_preview_error = ''
        if gio_object:
            try:
                sepidar_groups = gio_preview_groups(gio_object)
            except GIOSepidarError as exc:
                sepidar_preview_error = str(exc)

        recorded_group_statuses = list(
            gio_object.sepidar_groups.values_list('status', flat=True)
        ) if gio_object else []
        # Include unsent groups: these do not yet have a GIOSepidarGroup row.
        # Using only recorded statuses incorrectly marks one successful group
        # as a complete GIO while other planned groups remain pending.
        group_statuses = (
            [group['status'] for group in sepidar_groups]
            if sepidar_groups else list(recorded_group_statuses)
        )
        if sepidar_preview_error:
            # A broken/incomplete plan must never be declared fully sent.
            group_statuses.append('preview_error')
        sepidar_response = gio_document_display(gio_object) if gio_object else {}
        from .gio_weight_views import can_change_gio_weight
        context = {
            'gio_can_plan': can_plan(request.user),
            'gio_planning_fa': is_farsi(request),
            'gio_weight_summary': gio_object.get_weight_summary() if gio_object else None,
            'gio_can_change_weight': can_change_gio_weight(request.user, gio_object),
            'form': gio_form,
            'formset': gio_item_formset,
            'gios': (
                GIOItem.objects.filter(gio=gio_object, is_deleted=False).select_related(
                    'order', 'order__item', 'order__item_trade',
                ).order_by('id') if gio_object else GIOItem.objects.none()
            ),
            'gio_is_locked': gio_is_locked(gio_object),
            'gio_hero_status': gio_header_status(gio_object, group_statuses),
            'gio_registered_group_count': gio_registered_group_count(recorded_group_statuses),
            'gio_sepidar_can_send': user_can_send_gio(request.user),
            'gio_reconcile_can_review': bool(request.user.is_authenticated and request.user.is_active and request.user.is_superuser),
            'gio_can_manual_save_sepidar': bool(request.user.is_authenticated and request.user.is_active and request.user.is_superuser),
            'gio_sepidar_groups': sepidar_groups,
            'gio_has_group_submissions': bool(recorded_group_statuses),
            'gio_sepidar_preview_error': sepidar_preview_error,
            'gio_sepidar_response': sepidar_response,
        }
        
        attach_order_prices(request.user, context['gios'])
        return render(request, self.template_name, KTLayout.init(context))

    def get_object(self, pk):
        if pk is not None:
            return get_object_or_404(gio_documents_for(self.request.user), pk=pk)
        return None

    def form_valid(self, form):
        res = super().form_valid(form)
        return res

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        return context


class QuickGIODataTableListView(OrderPriceColumnsMixin, AjaxDatatableView):
    """Order picker. Record metadata lives on the add button, not hidden cells."""
    model = Order
    # customize_row reads final_item, currency and all quantity variants, not
    # just column_defs. The library's inferred only() defers FK connectors
    # required by our select_related(), which raises FieldError on pagination.
    disable_queryset_optimization_only = True
    title = 'order_list'
    initial_order = [['order_number', 'desc']]
    length_menu = [[10, 25, 50], [10, 25, 50]]
    search_values_separator = '+'
    show_column_filters = True
    column_defs = [
        {'name': 'order_number', 'title': '<span data-plan-fa="سفارش" data-plan-en="Order">سفارش</span>', 'orderable': True,
         'visible': True, 'searchable': True, 'className': 'gio-order-number'},
        {'name': 'item__part_number', 'title': '<span data-plan-fa="پارت نامبر" data-plan-en="Part number">پارت نامبر</span>', 'orderable': True,
         'visible': True, 'searchable': True, 'lookup_field': '__icontains'},
        {'name': 'quantity', 'title': '<span data-plan-fa="تعداد کل" data-plan-en="Total quantity">تعداد کل</span>', 'orderable': False,
         'visible': True, 'searchable': False},
        {'name': 'remaining_quantity', 'title': '<span data-plan-fa="قابل انتخاب" data-plan-en="Available">قابل انتخاب</span>', 'orderable': False,
         'visible': True, 'searchable': False},
        {'name': 'currency', 'title': '<span data-plan-fa="ارز" data-plan-en="Currency">ارز</span>', 'orderable': False,
         'visible': True, 'searchable': False},
        {'name': 'buy_factor', 'title': '<span data-plan-fa="انتخاب" data-plan-en="Select">انتخاب</span>', 'orderable': False,
         'visible': True, 'searchable': False, 'className': 'gio-pick-cell'},
    ]

    def dispatch(self, request, *args, **kwargs):
        params = request.POST if request.method == 'POST' else request.GET
        if not can_view_order_payments(request.user) and restricted_payment_request(params, request.user):
            raise PermissionDenied('Restricted GIO order column.')
        return super().dispatch(request, *args, **kwargs)

    def get_column_defs(self, request):
        columns = super().get_column_defs(request)
        if is_mac_price_viewer(request.user):
            columns = list(columns)
            columns[-1:-1] = order_price_columns(fa=is_farsi(request), existing=('currency',))
        return columns

    def render_row_details(self, pk, request=None):
        request = request or self.request
        order = get_object_or_404(self.get_initial_queryset(request), pk=pk)
        data = {'Order': order.order_number}
        if is_mac_price_viewer(request.user):
            data.update(order_price_values(order))
        return render_to_string('dw/partial/show_order_list_detail.html', {'data': data}, request=request)

    def get_initial_queryset(self, request=None):
        return ready_orders((request or self.request).user).select_related(
            'item', 'item_trade', 'currency')

    def customize_row(self, row, obj):
        remaining = min(obj.remaining_gio, obj.selection_capacity)
        part_number = getattr(obj.final_item, 'part_number', None) or '-'
        # Human-readable quantities only; leave picker data-max-qty numeric for JS.
        row['quantity'] = intcomma(obj.final_quantity)
        row['remaining_quantity'] = intcomma(remaining)
        row['item__part_number'] = escape(str(part_number))
        row['currency'] = escape(str(
            getattr(obj.currency, 'title_en', None)
            or getattr(obj.currency, 'title', None) or '-'
        ))
        label = '%s / %s' % (obj.order_number or obj.pk, part_number)
        if self.show_mac_prices:
            prices = order_price_values(obj)
            row.update(prices)
            row['currency'] = escape(prices['currency'] or '-')
            label += ' · ' + order_price_text(prices)
        row['buy_factor'] = mark_safe(
            '<button type="button" class="btn btn-sm btn-light-primary gio-pick-order" '
            'data-order-id="%s" data-max-qty="%s" data-label="%s" '
            'onclick="order_to_gio_item(event)"><span data-plan-fa="افزودن" data-plan-en="Add">افزودن</span></button>' % (
                obj.pk, remaining, escape(label),
            )
        )


class QuickPackingView(LoginRequiredMixin, View):
    template_name = 'order/packing/quick_packing_create.html'
    form_class = PackingSafeForm
    model = Packing
    has_flow = True
    flow_config = Base.get_flow_config(
        settings.BASE_DIR / '_keenthemes/view_config.json',
        'PackingView',
    )

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.object = self.get_object(kwargs.get('pk')) if kwargs.get('pk') else None

    def _assert_create_access(self):
        if not Packing.user_can_create_workflow(self.request.user):
            raise PermissionDenied('Packing workflow access denied.')

    def _flow_group(self, state_index):
        groups = self.flow_config.get('flow_users_groups') or []
        if not groups:
            return None
        state_index = max(0, min(state_index, len(groups) - 1))
        group = groups[state_index]
        if isinstance(group, list):
            group = group[0] if group else None
        return group

    def _is_warehouse_stage(self, packing_obj):
        if not packing_obj:
            return False
        states = self.flow_config.get('flow_state_list') or []
        # The terminal "Completed" stage is also handled by the warehouse group.
        return 'انبار' in states and packing_obj.workflow_state_index() >= states.index('انبار')

    @staticmethod
    def _warehouse_choices():
        # The selection catalog is intentionally narrower than the Order map.
        return [(str(code), label) for code, label in Packing.sepidar_wh_map.items()]

    @classmethod
    def _parse_wh_destination(cls, value):
        code = str(value if value is not None else '').strip()
        if not code:
            return None
        if code not in {key for key, _ in cls._warehouse_choices()}:
            raise ValueError('انبار مقصد انتخاب‌شده معتبر نیست.')
        return code

    @staticmethod
    def _has_saved_warehouse_data(packing_obj):
        """Once any warehouse detail is saved, the Packing cannot move backward.

        Include zero quantities: an explicitly entered zero is still warehouse
        information. Existing Sepidar documents also permanently lock return.
        """
        if not packing_obj:
            return False
        if str(packing_obj.wh_destination or '').strip() or packing_obj.sepidar_wh_to_wh:
            return True
        if packing_obj.sepidar_transfers.exists():
            return True
        return packing_obj.packing_item_rel.filter(is_deleted=False).filter(
            (Q(wh_destination__isnull=False) & ~Q(wh_destination=''))
            | Q(wh_receipt_quantity__isnull=False)
            | Q(ruined_quantity__isnull=False)
        ).exists()

    def _save_warehouse_destination(self, request, packing_obj):
        if (not self._is_warehouse_stage(packing_obj)
                or 'warehouse_destination' not in request.POST):
            return
        if not packing_obj.user_has_workflow_access(request.user):
            raise PermissionDenied('Packing workflow access denied.')
        destination = self._parse_wh_destination(
            request.POST.get('warehouse_destination'),
        )
        if str(packing_obj.wh_destination or '') == str(destination or ''):
            return
        packing_obj.wh_destination = destination
        packing_obj.editor_user = request.user
        packing_obj.extra_data.request = request
        packing_obj.save()

    def _workflow_constraint(self, packing_obj=None):
        state_index = packing_obj.workflow_state_index() if packing_obj else 0
        wf_access = (
            packing_obj.user_has_workflow_access(self.request.user)
            if packing_obj
            else Packing.user_can_create_workflow(self.request.user)
        )
        return {
            'form_state': state_index,
            'request': self.request,
            'wf_access': wf_access,
            'form_constraint': self.flow_config.get('flow_form_constraint'),
            'formset_constraint': self.flow_config.get('flow_formset_constraint'),
        }

    def _build_form(self, packing_obj=None, data=None, files=None, *, preserve_omitted=False):
        constraint = self._workflow_constraint(packing_obj)
        form_state = constraint.get('form_state') or 0
        form_constraints = constraint.get('form_constraint') or []
        state_constraint = (
            form_constraints[form_state]
            if form_state < len(form_constraints)
            else {}
        ) or {}
        if isinstance(state_constraint, list):
            state_constraint = state_constraint[0] if state_constraint else {}

        hidden = set(state_constraint.get('hide') or [])
        read = set(state_constraint.get('read') or [])

        quick_fields = [
            'packing_number',
            'currency',
            'shipment_type',
            'currency_exchange_rates',
            'bl_number',
            'bl_date',
            'transportation_company',
            'origin',
            'destination',
            'estimated_shipping_start_date',
            'estimated_arrive_to_wh_date',
            'description',
        ] + [f'file_{idx}' for idx in range(1, 12)]

        if not constraint.get('wf_access') or '__all__' in read:
            allowed_fields = []
            only_show = [name for name in quick_fields if name not in hidden]
        else:
            allowed_fields = [
                name for name in quick_fields
                if name not in hidden and name not in read
            ]
            only_show = [
                name for name in quick_fields
                if name in read and name not in hidden
            ]

        if getattr(self.request.user, 'is_superuser', False) is True:
            # The superuser's field set is the UNION of safe Packing fields
            # available to all workflow groups, independent of current stage.
            # Never expose audit/user/workflow relation fields from Meta='__all__'.
            allowed_fields = list(dict.fromkeys(
                list(PackingSafeForm.field_layout) + ['currency_exchange_rates']
                + [f'file_{idx}' for idx in range(1, PackingSafeForm.file_groups_2 + 1)]
            ))
            only_show = []
        elif not constraint.get('wf_access'):
            # Viewer group: no editable form fields, but show all existing
            # documents in read-only mode regardless of current workflow step.
            allowed_fields = []
            only_show = [f'file_{idx}' for idx in range(1, 12)]
        elif self._is_warehouse_stage(packing_obj):
            # Warehouse operators retain the legacy read-only header.
            allowed_fields = [name for name in allowed_fields if name.startswith('file_')]
            only_show = [name for name in only_show if name.startswith('file_')]

        if not Packing.user_can_view_prices(self.request.user):
            # A user who cannot see financial values must not silently
            # change the target currency while leaving its rates unchanged.
            allowed_fields = [
                name for name in allowed_fields
                if name not in ('currency', 'currency_exchange_rates')
            ]
        elif 'currency' not in allowed_fields:
            allowed_fields = [
                name for name in allowed_fields if name != 'currency_exchange_rates'
            ]

        if packing_obj and form_state > 0 and constraint.get('wf_access'):
            # These three registration fields are always editable by the
            # authorized workflow editor after leaving the draft.
            allowed_fields = list(dict.fromkeys(
                allowed_fields + list(Packing.POST_DRAFT_FIELDS)
            ))
            only_show = [
                name for name in only_show if name not in Packing.POST_DRAFT_FIELDS
            ]
        else:
            allowed_fields = [
                name for name in allowed_fields if name not in Packing.POST_DRAFT_FIELDS
            ]

        # Preserve the saved target/rates on workflow-only or partial POSTs.
        # When the destination field is absent, do not clear it implicitly.
        if packing_obj and data is not None and 'currency' not in data:
            allowed_fields = [
                name for name in allowed_fields
                if name not in ('currency', 'currency_exchange_rates')
            ]
        elif packing_obj and data is not None and 'currency_exchange_rates' not in data:
            allowed_fields = [
                name for name in allowed_fields if name != 'currency_exchange_rates'
            ]

        # Partial workflow requests that omit these optional fields must not
        # erase previously saved registration data.
        if packing_obj and data is not None:
            allowed_fields = [
                name for name in allowed_fields
                if name not in Packing.POST_DRAFT_FIELDS or name in data
            ]

        if preserve_omitted:
            allowed_fields = [name for name in allowed_fields if name in data or name in files]

        return self.form_class(
            data=data,
            files=files,
            instance=packing_obj,
            initial={'constraint': constraint},
            allowed_fields=allowed_fields,
            allowed_hidden=[],
            only_show=only_show,
        )

    def _workflow_description(self, request=None):
        request = request or getattr(self, 'request', None)
        post = getattr(request, 'POST', {})
        description = (post.get('wf_description') or '').strip()
        if len(description) > 255:
            raise ValueError('توضیحات جریان کاری نباید بیشتر از ۲۵۵ کاراکتر باشد.')
        return description

    def _create_initial_workflow(self, packing_obj):
        state = self.flow_config.get('flow_state_list', ['پیش‌نویس'])[0]
        group = self._flow_group(0) or 'packing_user_p'

        first_deadline = self.flow_config.get('flow_deadline', [0])[0] or 0
        if isinstance(first_deadline, list):
            first_deadline = first_deadline[0] if first_deadline else 0

        assignee = (
            self.request.user
            if self.request.user.groups.filter(name=group).exists()
            else packing_obj.workflow_assigned_user(group, fallback_first=True)
        )
        if not assignee:
            raise ValueError(f'No user is available in workflow group {group}.')

        wf = WorkFlow.objects.create(
            wf_status=5,
            action=self.flow_config.get('flow_action') or 'create',
            flow_name=self.flow_config.get('flow_name') or 'create packing',
            from_user=self.request.user,
            to_user=assignee,
            state=state,
            deadline=timezone.now() + timedelta(days=first_deadline),
            belong_to_group=group,
            content_type=ContentType.objects.get_for_model(Packing),
            object_id=packing_obj.pk,
            current_state_name=state,
            wf_description=self._workflow_description(),
            creator_user=self.request.user,
            editor_user=self.request.user,
        )
        packing_obj.last_work_flow = wf
        packing_obj.extra_data.request = self.request
        packing_obj.save()
        return wf

    def _pick_flow_user(self, packing_obj, group):
        # Keep ownership with the current assignee when that person is also
        # eligible for the destination stage. Historical destination-group
        # assignments are only a fallback when the current owner is ineligible.
        current_flow = getattr(packing_obj, 'last_work_flow', None)
        current_assignee = (
            getattr(current_flow, 'to_user', None)
            if current_flow else None
        )
        if not current_assignee:
            # Older records may not have a last_work_flow FK populated.
            current_group = self._flow_group(packing_obj.workflow_state_index())
            current_assignee = (
                packing_obj.workflow_assigned_user(
                    current_group,
                    fallback_first=False,
                )
                if current_group else None
            )
        if (
            current_assignee
            and group
            and getattr(current_assignee, 'is_active', False)
            and current_assignee.groups.filter(name=group).exists()
        ):
            return current_assignee

        user = packing_obj.workflow_assigned_user(
            group,
            fallback_first=True,
        )
        if not user:
            raise ValueError(f'No user is available in workflow group {group}.')
        return user

    def _can_change_user(self, packing_obj, user=None):
        if not packing_obj:
            return False
        user = user or getattr(getattr(self, 'request', None), 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if (
            getattr(user, 'is_superuser', False)
            or Packing.user_can_change_workflow_user(user)
        ):
            return True

        # A group admin already has current-stage workflow access. Checking
        # that first also avoids resolving the active stage for unrelated users.
        if not packing_obj.user_has_workflow_access(user):
            return False
        current_group = self._flow_group(packing_obj.workflow_state_index())
        return FlowAdminGroup.is_admin_of_group(
            user,
            current_group,
            model=Packing,
        )

    def _change_workflow_user(self, packing_obj, user_id, request=None):
        request = request or getattr(self, 'request', None)
        actor = getattr(request, 'user', None)
        if not self._can_change_user(packing_obj, user=actor):
            raise PermissionDenied('You are not authorized to change the workflow assignee.')

        state_index = packing_obj.workflow_state_index()
        states = self.flow_config.get('flow_state_list') or []
        if state_index < 0 or state_index >= len(states):
            raise ValueError('Packing workflow is not configured.')
        current_state = states[state_index]
        current_group = self._flow_group(state_index)
        if not current_group:
            raise ValueError('The current workflow group is not configured.')

        new_user = (
            get_user_model().objects
            .filter(
                pk=user_id,
                groups__name=current_group,
                is_active=True,
            )
            .distinct()
            .first()
        )
        if not new_user:
            raise ValueError('Selected user is not a valid member of the current workflow group.')

        deadline_days = self.flow_config.get('flow_deadline', [0])[state_index] or 0
        if isinstance(deadline_days, list):
            deadline_days = deadline_days[0] if deadline_days else 0

        wf = WorkFlow.objects.create(
            wf_status=4,
            action='change_user',
            flow_name=self.flow_config.get('flow_name') or 'create packing',
            from_user=actor,
            to_user=new_user,
            state=current_state,
            deadline=timezone.now() + timedelta(days=deadline_days),
            belong_to_group=current_group,
            content_type=ContentType.objects.get_for_model(Packing),
            object_id=packing_obj.pk,
            current_state_name=current_state,
            wf_description=self._workflow_description(request),
            creator_user=actor,
            editor_user=actor,
        )
        packing_obj.last_work_flow = wf
        packing_obj.extra_data.request = request
        packing_obj.save()
        return wf

    def _submit_workflow_action(self, packing_obj, action):
        if not packing_obj.user_has_workflow_access(self.request.user):
            raise PermissionDenied('Packing workflow access denied.')

        states = self.flow_config.get('flow_state_list') or []
        if not states:
            raise ValueError('Packing workflow is not configured.')

        state_index = packing_obj.workflow_state_index()
        current_state = states[state_index]
        current_group = self._flow_group(state_index)

        if action == 'next':
            if state_index >= len(states) - 1:
                raise ValueError('Packing is already in the last workflow state.')
            target_index = state_index + 1
            wf_status = 3
        elif action == 'back':
            if state_index <= 0:
                raise ValueError('Packing is already in the first workflow state.')
            if self._has_saved_warehouse_data(packing_obj):
                raise ValueError(
                    'برای این پکینگ اطلاعات انبار ثبت شده و امکان عودت به مرحله قبل وجود ندارد.'
                )
            target_index = state_index - 1
            wf_status = 2
        else:
            raise ValueError('Invalid workflow action.')

        target_state = states[target_index]
        if current_state == 'انبار' and target_state == 'اتمام کار':
            from order.packing_sepidar import transfer_preview
            if not packing_obj.sepidar_wh_to_wh:
                transfers = transfer_preview(packing_obj)
                if not all(x['status'] == 'success' for x in transfers):
                    raise ValueError('All Sepidar warehouse transfers must succeed before completion.')
        target_group = self._flow_group(target_index)
        to_user = self._pick_flow_user(packing_obj, target_group)

        deadline_days = self.flow_config.get('flow_deadline', [0])[state_index] or 0
        if isinstance(deadline_days, list):
            deadline_days = deadline_days[0] if deadline_days else 0

        wf = WorkFlow.objects.create(
            wf_status=wf_status,
            action=action,
            flow_name=self.flow_config.get('flow_name') or 'create packing',
            from_user=self.request.user,
            to_user=to_user,
            state=current_state,
            deadline=timezone.now() + timedelta(days=deadline_days),
            belong_to_group=current_group,
            content_type=ContentType.objects.get_for_model(Packing),
            object_id=packing_obj.pk,
            current_state_name=target_state,
            wf_description=self._workflow_description(),
            creator_user=self.request.user,
            editor_user=self.request.user,
        )
        packing_obj.last_work_flow = wf
        packing_obj.extra_data.request = self.request
        packing_obj.save()
        return wf

    @staticmethod
    def _to_float(value, default=0):
        try:
            return float(str(value).replace(',', '').strip())
        except (TypeError, ValueError):
            return default

    def _receipt_payload(self, post, prefix, required=False):
        """Validate receipt fields without confusing them with Packing quantity."""
        received_key = f'{prefix}-wh_receipt_quantity'
        damaged_key = f'{prefix}-ruined_quantity'
        if not required and received_key not in post and damaged_key not in post:
            return {}
        parsed = {}
        for field, key in (
            ('wh_receipt_quantity', received_key),
            ('ruined_quantity', damaged_key),
        ):
            raw = post.get(key)
            value = None if raw is None or str(raw).strip() == '' else self._to_float(raw, None)
            if (required and value is None) or (value is not None and not isfinite(value)):
                raise ValueError(f'Invalid {field} value.')
            parsed[field] = value
        return parsed

    @classmethod
    def _parse_gross_weight(cls, value):
        """Empty user weight is unknown, not the number zero."""
        if value is None or str(value).strip() == '':
            return None
        weight = cls._to_float(value, default=None)
        if weight is None or not isfinite(weight) or weight < 0:
            raise ValueError('وزن واردشده باید عددی معتبر و غیرمنفی باشد.')
        return weight

    @staticmethod
    def _parse_carton_quantity(value):
        if value is None or str(value).strip() == '':
            return None
        raw = str(value).strip()
        if not raw.isascii() or not raw.isdecimal():
            raise ValueError('تعداد کارتن باید عدد صحیح و غیرمنفی باشد.')
        number = int(raw)
        if number > 2147483647:
            raise ValueError('تعداد کارتن بیشتر از حد مجاز است.')
        return number

    def _parse_rows(self, request):
        total_forms = int(request.POST.get('form-TOTAL_FORMS', 1) or 1)
        rows = []
        for row_index in range(1, total_forms):
            order_id = request.POST.get(f'form-{row_index}-order')
            quantity = self._to_float(
                request.POST.get(f'form-{row_index}-quantity'),
                default=None,
            )
            if not order_id:
                continue
            if quantity is None:
                raise ValueError(f'Invalid quantity in row {row_index}.')

            size = str(request.POST.get(f'form-{row_index}-size') or '').strip()
            parse_packing_size(size)
            volume_is_confirmed = str(
                request.POST.get(f'form-{row_index}-volume_is_confirmed', '')
            ).strip().lower() in ('1', 'true', 'yes', 'on')
            row = {
                'index': row_index,
                'order_id': int(order_id),
                'quantity': quantity,
                'carton_number': request.POST.get(f'form-{row_index}-carton_number'),
                'carton_quantity': self._parse_carton_quantity(
                    request.POST.get(f'form-{row_index}-carton_quantity'),
                ),
                'gross_weight_kg': self._parse_gross_weight(
                    request.POST.get(f'form-{row_index}-gross_weight_kg'),
                ),
                'size': size or None,
                'volume_is_confirmed': volume_is_confirmed,
                'description': request.POST.get(f'form-{row_index}-description'),
                'category': normalize_packing_label(
                    'category', request.POST.get(f'form-{row_index}-category'),
                ),
                'main_category': normalize_packing_label(
                    'main_category', request.POST.get(f'form-{row_index}-main_category'),
                ),
                'volume': parse_packing_volume(
                    request.POST.get(f'form-{row_index}-volume'),
                ),
            }
            brand_key = f'form-{row_index}-brand'
            if brand_key in request.POST:
                row['brand'] = normalize_packing_label(
                    'brand', request.POST.get(brand_key),
                )
            if getattr(getattr(request, 'user', None), 'is_superuser', False) is True:
                dest_key = f'form-{row_index}-wh_destination'
                if dest_key in request.POST:
                    row['wh_destination'] = self._parse_wh_destination(request.POST.get(dest_key))
                row.update(self._receipt_payload(request.POST, f'form-{row_index}'))
                if row.get('wh_receipt_quantity') is not None or row.get('ruined_quantity') is not None:
                    self._validate_receipt_quantities(
                        row.get('wh_receipt_quantity'), row.get('ruined_quantity'),
                        row['quantity'],
                    )
            rows.append(row)
        return rows

    @staticmethod
    def _validate_receipt_quantities(received, ruined, quantity):
        if received is None and ruined is None:
            return
        if (
            received is None or ruined is None
            or not isfinite(float(received))
            or received < 0 or received > float(quantity or 0)
            or (ruined is not None and (
                not isfinite(float(ruined)) or ruined < 0 or ruined > received
            ))
        ):
            raise ValueError('Received/damaged quantities are outside the Packing quantity.')

    def _parse_existing_rows(self, request, warehouse_stage=False, superuser=False):
        rows = []
        prefix = 'existing-'
        item_ids = []

        for key in request.POST.keys():
            if key.startswith(prefix) and key.endswith('-id'):
                try:
                    item_ids.append(int(request.POST.get(key)))
                except (TypeError, ValueError):
                    continue

        for item_id in sorted(set(item_ids)):
            delete_requested = (
                str(request.POST.get(f'existing-{item_id}-delete', '')).lower()
                in ('1', 'true', 'yes', 'on')
            )

            if warehouse_stage:
                if delete_requested:
                    rows.append({'id': item_id, 'delete': True})
                    continue
                receipts = self._receipt_payload(
                    request.POST, f'existing-{item_id}', required=False,
                )
                row = {'id': item_id, 'delete': False, **receipts}
                dest_key = f'existing-{item_id}-wh_destination'
                if dest_key in request.POST or 'warehouse_destination' in request.POST:
                    row['wh_destination'] = self._parse_wh_destination(
                        request.POST.get(dest_key, request.POST.get('warehouse_destination')),
                    )
                rows.append(row)
                continue

            quantity = self._to_float(
                request.POST.get(f'existing-{item_id}-quantity'),
                default=None,
            )
            if quantity is None and not delete_requested:
                raise ValueError(f'Invalid quantity for PackingItem {item_id}.')

            row = {
                'id': item_id,
                'delete': delete_requested,
                'quantity': quantity,
            }
            # Validate changed dimensions against the locked persisted row,
            # not at parsing time: a legacy size may be unchanged in a POST.
            for field in ('carton_number', 'size', 'description'):
                key = f'existing-{item_id}-{field}'
                if key in request.POST and not delete_requested:
                    value = request.POST.get(key)
                    row[field] = (str(value or '').strip() or None) if field == 'size' else value
            gross_weight_key = f'existing-{item_id}-gross_weight_kg'
            if gross_weight_key in request.POST and not delete_requested:
                row['gross_weight_kg'] = self._parse_gross_weight(
                    request.POST.get(gross_weight_key),
                )
            carton_key = f'existing-{item_id}-carton_quantity'
            for field in ('category', 'main_category', 'brand'):
                key = f'existing-{item_id}-{field}'
                if key in request.POST and not delete_requested:
                    row[field] = normalize_packing_label(
                        field, request.POST.get(key),
                    )
            volume_key = f'existing-{item_id}-volume'
            if volume_key in request.POST and not delete_requested:
                row['volume'] = parse_packing_volume(request.POST.get(volume_key))
            volume_confirmed_key = f'existing-{item_id}-volume_is_confirmed'
            if volume_confirmed_key in request.POST and not delete_requested:
                row['volume_is_confirmed'] = str(
                    request.POST.get(volume_confirmed_key, '')
                ).strip().lower() in ('1', 'true', 'yes', 'on')
            if carton_key in request.POST and not delete_requested:
                row['carton_quantity'] = self._parse_carton_quantity(
                    request.POST.get(carton_key),
                )
            if superuser and not delete_requested:
                dest_key = f'existing-{item_id}-wh_destination'
                if dest_key in request.POST:
                    row['wh_destination'] = self._parse_wh_destination(request.POST.get(dest_key))
                row.update(self._receipt_payload(request.POST, f'existing-{item_id}'))
            rows.append(row)

        return rows

    def _prepare_carton_sizes(self, request, packing_obj, new_rows):
        superuser = getattr(request.user, 'is_superuser', False) is True
        warehouse_only = self._is_warehouse_stage(packing_obj) and not superuser
        existing_rows = self._parse_existing_rows(
            request, warehouse_stage=warehouse_only, superuser=superuser,
        )
        if warehouse_only or not (new_rows or existing_rows):
            return existing_rows

        # The Packing header is locked by the caller's transaction. Lock its
        # active items as well, so concurrent document edits cannot bypass the
        # cross-row carton invariant.
        saved_items = list(
            PackingItem.objects.select_for_update()
            .filter(packing=packing_obj, is_deleted=False)
            .only('pk', 'carton_number', 'size', 'volume', 'volume_is_confirmed')
        )
        fill_saved = reconcile_carton_sizes(saved_items, existing_rows, new_rows)
        for packing_item, size in fill_saved:
            # Inherited dimensions are also new input for the receiving row.
            packing_item.volume = resolve_packing_volume(
                packing_item.volume, size=size,
                is_confirmed=packing_item.volume_is_confirmed,
            )
            packing_item.volume_is_confirmed = bool(
                packing_item.volume_is_confirmed and packing_item.volume is not None
            )
            packing_item.size = size
            packing_item.editor_user = request.user
            packing_item.extra_data.request = request
            packing_item.save()
        return existing_rows

    def _update_existing_rows(self, request, packing_obj, pre_parsed_rows=None):
        superuser = getattr(request.user, 'is_superuser', False) is True
        warehouse_only = self._is_warehouse_stage(packing_obj) and not superuser
        rows = pre_parsed_rows if pre_parsed_rows is not None else self._parse_existing_rows(
            request, warehouse_stage=warehouse_only, superuser=superuser,
        )
        if not rows:
            return

        # Existing rows may be edited in every stage by the current workflow
        # assignee, their workflow group supervisor, or a superuser.
        if not packing_obj.user_has_workflow_access(request.user):
            raise PermissionDenied('Packing workflow access denied.')

        first_stage = packing_obj.workflow_state_index() == 0
        if not first_stage and any(row['delete'] for row in rows):
            raise PermissionDenied(
                'Packing items can only be deleted in the first workflow state.'
            )

        for row in rows:
            packing_item = (
                PackingItem.objects
                .select_for_update()
                .filter(
                    pk=row['id'],
                    packing=packing_obj,
                    is_deleted=False,
                )
                .first()
            )
            if not packing_item:
                raise ValueError('Packing item does not belong to this Packing.')

            if packing_item.sepidar_transfer_lines.filter(
                transfer__status__in=('success', 'sending', 'unknown'),
            ).exists():
                for locked_field in ('quantity', 'wh_receipt_quantity', 'ruined_quantity', 'wh_destination'):
                    if locked_field in row and row[locked_field] != getattr(packing_item, locked_field):
                        raise ValueError('A Sepidar transfer exists; quantities and destination are locked.')

            if row.get('delete'):
                packing_item.is_deleted = True
                packing_item.editor_user = request.user
                packing_item.extra_data.request = request
                packing_item.save()
                continue

            if warehouse_only:
                # Group's warehouse users edit ONLY their own received/damaged fields.
                arrived = row.get('wh_receipt_quantity', packing_item.wh_receipt_quantity)
                ruined = row.get('ruined_quantity', packing_item.ruined_quantity)
                self._validate_receipt_quantities(arrived, ruined, packing_item.quantity)
                dest = row.get('wh_destination', packing_item.wh_destination)
                if (
                    packing_item.wh_receipt_quantity == arrived
                    and packing_item.ruined_quantity == ruined
                    and str(packing_item.wh_destination or '') == str(dest or '')
                ):
                    continue
                packing_item.wh_receipt_quantity = arrived
                packing_item.ruined_quantity = ruined
                packing_item.wh_destination = dest
                packing_item.editor_user = request.user
                packing_item.extra_data.request = request
                packing_item.save()
                continue

            # Superuser may edit row fields from every workflow stage.
            receipt_updates = {}
            if superuser and 'wh_destination' in row:
                if str(packing_item.wh_destination or '') != str(row['wh_destination'] or ''):
                    receipt_updates['wh_destination'] = row['wh_destination']
            if superuser and (
                'wh_receipt_quantity' in row or 'ruined_quantity' in row
            ):
                arrived = row.get('wh_receipt_quantity', packing_item.wh_receipt_quantity)
                ruined = row.get('ruined_quantity', packing_item.ruined_quantity)
                self._validate_receipt_quantities(arrived, ruined, row['quantity'])
                for attr, new_value in (
                    ('wh_receipt_quantity', arrived),
                    ('ruined_quantity', ruined),
                ):
                    if getattr(packing_item, attr) != new_value:
                        receipt_updates[attr] = new_value

            order = Order.objects.select_for_update().get(pk=packing_item.order_id)

            quantity_changed = float(packing_item.quantity or 0) != row['quantity']
            new_size = row.get('size', packing_item.size)
            size_changed = str(new_size or '').strip() != str(packing_item.size or '').strip()
            if not size_changed:
                new_size = packing_item.size
            entered_volume = row.get('volume', packing_item.volume)
            was_confirmed = bool(packing_item.volume_is_confirmed)
            volume_is_confirmed = bool(
                row.get('volume_is_confirmed', was_confirmed)
                and entered_volume is not None
            )
            manual_changed = (
                volume_is_confirmed != was_confirmed
                or (volume_is_confirmed and entered_volume != packing_item.volume)
            )
            # Keep stored values during unrelated edits, including legacy
            # dimensions. A changed size or manual override still has to pass
            # the normal CBM and Decimal validation.
            if size_changed or manual_changed:
                resolved_volume = resolve_packing_volume(
                    entered_volume, size=new_size, is_confirmed=volume_is_confirmed,
                )
            else:
                resolved_volume = packing_item.volume

            # Do not save unchanged rows, and allow metadata edits when the
            # upstream GIO capacity has changed since this Packing was created.
            if not first_stage and not (
                quantity_changed
                or (
                    'gross_weight_kg' in row
                    and packing_item.gross_weight_kg != row['gross_weight_kg']
                )
                or (packing_item.carton_number or '') != (row.get('carton_number', packing_item.carton_number) or '')
                or ('carton_quantity' in row and packing_item.carton_quantity != row['carton_quantity'])
                or ('category' in row and (packing_item.category or '') != (row['category'] or ''))
                or ('main_category' in row and (packing_item.main_category or '') != (row['main_category'] or ''))
                or ('brand' in row and (packing_item.brand or '') != (row['brand'] or ''))
                or packing_item.volume != resolved_volume
                or packing_item.volume_is_confirmed != volume_is_confirmed
                or size_changed
                or (packing_item.description or '') != (row.get('description', packing_item.description) or '')
                or bool(receipt_updates)
            ):
                continue

            if quantity_changed and row['quantity'] > float(packing_item.quantity or 0):
                # An increase consumes new live capacity, too.
                validate_new_packing_allocation(
                    order, request.user, row['quantity'] - float(packing_item.quantity or 0),
                )
            if first_stage or quantity_changed:
                is_valid, validation_error = order.validate_for_packing(
                    row['quantity'],
                    packing_obj,
                    packing_item_obj=packing_item,
                )
                if not is_valid:
                    raise ValueError(validation_error)

            packing_item.quantity = row['quantity']
            if first_stage:
                # Later metadata edits must not silently reprice old items.
                item = order.final_item
                packing_item.price = float(order.final_price or 0)
                # A manually selected Packing brand is not overwritten from Item.brand.
            if first_stage or quantity_changed:
                # Keep the previously recorded weight for metadata-only edits.
                packing_item.net_weight_kg = (
                    float(order.final_weight or 0) * row['quantity']
                )
            if 'gross_weight_kg' in row:
                packing_item.gross_weight_kg = row['gross_weight_kg']
            if 'carton_number' in row:
                packing_item.carton_number = row['carton_number']
            if 'carton_quantity' in row:
                packing_item.carton_quantity = row['carton_quantity']
            packing_item.size = new_size
            if 'description' in row:
                packing_item.description = row['description']
            for field in ('category', 'main_category', 'brand'):
                if field in row:
                    setattr(packing_item, field, row[field])
            packing_item.volume = resolved_volume
            packing_item.volume_is_confirmed = volume_is_confirmed
            for attr, value in receipt_updates.items():
                setattr(packing_item, attr, value)
            packing_item.editor_user = request.user
            packing_item.extra_data.request = request
            packing_item.save()

    def _save_uploaded_files(self, request, packing_obj, form=None):
        supplied_files = {name for name in request.FILES if name.startswith('file_')}
        if not supplied_files:
            return
        if form is not None and not supplied_files.issubset(set(form.fields)):
            raise PermissionDenied('File upload is not allowed in this workflow stage.')

        packing_obj.save_file(
            request=request,
            file_groups=11,
            file_model=File,
            obj=packing_obj,
            input_prefix='file',
        )

    def _lock_row_orders(self, packing, order_ids=()):
        saved = packing.packing_item_rel.filter(is_deleted=False, order_id__isnull=False)
        return lock_orders(set(order_ids) | set(saved.values_list('order_id', flat=True)))

    def post(self, request, pk=None, *args, **kwargs):
        self.request = request
        packing_obj = self.get_object(pk) if pk else None

        error_row = None
        try:
            if packing_obj:
                workflow_action = request.POST.get('workflow_action')

                # Assignee changes are a narrowly scoped permission. Do not
                # bind/save document fields or rows for users who only hold
                # the model-specific *_user_changer group.
                if workflow_action == 'change_user':
                    with transaction.atomic():
                        packing_obj = Packing.objects.select_for_update().get(pk=packing_obj.pk)
                        self._change_workflow_user(
                            packing_obj,
                            request.POST.get('workflow_user_id'),
                            request=request,
                        )
                    return JsonResponse(
                        {'res': {'url': reverse_lazy('order:quick_packing', kwargs={'pk': packing_obj.pk})}},
                        status=200,
                    )

                if not packing_obj.user_has_workflow_access(request.user):
                    raise PermissionDenied('Packing workflow access denied.')

                if workflow_action:
                    if (parse_proposal_commands(request.POST.get('proposal_commands'))
                            or parse_proposal_commands(request.POST.get('initial_proposals'), initial=True)
                            or self._parse_rows(request)):
                        raise ProposalError('unsaved')
                    with transaction.atomic():
                        packing_obj = Packing.objects.select_for_update().get(pk=packing_obj.pk)
                        if not packing_obj.user_has_workflow_access(request.user):
                            raise PermissionDenied('Packing workflow access denied.')
                        if workflow_action in ('next', 'back'):
                            guard_packing_exit(packing_obj, forward=workflow_action == 'next')
                        self._lock_row_orders(packing_obj)

                        form = self._build_form(
                            packing_obj=packing_obj,
                            data=request.POST,
                            files=request.FILES,
                        )
                        if not form.is_valid():
                            return JsonResponse(
                                {'res': {'ERROR': form.errors.get_json_data()}, 'error_code': 'packing_err_form_invalid'},
                                status=400,
                            )

                        # Set the request before the *first* save so ChangeLog
                        # records both the correct field diff and the actor.
                        # Do not issue the old redundant second save.
                        form.instance.extra_data.request = request
                        packing_obj = form.save() or form.instance
                        self._save_warehouse_destination(request, packing_obj)
                        existing_rows = self._prepare_carton_sizes(
                            request, packing_obj, [],
                        )
                        self._update_existing_rows(
                            request, packing_obj, pre_parsed_rows=existing_rows,
                        )
                        if workflow_action == 'next':
                            guard_packing_exit(packing_obj, forward=True)
                        self._save_uploaded_files(request, packing_obj, form=form)
                        self._submit_workflow_action(packing_obj, workflow_action)

                    return JsonResponse(
                        {'res': {'url': reverse_lazy('order:quick_packing', kwargs={'pk': packing_obj.pk})}},
                        status=200,
                    )
            else:
                self._assert_create_access()

            legacy_proposals = request.POST.get('initial_proposals')
            command_payload = request.POST.get('proposal_commands')
            if legacy_proposals and command_payload:
                raise ProposalError('invalid')
            commands = parse_proposal_commands(command_payload or legacy_proposals, initial=bool(legacy_proposals))
            if (packing_obj and legacy_proposals and commands) or (
                not packing_obj and any(command.action != 'add' for command in commands)
            ):
                raise ProposalError('invalid')
            rows = self._parse_rows(request)
            state_index = packing_obj.workflow_state_index() if packing_obj else 0

            if packing_obj and state_index > 0 and rows:
                raise PermissionDenied(
                    'Packing items can only be added in the first workflow state.'
                )

            if not packing_obj and not (rows or commands):
                return JsonResponse(
                    {'res': {'ERROR': 'Select at least one order for Packing.'}, 'error_code': 'packing_err_no_order'},
                    status=400,
                )

            with transaction.atomic():
                if packing_obj:
                    # Lock first, then bind/validate the form against the exact
                    # instance that will be saved. Replacing form.instance after
                    # is_valid() discards ModelForm's cleaned values.
                    packing_obj = Packing.objects.select_for_update().get(pk=packing_obj.pk)
                    if not packing_obj.user_has_workflow_access(request.user):
                        raise PermissionDenied('Packing workflow access denied.')

                form = self._build_form(
                    packing_obj=packing_obj,
                    data=request.POST,
                    files=request.FILES,
                    preserve_omitted=bool(pk and commands),
                )
                if not form.is_valid():
                    return JsonResponse(
                        {'res': {'ERROR': form.errors.get_json_data()}, 'error_code': 'packing_err_form_invalid'},
                        status=400,
                    )

                order_ids = {row['order_id'] for row in rows}
                if len(order_ids) != len(rows):
                    raise ValueError('An order cannot be added twice in one request.')

                form.instance.extra_data.request = request
                if not pk:
                    packing_obj = form.save() or form.instance
                if pk and commands:
                    try:
                        require_proposal_editor(request.user, packing_obj)
                    except ProposalError as exc:
                        exc.row = commands[0].row
                        raise
                proposals = lock_proposal_commands(packing_obj, commands)
                order_ids.update(proposal.order_id for proposal in proposals.values())
                order_ids.update(command.target for command in commands if command.action == 'add')
                locked_orders = self._lock_row_orders(packing_obj, order_ids)

                if pk and (not commands or form.has_changed()):
                    packing_obj = form.save() or form.instance
                self._save_warehouse_destination(request, packing_obj)

                existing_rows = self._prepare_carton_sizes(
                    request, packing_obj, rows,
                )
                self._update_existing_rows(
                    request, packing_obj, pre_parsed_rows=existing_rows,
                )

                if rows:
                    if packing_obj.workflow_state_index() > 0:
                        raise PermissionDenied(
                            'Packing items can only be added in the first workflow state.'
                        )

                    for row in rows:
                        error_row = f"actual-{row['order_id']}"
                        order = locked_orders.get(row['order_id'])
                        if not order:
                            raise ValueError('Order is not available.')
                        guard_actual_row_add(packing_obj, order.pk)
                        quantity = validate_new_row(packing_obj, order, request.user, row['quantity'])
                        create_packing_item(
                            packing_obj, order, quantity, request,
                            gross_weight_kg=row['gross_weight_kg'],
                            carton_number=row['carton_number'],
                            carton_quantity=row['carton_quantity'],
                            size=row['size'],
                            brand=(
                                row['brand'] if 'brand' in row
                                else (order.brand.title if order.brand_id else None)
                            ),
                            category=row['category'],
                            main_category=row['main_category'],
                            description=row['description'],
                            volume=resolve_packing_volume(
                                row['volume'], size=row['size'],
                                is_confirmed=row['volume_is_confirmed'],
                            ),
                            volume_is_confirmed=bool(
                                row['volume_is_confirmed'] and row['volume'] is not None
                            ),
                            wh_receipt_quantity=row.get('wh_receipt_quantity'),
                            ruined_quantity=row.get('ruined_quantity'),
                            wh_destination=row.get('wh_destination'),
                        )

                error_row = None
                if not pk:
                    self._create_initial_workflow(packing_obj)
                for command in commands:
                    apply_proposal_command(request, packing_obj, command, proposals, locked_orders)
                self._save_uploaded_files(request, packing_obj, form=form)

        except ProposalError as exc:
            exc.row = exc.row or error_row
            return JsonResponse(proposal_error_payload(exc), status=exc.status)
        except PermissionDenied:
            raise
        except Exception as exc:
            return JsonResponse(
                {'res': {'ERROR': str(exc)}, 'row': error_row, **packing_error_payload(exc)},
                status=400,
            )

        messages.success(request, 'Packing با موفقیت ذخیره شد.')
        return JsonResponse(
            {
                'res': {
                    'url': reverse_lazy(
                        'order:quick_packing',
                        kwargs={'pk': packing_obj.pk},
                    )
                }
            },
            status=200,
        )

    def _render_change_history(self, request, packing_obj):
        """Fetch ONLY the selected model/object audit trail on demand.

        Do not send all Packing and PackingItem logs to the browser and hide
        unrelated records with CSS/JavaScript.
        """
        scope = request.GET.get('audit_scope')
        row_details = []

        if scope == 'header':
            target_model = Packing
            object_id = packing_obj.pk
        elif scope == 'item':
            item_id = request.GET.get('audit_item_id')
            if not item_id or not str(item_id).isdigit():
                raise Http404('Invalid PackingItem id.')
            # The row must belong to this Packing, including soft-deleted rows.
            row_details = list(
                PackingItem.objects.full_queryset()
                .filter(pk=int(item_id), packing_id=packing_obj.pk)
                .values('id', 'part_number', 'order_id', 'order__order_number')
            )
            if not row_details:
                raise Http404('PackingItem not found in this Packing.')
            target_model = PackingItem
            object_id = int(item_id)
        else:
            raise Http404('Invalid change history scope.')

        logs = (
            ChangeLog.objects.filter(
                content_type=ContentType.objects.get_for_model(target_model),
                object_id=object_id,
            )
            .select_related('content_type', 'editor_user', 'creator_user')
            .order_by('-created_date', '-pk')
        )
        history = build_packing_change_history(
            logs, Packing, PackingItem, row_details,
            include_financial=Packing.user_can_view_prices(
                getattr(request, 'user', None),
            ),
        )
        return render(
            request,
            'order/packing/partial/quick_packing_change_history.html',
            {'change_history': history},
        )

    def get(self, request, pk=None, *args, **kwargs):
        packing_obj = self.get_object(pk) if pk else None
        if packing_obj and not packing_obj.user_can_view_workflow(request.user):
            # Assignee changers get a deliberately minimal page. They can see
            # only the current stage/assignee and eligible users, not document
            # details, audit history, files, prices, or the packing item list.
            if not self._can_change_user(packing_obj, user=request.user):
                raise PermissionDenied('Packing document view access denied.')
            if request.GET:
                raise PermissionDenied('Packing document view access denied.')

            state_index = packing_obj.workflow_state_index()
            states = self.flow_config.get('flow_state_list') or []
            current_group = self._flow_group(state_index)
            return render(
                request,
                'order/packing/quick_packing_change_user.html',
                KTLayout.init({
                    'packing_object': packing_obj,
                    'current_state': states[state_index] if state_index < len(states) else '',
                    'workflow_current_user': (
                        packing_obj.workflow_assigned_user(
                            current_group,
                            fallback_first=False,
                        )
                        if current_group else None
                    ),
                    'workflow_group_users': (
                        get_user_model().objects.filter(
                            groups__name=current_group,
                            is_active=True,
                        ).distinct().order_by('id')
                        if current_group else get_user_model().objects.none()
                    ),
                }),
            )

        if request.GET.get('export_excel') is not None:
            if not packing_obj:
                raise Http404('Packing not found.')
            items = list(
                packing_obj.packing_item_rel
                .filter(is_deleted=False)
                .select_related(
                    'order', 'order__currency', 'order__brand',
                    'order__item', 'order__item__brand',
                    'order__item__purchase_group',
                    'order__item__purchase_group__hs', 'order__item__hs',
                    'order__item_trade', 'order__item_trade__brand',
                    'order__item_trade__purchase_group',
                    'order__item_trade__purchase_group__hs',
                    'order__item_trade__hs',
                )
                .order_by('carton_number', 'id')
            )
            attach_order_prices(request.user, items)
            output = build_packing_workbook(
                packing_obj,
                items,
                include_prices=Packing.user_can_view_prices(request.user),
            )
            filename = f"Packing_{packing_obj.packing_number or packing_obj.pk}.xlsx"
            response = HttpResponse(output.getvalue(), content_type=XLSX_CONTENT_TYPE)
            response['Content-Disposition'] = (
                "attachment; filename*=UTF-8''" + quote(filename, safe='')
            )
            return response

        # A provider rate request is separate from saving manual Packing rates.
        # Permission checks happen *before* any paid XE API lookup.
        # Same-page, read-only preview. No new form or page is created.
        if request.GET.get('volume_preview') is not None:
            if packing_obj:
                if not packing_obj.user_has_workflow_access(request.user):
                    raise PermissionDenied('Packing workflow access denied.')
            else:
                self._assert_create_access()
            try:
                proposed = calculate_packing_volume(
                    quantity=request.GET.get('quantity'),
                    size=request.GET.get('size'),
                    carton_quantity=request.GET.get('carton_quantity'),
                    order_id=request.GET.get('order_id'),
                )
            except ValueError as exc:
                return JsonResponse({
                    'calculated_volume': None,
                    **packing_error_payload(exc),
                })
            return JsonResponse({
                'calculated_volume': str(proposed) if proposed is not None else None,
            })

        if request.GET.get('packing_autocomplete') is not None:
            # Existing page, independent read-only suggestion endpoint.
            if packing_obj:
                if not packing_obj.user_has_workflow_access(request.user):
                    raise PermissionDenied('Packing workflow access denied.')
            else:
                self._assert_create_access()
            return JsonResponse({
                'results': packing_label_suggestions(
                    request.GET.get('packing_autocomplete'),
                    request.GET.get('q'),
                ),
            })

        if request.GET.get('audit_scope') is not None:
            if not packing_obj:
                raise Http404('Packing not found.')
            return self._render_change_history(request, packing_obj)

        if packing_obj:
            state_index = packing_obj.workflow_state_index()
            wf_access = packing_obj.user_has_workflow_access(request.user)
        else:
            self._assert_create_access()
            state_index = 0
            wf_access = True

        states = self.flow_config.get('flow_state_list') or []
        can_add_items = bool(
            state_index == 0
            and wf_access
        )
        can_edit_items = bool(packing_obj and wf_access)

        packing_items = []
        if packing_obj:
            packing_items = list(
                packing_obj.packing_item_rel
                .filter(is_deleted=False)
                .select_related('order', 'order__currency')
                .order_by('id')
            )
            if can_edit_items:
                for packing_item in packing_items:
                    packing_item.quick_available_quantity = (
                        packing_item.order.packing_available_quantity(
                            exclude_packing_item=packing_item,
                        )
                    )

        workflow_records = []
        if packing_obj:
            workflow_records = list(
                WorkFlow.objects.filter(
                    object_id=packing_obj.pk,
                    content_type=ContentType.objects.get_for_model(Packing),
                )
                .select_related('from_user', 'to_user', 'creator_user')
                .order_by('created_date', 'id')
            )
        timeline = build_packing_workflow_timeline(
            workflow_records,
            states,
            Packing.normalize_workflow_state_name,
        )

        warehouse_data_saved = (
            self._has_saved_warehouse_data(packing_obj)
            if packing_obj and state_index > 0 else False
        )

        price_access = Packing.user_can_view_prices(request.user)
        form = self._build_form(packing_obj=packing_obj)
        attach_order_prices(request.user, packing_items)
        proposal_rows = selected_proposal_rows(request, packing_obj, packing_items)
        attach_packing_comment_counts(request.user, packing_obj, packing_items, proposal_rows)
        rejected_rows = [row for row in proposal_rows if row[0].status == 'cancelled']
        context = {
            'workflow_stages': timeline['stages'],
            'workflow_history': timeline['history'],
            'form': form,
            'formset': PackingItemFormSet(),
            'packings': packing_items,
            'packing_object': packing_obj,
            'state_index': state_index,
            'flow_state_index': state_index,
            'flow_state_list': states,
            'current_state': states[state_index] if states else None,
            'wf_access': wf_access,
            'is_read_only_view': bool(packing_obj and not wf_access),
            'can_view_prices': price_access,
            'fx_currency_catalog': (
                list(Currency.objects.order_by('title_en', 'pk').values(
                    'id', 'title', 'title_en',
                )) if price_access else []
            ),
            'fx_saved_config': (
                packing_obj.currency_exchange_rates if price_access and packing_obj else {}
            ) or {},
            'fx_can_edit': bool(
                price_access
                and 'currency' in form.fields
                and 'currency_exchange_rates' in form.fields
            ),
            'can_add_items': can_add_items,
            'picker_today': timezone.localdate() if can_add_items and can_plan(request.user) else None,
            'show_packing_planning': can_add_items and can_plan(request.user) and Packing.user_can_create_workflow(request.user),
            'packing_planning_fa': is_farsi(request),
            'can_edit_proposals': can_edit_proposals(request.user, packing_obj),
            'proposal_rows': proposal_rows,
            'rejected_proposal_rows': rejected_rows,
            'rejected_proposal_quantity': sum(row[0].quantity for row in rejected_rows),
            'can_edit_items': can_edit_items,
            'is_superuser': getattr(request.user, 'is_superuser', False) is True,
            'is_warehouse_stage': self._is_warehouse_stage(packing_obj),
            'can_send_to_sepidar': bool(
                packing_obj and wf_access
                and 'انبار' in states
                and state_index == states.index('انبار')
            ),
            'warehouse_options': self._warehouse_choices(),
            'central_wh_id': str(settings.SEPIDAR_CONST_DATA.get('central_wh_id') or ''),
            'can_next': bool(wf_access and packing_obj and state_index < len(states) - 1),
            'can_back': bool(
                wf_access and packing_obj and state_index > 0
                and not warehouse_data_saved
            ),
            'can_change_user': bool(packing_obj and self._can_change_user(packing_obj, user=request.user)),
            'workflow_current_user': (
                packing_obj.workflow_assigned_user(
                    self._flow_group(state_index),
                    fallback_first=False,
                )
                if packing_obj else None
            ),
            'workflow_group_users': (
                get_user_model().objects.filter(
                    groups__name=self._flow_group(state_index),
                    is_active=True,
                ).distinct().order_by('id')
                if packing_obj else get_user_model().objects.none()
            ),
            'flow': list(reversed(workflow_records)),
        }
        return render(request, self.template_name, KTLayout.init(context))

    def get_object(self, pk):
        if not pk:
            return None
        return get_object_or_404(Packing, pk=pk)


class QuickPackingDataTableListView(OrderPriceColumnsMixin, AjaxDatatableView):
    unified = False
    show_forecast = False
    readiness_filter = None
    packing_context = None
    proposal_picker = False

    def dispatch(self, request, *args, **kwargs):
        self.unified = request.GET.get('mode') == 'unified'
        if self.unified and 'packing' in request.GET:
            try:
                packing_id = positive_id(request.GET['packing'])
            except ProposalError:
                raise Http404('Packing not found.')
            self.packing_context = get_object_or_404(Packing, pk=packing_id, is_deleted=False)
            if (not self.packing_context.user_has_workflow_access(request.user)
                    or self.packing_context.workflow_state_index() != 0):
                raise PermissionDenied('Packing order list access denied.')
        elif not Packing.user_can_create_workflow(request.user):
            raise PermissionDenied('Packing order list access denied.')
        if self.unified:
            self.proposal_picker = can_edit_proposals(request.user, self.packing_context)
        self.show_forecast = self.unified and can_plan(request.user)
        params = request.POST if request.method == 'POST' else request.GET
        if (self.show_mac_prices and not can_view_order_payments(request.user)
                and restricted_payment_request(params, request.user)):
            raise PermissionDenied('Restricted Packing order column.')
        if self.show_forecast:
            self.picker_today = timezone.localdate()
            try:
                self.readiness_filter = ReadinessFilter.from_params(params, self.picker_today)
            except ValidationError:
                return HttpResponseBadRequest(
                    'تاریخ یا فیلتر آمادگی معتبر نیست.' if is_farsi(request)
                    else 'Invalid shipping date or readiness filter.'
                )
        else:
            # A stale or forged DataTables schema must fail before the library
            # tries to resolve a column that was withheld at initialization.
            if any(field in params for field in ReadinessFilter.fields) or any(
                key.startswith('columns[') and key.endswith(('[name]', '[data]'))
                and value == 'packing_readiness' for key, value in params.items()
            ):
                raise PermissionDenied('Packing readiness access denied.')

        return super().dispatch(request, *args, **kwargs)

    def render_row_details(self, pk, request=None):
        request = request or self.request
        try:
            row_id = positive_id(pk)
        except ProposalError:
            raise Http404('Order not found.')
        order = self.get_initial_queryset(request).filter(pk=row_id).first()
        if order is None:
            raise Http404('Order not found.')
        if self._row_price_access() and not is_mac_price_viewer(request.user):
            return super().render_row_details(row_id, request)
        fa = is_farsi(request)
        data = {
            'شماره سفارش' if fa else 'Order number': order.order_number,
            'SKU': order.effective_sku,
            'پارت‌نامبر' if fa else 'Part number': order.effective_part_number,
            'برند' if fa else 'Brand': order.effective_brand_title,
            'شرح بازرگانی' if fa else 'Trade description': order.description_trade,
        }
        if is_mac_price_viewer(request.user):
            data.update(order_price_values(order))
        return render_to_string('dw/partial/show_order_list_detail.html', {'data': data}, request=request)

    def get_column_defs(self, request):
        columns = super().get_column_defs(request)
        if is_mac_price_viewer(request.user):
            self.disable_queryset_optimization_only = True
            columns = list(columns)
            columns.insert(2, {
                'name': 'order_prices', 'title': 'قیمت سفارش' if is_farsi(request) else 'Order prices',
                'visible': True, 'searchable': False, 'orderable': False,
            })
        if not self.unified:
            return columns
        # The unified picker reads metadata from the DataTables JSON, not hidden cells.
        columns = [dict(column) for column in columns
                   if 'd-none' not in column.get('className', '').split()]
        for column in columns:
            effective = {'sku': 'effective_sku', 'part_number': 'effective_part_number'}.get(column['name'])
            if effective:
                column.update(searchable=True, sort_field=effective)
        position = next(i for i, column in enumerate(columns) if column['name'] == 'remaining_quantity_in_order')
        columns.insert(position, {
            'name': 'total_quantity', 'sort_field': 'effective_quantity',
            'title': '<span data-key="pk_order_total">Total order quantity</span>',
            'className': 'py-1 total-order-quantity', 'orderable': True, 'searchable': False,
        })
        position = next(i for i, column in enumerate(columns) if column['name'] == 'add_to_packing')
        if self.show_forecast:
            columns.insert(position, {
                'name': 'packing_readiness', 'title': '<span data-key="pk_readiness">Packing readiness</span>',
                'className': 'py-1 packing-readiness', 'orderable': True, 'searchable': False,
            })
        columns[position:position] = [
            {'name': 'packing_stage', 'title': '<span data-key="pk_order_stage">Stage</span>',
             'className': 'py-1 packing-stage', 'orderable': True, 'searchable': False},
            {'name': 'packing_eligibility', 'title': '<span data-key="pk_eligibility">Eligibility</span>',
             'className': 'py-1 packing-eligibility', 'orderable': False, 'searchable': False},
        ]
        return columns

    def filter_queryset(self, params, qs):
        qs = super().filter_queryset(params, qs)
        if self.readiness_filter:
            qs = with_readiness_day(qs, self.picker_today, self.readiness_filter)
        return qs

    def sort_queryset(self, params, qs):
        if not self.unified:
            return super().sort_queryset(params, qs)
        ordering = [order.get_order_mode() for order in params['orders']]
        if self.show_forecast and any(field.lstrip('-') == 'packing_readiness' for field in ordering):
            if not self.readiness_filter:
                qs = with_readiness_day(qs, self.picker_today)
            ordering = [
                F('packing_readiness').desc(nulls_last=True) if field == '-packing_readiness'
                else F('packing_readiness').asc(nulls_last=True) if field == 'packing_readiness'
                else field for field in ordering
            ]
        return qs.order_by(*(ordering or ['-created_date']), 'pk')

    def render_column(self, row, column):
        if column == 'packing_readiness':
            return readiness_cell(row, is_farsi(self.request))
        if column == 'order_prices':
            return ''
        if column == 'final_price':
            # customize_row uses the price annotation and access check. The model
            # property would load three deferred prices for every listed Order.
            return ''
        return super().render_column(row, column)

    def get_response_dict(self, request, paginator, draw_idx, start_pos):
        if not self.unified:
            return super().get_response_dict(request, paginator, draw_idx, start_pos)
        start = max(start_pos, 0)
        page = paginator.object_list[start:start + paginator.per_page]
        if self.show_forecast:
            page = readiness_page(page, self.picker_today)
        data = list(self.prepare_results(request, page))
        pending = other_pending_proposals(
            request.user, (int(row['pk']) for row in data if row['proposal_eligible']), self.packing_context,
        )
        for row in data:
            if row['proposal_eligible']:
                row['other_pending'] = pending[int(row['pk'])]
        return {
            'draw': draw_idx,
            'recordsTotal': self.get_initial_queryset(request).count(),
            'recordsFiltered': paginator.count,
            'data': data,
        }

    model = Order
    title = 'order_list'
    initial_order = [['created_date', 'des']]
    length_menu = [[10, 25, 50], [10, 25, 50]]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'
    show_column_filters = True

    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {
            'name': 'order_number',
            'title': '<span data-key="packing_order_number">Order Number</span>',
            'orderable': True,
            'visible': True,
            'searchable': True,
            'className': 'py-1 order-number',
        },
        {
            'name': 'sku',
            'title': 'SKU',
            'orderable': False,
            'visible': True,
            'searchable': False,
            'className': 'py-1 sku',
        },
        {
            'name': 'part_number',
            'title': '<span data-key="part_number">Part Number</span>',
            'orderable': False,
            'visible': True,
            'searchable': False,
            'className': 'py-1 partnumber',
        },
        {
            'name': 'quantity_in_gio',
            'title': '<span data-key="packing_gio_quantity">GIO Qty</span>',
            'orderable': True,
            'visible': True,
            'searchable': False,
            'className': 'py-1 quantity-in-gio',
        },
        {
            'name': 'available_for_packing',
            'title': '<span data-key="packing_available">Available for Packing</span>',
            'orderable': True,
            'visible': True,
            'searchable': False,
            'className': 'py-1 available-for-packing',
        },
        {
            'name': 'remaining_quantity_in_order',
            'title': '<span data-key="packing_order_remaining">Remaining in Order</span>',
            'orderable': True,
            'visible': True,
            'searchable': False,
            'className': 'py-1 remaining-quantity-in-order',
        },
        {
            'name': 'created_date',
            'title': '<span data-key="created_date">Created Date</span>',
            'orderable': True,
            'visible': True,
        },
        {
            'name': 'description_trade',
            'title': '<span data-key="description_trade">Trade Description</span>',
            'orderable': True,
            'visible': True,
        },
        {
            'name': 'add_to_packing',
            'title': '<span data-key="add">Add</span>',
            'orderable': False,
            'visible': True,
            'searchable': False,
            'className': 'py-1',
        },
        {
            'name': 'id',
            'title': 'id',
            'orderable': False,
            'searchable': False,
            'visible': True,
            'className': 'order d-none',
        },
        {
            'name': 'brand_title',
            'title': 'brand_title',
            'orderable': False,
            'searchable': False,
            'visible': True,
            'className': 'order-brand d-none',
        },
        {
            'name': 'unit_weight',
            'title': 'unit_weight',
            'orderable': False,
            'searchable': False,
            'visible': True,
            'className': 'unit-weight d-none',
        },
        {
            'name': 'final_price',
            'title': 'final_price',
            'orderable': False,
            'searchable': False,
            'visible': True,
            'className': 'final-price d-none',
        },
        {
            'name': 'currency_title',
            'title': 'currency_title',
            'orderable': False,
            'searchable': False,
            'visible': True,
            'className': 'currency-title d-none',
        },
        {
            'name': 'currency_pk',
            'title': 'currency_pk',
            'orderable': False,
            'searchable': False,
            'visible': True,
            'className': 'currency-pk d-none',
        },
        {
            'name': 'show_order_str',
            'title': 'show_order_str',
            'orderable': False,
            'searchable': False,
            'visible': True,
            'className': 'show-order-str d-none',
        },
    ]

    def get_initial_queryset(self, request=None):
        item_weight_subquery = (
            ItemWeight.objects
            .filter(
                sku_id=OuterRef('item_id'),
                creator_user__isnull=False,
            )
            .order_by('-editor_user__groups__name', '-created_date')
            .values('weight')[:1]
        )
        trade_item_weight_subquery = (
            ItemWeight.objects
            .filter(
                sku_id=OuterRef('item_trade_id'),
                creator_user__isnull=False,
            )
            .order_by('-editor_user__groups__name', '-created_date')
            .values('weight')[:1]
        )

        qs = (
            packing_capacity_queryset(scoped_orders((request or self.request).user))
            .annotate(
                effective_sku=Case(
                    When(item_trade__isnull=False, then=F('item_trade__sku')),
                    default=F('item__sku'),
                    output_field=CharField(),
                ),
                effective_part_number=Case(
                    When(item_trade__isnull=False, then=F('item_trade__part_number')),
                    default=F('item__part_number'),
                    output_field=CharField(),
                ),
                effective_unit_weight=Coalesce(
                    Case(
                        When(
                            item_trade__isnull=False,
                            then=Subquery(
                                trade_item_weight_subquery,
                                output_field=FloatField(),
                            ),
                        ),
                        default=Subquery(
                            item_weight_subquery,
                            output_field=FloatField(),
                        ),
                        output_field=FloatField(),
                    ),
                    Value(0.0),
                ),
                effective_unit_price=Coalesce(
                    NullIf(F('price'), Value(0.0)),
                    NullIf(F('price_mac'), Value(0.0)),
                    NullIf(F('price_trade'), Value(0.0)),
                    Value(0.0),
                    output_field=FloatField(),
                ),
                effective_currency_title=Coalesce(
                    F('currency__title_en'),
                    Value(''),
                    output_field=CharField(),
                ),
                # Use an annotation rather than deferred FK traversal:
                # ajax_datatable can defer Order.currency in pagination.
                effective_currency_pk=F('currency_id'),
                # Annotate the brand title instead of select_related('brand'):
                # ajax_datatable uses a deferred-field queryset for paging.
                # Joining a deferred relation via select_related raises
                # FieldError: brand cannot be deferred and traversed.
                effective_brand_title=Coalesce(
                    F('brand__title'),
                    Value(''),
                    output_field=CharField(),
                ),
                quantity_in_gio=F('active_gio'),
                quantity_in_packing=F('active_packing'),
                remaining_quantity_in_order=F('remaining_gio'),
                available_for_packing=F('packing_ready_quantity'),
            )
        )
        actual = Q(
            last_work_flow__current_state_name=PACKING_ALLOCATION_STAGE,
            quantity_in_gio__gt=0, available_for_packing__gt=0,
        )
        if is_mac_price_viewer((request or self.request).user):
            qs = qs.select_related('currency')
        if not self.unified:
            return qs.filter(actual)
        proposal = Q(pk__in=[])
        if self.proposal_picker:
            proposal = proposal_eligibility_filter()
            if self.packing_context:
                pending = self.packing_context.proposals.filter(status='pending').values('order_id')
                proposal &= ~Q(pk__in=pending)
        return qs.annotate(
            packing_stage=F('last_work_flow__current_state_name'),
            remaining_quantity_in_order=F('remaining_packing'),
            actual_eligible=Case(When(actual, then=Value(True)), default=Value(False)),
            proposal_eligible=Case(When(proposal, then=Value(True)), default=Value(False)),
        ).filter(actual | proposal)

    def _row_price_access(self):
        if not hasattr(self, 'price_access'):
            self.price_access = Packing.user_can_view_prices(self.request.user)
        return self.price_access

    def customize_row(self, row, obj):
        row['sku'] = escape(obj.effective_sku or '')
        row['part_number'] = escape(obj.effective_part_number or '')
        row['quantity_in_gio'] = obj.quantity_in_gio or 0
        row['available_for_packing'] = obj.available_for_packing or 0
        row['remaining_quantity_in_order'] = obj.remaining_quantity_in_order or 0
        row['unit_weight'] = obj.effective_unit_weight or 0
        row['brand_title'] = escape(obj.effective_brand_title or '')
        # Hiding a DataTables column does not hide its HTTP response data.
        row['final_price'] = (
            (obj.effective_unit_price or 0)
            if self._row_price_access() else ''
        )
        row['currency_title'] = obj.effective_currency_title or ''
        if self.show_mac_prices:
            prices = order_price_values(obj)
            row.update(prices)
            row['currency'] = row['currency_title'] = escape(prices['currency'])
            row['order_prices'] = escape(order_price_text(prices))
        row['currency_pk'] = (
            str(obj.effective_currency_pk or '')
            if self._row_price_access() else ''
        )
        row['show_order_str'] = mark_safe(
            '<div class="d-flex gap-3">'
            f'<span>{escape(obj.order_number or obj.pk)}</span>'
            f'<span>SKU: {escape(obj.effective_sku or "-")}</span>'
            f'<span>{escape(obj.effective_part_number or "-")}</span>'
            '</div>'
        )
        row['add_to_packing'] = (
            '<button type="button" class="btn btn-sm btn-light-primary action" '
            'data-is-selected="no" onclick="order_to_packing_item(event)">➕</button>'
        )
        if not self.unified:
            return

        fa = is_farsi(self.request)
        stage_fa, stage_en = stage_label(obj.packing_stage, True), stage_label(obj.packing_stage, False)
        reason = actual_unavailable_reason(
            obj.packing_stage, obj.quantity_in_gio, obj.available_for_packing,
        )
        # Removing the visible-table definition for id also removes ajax_datatable's
        # implicit pk. Keep the picker identity independent of rendered columns.
        row.update(
            pk=str(obj.pk),
            packing_stage=format_html(
                '<span data-pk-fa="{}" data-pk-en="{}">{}</span>',
                stage_fa, stage_en, stage_fa if fa else stage_en,
            ),
            actual_eligible=obj.actual_eligible,
            proposal_eligible=obj.proposal_eligible,
            actual_unavailable_reason=reason,
            remaining_gio=obj.remaining_gio,
            total_quantity=obj.effective_quantity,
        )
        if obj.actual_eligible:
            key, label = 'pk_actual_row', ('واقعی' if fa else 'Actual')
        else:
            key, label = 'pk_proposal_only', ('فقط پیشنهاد' if fa else 'Proposal only')
        reason_fa, reason_en, _ = PROPOSAL_ERRORS[reason] if reason else ('', '', None)
        row['packing_eligibility'] = format_html(
            '<span class="badge text-bg-light" data-key="{}">{}</span>'
            '<small class="d-block" data-pk-fa="{}" data-pk-en="{}">{}</small>',
            key, label, reason_fa, reason_en, reason_fa if fa else reason_en,
        )
        default_kind = 'actual' if obj.actual_eligible else 'proposal'
        row['add_to_packing'] = (
            '<button type="button" class="btn btn-sm btn-light-primary action" data-is-selected="no" '
            f'data-kind="{default_kind}" '
            'onclick="order_to_packing_item(event)" aria-label="Add">➕</button>'
        )
        if obj.actual_eligible and obj.proposal_eligible:
            label = 'پیشنهاد' if fa else 'Propose'
            row['add_to_packing'] += (
                '<button type="button" class="btn btn-sm btn-light action ms-1" data-kind="proposal" data-explicit-proposal '
                f'onclick="order_to_packing_item(event)">{label}</button>'
            )


# class SafeFactorView(LoginRequiredMixin, BaseView):
#     safe_methods = {'get_quotation_items_for_factor_safe'}
#     template_name = 'order/packing/quick_packing_create.html'
#     form_class = FactorEditForm
#     model = Factor
#     form_struct = {
#         'form': FactorEditForm,
#         'childes': [
#             {
#                 'form': FactorItemFormset,
#                 'childes': [{}]
#             },
#         ]
#     }
#     flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'Factor')
#     has_flow = True
#     has_formset = True
#     wf_last_step_is_open = True
#     formset_form = FactorItemFormset
#     formset_model = FactorItem
#     formset_fk_field = 'factoritem_set'
#     related_name_fk = 'factoritem_set'
#     wf_last_step_is_open = True
#
#     allow_perms = [f'{model._meta.app_label}.view_{model._meta.model_name}',
#                 f'{model._meta.app_label}.add_{model._meta.model_name}',
#                 f'{model._meta.app_label}.change_{model._meta.model_name}',
#                 f'{model._meta.app_label}.delete_{model._meta.model_name}',
#                 f'{model._meta.app_label}.factor_send_or_delivery_{model._meta.model_name}'
#                 ]
#
#     def get_success_url(self):
#         return reverse_lazy('factor:safe.factor.view', kwargs={'pk': self.object.pk})
#
#     def post(self, request, *args, **kwargs):
#         if self.object is None:
#             is_new = True
#         else:
#             is_new = False
#
#         self.get_form_kwargs()
#
#         self.object = self.get_object()
#         form = self.get_form()
#         if not form.is_valid():
#             return self.render_to_response(self.get_context_data(form=form))
#         form.instance.extra_data.request = self.request
#         self.object = form.save()
#
#         if form.file_model and form.file_groups_2:
#             self.object.save_file(request=self.request,
#                                   file_groups=form.file_groups_2,
#                                   file_model=form.file_model,
#                                   obj=self.object,
#                                   input_prefix='file'
#                                   )
#
#         form_set = self._build_item_formset(data=request.POST, instance=self.object)
#         if not form_set.is_valid():
#             return self.render_to_response(self.get_context_data(form_s=form_set))
#
#         service = SupplyLocationService()
#         try:
#             with transaction.atomic():
#                 for f_s in form_set.forms:
#                     f_s.instance.extra_data.request = self.request
#                 instances = form_set.save(commit=False)  # حذف‌ها را خودمان مدیریت می‌کنیم
#
#                 # ۱) ردیف‌های حذف‌شده: آزادسازی SL + اعتبارسنجی قفل + حذف ردیف
#                 for obj in form_set.deleted_objects:
#                     service.delete_factor_item(obj, request.user)
#
#                 # ۲) ذخیره‌ی ردیف‌های باقی‌مانده
#                 for instance in instances:
#                     instance.extra_data.request = self.request
#                     instance.save()
#                 for fi in self.object.factoritem_set.all():
#                     fi.save_comment(self.request, CommentsForm)
#
#                 # ۳) save_m2m امن — فقط فرم‌هایی که این متد را دارند
#                 for form in form_set.saved_forms:
#                     if hasattr(form, 'save_m2m'):
#                         form.save_m2m()
#
#                 # ۳) sync محل تامین فقط برای ردیف‌های غیرحذفی
#                 if self.state_index < 2:
#                     for idx, form in enumerate(form_set.forms):
#                         if form.instance.pk and not form.cleaned_data.get('DELETE'):
#                             raw = request.POST.get(f'factoritem_set-{idx}-supply_locations')
#                             selections = json.loads(raw or '[]')
#                             service.sync_factor_item(form.instance, selections, request.user)
#
#                 wf_obj = self.submit_flow(is_new=is_new)
#                 self.object.last_work_flow = wf_obj
#                 self.object.save_comment(self.request, CommentsForm)
#                 customer_party_id = getattr(self.object, 'customer_party_id', None)
#                 if customer_party_id and not self.object.notify_number and customer_party_id.customerexpert_set.filter(send_notification=True, phone__icontains='09').exists():
#                     self.object.notify_number = customer_party_id.customerexpert_set.filter(send_notification=True, phone__icontains='09').last().phone
#
#                 self.object.save()
#                 self.tired_q()
#
#                 if 'send_factor_to_sepidar' in self.request.POST:
#                     self.send_factor_to_sepidar()
#
#                 if 'new_address' in self.request.POST:
#                     self.save_new_address()
#
#         except ValidationError as e:
#             form_set._non_form_errors = form_set.error_class([str(e)])
#             form_set.non_form_errors = form_set.error_class([str(e)])
#             return self.render_to_response(self.get_context_data(form_s=form_set))
#
#         return redirect(self.get_success_url())
#
#
#         return super().post(request, *args, **kwargs)
#
#     def submit_flow(self, is_new):
#         groups = {
#                     0: {"group": "sales_user", "state_name": "پیش‌نویس"},
#                     1: {"group": "sales_admin", "state_name": "تایید مدیر فروش"},
#                     2: {"group": "wh_admin", "state_name": "تخصیص کارشناس انبار"},
#                     3: {"group": "factor_collector", "state_name": "جمع‌‌آوری"},
#                     4: {"group": "factor_final_check", "state_name": "چک نهایی"},
#                     5: {"group": "factor_send_or_delivery", "state_name": "ارسال یا تحویل"},
#                     6: {"group": "factor_delivery_approve", "state_name": "تایید تحویل"},
#                     7: {"group": "factor_delivery_approve", "state_name": "مرحله نهایی"},
#                 }
#
#         last_flow = self.object.last_work_flow
#         current_state_index = self.state_index
#         if 0 < current_state_index < 7:
#             next_state_index = getattr(self, 'state_index') + 1
#             previews_state_index = getattr(self, 'state_index') - 1
#
#         if current_state_index == 0:
#             next_state_index = getattr(self, 'state_index') + 1
#             previews_state_index = 0
#
#         if current_state_index == 7:
#             next_state_index = 7
#             previews_state_index = getattr(self, 'state_index') - 1
#
#         current_group_name = groups.get(current_state_index).get('group')
#         next_group_name = groups.get(next_state_index).get('group')
#         previews_group_name = groups.get(previews_state_index).get('group')
#
#         current_state_name = groups.get(current_state_index).get('state_name')
#         next_state_name = groups.get(next_state_index).get('state_name')
#         previews_state_name = groups.get(previews_state_index).get('state_name')
#
#         if 'next' in self.request.POST:  # 3 next
#             current_group_last_wf_obj = self.object.workflows.filter(belong_to_group=next_group_name)
#             if current_group_last_wf_obj:
#                 to_user = current_group_last_wf_obj.latest("pk").from_user
#             else:
#                 next_state_user = get_user_model().objects.filter(groups__name=next_group_name)
#                 to_user = next_state_user.last()
#
#             wf = WorkFlow.objects.create(action='next', flow_name='factor',creator_user=self.request.user,
#                                          editor_user=self.request.user, wf_status=3, from_user=last_flow.to_user,
#                                          to_user=to_user,
#                                          content_type=self.model.content_type(), object_id=self.object.pk,
#                                          belong_to_group=current_group_name, current_state_name=next_state_name,
#                                          wf_description=self.request.POST.get('wf_description'),
#                                          state=current_state_name)
#             return wf
#         elif 'draft' in self.request.POST and (is_new or not last_flow):  # 5 first draft
#             wf = WorkFlow.objects.create(action='draft', flow_name='factor', wf_status=5,
#                                          creator_user=self.request.user,
#                                          editor_user=self.request.user,
#                                          from_user=self.request.user,
#                                          to_user=self.request.user,
#                                          content_type=self.model.content_type(), object_id=self.object.pk,
#                                          belong_to_group=current_group_name, current_state_name=current_state_name,
#                                          wf_description=self.request.POST.get('wf_description'),
#                                          state=current_state_name)
#             return wf
#
#         elif 'back' in self.request.POST:  # 2 back
#             current_group_last_wf_obj = self.object.workflows.filter(belong_to_group=previews_group_name).latest("pk")
#             if current_group_last_wf_obj:
#                 to_user = current_group_last_wf_obj.from_user
#             else:
#                 previews_state_user = get_user_model().objects.filter(groups__name=previews_group_name)
#                 to_user = previews_state_user.first()
#
#             wf = WorkFlow.objects.create(action='back', flow_name='factor',creator_user=self.request.user,
#                                          editor_user=self.request.user, wf_status=2,
#                                          from_user=last_flow.to_user,
#                                          to_user=to_user,
#                                          content_type=self.model.content_type(), object_id=self.object.pk,
#                                          belong_to_group=current_group_name, current_state_name=previews_state_name,
#                                          wf_description=self.request.POST.get('wf_description'),
#                                          state=current_state_name)
#             return wf
#
#         elif 'change_user' in self.request.POST:  # 4 change user
#             to_user = self.request.POST.get('to_current_group_user')
#             wf = WorkFlow.objects.create(action='change user', flow_name='factor', creator_user=self.request.user,
#                                          editor_user=self.request.user, wf_status=4,
#                                          from_user=last_flow.to_user,
#                                          to_user_id=to_user,
#                                          content_type=self.model.content_type(), object_id=self.object.pk,
#                                          belong_to_group=current_group_name, current_state_name=current_state_name,
#                                          wf_description=self.request.POST.get('wf_description'),
#                                          state=current_state_name)
#             return wf
#
#         return last_flow
#
#     def tired_q(self):
#         if not self.object.q:
#             return
#
#         try:
#             pass
#         except Exception as e:
#             pass
#
#     def form_valid(self, form):
#         try:
#             condition = self.object and self.object.last_work_flow.current_state_name == 'جمع‌‌آوری' and 'next' in self.request.POST
#         except Exception as e:
#             condition = False
#         if condition:
#             self.form.instance.collecting_end_time = timezone.now()
#         obj_before_save = self.object
#         res = super().form_valid(form)
#         self.factor_service()
#
#         if 'next' in self.request.POST and not self.object.is_need_sales_admin_confirmation() and self.object.is_all_supplied and self.state_index == 0:
#             # "بدون نیاز به تایید مدیر فروش" and "بدون نیاز به تامین کالا" and "در مرحله پیش نویس هستیم" and 'next':
#             next = "مرحله تایید مدیر فروش"
#             wf_data = {
#                 'state': self.flow_config.get('flow_state_list')[self.state_index + 1],
#                 'wf_description': 'بدون نیاز به تایید مدیر فروش',
#                 'from_user': self.request.user,
#                 'to_user': get_user_model().objects.filter(groups__name='wh_admin').last(),
#                 'current_state_name': self.flow_config.get('flow_state_list')[self.state_index + 2],
#                 'object_id': self.object.pk,
#             }
#             self.save_flow(self.request, **wf_data)
#
#         elif 'next' in self.request.POST and not self.object.is_need_sales_admin_confirmation() and not self.object.is_all_supplied and self.state_index == 0:
#             # "بدون نیاز به تایید مدیر فروش" and "در مرحله پیش نویس هستیم" and "next": و کالا تامیین نشده
#             next = "تاید مدیر فروش"
#             wf_data = {
#                 'state': self.flow_config.get('flow_state_list')[self.state_index + 1],
#                 'wf_description': 'بدون نیاز به تایید مدیر فروش',
#                 'from_user': self.request.user,
#                 'to_user': self.object.creator_user, # get_user_model().objects.filter(groups__name='wh_admin').first(),
#                 'current_state_name': self.flow_config.get('flow_state_list')[self.state_index + 2],
#                 'object_id': self.object.pk,
#             }
#             self.save_flow(self.request, **wf_data)
#
#         if 'back' in self.request.POST and not self.object.is_need_sales_admin_confirmation() and self.state_index == 2:
#             # "بدون نیاز به تایید مدیر فروش" and "بدون نیاز به تامین کالا" and "در مرحله تخصیص کارشناس انبار هستیم" and 'back':
#             back = "مرحله تایید مدیر فروش"
#             wf_data = {
#                 'wf_status': 2,  # back
#                 'state': self.flow_config.get('flow_state_list')[self.state_index - 1],
#                 'wf_description': 'کالا موجود در انبار',
#                 'from_user': self.request.user,
#                 'to_user': self.object.creator_user, # get_user_model().objects.filter(groups__name='wh_admin').first(),
#                 'current_state_name': self.flow_config.get('flow_state_list')[self.state_index - 2],
#                 'object_id': self.object.pk,
#             }
#             self.save_flow(self.request, **wf_data)
#
#         if 'send_factor_to_sepidar' in self.request.POST:
#             self.send_factor_to_sepidar()
#
#         self.object.need_financial_approval = True
#         if obj_before_save and obj_before_save.accounting_confirm:
#             self.object.accounting_confirm = True
#         self.object.save()
#         return res
#
#     @timer
#     def get_context_data(self, **kwargs):
#         print('get context data')
#         context = super().get_context_data(**kwargs)
#         context['f_warning'] = []
#
#         if self.request.method == "POST":
#             for f in context['form_s'].forms:
#                 f.initial['supply_locations'] = self.request.POST.get(f'{f.prefix}-supply_locations')
#             # [self.request.POST.get(f'{x.prefix}-supply_locations') for x in context['form_s'].forms]
#             context["form_s"] = context['form_s']
#             context["form"] = self._build_factor_form(
#                 data=self.request.POST,
#                 instance=self.object,
#             )
#         else:
#             initial = dict()
#             if self.object:
#                 Notification.notify_customer_for_factor(self.object, self.request)
#                 if self.object.last_work_flow and (self.object.last_work_flow.to_user == self.request.user or self.object.last_work_flow.to_user.team == self.request.user):
#                     context['allow_cancel'] = self.object.last_work_flow.to_user
#                 if self.request.user.is_superuser:
#                     context['allow_cancel'] = self.object.last_work_flow.to_user
#
#                 if not self.object.is_all_supplied2:
#                     context['f_warning'].append('همه ردیف ها تامین نشده یا سفارش در راه دارد')
#                     if self.state_index >= 4:
#                         context['allow_next'] = False
#
#                 if self.object.is_reserve:
#                     context['allow_next'] = False
#                     context['f_warning'].append('فاکتور های رزرو امکان خروج از پیش نویس را ندارند.')
#
#                 if self.object and self.state_index == 4 and (self.object.need_financial_approval and not self.object.accounting_confirm):
#                     context['f_warning'].append('نیاز به تایید مالی دارد.')
#                     context['allow_next'] = False
#
#                 if self.object and self.state_index == 5 and not self.object.sepidar_id:
#                     context['allow_next'] = False
#                     context['f_warning'].append('فاکتور به سپیدار ارسال نشده')
#
#                 if self.object.sepidar_id:
#                     context['allow_back'] = False
#                     context['f_warning'].append('فاکتوری که به سپیدار ارسال شده امکان عودت ندارد')
#
#                 exclude_qi_id = self.object.factoritem_set.values_list('qi')
#                 other_qi = QuotationItem.objects.filter(quotation=self.object.q).exclude(pk__in=exclude_qi_id)
#                 initial = [
#                     {
#                         'goods_code': row.goods_code_fk.pk,  # FK → فقط pk بده
#                         'part_number_show': row.goods_code_fk.part_number or "",
#                         'quantity': row.quantity or 0,
#                         'price': row.final_price or 0,
#                         'discount_per_item': row.discount_per_item or 0,
#                         'qi': row.pk,
#                         'DELETE': True,
#                         # ... سایر فیلدهای FactorItem
#                     }
#                     for row in other_qi
#                 ]
#             else:
#                 context['allow_next'] = False
#             context["form_s"] = self._build_item_formset(
#                 instance=self.object, initial=initial
#             )
#             if not self.object:
#                 self.template_name = 'factor/safe_factor_create.html'
#
#         context["factor"] = self.object
#         context["object"] = self.object
#         context["app_name"] = 'factor'
#
#
#         return context
#
#     @timer
#     def dispatch(self, request, *args, **kwargs):
#         view_name = self.request.GET.get('view_name', None)
#         if view_name in self.__class__.safe_methods and hasattr(self, view_name):
#             method = getattr(self, view_name)
#             return method(request, *args, **kwargs)
#
#         return super().dispatch(request, *args, **kwargs)
#
#     def _get_factor_allowed_fields(self):
#         permissions = self.request.user.get_all_permissions()
#         user_exist_perm = []
#         allowed_hidden = []
#         allowed_edit = []
#         allowed_show = []
#         for p in permissions:
#             exist_perm = FACTOR_FIELDS_BY_PERMISSION.get(p, None)
#             if exist_perm:
#                 user_exist_perm.append(exist_perm)
#
#         for perm in user_exist_perm:
#             if perm:
#                 data = perm.get(self.state_index or 0)
#                 if data:
#                     allowed_hidden += data['hidden']
#                     allowed_edit += data['edit']
#                     allowed_show += data['show']
#
#         if not allowed_edit and not allowed_show:
#             raise PermissionDenied("شما دسترسی لازم برای ویرایش این فاکتور را ندارید.")
#         hidden = []
#         edit = []
#         show = []
#         for h in allowed_hidden:
#             if h not in hidden:
#                 hidden.append(h)
#
#         for e in allowed_edit:
#             if e not in edit:
#                 edit.append(e)
#
#         for s in allowed_show:
#             if s not in show:
#                 show.append(s)
#         # allowed_hidden = list(set(allowed_hidden))
#         # allowed_edit = list(set(allowed_edit))
#         # allowed_show = list(set(allowed_show))
#         return edit, hidden, show
#         return allowed_edit, allowed_hidden, allowed_show
#
#     def _get_factor_item_allowed_fields(self):
#         # permissions = _get_permission_list(self.request.user)
#         permissions = self.request.user.get_all_permissions()
#         user_exist_perm = []
#         allowed_hidden = []
#         allowed_edit = []
#         allowed_show = []
#         for p in permissions:
#             exist_perm = FACTOR_ITEM_FIELDS_BY_PERMISSION.get(p, None)
#             if exist_perm:
#                 user_exist_perm.append(exist_perm)
#
#         for perm in user_exist_perm:
#             if perm:
#                 data = perm.get(self.state_index or 0)
#                 if data:
#                     allowed_hidden += data['hidden']
#                     allowed_edit += data['edit']
#                     allowed_show += data['show']
#
#         if not allowed_edit and not allowed_show:
#             raise PermissionDenied("شما دسترسی لازم برای ویرایش این فاکتور را ندارید.")
#         return allowed_edit, allowed_hidden, allowed_show
#
#     @timer
#     def _get_factor_item_formset(self, user, data=None, instance=None, initial=None, *args, **kwargs):
#         """
#         یک inline formset برای FactorItem با فیلدهای محدودشده بر اساس گروه کاربر برمی‌گرداند.
#         """
#         if initial and data is None:
#             extra = len(initial)
#         else:
#             extra = 0
#         edit, hidden, show = self._get_factor_item_allowed_fields()
#
#         # یک فرم پویا با فیلدهای مجاز می‌سازیم
#         class _FactorItemForm(FactorItemForm):
#             def __init__(self, *args, **kwargs):
#                 super().__init__(*args, allowed_fields=edit, allowed_hidden=hidden, **kwargs)
#
#         FactorItemInlineFormset = inlineformset_factory(
#             Factor,
#             FactorItem,
#             form=_FactorItemForm,
#             formset=FactorItemInlineFormSetBase,
#             extra=extra,  # ردیف خالی اضافه نمی‌شود؛ در template با JS مدیریت کنید
#             can_delete=True,
#         )
#
#         kwargs = {
#             'data': data,
#             'instance': instance,
#             'prefix': 'factoritem_set',
#             'form_kwargs': kwargs,  # هرچه الان پاس می‌دهی
#             # 'form_kwargs': {'user': self.request.user},  # هرچه الان پاس می‌دهی
#         }
#         if initial and data is None:
#             kwargs['initial'] = initial
#         return FactorItemInlineFormset(*args, **kwargs)
#
#     @timer
#     def _build_factor_form(self, data=None, instance=None, initial=None, **kwargs):
#         allowed, hidden, show = self._get_factor_allowed_fields()
#         return FactorEditForm(allowed_fields=allowed, allowed_hidden=hidden, only_show=show, data=data, instance=instance, initial=initial, **kwargs)
#
#     def _build_item_formset(self, data=None, instance=None, initial=None, **kwargs):
#         return self._get_factor_item_formset(self.request.user, data=data, instance=instance, initial=initial, **kwargs)
#
#     def get_initial(self):
#         initial = super().get_initial()
#         source_pk = self.request.GET.get('pk')  # /factor/create/?from=123
#
#         # فقط در GETِ حالت create
#         if source_pk and self.request.method == 'GET':
#             quotation = Quotation.objects.filter(pk=source_pk).first()
#             initial.update({
#                 'customer': quotation.customer_party_id.sepidar_party_id,  # FK → فقط pk
#                 'currency': quotation.currency_ref.pk,
#                 'description': quotation.description,
#                 'sale_type': quotation.sale_type,
#                 'self_discount': quotation.self_discount,
#                 'is_official': quotation.is_official,
#                 'official_value': quotation.official_value,
#             })
#         return initial
#     # ── django UpdateView hooks ───────────────────────────────────────────────
#
#     def get_form(self, form_class=None):
#         return self._build_factor_form(**self.get_form_kwargs())
#
#     def get_quotation_items_for_factor_safe(self, request, *args, **kwargs):
#         pk = self.request.GET.get('pk')
#         from workflow.forms import WorkFlowModelForm
#         flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'Factor')
#         quotation = Quotation.objects.filter(pk=pk).first()
#         qis = QuotationItem.objects.filter(quotation_id=pk).select_related('goods_code_fk', 'quotation')
#         context = self.get_context_data()
#
#         qis_data = [
#                         {
#                             'goods_code': row.goods_code_fk.pk,  # FK → فقط pk بده
#                             'quantity': row.quantity,
#                             'price': row.final_price,
#                             'discount_per_item': row.discount_per_item,
#                             'part_number_show': row.goods_code_fk.part_number,
#                         }
#                         for row in qis
#                     ]
#
#         def num(v):
#             return v if v is not None else 0
#
#         return JsonResponse({
#             "id": quotation.pk,
#             # ── فیلدهای ساده‌ی فاکتور ──
#             "description": quotation.description or "",
#             "date": quotation.date.isoformat() if getattr(quotation, "date", None) else "",
#             # ── فیلدهای Select2 فاکتور (id + برچسب) ──
#             "customer_id": quotation.customer_party_id.sepidar_party_id,
#             "customer_name": str(quotation.customer_party_id) if quotation.customer_party_id else "",
#             "currency_id": quotation.currency_ref.pk,
#             "currency_name": str(quotation.currency_ref) if quotation.currency_ref else "",
#             # ── ردیف‌ها ──
#             "rows": [
#                 {
#                     "goods_code_id": r.goods_code_fk.pk,
#                     "part_number_show": str(r.goods_code_fk.part_number) if r.goods_code_fk else "",
#                     "quantity": num(r.quantity),
#                     "price": num(r.final_price),
#                     "discount_per_item": num(getattr(r, "discount_per_item", 0)),
#                 }
#                 for r in quotation.q.all()
#             ],
#         })
#
#         html = render_to_string('factor/safe_factor_create.html', context, request=self.request)
#         return JsonResponse({'res': html})

def expert_list_api(request):
    User = get_user_model()
    users = User.objects.filter(is_active=True)
    experts = [
        {'id': u.id, 'username': u.username}
        for u in users if u.base_group == 'trade'
    ]
    return JsonResponse(experts, safe=False)


def my_orders(request, *args, **kwargs):
    my_orders_ = Order.objects.filter(trade_user=request.user, last_work_flow__current_state_name='تایید بازرگانی').values_list('id', flat=True)
    my_orders_count = my_orders_.count()
    return JsonResponse({'res': list(my_orders_), 'count': my_orders_count}, safe=False)
